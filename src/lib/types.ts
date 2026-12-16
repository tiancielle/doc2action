export type UserRole = "student" | "professor" | "admin";

export interface User {
  id: string;
  fullName: string;
  email: string;
  role: UserRole;
  classId: string;
}

export interface AcademicModule {
  id: string;
  name: string;
  professorIds: string[];
  semester: string;
  classId: string;
  code?: string;
  description?: string;
  resourceCount?: number;
}

export interface AppUser {
  id: string;
  fullName: string;
  email: string;
  role: UserRole;
  isActive: boolean;
  createdAt: string;
}

export type ResourceType = "course" | "practical" | "tutorial" | "project" | "mock_exam" | "other";
export type FileType = "pdf" | "docx";
export type ResourceStatus =
  | "draft"
  | "pending_review"
  | "published"
  | "rejected"
  | "duplicate"
  // raw backend statuses that the services pass through unchanged
  | "received"
  | "awaiting_review"
  | "processing_error";

export interface Resource {
  id: string;
  title: string;
  originalFilename: string;
  fileType: FileType;
  moduleId: string;
  resourceType: ResourceType;
  description?: string;
  status: ResourceStatus;
  uploadedBy: string;
  uploadedAt: string;
  publishedAt?: string;
  fileSize?: number;
  classificationConfidence?: number;
  duplicateOf?: string;
  version?: number;
  uploaderName?: string;
  moduleName?: string;
}

export type ProcessingStatus =
  | "received"
  | "extracting"
  | "classifying"
  | "pending_review"
  | "auto_published"
  | "published_after_review"
  | "potential_duplicate"
  | "error";

export interface ProcessingJob {
  id: string;
  resourceId: string;
  status: ProcessingStatus;
  currentStep?: string;
  extractedTextPreview?: string;
  predictedModuleId?: string;
  predictedResourceType?: ResourceType;
  confidence?: number;
  duplicateWarning?: boolean;
  error?: string;
  createdAt: string;
  completedAt?: string;
}

// Échéances extraites par le workflow n8n doc2action (logique LifeOS)
export type ActionKind = "deadline" | "examen" | "reunion" | "tache" | "info";
export type ActionPriority = "en_retard" | "urgent" | "bientot" | "plus_tard" | "sans_date";
export type ActionFilter = "a_venir" | "urgent" | "a_verifier";

export type ActionOrigin = "cours" | "perso";

export interface DeadlineAction {
  id: string;
  /** Set for course actions (SAHub document, extracted by n8n) */
  resourceId?: string;
  /** Set for personal actions (my own sources, LifeOS) */
  sourceId?: string;
  origine: ActionOrigin;
  moduleId?: string;
  type: ActionKind;
  titre: string;
  /** Local date-time "YYYY-MM-DDTHH:mm:ss" (Africa/Casablanca), no timezone */
  echeance?: string;
  heureConnue: boolean;
  effortMin?: number;
  priorite: ActionPriority;
  citation?: string;
  citationVerifiee: boolean;
  confiance?: number;
  flags?: string;
  statut: "a_verifier" | "valide";
  /** Done for the current user */
  fait: boolean;
  resourceTitle?: string;
  sourceTitle?: string;
  moduleName?: string;
}

export type SourceChannel = "whatsapp" | "email" | "annonce" | "autre";

export interface PersonalSource {
  id: string;
  titre: string;
  canal: SourceChannel;
  originalFilename?: string;
  statut: "en_attente" | "traitee" | "erreur";
  erreur?: string;
  createdAt?: string;
  nbActions: number;
  nbAVerifier: number;
  apercu: string;
}

export interface PersonalSourceResult {
  source: PersonalSource;
  actions: DeadlineAction[];
  doublonsIgnores: number;
}

export interface PlanningBlock {
  actionId: string;
  titre: string;
  debut: string;
  fin: string;
  echeance?: string;
}

export interface Planning {
  brief: string;
  onTrack: number | null;
  blocks: PlanningBlock[];
  unplaced: { actionId: string; titre: string; echeance?: string; blocsManquants: number }[];
  conflicts: { type: "clash" | "crunch"; jour: string; actions: { actionId: string; titre: string; echeance?: string }[] }[];
}

export type MatchType = "keyword" | "semantic" | "hybrid";

export interface SearchResult {
  resource: Resource;
  snippet: string;
  matchType: MatchType;
}

export type ActivityEventType =
  | "upload"
  | "classification"
  | "publication"
  | "validation"
  | "rejection"
  | "duplicate_detection";

export interface ActivityEvent {
  id: string;
  eventType: ActivityEventType;
  resourceId: string;
  actorId: string;
  timestamp: string;
  description: string;
}

export interface ProcessingSettings {
  classificationConfidenceThreshold: number;
  automaticPublicationEnabled: boolean;
  duplicateHandlingMode: "block" | "warn" | "allow";
  allowedDocumentFormats: FileType[];
}
