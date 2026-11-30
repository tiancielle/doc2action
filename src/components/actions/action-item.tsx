"use client";

import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { ActionKind, ActionPriority, DeadlineAction } from "@/lib/types";
import { cn } from "@/lib/utils";
import { FileText, ShieldAlert, ShieldCheck } from "lucide-react";

const KIND_LABELS: Record<ActionKind, string> = {
  deadline: "Rendu",
  examen: "Examen",
  reunion: "Réunion",
  tache: "Tâche",
  info: "Info",
};

const PRIORITY: Record<ActionPriority, { label: string; className: string }> = {
  en_retard: { label: "En retard", className: "bg-error text-white border-transparent" },
  urgent: { label: "Urgent", className: "bg-warning text-white border-transparent" },
  bientot: { label: "Bientôt", className: "bg-secondary text-white border-transparent" },
  plus_tard: { label: "Plus tard", className: "bg-success text-white border-transparent" },
  sans_date: { label: "Sans date", className: "text-text-secondary border-border" },
};

export function formatKind(kind: ActionKind): string {
  return KIND_LABELS[kind] || kind;
}

/** "sam. 12 déc. 2026 · 09:00", or the date only when no time was given. */
export function formatEcheance(action: Pick<DeadlineAction, "echeance" | "heureConnue">): string {
  if (!action.echeance) return "Sans date";
  const d = new Date(action.echeance); // naive local date-time from the API
  const date = d.toLocaleDateString("fr-FR", { weekday: "short", day: "numeric", month: "short", year: "numeric" });
  if (!action.heureConnue) return date;
  return `${date} · ${d.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })}`;
}

export function PriorityBadge({ priorite }: { priorite: ActionPriority }) {
  const p = PRIORITY[priorite] || PRIORITY.sans_date;
  return <Badge variant="outline" className={p.className}>{p.label}</Badge>;
}

export function VerificationBadge({ action }: { action: DeadlineAction }) {
  return action.statut === "valide" ? (
    <Badge variant="outline" className="gap-1 border-success text-success">
      <ShieldCheck className="h-3 w-3" />
      Vérifiée
    </Badge>
  ) : (
    <Badge variant="outline" className="gap-1 border-warning text-warning" title={action.flags || undefined}>
      <ShieldAlert className="h-3 w-3" />
      À vérifier
    </Badge>
  );
}

interface ActionItemProps {
  action: DeadlineAction;
  /** Show the source document link (lists that mix several documents). */
  showSource?: boolean;
  /** When provided, a "fait" checkbox is displayed. */
  onToggleDone?: (action: DeadlineAction, fait: boolean) => void;
  compact?: boolean;
}

export function ActionItem({ action, showSource, onToggleDone, compact }: ActionItemProps) {
  return (
    <div className={cn("flex items-start gap-3 rounded-md border border-border p-3", action.fait && "opacity-60")}>
      {onToggleDone && (
        <input
          type="checkbox"
          checked={action.fait}
          onChange={(e) => onToggleDone(action, e.target.checked)}
          className="mt-1 h-4 w-4 accent-primary cursor-pointer"
          aria-label={`Marquer « ${action.titre} » comme fait`}
        />
      )}
      <div className="flex-1 min-w-0">
        <div className="flex flex-wrap items-center gap-2">
          <p className={cn("font-medium text-sm", action.fait && "line-through")}>{action.titre}</p>
          <Badge variant="secondary" className="text-xs">{formatKind(action.type)}</Badge>
          <PriorityBadge priorite={action.priorite} />
          {!compact && <VerificationBadge action={action} />}
        </div>
        <p className="text-xs text-text-secondary mt-1">
          {formatEcheance(action)}
          {action.moduleName && ` · ${action.moduleName}`}
        </p>
        {!compact && action.citation && (
          <blockquote className="mt-2 border-l-2 border-border pl-3 text-xs italic text-text-secondary">
            « {action.citation} »
          </blockquote>
        )}
        {showSource && (
          <Link
            href={`/resources/${action.resourceId}`}
            className="mt-2 inline-flex items-center gap-1 text-xs text-primary hover:underline"
          >
            <FileText className="h-3 w-3" />
            {action.resourceTitle || `Document #${action.resourceId}`}
          </Link>
        )}
      </div>
    </div>
  );
}
