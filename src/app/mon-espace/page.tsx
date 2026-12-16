"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { DashboardLayout } from "@/components/layout/dashboard-layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { ActionItem } from "@/components/actions/action-item";
import {
  createMySource,
  deleteAction,
  deleteMySource,
  getActions,
  getMySources,
  retryMySource,
  updateAction,
} from "@/services/action-service";
import { DeadlineAction, PersonalSource, SourceChannel } from "@/lib/types";
import { formatDate } from "@/lib/utils";
import { AlertTriangle, CalendarRange, Inbox, Loader2, RefreshCw, Sparkles, Trash2, Upload } from "lucide-react";
import { toast } from "sonner";

const CANAUX: { value: SourceChannel; label: string; placeholder: string }[] = [
  { value: "whatsapp", label: "Message WhatsApp", placeholder: "Collez ici les messages du groupe de classe…" },
  { value: "email", label: "E-mail", placeholder: "Collez ici le texte d'un e-mail (prof, administration…)" },
  { value: "annonce", label: "Annonce / affiche", placeholder: "Collez ici le texte d'une annonce…" },
  { value: "autre", label: "Autre", placeholder: "Collez ici n'importe quel texte contenant des échéances…" },
];

const CANAL_LABELS: Record<SourceChannel, string> = {
  whatsapp: "WhatsApp",
  email: "E-mail",
  annonce: "Annonce",
  autre: "Autre",
};

