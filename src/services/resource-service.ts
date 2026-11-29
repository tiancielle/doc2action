import { Resource, ResourceType, ResourceStatus, UserRole } from "@/lib/types";
import apiRequest, { apiRequestBlob, apiRequestMultipart, downloadFile } from "@/lib/api-client";

const API_TYPES: Record<ResourceType, string> = {
  course: "cours",
  practical: "TP",
  tutorial: "TD",
  project: "projet",
  mock_exam: "examen_blanc",
  other: "autre",
};

const API_TYPES_REVERSE: Record<string, ResourceType> = {
  cours: "course",
  TP: "practical",
  TD: "tutorial",
  projet: "project",
  examen_blanc: "mock_exam",
  autre: "other",
};

const API_STATUSES: Record<ResourceStatus, string> = {
  draft: "received",
  received: "received",
  pending_review: "awaiting_review",
  published: "published",
  rejected: "rejected",
  duplicate: "duplicate",
  awaiting_review: "awaiting_review",
  processing_error: "processing_error",
};

export async function getResources(
  filters?: {
    moduleId?: string;
    resourceType?: ResourceType;
    status?: ResourceStatus;
    fileType?: string;
    search?: string;
  },
  sortBy?: "newest" | "oldest" | "title"
): Promise<Resource[]> {
  const params = new URLSearchParams();
  
  if (filters?.moduleId) params.append("module_id", filters.moduleId);
  if (filters?.resourceType) params.append("document_type", API_TYPES[filters.resourceType]);
  if (filters?.status) params.append("status", API_STATUSES[filters.status] || filters.status);
  if (filters?.search) params.append("search", filters.search);
  
  const queryString = params.toString();
  const endpoint = `/api/v1/resources${queryString ? `?${queryString}` : ""}`;
  
  const response = await apiRequest<any[]>(endpoint);
  
  let resources = response.map((r) => ({
    id: r.id.toString(),
    title: r.title,
    originalFilename: r.original_filename,
    fileType: r.mime_type.includes("pdf") ? "pdf" : "docx",
    moduleId: r.module_id?.toString() || "",
    resourceType: r.document_type ? API_TYPES_REVERSE[r.document_type] : "other",
    description: r.description || undefined,
    status: r.status === "published" ? "published" : r.status === "awaiting_review" ? "pending_review" : r.status,
    uploadedBy: r.uploaded_by_id.toString(),
    uploadedAt: r.created_at,
    publishedAt: r.updated_at,
    fileSize: r.file_size,
    classificationConfidence: r.classification_confidence,
    uploaderName: r.uploader_name || undefined,
    moduleName: r.module_name || undefined,
  }));

  if (sortBy === "newest") {
    resources.sort((a, b) => new Date(b.uploadedAt).getTime() - new Date(a.uploadedAt).getTime());
  } else if (sortBy === "oldest") {
    resources.sort((a, b) => new Date(a.uploadedAt).getTime() - new Date(b.uploadedAt).getTime());
  } else if (sortBy === "title") {
    resources.sort((a, b) => a.title.localeCompare(b.title));
  }

  return resources as Resource[];
}

export async function getResourceById(id: string): Promise<Resource | undefined> {
  try {
    const response = await apiRequest<any>(`/api/v1/resources/${id}`);
    return {
      id: response.id.toString(),
      title: response.title,
      originalFilename: response.original_filename,
      fileType: response.mime_type.includes("pdf") ? "pdf" : "docx",
      moduleId: response.module_id?.toString() || "",
      resourceType: response.document_type ? API_TYPES_REVERSE[response.document_type] : "other",
      description: response.description || undefined,
      status: response.status === "published" ? "published" : response.status === "awaiting_review" ? "pending_review" : response.status,
      uploadedBy: response.uploaded_by_id.toString(),
      uploadedAt: response.created_at,
      publishedAt: response.updated_at,
      fileSize: response.file_size,
      classificationConfidence: response.classification_confidence,
      uploaderName: response.uploader_name || undefined,
      moduleName: response.module_name || undefined,
    };
  } catch (error) {
    return undefined;
  }
}

