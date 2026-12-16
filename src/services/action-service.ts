import {
  ActionFilter,
  ActionOrigin,
  DeadlineAction,
  PersonalSource,
  PersonalSourceResult,
  Planning,
  SourceChannel,
} from "@/lib/types";
import apiRequest, { apiRequestMultipart, downloadFile } from "@/lib/api-client";

function toAction(a: any): DeadlineAction {
  return {
    id: a.id.toString(),
    resourceId: a.resource_id?.toString(),
    sourceId: a.source_id?.toString(),
    origine: a.origine,
    moduleId: a.module_id?.toString(),
    type: a.type,
    titre: a.titre,
    echeance: a.echeance ?? undefined,
    heureConnue: a.heure_connue,
    effortMin: a.effort_min ?? undefined,
    priorite: a.priorite,
    citation: a.citation ?? undefined,
    citationVerifiee: a.citation_verifiee,
    confiance: a.confiance ?? undefined,
    flags: a.flags ?? undefined,
    statut: a.statut,
    fait: a.fait,
    resourceTitle: a.resource_title ?? undefined,
    sourceTitle: a.source_title ?? undefined,
    moduleName: a.module_name ?? undefined,
  };
}

function toSource(s: any): PersonalSource {
  return {
    id: s.id.toString(),
    titre: s.titre,
    canal: s.canal,
    originalFilename: s.original_filename ?? undefined,
    statut: s.statut,
    erreur: s.erreur ?? undefined,
    createdAt: s.created_at ?? undefined,
    nbActions: s.nb_actions,
    nbAVerifier: s.nb_a_verifier,
    apercu: s.apercu,
  };
}

function toResult(r: any): PersonalSourceResult {
  return { source: toSource(r.source), actions: r.actions.map(toAction), doublonsIgnores: r.doublons_ignores };
}

/** Visible deadlines (course documents + my own sources), sorted by date (undated last). */
export async function getActions(filtre?: ActionFilter, limit?: number, origine?: ActionOrigin): Promise<DeadlineAction[]> {
  const params = new URLSearchParams();
  if (filtre) params.set("filtre", filtre);
  if (origine) params.set("origine", origine);
  if (limit) params.set("limit", String(limit));
  const query = params.toString();
  const response = await apiRequest<any[]>(`/api/v1/actions${query ? `?${query}` : ""}`);
  return response.map(toAction);
}

export async function getResourceActions(resourceId: string): Promise<DeadlineAction[]> {
  const response = await apiRequest<any[]>(`/api/v1/resources/${resourceId}/actions`);
  return response.map(toAction);
}

/** Done/undone for me only. */
export async function setActionDone(id: string, fait: boolean): Promise<DeadlineAction> {
  return updateAction(id, { fait });
}

export async function updateAction(
  id: string,
  changes: Partial<{ fait: boolean; statut: "a_verifier" | "valide"; titre: string; echeance: string | null; heure_connue: boolean }>
): Promise<DeadlineAction> {
  const response = await apiRequest<any>(`/api/v1/actions/${id}`, {
    method: "PATCH",
    body: JSON.stringify(changes),
  });
  return toAction(response);
}

/** Reject a personal action (false detection). */
export async function deleteAction(id: string): Promise<void> {
  await apiRequest(`/api/v1/actions/${id}`, { method: "DELETE" });
}

// --- Personal space (LifeOS) ---

export async function getMySources(): Promise<PersonalSource[]> {
  const response = await apiRequest<any[]>("/api/v1/me/sources");
  return response.map(toSource);
}

export async function createMySource(data: {
  canal: SourceChannel;
  titre?: string;
  texte?: string;
  file?: File | null;
}): Promise<PersonalSourceResult> {
  const form = new FormData();
  form.append("canal", data.canal);
  if (data.titre) form.append("titre", data.titre);
  if (data.texte) form.append("texte", data.texte);
  if (data.file) form.append("file", data.file);
  return toResult(await apiRequestMultipart<any>("/api/v1/me/sources", form));
}

export async function retryMySource(id: string): Promise<PersonalSourceResult> {
  return toResult(await apiRequest<any>(`/api/v1/me/sources/${id}/retry`, { method: "POST" }));
}

export async function deleteMySource(id: string): Promise<void> {
  await apiRequest(`/api/v1/me/sources/${id}`, { method: "DELETE" });
}

export async function getMyPlanning(): Promise<Planning> {
  const p = await apiRequest<any>("/api/v1/me/planning");
  return {
    brief: p.brief,
    onTrack: p.on_track,
    blocks: p.blocks.map((b: any) => ({
      actionId: b.action_id.toString(), titre: b.titre, debut: b.debut, fin: b.fin, echeance: b.echeance ?? undefined,
    })),
    unplaced: p.unplaced.map((u: any) => ({
      actionId: u.action_id.toString(), titre: u.titre, echeance: u.echeance ?? undefined, blocsManquants: u.blocs_manquants,
    })),
    conflicts: p.conflicts.map((c: any) => ({
      type: c.type,
      jour: c.jour,
      actions: c.actions.map((a: any) => ({ actionId: a.action_id.toString(), titre: a.titre, echeance: a.echeance ?? undefined })),
    })),
  };
}

/** Download my deadlines as an .ics file (Google Calendar, Outlook, phone). */
export async function downloadMyCalendar(): Promise<void> {
  await downloadFile("/api/v1/me/calendar.ics", "mes-echeances-sahub.ics");
}
