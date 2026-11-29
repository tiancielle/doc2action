import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatDate(date: string): string {
  return new Date(date).toLocaleDateString("fr-FR", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}

export function formatFileSize(bytes?: number): string {
  if (!bytes) return "-";
  const units = ["o", "Ko", "Mo", "Go"];
  const i = Math.floor(Math.log(bytes) / Math.log(1024));
  return `${(bytes / Math.pow(1024, i)).toFixed(1)} ${units[i]}`;
}

export function formatResourceType(type: string): string {
  const types: Record<string, string> = {
    course: "Cours",
    practical: "TP",
    tutorial: "TD",
    project: "Projet",
    mock_exam: "Examen blanc",
    other: "Autre",
  };
  return types[type] || type;
}

export function formatProcessingStatus(status: string): string {
  const statuses: Record<string, string> = {
    received: "Reçu",
    extracting: "Extraction en cours",
    analyzing: "Analyse en cours",
    pending_review: "En attente de validation",
    auto_published: "Publié automatiquement",
    published_after_review: "Publié après validation",
    potential_duplicate: "Doublon potentiel",
    error: "Erreur de traitement",
  };
  return statuses[status] || status;
}

export function formatResourceStatus(status: string): string {
  const statuses: Record<string, string> = {
    draft: "Brouillon",
    pending_review: "En attente de validation",
    published: "Publié",
    rejected: "Rejeté",
    duplicate: "Doublon",
  };
  return statuses[status] || status;
}

export function getRoleLabel(role: string): string {
  const roles: Record<string, string> = {
    student: "Étudiant",
    professor: "Professeur",
    admin: "Administrateur",
  };
  return roles[role] || role;
}
