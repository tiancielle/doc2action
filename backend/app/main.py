from fastapi import FastAPI, Depends, HTTPException, status, UploadFile, File, Form, BackgroundTasks, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from datetime import date, datetime, timedelta
import tempfile
import os
import io
import hmac
import zipfile
import hashlib
import uuid
from urllib.parse import quote
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response, StreamingResponse
from typing import Literal, Optional, List

from app.database import get_db, engine, Base
from app.models import User, Module, Resource, UserRole, ResourceStatus, DocumentType, ProcessingJob, Action, ActionState, PersonalSource
from app.schemas import (
    UserCreate, UserResponse, UserLogin, Token,
    ModuleCreate, ModuleUpdate, ModuleResponse,
    ResourceCreate, ResourceUpdate, ResourceResponse, ResourceListResponse,
    ProcessingJobResponse, DashboardStats,
    N8nActionsPayload, ActionResponse, ActionUpdate, PersonalSourceResponse, PersonalSourceResult,
)
from app.services import personal_extraction
from app.services.actions.validation import action_key
from app.services.actions_service import (
    calendar_ics, done_ids, matches_filter, planning, priorite, set_done, sort_key, store_personal_actions,
    sync_actions, visible_actions_query,
)
from app.services.document_extractor import extract_text
from app.auth import (
    verify_password, get_password_hash, create_access_token,
    get_current_user, require_admin, require_professor_or_admin,
    settings
)
from app.config import settings
from app.services.processing_service import process_document, retry_processing, ProcessingStatus
import logging

# Make app loggers (processing pipeline, Gemini classifier) visible in the uvicorn terminal
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [%(name)s] %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)

# Create tables
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Smart Academic Hub API", version="1.0.0")

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Auth endpoints
@app.post("/api/v1/auth/login", response_model=Token)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password"
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user"
        )
    
    access_token_expires = timedelta(minutes=settings.access_token_expire_minutes)
    access_token = create_access_token(
        data={"sub": user.email}, expires_delta=access_token_expires
    )
    
    return Token(
        access_token=access_token,
        user=UserResponse.model_validate(user)
    )


@app.post("/api/v1/auth/logout")
async def logout():
    # With HttpOnly cookies, logout is handled by client-side cookie deletion
    return {"message": "Successfully logged out"}


@app.get("/api/v1/auth/me", response_model=UserResponse)
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)


