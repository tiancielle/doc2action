from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Text, Enum as SQLEnum, Float, LargeBinary, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base
import enum


class UserRole(str, enum.Enum):
    STUDENT = "student"
    PROFESSOR = "professor"
    ADMIN = "admin"


class ResourceStatus(str, enum.Enum):
    RECEIVED = "received"
    AWAITING_AUTOMATION = "awaiting_automation"
    AWAITING_REVIEW = "awaiting_review"
    PUBLISHED = "published"
    REJECTED = "rejected"
    DUPLICATE = "duplicate"
    PROCESSING_ERROR = "processing_error"


class DocumentType(str, enum.Enum):
    COURS = "cours"
    TD = "TD"
    TP = "TP"
    PROJET = "projet"
    EXAMEN_BLANC = "examen_blanc"
    AUTRE = "autre"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(255), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(SQLEnum(UserRole), nullable=False, default=UserRole.STUDENT)
    is_active = Column(Boolean, default=True)
    module_id = Column(Integer, ForeignKey("modules.id"), nullable=True)  # Un prof enseigne un seul module
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    uploaded_resources = relationship("Resource", back_populates="uploader")
    module = relationship("Module")


class Module(Base):
    __tablename__ = "modules"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    code = Column(String(50), unique=True, nullable=True)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Resource(Base):
    __tablename__ = "resources"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    original_filename = Column(String(255), nullable=False)
    stored_filename = Column(String(255), nullable=False)
    file_path = Column(String(512), nullable=False)
    file_size = Column(Integer, nullable=False)
    mime_type = Column(String(100), nullable=False)
    file_sha256 = Column(String(64), unique=True, index=True, nullable=True)
    document_type = Column(SQLEnum(DocumentType), nullable=True)
    module_id = Column(Integer, ForeignKey("modules.id"), nullable=True)
    uploaded_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    status = Column(SQLEnum(ResourceStatus), default=ResourceStatus.RECEIVED, nullable=False)
    extracted_text = Column(Text, nullable=True)
    predicted_module_id = Column(Integer, ForeignKey("modules.id"), nullable=True)
    classification_confidence = Column(Float, nullable=True)
    review_required = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    uploader = relationship("User", back_populates="uploaded_resources")
    module = relationship("Module", foreign_keys="Resource.module_id")
    predicted_module = relationship("Module", foreign_keys="Resource.predicted_module_id")


class ProcessingJob(Base):
    __tablename__ = "processing_jobs"

    id = Column(Integer, primary_key=True, index=True)
    resource_id = Column(Integer, ForeignKey("resources.id"), nullable=False)
    status = Column(String(50), default="pending", nullable=False)
    current_step = Column(String(255), nullable=True)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    resource = relationship("Resource")


class Action(Base):
    """Échéance / action extraite d'un document par le workflow n8n doc2action (logique LifeOS).

    Les dates sont naïves, en heure locale (Africa/Casablanca), comme dans LifeOS.
    """
    __tablename__ = "actions"
    __table_args__ = (UniqueConstraint("resource_id", "cle", name="uq_actions_resource_cle"),)

    id = Column(Integer, primary_key=True, index=True)
    resource_id = Column(Integer, ForeignKey("resources.id", ondelete="CASCADE"), nullable=False, index=True)
    module_id = Column(Integer, ForeignKey("modules.id"), nullable=True)
    cle = Column(String(32), nullable=False)  # clé de dédoublonnage LifeOS (titre normalisé + jour)
    type = Column(String(20), nullable=False)  # deadline | examen | reunion | tache | info
    titre = Column(String(255), nullable=False)
    echeance = Column(DateTime, nullable=True)
    heure_connue = Column(Boolean, nullable=False, default=False)
    priorite = Column(String(20), nullable=False, default="sans_date")
    citation = Column(Text, nullable=True)
    citation_verifiee = Column(Boolean, nullable=False, default=False)
    confiance = Column(Float, nullable=True)
    flags = Column(String(255), nullable=True)
    statut = Column(String(20), nullable=False, default="a_verifier")  # a_verifier | valide
    fait = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    resource = relationship("Resource")
    module = relationship("Module")
