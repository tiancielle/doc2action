import { ProcessingJob, ProcessingStatus, ResourceType } from "@/lib/types";
import apiRequest from "@/lib/api-client";

const API_STATUSES: Record<ProcessingStatus, string> = {
  received: "pending",
  extracting: "extracting",
  classifying: "classifying",
  pending_review: "awaiting_review",
  auto_published: "completed",
  published_after_review: "completed",
  potential_duplicate: "duplicate",
  error: "failed",
};

const FRONTEND_STATUSES: Record<string, ProcessingStatus> = {
  pending: "received",
  extracting: "extracting",
  classifying: "classifying",
  awaiting_review: "pending_review",
  completed: "published_after_review",
  failed: "error",
  duplicate: "potential_duplicate",
};

export async function getProcessingJobs(
  status?: ProcessingStatus
): Promise<ProcessingJob[]> {
  try {
    const params = status ? `?status=${API_STATUSES[status]}` : "";
    const response = await apiRequest<any[]>(`/api/v1/processing/jobs${params}`);
    
    return response.map((j) => ({
      id: j.id.toString(),
      resourceId: j.resource_id.toString(),
      status: FRONTEND_STATUSES[j.status] || "error",
      currentStep: j.current_step || undefined,
      confidence: undefined,
      duplicateWarning: j.status === "duplicate",
      error: j.error_message || undefined,
      predictedModuleId: undefined,
      predictedResourceType: undefined,
      createdAt: j.created_at,
      completedAt: j.completed_at || undefined,
      extractedTextPreview: undefined,
    }));
  } catch (error) {
    return [];
  }
}

export async function getProcessingJobById(id: string): Promise<ProcessingJob | undefined> {
  try {
    const response = await apiRequest<any>(`/api/v1/processing/jobs/${id}`);
    return {
      id: response.id.toString(),
      resourceId: response.resource_id.toString(),
      status: FRONTEND_STATUSES[response.status] || "error",
      currentStep: response.current_step || undefined,
      confidence: undefined,
      duplicateWarning: response.status === "duplicate",
      error: response.error_message || undefined,
      predictedModuleId: undefined,
      predictedResourceType: undefined,
      createdAt: response.created_at,
      completedAt: response.completed_at || undefined,
      extractedTextPreview: undefined,
    };
  } catch (error) {
    return undefined;
  }
}

export async function createProcessingJob(
  data: Omit<ProcessingJob, "id" | "createdAt">
): Promise<ProcessingJob> {
  // Processing jobs are created automatically on upload
  return data as ProcessingJob;
}

export async function updateProcessingJob(
  id: string,
  data: Partial<ProcessingJob>
): Promise<ProcessingJob | undefined> {
  return undefined;
}

export async function reviewClassification(
  jobId: string,
  action: "approve" | "reject",
  correctedModuleId?: string,
  correctedResourceType?: ResourceType
): Promise<ProcessingJob | undefined> {
  // This is now handled through resource approve/reject endpoints
  return undefined;
}

export async function retryProcessingJob(jobId: string): Promise<boolean> {
  try {
    await apiRequest(`/api/v1/processing/jobs/${jobId}/retry`, { method: "POST" });
    return true;
  } catch (error) {
    return false;
  }
}

export async function getReviewQueue(): Promise<any[]> {
  try {
    const response = await apiRequest<any[]>("/api/v1/review-queue");
    return response;
  } catch (error) {
    return [];
  }
}

export async function approveResource(resourceId: string): Promise<boolean> {
  try {
    await apiRequest(`/api/v1/resources/${resourceId}/approve`, { method: "POST" });
    return true;
  } catch (error) {
    return false;
  }
}

export async function rejectResource(resourceId: string): Promise<boolean> {
  try {
    await apiRequest(`/api/v1/resources/${resourceId}/reject`, { method: "POST" });
    return true;
  } catch (error) {
    return false;
  }
}
