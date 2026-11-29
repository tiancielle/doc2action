import fitz  # PyMuPDF
from docx import Document
from typing import Tuple, Optional
import os


class ExtractionResult:
    def __init__(
        self,
        text: str,
        success: bool,
        error_message: Optional[str] = None,
        is_scanned: bool = False
    ):
        self.text = text
        self.success = success
        self.error_message = error_message
        self.is_scanned = is_scanned


def extract_text_from_pdf(file_path: str) -> ExtractionResult:
    """
    Extract text from a PDF file using PyMuPDF.
    
    Returns:
        ExtractionResult with extracted text, success status, and error details
    """
    try:
        if not os.path.exists(file_path):
            return ExtractionResult(
                text="",
                success=False,
                error_message="File not found"
            )
        
        doc = fitz.open(file_path)
        text_parts = []
        
        for page in doc:
            page_text = page.get_text()
            if page_text.strip():
                text_parts.append(page_text)
        
        doc.close()
        
        full_text = "\n\n".join(text_parts)
        
        # Check if PDF is likely scanned (no extractable text)
        if not full_text.strip():
            return ExtractionResult(
                text="",
                success=False,
                error_message="PDF contains no extractable text (scanned document)",
                is_scanned=True
            )
        
        # Normalize whitespace
        normalized_text = " ".join(full_text.split())
        
        return ExtractionResult(
            text=normalized_text,
            success=True
        )
        
    except Exception as e:
        return ExtractionResult(
            text="",
            success=False,
            error_message=f"PDF extraction error: {str(e)}"
        )


def extract_text_from_docx(file_path: str) -> ExtractionResult:
    """
    Extract text from a DOCX file using python-docx.
    
    Returns:
        ExtractionResult with extracted text, success status, and error details
    """
    try:
        if not os.path.exists(file_path):
            return ExtractionResult(
                text="",
                success=False,
                error_message="File not found"
            )
        
        doc = Document(file_path)
        text_parts = []
        
        for paragraph in doc.paragraphs:
            if paragraph.text.strip():
                text_parts.append(paragraph.text)
        
        full_text = "\n\n".join(text_parts)
        
        if not full_text.strip():
            return ExtractionResult(
                text="",
                success=False,
                error_message="DOCX contains no text"
            )
        
        # Normalize whitespace
        normalized_text = " ".join(full_text.split())
        
        return ExtractionResult(
            text=normalized_text,
            success=True
        )
        
    except Exception as e:
        return ExtractionResult(
            text="",
            success=False,
            error_message=f"DOCX extraction error: {str(e)}"
        )


def extract_text(file_path: str, mime_type: str) -> ExtractionResult:
    """
    Extract text from a file based on its MIME type.
    
    Args:
        file_path: Path to the file
        mime_type: MIME type of the file
    
    Returns:
        ExtractionResult with extracted text and status
    """
    if mime_type == "application/pdf":
        return extract_text_from_pdf(file_path)
    elif mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        return extract_text_from_docx(file_path)
    else:
        return ExtractionResult(
            text="",
            success=False,
            error_message=f"Unsupported file type: {mime_type}"
        )
