"use client";

import { useEffect, useState } from "react";
import { DashboardLayout } from "@/components/layout/dashboard-layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { ActionItem } from "@/components/actions/action-item";
import { getActions, setActionDone } from "@/services/action-service";
import { ActionFilter, ActionOrigin, DeadlineAction } from "@/lib/types";
import { CalendarClock } from "lucide-react";
import { toast } from "sonner";

const FILTERS: { value: ActionFilter | "toutes"; label: string }[] = [
  { value: "a_venir", label: "À venir" },
  { value: "urgent", label: "Urgentes (≤ 2 jours)" },
  { value: "a_verifier", label: "À vérifier" },
  { value: "toutes", label: "Toutes" },
];

const ORIGINS: { value: ActionOrigin | "toutes"; label: string }[] = [
  { value: "toutes", label: "Cours + perso" },
  { value: "cours", label: "Documents des cours" },
  { value: "perso", label: "Mes sources" },
];

export default function EcheancesPage() {
  const [filter, setFilter] = useState<ActionFilter | "toutes">("a_venir");
  const [origin, setOrigin] = useState<ActionOrigin | "toutes">("toutes");
  const [actions, setActions] = useState<DeadlineAction[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    getActions(filter === "toutes" ? undefined : filter, undefined, origin === "toutes" ? undefined : origin)
      .then(setActions)
      .catch((error) => {
        setActions([]);
        toast.error(error.message || "Impossible de charger les échéances");
      })
      .finally(() => setLoading(false));
  }, [filter, origin]);

  const handleToggleDone = async (action: DeadlineAction, fait: boolean) => {
    try {
      const updated = await setActionDone(action.id, fait);
      // "À venir" / "Urgentes" hide what is done
      setActions((list) =>
        (filter === "a_venir" || filter === "urgent") && fait
          ? list.filter((a) => a.id !== action.id)
          : list.map((a) => (a.id === action.id ? updated : a))
      );
      toast.success(fait ? "Échéance marquée comme faite" : "Échéance rouverte");
    } catch (error: any) {
      toast.error(error.message || "Mise à jour impossible");
    }
  };

  return (
    <DashboardLayout
      title="Échéances"
      subtitle="Examens, rendus et réunions détectés automatiquement dans les documents des cours (via n8n) et dans vos propres sources (Mon espace). « Fait » est personnel."
    >
      <div className="mb-6 flex flex-wrap gap-2">
        {FILTERS.map((f) => (
          <Button
            key={f.value}
            size="sm"
            variant={filter === f.value ? "default" : "outline"}
            onClick={() => setFilter(f.value)}
          >
            {f.label}
          </Button>
        ))}
        <div className="w-px bg-border mx-1" />
        {ORIGINS.map((o) => (
          <Button
            key={o.value}
            size="sm"
            variant={origin === o.value ? "secondary" : "ghost"}
            onClick={() => setOrigin(o.value)}
          >
            {o.label}
          </Button>
        ))}
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <CalendarClock className="h-5 w-5 text-primary" />
            {FILTERS.find((f) => f.value === filter)?.label} ({actions.length})
          </CardTitle>
        </CardHeader>
        <CardContent>
          {loading ? (
            <p className="text-sm text-text-secondary">Chargement…</p>
          ) : actions.length === 0 ? (
            <div className="py-8 text-center">
              <CalendarClock className="h-10 w-10 mx-auto mb-3 text-text-secondary" />
              <p className="text-sm text-text-secondary">
                Aucune échéance ici. Déposez un document puis lancez « Analyser » : les échéances apparaissent
                quelques secondes après la fin de l'analyse.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {actions.map((action) => (
                <ActionItem key={action.id} action={action} showSource onToggleDone={handleToggleDone} />
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </DashboardLayout>
  );
}
