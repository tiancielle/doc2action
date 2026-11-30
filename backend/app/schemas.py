from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime
from app.models import UserRole, ResourceStatus, DocumentType


# User Schemas
class UserBase(BaseModel):
    full_name: str
    email: EmailStr
    role: UserRole


class UserCreate(UserBase):
    password: str


class UserResponse(UserBase):
    id: int
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# Module Schemas
class ModuleBase(BaseModel):
    name: str
    code: Optional[str] = None
    description: Optional[str] = None


class ModuleCreate(ModuleBase):
    pass


class ModuleUpdate(BaseModel):
    name: Optional[str] = None
    code: Optional[str] = None
    description: Optional[str] = None


class ModuleResponse(ModuleBase):
    id: int
    created_at: datetime
    resource_count: int = 0  # published resources in this module

    class Config:
        from_attributes = True


# Resource Schemas
class ResourceBase(BaseModel):
    title: str
    description: Optional[str] = None
    document_type: Optional[DocumentType] = None
    module_id: Optional[int] = None


class ResourceCreate(ResourceBase):
    pass


class ResourceUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    document_type: Optional[DocumentType] = None
    module_id: Optional[int] = None
    status: Optional[ResourceStatus] = None


class ResourceResponse(ResourceBase):
    id: int
    original_filename: str
    file_size: int
    mime_type: str
    status: ResourceStatus
    review_required: bool
    uploaded_by_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    classification_confidence: Optional[float] = None
    predicted_module_id: Optional[int] = None

    class Config:
        from_attributes = True


class ResourceListResponse(ResourceResponse):
    uploader_name: Optional[str] = None
    module_name: Optional[str] = None


# Processing Job Schemas
class ProcessingJobResponse(BaseModel):
    id: int
    resource_id: int
    status: str
    current_step: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# Actions (échéances extraites par n8n / logique LifeOS)
class N8nActionsPayload(BaseModel):
    """Corps envoyé par n8n : les lignes du nœud de validation, telles quelles."""
    resource_id: int
    actions: list[dict] = Field(default_factory=list)


class ActionResponse(BaseModel):
    id: int
    resource_id: int
    module_id: Optional[int] = None
    type: str
    titre: str
    echeance: Optional[datetime] = None
    heure_connue: bool
    priorite: str
    citation: Optional[str] = None
    citation_verifiee: bool
    confiance: Optional[float] = None
    flags: Optional[str] = None
    statut: str
    fait: bool
    created_at: Optional[datetime] = None
    resource_title: Optional[str] = None
    module_name: Optional[str] = None

    class Config:
        from_attributes = True


class ActionUpdate(BaseModel):
    fait: bool


# Dashboard Stats
class DashboardStats(BaseModel):
    total_resources: int
    published_resources: int
    pending_review: int
    total_modules: int