export default function MonEspacePage() {
  const [canal, setCanal] = useState<SourceChannel>("whatsapp");
  const [titre, setTitre] = useState("");
  const [texte, setTexte] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [sources, setSources] = useState<PersonalSource[]>([]);
  const [toCheck, setToCheck] = useState<DeadlineAction[]>([]);
  const [lastResult, setLastResult] = useState<DeadlineAction[] | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  useEffect(() => {
    refresh();
  }, []);

  const refresh = async () => {
    try {
      const [s, a] = await Promise.all([getMySources(), getActions("a_verifier", undefined, "perso")]);
      setSources(s);
      setToCheck(a);
    } catch (error: any) {
      toast.error(error.message || "Chargement impossible");
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file && texte.trim().length < 10) {
      toast.error("Collez un texte ou choisissez un fichier");
      return;
    }
    setSubmitting(true);
    try {
      const result = await createMySource({ canal, titre: titre.trim() || undefined, texte: file ? undefined : texte, file });
      if (result.source.statut === "erreur") {
        toast.error(`Extraction impossible : ${result.source.erreur || "erreur IA"}. Vous pourrez réessayer.`);
      } else {
        const aVerifier = result.actions.filter((a) => a.statut === "a_verifier").length;
        toast.success(
          `${result.actions.length} échéance(s) détectée(s)` +
            (aVerifier ? `, dont ${aVerifier} à vérifier` : "") +
            (result.doublonsIgnores ? ` · ${result.doublonsIgnores} déjà connue(s)` : "")
        );
        setTexte("");
        setTitre("");
        setFile(null);
        if (fileInput.current) fileInput.current.value = "";
      }
      setLastResult(result.actions);
      refresh();
    } catch (error: any) {
      toast.error(error.message || "Dépôt impossible");
    } finally {
      setSubmitting(false);
    }
  };

  const handleValidate = async (action: DeadlineAction) => {
    try {
      await updateAction(action.id, { statut: "valide" });
      toast.success("Échéance validée : elle entre dans votre planning et votre agenda");
      setLastResult((list) => list?.map((a) => (a.id === action.id ? { ...a, statut: "valide" } : a)) ?? null);
      refresh();
    } catch (error: any) {
      toast.error(error.message || "Validation impossible");
    }
  };

  const handleReject = async (action: DeadlineAction) => {
    if (!confirm(`Rejeter « ${action.titre} » (fausse détection) ?`)) return;
    try {
      await deleteAction(action.id);
      toast.success("Échéance rejetée");
      setLastResult((list) => list?.filter((a) => a.id !== action.id) ?? null);
      refresh();
    } catch (error: any) {
      toast.error(error.message || "Suppression impossible");
    }
  };

  const handleRetry = async (source: PersonalSource) => {
    try {
      const result = await retryMySource(source.id);
      if (result.source.statut === "erreur") toast.error(`Toujours en erreur : ${result.source.erreur}`);
      else toast.success(`${result.actions.length} échéance(s) détectée(s)`);
      refresh();
    } catch (error: any) {
      toast.error(error.message || "Nouvel essai impossible");
    }
  };

  const handleDeleteSource = async (source: PersonalSource) => {
    if (!confirm(`Supprimer « ${source.titre} » et ses ${source.nbActions} échéance(s) ?`)) return;
    try {
      await deleteMySource(source.id);
      toast.success("Source supprimée");
      refresh();
    } catch (error: any) {
      toast.error(error.message || "Suppression impossible");
    }
  };

  return (
    <DashboardLayout
      title="Mon espace"
      subtitle="Déposez vos messages et documents personnels : l'IA en extrait les échéances, des règles vérifient chaque date et chaque citation."
    >
      <div className="mb-6 flex flex-wrap gap-2">
        <Link href="/planning">
          <Button variant="outline">
            <CalendarRange className="h-4 w-4 mr-2" />
            Mon planning
          </Button>
        </Link>
        <Link href="/echeances">
          <Button variant="outline">Toutes mes échéances</Button>
        </Link>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Upload className="h-5 w-5 text-primary" />
              Déposer une source
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="text-xs text-text-secondary">Type de source</label>
                  <Select value={canal} onChange={(e) => setCanal(e.target.value as SourceChannel)}>
                    {CANAUX.map((c) => (
                      <option key={c.value} value={c.value}>{c.label}</option>
                    ))}
                  </Select>
                </div>
                <div>
                  <label className="text-xs text-text-secondary">Titre (facultatif)</label>
                  <Input value={titre} onChange={(e) => setTitre(e.target.value)} placeholder="ex : Groupe 5IASDR" />
                </div>
              </div>
              <div>
                <label className="text-xs text-text-secondary">Texte</label>
                <textarea
                  value={texte}
                  onChange={(e) => setTexte(e.target.value)}
                  disabled={!!file}
                  rows={8}
                  placeholder={CANAUX.find((c) => c.value === canal)?.placeholder}
                  className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm shadow-sm focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-primary disabled:opacity-50"
                />
              </div>
              <div>
                <label className="text-xs text-text-secondary">… ou un fichier (PDF, DOCX, TXT)</label>
                <Input
                  ref={fileInput}
                  type="file"
                  accept=".pdf,.docx,.txt,application/pdf,text/plain,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                  onChange={(e) => setFile(e.target.files?.[0] || null)}
                />
              </div>
              <Button type="submit" className="w-full" disabled={submitting}>
                {submitting ? (
                  <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                ) : (
                  <Sparkles className="h-4 w-4 mr-2" />
                )}
                {submitting ? "Extraction en cours…" : "Extraire les échéances"}
              </Button>
              <p className="text-xs text-text-secondary">
                Vos sources sont privées : seul vous les voyez. Une échéance douteuse (citation introuvable, confiance
                faible, date relative) est mise « à vérifier » et n'entre pas dans votre planning tant que vous ne
                l'avez pas validée.
              </p>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <AlertTriangle className="h-5 w-5 text-warning" />
              À vérifier ({toCheck.length})
            </CardTitle>
          </CardHeader>
          <CardContent>
            {toCheck.length === 0 ? (
              <p className="text-sm text-text-secondary">Rien à vérifier : toutes vos échéances sont validées.</p>
            ) : (
              <div className="space-y-3">
                {toCheck.map((action) => (
                  <ActionItem key={action.id} action={action} showSource onValidate={handleValidate} onReject={handleReject} />
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {lastResult && lastResult.length > 0 && (
        <Card className="mt-6">
          <CardHeader>
            <CardTitle>Résultat du dernier dépôt</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {lastResult.map((action) => (
              <ActionItem key={action.id} action={action} onValidate={handleValidate} onReject={handleReject} />
            ))}
          </CardContent>
        </Card>
      )}

      <Card className="mt-6">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Inbox className="h-5 w-5 text-primary" />
            Mes sources ({sources.length})
          </CardTitle>
        </CardHeader>
        <CardContent>
          {sources.length === 0 ? (
            <p className="text-sm text-text-secondary">Aucune source déposée pour l'instant.</p>
          ) : (
            <div className="space-y-3">
              {sources.map((source) => (
                <div key={source.id} className="flex items-start justify-between gap-3 rounded-md border border-border p-3">
                  <div className="flex-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="font-medium text-sm truncate">{source.titre}</p>
                      <Badge variant="secondary" className="text-xs">{CANAL_LABELS[source.canal] || source.canal}</Badge>
                      {source.statut === "traitee" && (
                        <Badge variant="outline" className="text-xs">
                          {source.nbActions} échéance(s){source.nbAVerifier ? ` · ${source.nbAVerifier} à vérifier` : ""}
                        </Badge>
                      )}
                      {source.statut === "erreur" && <Badge variant="error">Erreur</Badge>}
                    </div>
                    <p className="text-xs text-text-secondary mt-1 truncate">{source.apercu}</p>
                    {source.statut === "erreur" && source.erreur && (
                      <p className="text-xs text-error mt-1">{source.erreur}</p>
                    )}
                    {source.createdAt && (
                      <p className="text-xs text-text-secondary mt-1">Déposée le {formatDate(source.createdAt)}</p>
                    )}
                  </div>
                  <div className="flex gap-1">
                    {source.statut === "erreur" && (
                      <Button size="sm" variant="outline" onClick={() => handleRetry(source)}>
                        <RefreshCw className="h-4 w-4 mr-1" />
                        Réessayer
                      </Button>
                    )}
                    <Button size="sm" variant="ghost" className="text-error" onClick={() => handleDeleteSource(source)} aria-label="Supprimer la source">
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </DashboardLayout>
  );
}