export async function createResource(
  data: Omit<Resource, "id" | "uploadedAt">,
  file: File
): Promise<Resource> {
  const formData = new FormData();
  formData.append("title", data.title);
  if (data.description) formData.append("description", data.description);
  if (data.resourceType) formData.append("document_type", API_TYPES[data.resourceType]);
  if (data.moduleId) formData.append("module_id", data.moduleId);
  formData.append("file", file);

  const response = await apiRequestMultipart<any>("/api/v1/resources", formData);
  
  return {
    id: response.id.toString(),
    title: response.title,
    originalFilename: response.original_filename,
    fileType: response.mime_type.includes("pdf") ? "pdf" : "docx",
    moduleId: response.module_id?.toString() || "",
    resourceType: response.document_type ? API_TYPES_REVERSE[response.document_type] : "other",
    description: response.description || undefined,
    status: response.status === "published" ? "published" : response.status === "awaiting_review" ? "pending_review" : response.status,
    uploadedBy: response.uploaded_by_id.toString(),
    uploadedAt: response.created_at,
    publishedAt: response.updated_at,
    fileSize: response.file_size,
    classificationConfidence: response.classification_confidence,
  };
}

export async function updateResource(
  id: string,
  data: Partial<Resource>
): Promise<Resource | undefined> {
  try {
    const updateData: any = {};
    if (data.title) updateData.title = data.title;
    if (data.description !== undefined) updateData.description = data.description;
    if (data.resourceType) updateData.document_type = API_TYPES[data.resourceType];
    if (data.moduleId) updateData.module_id = parseInt(data.moduleId);
    if (data.status) updateData.status = API_STATUSES[data.status] || data.status;

    const response = await apiRequest<any>(`/api/v1/resources/${id}`, {
      method: "PATCH",
      body: JSON.stringify(updateData),
    });
    
    return {
      id: response.id.toString(),
      title: response.title,
      originalFilename: response.original_filename,
      fileType: response.mime_type.includes("pdf") ? "pdf" : "docx",
      moduleId: response.module_id?.toString() || "",
      resourceType: response.document_type ? API_TYPES_REVERSE[response.document_type] : "other",
      description: response.description || undefined,
      status: response.status === "published" ? "published" : response.status === "awaiting_review" ? "pending_review" : response.status,
      uploadedBy: response.uploaded_by_id.toString(),
      uploadedAt: response.created_at,
      publishedAt: response.updated_at,
      fileSize: response.file_size,
      classificationConfidence: response.classification_confidence,
    };
  } catch (error) {
    return undefined;
  }
}

export async function deleteResource(id: string): Promise<boolean> {
  try {
    await apiRequest(`/api/v1/resources/${id}`, { method: "DELETE" });
    return true;
  } catch (error) {
    return false;
  }
}

export async function getResourcesByModule(moduleId: string): Promise<Resource[]> {
  return getResources({ moduleId, status: "published" });
}

export async function getRecentResources(limit: number = 5): Promise<Resource[]> {
  return getResources({ status: "published" }, "newest").then(resources => resources.slice(0, limit));
}

export function getModuleById(id: string) {
  // For now, this is handled by the API response in getResources
  return null;
}

export function getAllModules() {
  // This will be fetched from the API
  return [];
}

export async function analyzeResource(id: string): Promise<void> {
  await apiRequest(`/api/v1/resources/${id}/analyze`, { method: "POST" });
}

/** Download the original file (authenticated). */
export async function downloadResource(resource: Pick<Resource, "id" | "originalFilename">): Promise<void> {
  await downloadFile(`/api/v1/resources/${resource.id}/download`, resource.originalFilename);
}

/** Returns an object URL to display the file in the browser (call URL.revokeObjectURL when done). */
export async function getResourcePreviewUrl(id: string): Promise<string> {
  const { blob } = await apiRequestBlob(`/api/v1/resources/${id}/download?inline=true`);
  return URL.createObjectURL(blob);
}

/** Assign a resource to a module / type, optionally publishing it. moduleId=null removes the module. */
export async function classifyResource(
  id: string,
  data: { moduleId: string | null; resourceType?: ResourceType; publish?: boolean }
): Promise<void> {
  const payload: Record<string, unknown> = {
    module_id: data.moduleId ? parseInt(data.moduleId) : null,
  };
  if (data.resourceType) payload.document_type = API_TYPES[data.resourceType];
  if (data.publish) payload.status = "published";
  await apiRequest(`/api/v1/resources/${id}`, { method: "PATCH", body: JSON.stringify(payload) });
}
