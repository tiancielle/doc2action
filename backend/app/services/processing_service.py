from sqlalchemy.orm import Session
from app.models import Resource, Module, ProcessingJob, ResourceStatus, DocumentType
from app.services.document_extractor import extract_text, ExtractionResult
from app.services.gemini_classifier import ClassificationRequest, classifier
from app.services.n8n_client import notify_document_classified
from app.config import settings
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class ProcessingStatus:
    PENDING = "pending"
    EXTRACTING = "extracting"
    CLASSIFYING = "classifying"
    AWAITING_REVIEW = "awaiting_review"
    COMPLETED = "completed"
    FAILED = "failed"
    DUPLICATE = "duplicate"


def create_processing_job(db: Session, resource_id: int) -> ProcessingJob:
    """Create a new processing job for a resource"""
    job = ProcessingJob(
        resource_id=resource_id,
        status=ProcessingStatus.PENDING,
        started_at=datetime.utcnow()
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def update_processing_job(db: Session, job_id: int, status: str, 
                          current_step: str = None, error_message: str = None) -> ProcessingJob:
    """Update a processing job's status"""
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        return None
    
    job.status = status
    if current_step:
        job.current_step = current_step
    if error_message:
        job.error_message = error_message
    if status in [ProcessingStatus.COMPLETED, ProcessingStatus.FAILED, ProcessingStatus.DUPLICATE]:
        job.completed_at = datetime.utcnow()
    
    db.commit()
    db.refresh(job)
    return job


def process_document(db: Session, resource_id: int) -> ProcessingJob:
    """
    Process a document: extract text and classify with AI
    
    Args:
        db: Database session
        resource_id: ID of the resource to process
    
    Returns:
        Updated ProcessingJob
    """
    # Get resource
    resource = db.query(Resource).filter(Resource.id == resource_id).first()
    if not resource:
        logger.error(f"Resource {resource_id} not found")
        return None
    
    # Check if resource is a duplicate
    if resource.status == ResourceStatus.DUPLICATE:
        job = create_processing_job(db, resource_id)
        return update_processing_job(db, job.id, ProcessingStatus.DUPLICATE, "Duplicate file detected")
    
    # Create processing job
    job = create_processing_job(db, resource_id)
    logger.info(f"[job {job.id}] Start processing resource {resource_id} ({resource.mime_type}, {resource.file_path})")

    try:
        # Step 1: Extract text
        logger.info(f"Extracting text from resource {resource_id}")
        job = update_processing_job(db, job.id, ProcessingStatus.EXTRACTING, "Extracting text from document")
        
        extraction_result = extract_text(resource.file_path, resource.mime_type)
        
        if not extraction_result.success:
            logger.error(f"Text extraction failed: {extraction_result.error_message}")
            if extraction_result.is_scanned:
                # OCR not supported yet
                job = update_processing_job(
                    db, job.id, ProcessingStatus.FAILED, "Extraction failed",
                    error_message="Scanned PDF detected - OCR not yet supported"
                )
            else:
                job = update_processing_job(
                    db, job.id, ProcessingStatus.FAILED, "Extraction failed",
                    error_message=f"Extraction failed: {extraction_result.error_message}"
                )
            return job
        
        # Store extracted text
        resource.extracted_text = extraction_result.text
        db.commit()
        logger.info(f"[job {job.id}] Extracted {len(extraction_result.text)} characters")
        
        # Step 2: Classify with AI
        logger.info(f"Classifying resource {resource_id} with {classifier.provider.name} ({classifier.model_name})")
        job = update_processing_job(db, job.id, ProcessingStatus.CLASSIFYING, "Classifying with AI")
        
        # Get available modules
        modules = db.query(Module).all()
        modules_list = [
            {
                "id": m.id,
                "name": m.name,
                "code": m.code,
                "description": m.description
            }
            for m in modules
        ]
        
        # Get allowed document types
        allowed_types = [dt.value for dt in DocumentType]
        
        # Prepare classification request
        classification_request = ClassificationRequest(
            document_text=extraction_result.text,
            modules=modules_list,
            allowed_document_types=allowed_types
        )
        
        # Classify
        classification = classifier.classify(classification_request)
        
        if not classification:
            logger.error(f"Classification failed for resource {resource_id}: {classifier.last_error}")
            job = update_processing_job(
                db, job.id, ProcessingStatus.FAILED, "Classification failed",
                error_message=f"AI service error: {classifier.last_error}"
            )
            return job
        
        # Step 3: Update resource with classification results
        logger.info(f"Classification results: type={classification.document_type}, module={classification.suggested_module_id}")
        
        # Update resource metadata
        resource.title = classification.suggested_title
        resource.description = classification.description
        resource.document_type = DocumentType(classification.document_type)
        resource.predicted_module_id = classification.suggested_module_id
        resource.classification_confidence = classification.confidence
        resource.review_required = classification.requires_review
        
        # If confidence is high and auto-publish is enabled, and review not required
        if (settings.ai_auto_publish_enabled and 
            classification.confidence >= settings.ai_confidence_threshold and
            not classification.requires_review):
            resource.status = ResourceStatus.PUBLISHED
            resource.module_id = classification.suggested_module_id
            job = update_processing_job(db, job.id, ProcessingStatus.COMPLETED, "Auto-published")
        else:
            # Send to review queue
            resource.status = ResourceStatus.AWAITING_REVIEW
            job = update_processing_job(db, job.id, ProcessingStatus.AWAITING_REVIEW, "Awaiting professor review")
        
        db.commit()

        logger.info(f"[job {job.id}] Processing completed for resource {resource_id}: "
                    f"job={job.status}, resource={resource.status.value}, confidence={classification.confidence}")

        # Step 4: hand the document to n8n (actions layer, LifeOS logic) in the background; never blocking
        try:
            module = resource.module or resource.predicted_module
            notify_document_classified(resource, module.name if module else None)
        except Exception as e:  # the document stays classified whatever happens
            logger.warning(f"Envoi à n8n impossible pour la ressource {resource_id}: {e}")
        return job
        
    except Exception as e:
        logger.exception(f"Processing failed for resource {resource_id}: {e}")
        db.rollback()
        job = update_processing_job(
            db, job.id, ProcessingStatus.FAILED, "Processing error",
            error_message=f"Processing error: {str(e)}"
        )
        return job


def retry_processing(db: Session, job_id: int) -> ProcessingJob:
    """
    Retry a failed processing job
    
    Args:
        db: Database session
        job_id: ID of the job to retry
    
    Returns:
        New ProcessingJob
    """
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        return None
    
    # Don't retry if already completed or duplicate
    if job.status in [ProcessingStatus.COMPLETED, ProcessingStatus.DUPLICATE]:
        return job
    
    # Check if resource already has human-approved metadata
    resource = db.query(Resource).filter(Resource.id == job.resource_id).first()
    if resource and resource.module_id and not resource.review_required:
        logger.warning(f"Resource {job.resource_id} already has approved metadata, skipping retry")
        return job
    
    # Create new job and process
    return process_document(db, job.resource_id)
