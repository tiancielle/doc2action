import { AcademicModule, Resource } from "@/lib/types";
import apiRequest, { downloadFile } from "@/lib/api-client";
import { getResources } from "@/services/resource-service";

export interface ModuleInput {
  name: string;
  code?: string;
  description?: string;
}

function toModule(m: any): AcademicModule {
  return {
    id: m.id.toString(),
    name: m.name,
    code: m.code || undefined,
    description: m.description || undefined,
    resourceCount: m.resource_count ?? 0,
    professorIds: [],
    semester: m.code || "",
    classId: "class-1",
  };
}

function toPayload(data: ModuleInput) {
  return {
    name: data.name.trim(),
    code: data.code?.trim() || null,
    description: data.description?.trim() || null,
  };
}

export async function getAllModules(): Promise<AcademicModule[]> {
  const response = await apiRequest<any[]>("/api/v1/modules");
  return response.map(toModule);
}

export async function getModuleById(id: string): Promise<AcademicModule | undefined> {
  try {
    return toModule(await apiRequest<any>(`/api/v1/modules/${id}`));
  } catch (error) {
    return undefined;
  }
}

export async function createModule(data: ModuleInput): Promise<AcademicModule> {
  const response = await apiRequest<any>("/api/v1/modules", {
    method: "POST",
    body: JSON.stringify(toPayload(data)),
  });
  return toModule(response);
}

export async function updateModule(id: string, data: ModuleInput): Promise<AcademicModule> {
  const response = await apiRequest<any>(`/api/v1/modules/${id}`, {
    method: "PATCH",
    body: JSON.stringify(toPayload(data)),
  });
  return toModule(response);
}

/** Throws ApiError (e.g. module still contains resources). */
export async function deleteModule(id: string): Promise<void> {
  await apiRequest(`/api/v1/modules/${id}`, { method: "DELETE" });
}

/** Downloads a ZIP of every published resource of the module (one folder per type). */
export async function downloadModuleZip(module: AcademicModule): Promise<void> {
  await downloadFile(`/api/v1/modules/${module.id}/download`, `${module.code || "module"}_${module.name}.zip`);
}

export async function getResourcesByModule(moduleId: string): Promise<Resource[]> {
  return getResources({ moduleId });
}
