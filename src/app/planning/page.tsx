"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { DashboardLayout } from "@/components/layout/dashboard-layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { downloadMyCalendar, getMyPlanning } from "@/services/action-service";
import { Planning, PlanningBlock } from "@/lib/types";
import { AlertTriangle, CalendarDays, CalendarRange, Clock, Download, Gauge } from "lucide-react";
import { toast } from "sonner";

const time = (iso: string) => new Date(iso).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
const dayLabel = (iso: string) =>
  new Date(iso).toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long" });
const shortDate = (iso?: string) =>
  iso ? new Date(iso).toLocaleDateString("fr-FR", { weekday: "short", day: "numeric", month: "short" }) : "sans date";

function groupByDay(blocks: PlanningBlock[]): [string, PlanningBlock[]][] {
  const groups = new Map<string, PlanningBlock[]>();
  for (const b of blocks) {
    const key = b.debut.slice(0, 10);
    groups.set(key, [...(groups.get(key) || []), b]);
  }
  return Array.from(groups.entries());
}

export default function PlanningPage() {
  const [planning, setPlanning] = useState<Planning | null>(null);
  const [downloading, setDownloading] = useState(false);

  useEffect(() => {
    getMyPlanning()
      .then(setPlanning)
      .catch((error) => toast.error(error.message || "Impossible de calculer le planning"));
  }, []);

  const handleExport = async () => {
    setDownloading(true);
    try {
      await downloadMyCalendar();
      toast.success("Fichier .ics téléchargé : importez-le dans Google Agenda, Outlook ou votre téléphone");
    } catch (error: any) {
      toast.error(error.message || "Export impossible");
    } finally {
      setDownloading(false);
    }
  };

  const onTrack = planning?.onTrack;
  const onTrackColor =
    onTrack == null ? "text-text-secondary" : onTrack >= 80 ? "text-success" : onTrack >= 50 ? "text-warning" : "text-error";

  return (
    <DashboardLayout
      title="Mon planning"
      subtitle="Des créneaux de travail de 1 h 30 placés avant chaque échéance, en semaine, sans chevaucher vos examens et réunions."
    >
      <div className="mb-6 flex flex-wrap gap-2">
        <Button onClick={handleExport} disabled={downloading}>
          <Download className="h-4 w-4 mr-2" />
          {downloading ? "Export…" : "Exporter mon agenda (.ics)"}
        </Button>
        <Link href="/mon-espace">
          <Button variant="outline">Déposer une source</Button>
        </Link>
      </div>

      {!planning ? (
        <p className="text-sm text-text-secondary">Calcul du planning…</p>
      ) : (
        <>
          <div className="grid gap-4 md:grid-cols-3 mb-6">
            <Card className="md:col-span-2">
              <CardHeader className="pb-2">
                <CardTitle className="text-sm font-medium flex items-center gap-2">
                  <CalendarRange className="h-4 w-4 text-primary" />
                  Résumé du jour
                </CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm">{planning.brief}</p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm font-medium flex items-center gap-2">
                  <Gauge className="h-4 w-4 text-primary" />
                  Dans les temps (7 jours)
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className={`text-2xl font-bold ${onTrackColor}`}>{onTrack == null ? "—" : `${onTrack} %`}</div>
                <p className="text-xs text-text-secondary">Part du travail des 7 prochains jours qui tient dans le planning</p>
              </CardContent>
            </Card>
          </div>

          {(planning.conflicts.length > 0 || planning.unplaced.length > 0) && (
            <Card className="mb-6 border-warning">
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-warning">
                  <AlertTriangle className="h-5 w-5" />
                  Points d'attention
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-sm">
                {planning.conflicts.map((c, i) => (
                  <p key={`c${i}`}>
                    <Badge variant="warning" className="mr-2">{c.type === "clash" ? "Conflit" : "Journée chargée"}</Badge>
                    {c.type === "clash"
                      ? `Même horaire le ${shortDate(c.actions[0]?.echeance)} : `
                      : `${c.actions.length} échéances le ${shortDate(c.jour)} : `}
                    {c.actions.map((a) => a.titre).join(", ")}
                  </p>
                ))}
                {planning.unplaced.map((u) => (
                  <p key={`u${u.actionId}`}>
                    <Badge variant="error" className="mr-2">Surcharge</Badge>
                    « {u.titre} » ({shortDate(u.echeance)}) : il manque {u.blocsManquants} créneau(x) de 1 h 30 avant
                    l'échéance.
                  </p>
                ))}
              </CardContent>
            </Card>
          )}

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <CalendarDays className="h-5 w-5 text-primary" />
                Créneaux de travail ({planning.blocks.length})
              </CardTitle>
            </CardHeader>
            <CardContent>
              {planning.blocks.length === 0 ? (
                <p className="text-sm text-text-secondary">
                  Aucun créneau à planifier : pas d'échéance validée à venir (ou tout est fait). Les échéances « à
                  vérifier » n'entrent dans le planning qu'une fois validées dans « Mon espace ».
                </p>
              ) : (
                <div className="space-y-5">
                  {groupByDay(planning.blocks).map(([day, blocks]) => (
                    <div key={day}>
                      <p className="text-sm font-medium capitalize mb-2">{dayLabel(blocks[0].debut)}</p>
                      <div className="space-y-2">
                        {blocks.map((b) => (
                          <div key={`${b.actionId}-${b.debut}`} className="flex items-center gap-3 rounded-md border border-border p-3">
                            <Clock className="h-4 w-4 text-primary shrink-0" />
                            <span className="text-sm font-mono">{time(b.debut)}–{time(b.fin)}</span>
                            <span className="text-sm flex-1">Travailler sur « {b.titre} »</span>
                            <span className="text-xs text-text-secondary">échéance {shortDate(b.echeance)}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </>
      )}
    </DashboardLayout>
  );
}