# Module endpoints
@app.get("/api/v1/modules", response_model=List[ModuleResponse])
async def get_modules(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    modules = db.query(Module).offset(skip).limit(limit).all()
    return [_module_response(db, m) for m in modules]


def _module_response(db: Session, module: Module) -> ModuleResponse:
    response = ModuleResponse.model_validate(module)
    response.resource_count = db.query(Resource).filter(
        Resource.module_id == module.id, Resource.status == ResourceStatus.PUBLISHED
    ).count()
    return response


@app.get("/api/v1/modules/{module_id}", response_model=ModuleResponse)
async def get_module(module_id: int, db: Session = Depends(get_db)):
    module = db.query(Module).filter(Module.id == module_id).first()
    if not module:
        raise HTTPException(status_code=404, detail="Module not found")
    return _module_response(db, module)


@app.post("/api/v1/modules", response_model=ModuleResponse)
async def create_module(
    module: ModuleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    if module.code and db.query(Module).filter(Module.code == module.code).first():
        raise HTTPException(status_code=400, detail=f"Un module avec le code {module.code} existe déjà")
    db_module = Module(**module.model_dump())
    db.add(db_module)
    db.commit()
    db.refresh(db_module)
    return ModuleResponse.model_validate(db_module)


@app.patch("/api/v1/modules/{module_id}", response_model=ModuleResponse)
async def update_module(
    module_id: int,
    module_update: ModuleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    db_module = db.query(Module).filter(Module.id == module_id).first()
    if not db_module:
        raise HTTPException(status_code=404, detail="Module not found")
    
    updates = module_update.model_dump(exclude_unset=True)
    if updates.get("code") and db.query(Module).filter(Module.code == updates["code"], Module.id != module_id).first():
        raise HTTPException(status_code=400, detail=f"Un module avec le code {updates['code']} existe déjà")
    for field, value in updates.items():
        setattr(db_module, field, value)
    
    db.commit()
    db.refresh(db_module)
    return ModuleResponse.model_validate(db_module)


@app.delete("/api/v1/modules/{module_id}")
async def delete_module(
    module_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    db_module = db.query(Module).filter(Module.id == module_id).first()
    if not db_module:
        raise HTTPException(status_code=404, detail="Module not found")
    
    # Check if module has resources
    resource_count = db.query(Resource).filter(Resource.module_id == module_id).count()
    if resource_count > 0:
        raise HTTPException(
            status_code=400,
            detail=f"Impossible de supprimer : ce module contient {resource_count} ressource(s). Déplacez-les d'abord."
        )
    
    db.delete(db_module)
    db.commit()
    return {"message": "Module deleted successfully"}


# Resource endpoints
@app.get("/api/v1/resources", response_model=List[ResourceListResponse])
async def get_resources(
    skip: int = 0,
    limit: int = 100,
    module_id: Optional[int] = None,
    document_type: Optional[DocumentType] = None,
    status: Optional[ResourceStatus] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Resource).join(User, Resource.uploaded_by_id == User.id).outerjoin(Module, Resource.module_id == Module.id)
    
    # Students only see published resources
    if current_user.role == UserRole.STUDENT:
        query = query.filter(Resource.status == ResourceStatus.PUBLISHED)
    
    if module_id:
        query = query.filter(Resource.module_id == module_id)
    if document_type:
        query = query.filter(Resource.document_type == document_type)
    if status:
        query = query.filter(Resource.status == status)
    if search:
        query = query.filter(Resource.title.contains(search))
    
    resources = query.offset(skip).limit(limit).all()
    
    result = []
    for r in resources:
        r_dict = ResourceListResponse.model_validate(r).model_dump()
        r_dict['uploader_name'] = r.uploader.full_name
        if r.module:
            r_dict['module_name'] = r.module.name
        result.append(ResourceListResponse(**r_dict))
    
    return result


@app.get("/api/v1/resources/{resource_id}", response_model=ResourceListResponse)
async def get_resource(
    resource_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    resource = db.query(Resource).filter(Resource.id == resource_id).first()
    if not resource:
        raise HTTPException(status_code=404, detail="Resource not found")
    
    # Students can only access published resources
    if current_user.role == UserRole.STUDENT and resource.status != ResourceStatus.PUBLISHED:
        raise HTTPException(status_code=403, detail="Access denied")

    response = ResourceListResponse.model_validate(resource)
    response.uploader_name = resource.uploader.full_name if resource.uploader else None
    response.module_name = resource.module.name if resource.module else None
    return response


@app.post("/api/v1/resources", response_model=ResourceResponse)
async def create_resource(
    title: str = Form(...),
    description: Optional[str] = Form(None),
    document_type: Optional[DocumentType] = Form(None),
    module_id: Optional[int] = Form(None),
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_professor_or_admin)
):
    # Validate file type
    if file.content_type not in ["application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"]:
        raise HTTPException(status_code=400, detail="Only PDF and DOCX files are allowed")
    
    # Validate file size
    file_content = await file.read()
    if len(file_content) > settings.max_upload_size:
        raise HTTPException(status_code=400, detail="File too large")
    
    # Calculate SHA256
    file_sha256 = hashlib.sha256(file_content).hexdigest()
    
    # Check for duplicate
    existing = db.query(Resource).filter(Resource.file_sha256 == file_sha256).first()
    if existing:
        raise HTTPException(status_code=400, detail="Duplicate file detected")
    
    # Generate unique filename
    file_extension = os.path.splitext(file.filename)[1]
    stored_filename = f"{uuid.uuid4()}{file_extension}"
    file_path = os.path.join(settings.upload_dir, stored_filename)
    
    # Save file
    with open(file_path, "wb") as f:
        f.write(file_content)
    
    # Create resource record
    resource = Resource(
        title=title,
        description=description,
        original_filename=file.filename,
        stored_filename=stored_filename,
        file_path=file_path,
        file_size=len(file_content),
        mime_type=file.content_type,
        file_sha256=file_sha256,
        document_type=document_type,
        module_id=module_id,
        uploaded_by_id=current_user.id,
        status=ResourceStatus.RECEIVED,
        review_required=True
    )
    
    db.add(resource)
    db.commit()
    db.refresh(resource)

    # Don't auto-process - let user manually trigger analysis
    # background_tasks.add_task(process_document, db, resource.id)

    return ResourceResponse.model_validate(resource)


@app.patch("/api/v1/resources/{resource_id}", response_model=ResourceResponse)
async def update_resource(
    resource_id: int,
    resource_update: ResourceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    resource = db.query(Resource).filter(Resource.id == resource_id).first()
    if not resource:
        raise HTTPException(status_code=404, detail="Resource not found")
    
    # Only uploader or admin can edit
    if current_user.role != UserRole.ADMIN and resource.uploaded_by_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    for field, value in resource_update.model_dump(exclude_unset=True).items():
        setattr(resource, field, value)
    
    db.commit()
    db.refresh(resource)
    return ResourceResponse.model_validate(resource)


@app.delete("/api/v1/resources/{resource_id}")
async def delete_resource(
    resource_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    resource = db.query(Resource).filter(Resource.id == resource_id).first()
    if not resource:
        raise HTTPException(status_code=404, detail="Resource not found")
    
    # Only uploader or admin can delete
    if current_user.role != UserRole.ADMIN and resource.uploaded_by_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # Delete file
    if os.path.exists(resource.file_path):
        os.remove(resource.file_path)

    action_ids = [aid for (aid,) in db.query(Action.id).filter(Action.resource_id == resource_id).all()]
    if action_ids:  # SQLite does not enforce ON DELETE CASCADE
        db.query(ActionState).filter(ActionState.action_id.in_(action_ids)).delete(synchronize_session=False)
        db.query(Action).filter(Action.id.in_(action_ids)).delete(synchronize_session=False)
    db.delete(resource)
    db.commit()
    return {"message": "Resource deleted successfully"}


@app.get("/api/v1/resources/{resource_id}/download")
async def download_resource(
    resource_id: int,
    inline: bool = False,  # inline=true: open in the browser (preview) instead of downloading
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    resource = db.query(Resource).filter(Resource.id == resource_id).first()
    if not resource:
        raise HTTPException(status_code=404, detail="Resource not found")
    
    # Students can only download published resources
    if current_user.role == UserRole.STUDENT and resource.status != ResourceStatus.PUBLISHED:
        raise HTTPException(status_code=403, detail="Access denied")
    
    if not os.path.exists(resource.file_path):
        raise HTTPException(status_code=404, detail="File not found")
    
    from fastapi.responses import FileResponse
    return FileResponse(
        resource.file_path,
        filename=resource.original_filename,
        media_type=resource.mime_type,
        content_disposition_type="inline" if inline else "attachment",
    )


# Module ZIP download: every published resource of the module, one folder per document type
DOCUMENT_TYPE_FOLDERS = {
    DocumentType.COURS: "Cours", DocumentType.TD: "TD", DocumentType.TP: "TP",
    DocumentType.PROJET: "Projets", DocumentType.EXAMEN_BLANC: "Examens blancs", DocumentType.AUTRE: "Autres",
}


@app.get("/api/v1/modules/{module_id}/download")
def download_module(
    module_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    module = db.query(Module).filter(Module.id == module_id).first()
    if not module:
        raise HTTPException(status_code=404, detail="Module not found")

    resources = db.query(Resource).filter(
        Resource.module_id == module_id, Resource.status == ResourceStatus.PUBLISHED
    ).all()
    files = [r for r in resources if os.path.exists(r.file_path)]
    if not files:
        raise HTTPException(status_code=404, detail="Aucune ressource publiée à télécharger dans ce module")

    buffer = io.BytesIO()
    used_names = set()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for r in files:
            folder = DOCUMENT_TYPE_FOLDERS.get(r.document_type, "Autres")
            name = f"{folder}/{r.original_filename}"
            base, ext = os.path.splitext(name)
            counter = 2
            while name in used_names:  # two files with the same original name
                name = f"{base} ({counter}){ext}"
                counter += 1
            used_names.add(name)
            archive.write(r.file_path, name)
    buffer.seek(0)

    zip_name = f"{module.code or 'module'}_{module.name}.zip".replace(" ", "_")
    return StreamingResponse(
        buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(zip_name)}"},
    )


# User management (admin)
@app.get("/api/v1/users", response_model=List[UserResponse])
def list_users(db: Session = Depends(get_db), current_user: User = Depends(require_admin)):
    return [UserResponse.model_validate(u) for u in db.query(User).order_by(User.id).all()]


@app.post("/api/v1/users", response_model=UserResponse)
def create_user(user: UserCreate, db: Session = Depends(get_db), current_user: User = Depends(require_admin)):
    if db.query(User).filter(User.email == user.email).first():
        raise HTTPException(status_code=400, detail="Un utilisateur avec cet email existe déjà")
    if len(user.password) < 6:
        raise HTTPException(status_code=400, detail="Le mot de passe doit contenir au moins 6 caractères")
    db_user = User(
        full_name=user.full_name, email=user.email, role=user.role,
        hashed_password=get_password_hash(user.password), is_active=True,
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return UserResponse.model_validate(db_user)


@app.delete("/api/v1/users/{user_id}")
def delete_user(user_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_admin)):
    db_user = db.query(User).filter(User.id == user_id).first()
    if not db_user:
        raise HTTPException(status_code=404, detail="User not found")
    if db_user.id == current_user.id:
        raise HTTPException(status_code=400, detail="Vous ne pouvez pas supprimer votre propre compte")
    if db.query(Resource).filter(Resource.uploaded_by_id == user_id).count() > 0:
        # keep resources' authorship intact: deactivate instead of deleting
        db_user.is_active = False
        db.commit()
        return {"message": "Utilisateur désactivé (il a déposé des ressources)"}
    db.delete(db_user)
    db.commit()
    return {"message": "Utilisateur supprimé"}


# Dashboard endpoint
@app.get("/api/v1/dashboard/stats", response_model=DashboardStats)
async def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    total_resources = db.query(Resource).count()
    published_resources = db.query(Resource).filter(Resource.status == ResourceStatus.PUBLISHED).count()
    pending_review = db.query(Resource).filter(Resource.status == ResourceStatus.AWAITING_REVIEW).count()
    total_modules = db.query(Module).count()
    
    return DashboardStats(
        total_resources=total_resources,
        published_resources=published_resources,
        pending_review=pending_review,
        total_modules=total_modules
    )


# Processing job endpoints
@app.get("/api/v1/processing/jobs", response_model=List[ProcessingJobResponse])
async def get_processing_jobs(
    skip: int = 0,
    limit: int = 100,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(ProcessingJob)
    
    # Students cannot see processing jobs
    if current_user.role == UserRole.STUDENT:
        return []
    
    if status:
        query = query.filter(ProcessingJob.status == status)
    
    jobs = query.offset(skip).limit(limit).all()
    return [ProcessingJobResponse.model_validate(j) for j in jobs]


@app.get("/api/v1/processing/jobs/{job_id}", response_model=ProcessingJobResponse)
async def get_processing_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_professor_or_admin)
):
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Processing job not found")
    return ProcessingJobResponse.model_validate(job)


@app.post("/api/v1/processing/jobs/{job_id}/retry", response_model=ProcessingJobResponse)
def retry_processing_job(  # sync: runs in threadpool, Gemini call is blocking
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_professor_or_admin)
):
    job = retry_processing(db, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Processing job not found or cannot be retried")
    return ProcessingJobResponse.model_validate(job)


# Review queue endpoints
@app.get("/api/v1/review-queue", response_model=List[ResourceListResponse])
async def get_review_queue(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_professor_or_admin)
):
    query = db.query(Resource).join(User, Resource.uploaded_by_id == User.id).outerjoin(Module, Resource.module_id == Module.id)
    query = query.filter(Resource.status == ResourceStatus.AWAITING_REVIEW)
    
    resources = query.offset(skip).limit(limit).all()
    
    result = []
    for r in resources:
        r_dict = ResourceListResponse.model_validate(r).model_dump()
        r_dict['uploader_name'] = r.uploader.full_name
        if r.module:
            r_dict['module_name'] = r.module.name
        result.append(ResourceListResponse(**r_dict))
    
    return result


@app.post("/api/v1/resources/{resource_id}/approve")
async def approve_resource(
    resource_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_professor_or_admin)
):
    resource = db.query(Resource).filter(Resource.id == resource_id).first()
    if not resource:
        raise HTTPException(status_code=404, detail="Resource not found")
    
    # Apply AI suggestion or keep current values
    if resource.predicted_module_id:
        resource.module_id = resource.predicted_module_id
    if resource.document_type:
        pass  # Keep the AI-suggested type
    
    resource.status = ResourceStatus.PUBLISHED
    resource.review_required = False
    db.commit()
    
    return {"message": "Resource approved and published"}


@app.post("/api/v1/resources/{resource_id}/reject")
async def reject_resource(
    resource_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_professor_or_admin)
):
    resource = db.query(Resource).filter(Resource.id == resource_id).first()
    if not resource:
        raise HTTPException(status_code=404, detail="Resource not found")

    resource.status = ResourceStatus.REJECTED
    resource.review_required = False
    db.commit()

    return {"message": "Resource rejected"}


@app.post("/api/v1/resources/{resource_id}/analyze", response_model=ResourceResponse)
def analyze_resource(  # sync: runs in threadpool, Gemini call is blocking
    resource_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_professor_or_admin)
):
    """Manually trigger AI analysis for a resource"""
    resource = db.query(Resource).filter(Resource.id == resource_id).first()
    if not resource:
        raise HTTPException(status_code=404, detail="Resource not found")

    # Trigger processing
    job = process_document(db, resource_id)

    if job is None or job.status in (ProcessingStatus.FAILED, ProcessingStatus.DUPLICATE):
        detail = (job.error_message or job.current_step) if job else "Processing could not start"
        raise HTTPException(status_code=502, detail=f"Analyse échouée : {detail}")

    db.refresh(resource)
    return ResourceResponse.model_validate(resource)


# Actions (logique LifeOS) : documents SAHub via n8n + sources personnelles des utilisateurs
def _action_responses(db: Session, user: User, actions: List[Action], now: datetime) -> List[ActionResponse]:
    done = done_ids(db, user, (a.id for a in actions))
    out = []
    for a in actions:
        response = ActionResponse.model_validate(a)
        response.priorite = priorite(a.echeance, a.heure_connue, now)  # depends on today: recomputed on read
        response.fait = a.id in done
        response.origine = "perso" if a.source_id else "cours"
        response.resource_title = a.resource.title if a.resource else None
        response.source_title = a.source.titre if a.source else None
        response.module_name = a.module.name if a.module else None
        out.append(response)
    return out


def _source_response(db: Session, source: PersonalSource) -> PersonalSourceResponse:
    response = PersonalSourceResponse.model_validate(source)
    actions = db.query(Action).filter(Action.source_id == source.id).all()
    response.nb_actions = len(actions)
    response.nb_a_verifier = sum(a.statut == "a_verifier" for a in actions)
    response.apercu = " ".join(source.texte.split())[:160]
    return response


def _get_own_source(db: Session, source_id: int, user: User) -> PersonalSource:
    source = db.query(PersonalSource).filter(PersonalSource.id == source_id, PersonalSource.owner_id == user.id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Source introuvable")
    return source


def _process_source(db: Session, source: PersonalSource, user: User) -> PersonalSourceResult:
    """Extraction LifeOS (Gemini) + validation déterministe. En cas d'échec, la source passe en « erreur »."""
    try:
        raw = personal_extraction.extract(source.texte, date.today())
        result = store_personal_actions(db, source, raw, date.today())
        source.statut, source.erreur = "traitee", None
        logging.getLogger(__name__).info(f"Source perso {source.id} ({user.email}) : {result}")
    except personal_extraction.ExtractionError as e:
        source.statut, source.erreur = "erreur", str(e)[:500]
        result = {"doublons_ignores": 0}
    db.commit()
    db.refresh(source)
    actions = sorted(db.query(Action).filter(Action.source_id == source.id).all(), key=sort_key)
    return PersonalSourceResult(source=_source_response(db, source),
                                actions=_action_responses(db, user, actions, datetime.now()),
                                doublons_ignores=result.get("doublons_ignores", 0))


@app.post("/api/v1/integrations/n8n/actions")
def receive_n8n_actions(
    payload: N8nActionsPayload,
    x_doc2action_token: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Retour du workflow n8n : remplace les actions du document (idempotent), protégé par X-Doc2action-Token."""
    expected = settings.n8n_webhook_token
    if not expected:
        raise HTTPException(status_code=503, detail="Intégration n8n non configurée (N8N_WEBHOOK_TOKEN vide)")
    if not x_doc2action_token or not hmac.compare_digest(x_doc2action_token, expected):
        raise HTTPException(status_code=401, detail="Jeton X-Doc2action-Token invalide")
    resource = db.query(Resource).filter(Resource.id == payload.resource_id).first()
    if not resource:
        raise HTTPException(status_code=404, detail="Resource not found")
    result = sync_actions(db, resource, payload.actions)
    logging.getLogger(__name__).info(f"n8n -> SAHub : ressource {resource.id}, actions {result}")
    return {"resource_id": resource.id, **result}


@app.get("/api/v1/resources/{resource_id}/actions", response_model=List[ActionResponse])
def get_resource_actions(
    resource_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    resource = db.query(Resource).filter(Resource.id == resource_id).first()
    if not resource:
        raise HTTPException(status_code=404, detail="Resource not found")
    if current_user.role == UserRole.STUDENT and resource.status != ResourceStatus.PUBLISHED:
        raise HTTPException(status_code=403, detail="Access denied")
    actions = sorted(db.query(Action).filter(Action.resource_id == resource_id).all(), key=sort_key)
    return _action_responses(db, current_user, actions, datetime.now())


@app.get("/api/v1/actions", response_model=List[ActionResponse])
def list_actions(
    filtre: Optional[Literal["a_venir", "urgent", "a_verifier"]] = None,
    origine: Optional[Literal["cours", "perso"]] = None,
    module_id: Optional[int] = None,
    limit: int = 200,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Échéances visibles (documents SAHub + sources personnelles), triées par date."""
    query = visible_actions_query(db, current_user)
    if origine == "cours":
        query = query.filter(Action.resource_id.isnot(None))
    elif origine == "perso":
        query = query.filter(Action.owner_id == current_user.id)
    if module_id:
        query = query.filter(Action.module_id == module_id)
    actions = query.all()
    done = done_ids(db, current_user, (a.id for a in actions))
    now = datetime.now()
    actions = sorted((a for a in actions if matches_filter(a, filtre, a.id in done, now)), key=sort_key)[:limit]
    return _action_responses(db, current_user, actions, now)


@app.patch("/api/v1/actions/{action_id}", response_model=ActionResponse)
def update_action(
    action_id: int,
    update: ActionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """« fait » : pour soi. Correction (statut, titre, date, type, effort) : propriétaire ou professeur/admin."""
    action = visible_actions_query(db, current_user).filter(Action.id == action_id).first()
    if not action:
        raise HTTPException(status_code=404, detail="Action not found")
    changes = update.model_dump(exclude_unset=True)
    fait = changes.pop("fait", None)
    if changes:
        can_edit = (action.owner_id == current_user.id if action.source_id
                    else current_user.role in (UserRole.PROFESSOR, UserRole.ADMIN))
        if not can_edit:
            raise HTTPException(status_code=403, detail="Seul le propriétaire (ou un professeur) peut corriger cette échéance")
        if "echeance" in changes and changes["echeance"] is not None:
            changes["echeance"] = changes["echeance"].replace(tzinfo=None)
        for field, value in changes.items():
            setattr(action, field, value)
        if {"titre", "echeance"} & changes.keys():
            action.cle = action_key(action.titre, action.echeance)
        action.priorite = priorite(action.echeance, action.heure_connue)
        db.commit()
    if fait is not None:
        set_done(db, current_user, action, fait)
    db.refresh(action)
    return _action_responses(db, current_user, [action], datetime.now())[0]


@app.delete("/api/v1/actions/{action_id}")
def delete_action(
    action_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Rejeter une action personnelle (fausse détection)."""
    action = db.query(Action).filter(Action.id == action_id, Action.owner_id == current_user.id).first()
    if not action:
        raise HTTPException(status_code=404, detail="Action not found")
    db.query(ActionState).filter(ActionState.action_id == action.id).delete()
    db.delete(action)
    db.commit()
    return {"message": "Échéance supprimée"}


# Espace personnel (LifeOS) : sources déposées par l'utilisateur, planning, export agenda
CANAUX = ("whatsapp", "email", "annonce", "autre")
PERSONAL_MIME = {
    "application/pdf": ".pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
    "text/plain": ".txt",
}


@app.get("/api/v1/me/sources", response_model=List[PersonalSourceResponse])
def list_my_sources(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    sources = db.query(PersonalSource).filter(PersonalSource.owner_id == current_user.id) \
        .order_by(PersonalSource.created_at.desc(), PersonalSource.id.desc()).all()
    return [_source_response(db, s) for s in sources]


@app.post("/api/v1/me/sources", response_model=PersonalSourceResult)
async def create_my_source(
    canal: str = Form("autre"),
    titre: Optional[str] = Form(None),
    texte: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Déposer un message (WhatsApp, e-mail, annonce) ou un fichier PDF/DOCX/TXT : les échéances en sont extraites."""
    if canal not in CANAUX:
        raise HTTPException(status_code=400, detail=f"Canal invalide (valeurs : {', '.join(CANAUX)})")
    filename = None
    if file is not None and file.filename:
        if file.content_type not in PERSONAL_MIME:
            raise HTTPException(status_code=400, detail="Seuls les fichiers PDF, DOCX et TXT sont acceptés")
        content = await file.read()
        if len(content) > settings.max_upload_size:
            raise HTTPException(status_code=400, detail="Fichier trop volumineux")
        filename = file.filename
        if file.content_type == "text/plain":
            texte = content.decode("utf-8", errors="ignore")
        else:
            with tempfile.NamedTemporaryFile(suffix=PERSONAL_MIME[file.content_type], delete=False) as tmp:
                tmp.write(content)
            try:
                extraction = extract_text(tmp.name, file.content_type)
            finally:
                os.remove(tmp.name)
            if not extraction.success:
                detail = "PDF scanné (image) : utilisez un PDF qui contient du texte" if extraction.is_scanned \
                    else f"Lecture du fichier impossible : {extraction.error_message}"
                raise HTTPException(status_code=400, detail=detail)
            texte = extraction.text
    texte = (texte or "").strip()
    if len(texte) < 10:
        raise HTTPException(status_code=400, detail="Collez un texte ou joignez un fichier (10 caractères minimum)")
    titre = (titre or "").strip() or filename or " ".join(texte.split())[:60]
    source = PersonalSource(owner_id=current_user.id, titre=titre[:255], canal=canal,
                            original_filename=filename, texte=texte, statut="en_attente")
    db.add(source)
    db.commit()
    db.refresh(source)
    return await run_in_threadpool(_process_source, db, source, current_user)  # blocking LLM call


@app.post("/api/v1/me/sources/{source_id}/retry", response_model=PersonalSourceResult)
def retry_my_source(source_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return _process_source(db, _get_own_source(db, source_id, current_user), current_user)


@app.delete("/api/v1/me/sources/{source_id}")
def delete_my_source(source_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    source = _get_own_source(db, source_id, current_user)
    ids = [aid for (aid,) in db.query(Action.id).filter(Action.source_id == source.id).all()]
    if ids:
        db.query(ActionState).filter(ActionState.action_id.in_(ids)).delete(synchronize_session=False)
        db.query(Action).filter(Action.id.in_(ids)).delete(synchronize_session=False)
    db.delete(source)
    db.commit()
    return {"message": "Source et échéances associées supprimées"}


@app.get("/api/v1/me/planning")
def my_planning(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Planificateur LifeOS : blocs de travail avant chaque échéance, conflits, surcharge, score."""
    return planning(db, current_user)


@app.get("/api/v1/me/calendar.ics")
def my_calendar(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Export iCalendar (avec rappel la veille) de mes échéances validées, à importer dans Google/Outlook."""
    return Response(
        content=calendar_ics(db, current_user),
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="mes-echeances-sahub.ics"'},
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
