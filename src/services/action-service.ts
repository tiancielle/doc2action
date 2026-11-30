import { ActionFilter, DeadlineAction } from "@/lib/types";
import apiRequest from "@/lib/api-client";

function toAction(a: any): DeadlineAction {
  return {
    id: a.id.toString(),
    resourceId: a.resource_id.toString(),
    moduleId: a.module_id?.toString(),
    type: a.type,
    titre: a.titre,
    echeance: a.echeance ?? undefined,
    heureConnue: a.heure_connue,
    priorite: a.priorite,
    citation: a.citation ?? undefined,
    citationVerifiee: a.citation_verifiee,
    confiance: a.confiance ?? undefined,
    flags: a.flags ?? undefined,
    statut: a.statut,
    fait: a.fait,
    resourceTitle: a.resource_title ?? undefined,
    moduleName: a.module_name ?? undefined,
  };
}

/** All visible deadlines, sorted by date (undated last). */
export async function getActions(filtre?: ActionFilter, limit?: number): Promise<DeadlineAction[]> {
  const params = new URLSearchParams();
  if (filtre) params.set("filtre", filtre);
  if (limit) params.set("limit", String(limit));
  const query = params.toString();
  const response = await apiRequest<any[]>(`/api/v1/actions${query ? `?${query}` : ""}`);
  return response.map(toAction);
}

export async function getResourceActions(resourceId: string): Promise<DeadlineAction[]> {
  const response = await apiRequest<any[]>(`/api/v1/resources/${resourceId}/actions`);
  return response.map(toAction);
}

export async function setActionDone(id: string, fait: boolean): Promise<DeadlineAction> {
  const response = await apiRequest<any>(`/api/v1/actions/${id}`, {
    method: "PATCH",
    body: JSON.stringify({ fait }),
  });
  return toAction(response);
}
