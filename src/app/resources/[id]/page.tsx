"use client";

import { useEffect, useState } from "react";
import { DashboardLayout } from "@/components/layout/dashboard-layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { deleteResource, downloadResource, getResourceById, getResourcePreviewUrl } from "@/services/resource-service";
import { getAllModules } from "@/services/module-service";
import { ClassifyControls } from "@/components/resources/classify-controls";
import { ActionItem } from "@/components/actions/action-item";
import { getResourceActions, setActionDone } from "@/services/action-service";
import { AcademicModule, DeadlineAction, Resource } from "@/lib/types";
import { FileText, Download, Calendar, CalendarClock, HardDrive, User, ArrowLeft, Edit, Trash2, RefreshCw } from "lucide-react";
import { formatResourceType, formatDate, formatFileSize } from "@/lib/utils";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { toast } from "sonner";
import { useAuth } from "@/contexts/auth-context";

export default function ResourceDetailPage() {
  const params = useParams();
  const resourceId = params.id as string;
  const { user } = useAuth();
  const currentRole = user?.role || "student";
  const router = useRouter();
  const [resource, setResource] = useState<Resource | null>(null);
  const [modules, setModules] = useState<AcademicModule[]>([]);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [downloading, setDownloading] = useState(false);
  const [classifying, setClassifying] = useState(false);
  const [actions, setActions] = useState<DeadlineAction[]>([]);
  const [loadingActions, setLoadingActions] = useState(false);

  useEffect(() => {
    loadResource();
  }, [resourceId]);

  // Load the PDF preview (authenticated blob) and free it when leaving the page
  useEffect(() => {
    if (!resource || resource.fileType !== "pdf") return;
    let url: string | null = null;
    getResourcePreviewUrl(resource.id)
      .then((u) => {
        url = u;
        setPreviewUrl(u);
      })
      .catch((error) => setPreviewError(error.message || "Aperçu indisponible"));
    return () => {
      if (url) URL.revokeObjectURL(url);
    };
  }, [resource?.id, resource?.fileType]);

  const loadResource = async () => {
    const data = await getResourceById(resourceId);
    setResource(data || null);
    getAllModules().then(setModules).catch(() => setModules([]));
    if (data) loadActions();
  };

  const loadActions = async () => {
    setLoadingActions(true);
    try {
      setActions(await getResourceActions(resourceId));
    } catch {
      setActions([]);
    } finally {
      setLoadingActions(false);
    }
  };

  const handleToggleDone = async (action: DeadlineAction, fait: boolean) => {
    try {
      const updated = await setActionDone(action.id, fait);
      setActions((list) => list.map((a) => (a.id === action.id ? updated : a)));
    } catch (error: any) {
      toast.error(error.message || "Mise à jour impossible");
    }
  };

  const handleDownload = async () => {
    if (!resource) return;
    setDownloading(true);
    try {
      await downloadResource(resource);
    } catch (error: any) {
      toast.error(error.message || "Téléchargement impossible");
    } finally {
      setDownloading(false);
    }
  };

  const handleDelete = async () => {
    if (!resource || !confirm(`Supprimer définitivement « ${resource.title} » ?`)) return;
    if (await deleteResource(resource.id)) {
      toast.success("Document supprimé");
      router.push(resource.moduleId ? `/modules/${resource.moduleId}` : "/resources");
    } else {
      toast.error("Suppression impossible (droits insuffisants ?)");
    }
  };

  if (!resource) {
    return (
      <DashboardLayout title="Détail du document" subtitle="">
        <Card>
          <CardContent className="p-12 text-center">
            <FileText className="h-12 w-12 mx-auto mb-4 text-text-secondary" />
            <h3 className="text-lg font-medium mb-2">Document non trouvé</h3>
            <p className="text-text-secondary mb-4">
              Ce document n'existe pas ou a été supprimé.
            </p>
            <Link href="/resources">
              <Button variant="outline">
                <ArrowLeft className="h-4 w-4 mr-2" />
                Retour aux ressources
              </Button>
            </Link>
          </CardContent>
        </Card>
      </DashboardLayout>
    );
  }

  return (
    <DashboardLayout title={resource.title} subtitle="">
      <div className="mb-4">
        <Link href={resource.moduleId ? `/modules/${resource.moduleId}` : "/resources"}>
          <Button variant="ghost" size="sm">
            <ArrowLeft className="h-4 w-4 mr-2" />
            {resource.moduleId ? "Retour au module" : "Retour aux ressources"}
          </Button>
        </Link>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 space-y-6">
          <Card>
            <CardHeader>
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  <CardTitle className="text-2xl">{resource.title}</CardTitle>
                  {resource.originalFilename !== resource.title && (
                    <p className="text-sm text-text-secondary mt-1">
                      Nom original: {resource.originalFilename}
                    </p>
                  )}
                </div>
                <div className="h-12 w-12 rounded bg-primary/10 flex items-center justify-center">
                  <FileText className="h-6 w-6 text-primary" />
                </div>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              {resource.description && (
                <div>
                  <h3 className="text-sm font-medium mb-2">Description</h3>
                  <p className="text-sm text-text-secondary">{resource.description}</p>
                </div>
              )}

              <div className="grid gap-4 md:grid-cols-2">
                <div className="flex items-center gap-3 p-3 bg-muted rounded-md">
                  <Calendar className="h-5 w-5 text-text-secondary" />
                  <div>
                    <p className="text-xs text-text-secondary">Date de publication</p>
                    <p className="text-sm font-medium">
                      {formatDate(resource.publishedAt || resource.uploadedAt)}
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-3 p-3 bg-muted rounded-md">
                  <HardDrive className="h-5 w-5 text-text-secondary" />
                  <div>
                    <p className="text-xs text-text-secondary">Taille du fichier</p>
                    <p className="text-sm font-medium">{formatFileSize(resource.fileSize)}</p>
                  </div>
                </div>

                <div className="flex items-center gap-3 p-3 bg-muted rounded-md">
                  <FileText className="h-5 w-5 text-text-secondary" />
                  <div>
                    <p className="text-xs text-text-secondary">Format</p>
                    <p className="text-sm font-medium uppercase">{resource.fileType}</p>
                  </div>
                </div>

                <div className="flex items-center gap-3 p-3 bg-muted rounded-md">
                  <User className="h-5 w-5 text-text-secondary" />
                  <div>
                    <p className="text-xs text-text-secondary">Déposé par</p>
                    <p className="text-sm font-medium">{resource.uploaderName || "—"}</p>
                  </div>
                </div>
              </div>

              <div className="pt-4 border-t border-border">
                <Button onClick={handleDownload} className="w-full" disabled={downloading}>
                  <Download className="h-4 w-4 mr-2" />
                  {downloading ? "Téléchargement…" : "Télécharger le document"}
                </Button>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div className="flex items-center justify-between gap-2">
                <CardTitle className="flex items-center gap-2">
                  <CalendarClock className="h-5 w-5 text-primary" />
                  Échéances détectées
                </CardTitle>
                <Button variant="ghost" size="sm" onClick={loadActions} disabled={loadingActions}>
                  <RefreshCw className={`h-4 w-4 mr-2 ${loadingActions ? "animate-spin" : ""}`} />
                  Actualiser
                </Button>
              </div>
            </CardHeader>
            <CardContent>
              {actions.length === 0 ? (
                <p className="text-sm text-text-secondary">
                  Aucune échéance détectée pour ce document. Après « Analyser », le workflow n8n les extrait en
                  quelques secondes : cliquez sur « Actualiser ».
                </p>
              ) : (
                <div className="space-y-3">
                  {actions.map((action) => (
                    <ActionItem key={action.id} action={action} onToggleDone={handleToggleDone} />
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Aperçu du document</CardTitle>
            </CardHeader>
            <CardContent>
              {previewUrl ? (
                <iframe
                  src={previewUrl}
                  title={`Aperçu de ${resource.title}`}
                  className="w-full h-[75vh] rounded-md border border-border bg-muted"
                />
              ) : (
                <div className="aspect-[3/4] bg-muted rounded-md flex items-center justify-center">
                  <div className="text-center px-4">
                    <FileText className="h-16 w-16 mx-auto mb-4 text-text-secondary" />
                    <p className="text-sm text-text-secondary">
                      {resource.fileType !== "pdf"
                        ? "L'aperçu n'est disponible que pour les PDF. Téléchargez le fichier pour l'ouvrir."
                        : previewError || "Chargement de l'aperçu…"}
                    </p>
                  </div>
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Informations</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div>
                <p className="text-xs text-text-secondary mb-1">Module</p>
                {resource.moduleId ? (
                  <Link href={`/modules/${resource.moduleId}`}>
                    <Badge variant="secondary" className="hover:opacity-80">
                      {resource.moduleName || modules.find((m) => m.id === resource.moduleId)?.name || "Module"}
                    </Badge>
                  </Link>
                ) : (
                  <Badge variant="outline">Non classée</Badge>
                )}
              </div>

              <div>
                <p className="text-xs text-text-secondary mb-1">Type de ressource</p>
                <Badge variant="outline">{formatResourceType(resource.resourceType)}</Badge>
              </div>

              <div>
                <p className="text-xs text-text-secondary mb-1">Statut</p>
                <Badge
                  variant={
                    resource.status === "published"
                      ? "success"
                      : resource.status === "pending_review"
                      ? "warning"
                      : "default"
                  }
                >
                  {resource.status === "published"
                    ? "Publié"
                    : resource.status === "pending_review"
                    ? "En attente"
                    : resource.status}
                </Badge>
              </div>

              {resource.classificationConfidence && (
                <div>
                  <p className="text-xs text-text-secondary mb-1">Confiance IA</p>
                  <Badge variant="secondary">
                    {(resource.classificationConfidence * 100).toFixed(0)}%
                  </Badge>
                </div>
              )}

              {resource.duplicateOf && (
                <div>
                  <p className="text-xs text-text-secondary mb-1">Doublon de</p>
                  <p className="text-sm">Document #{resource.duplicateOf}</p>
                </div>
              )}
            </CardContent>
          </Card>

          {(currentRole === "professor" || currentRole === "admin") && (
            <Card>
              <CardHeader>
                <CardTitle>Actions</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2">
                <Button variant="outline" className="w-full" onClick={() => setClassifying(!classifying)}>
                  <Edit className="h-4 w-4 mr-2" />
                  Classer (module / type)
                </Button>
                {classifying && (
                  <div className="pt-2">
                    <ClassifyControls
                      resource={resource}
                      modules={modules}
                      onSaved={() => {
                        setClassifying(false);
                        loadResource();
                      }}
                    />
                  </div>
                )}
                <Button variant="outline" className="w-full text-error" onClick={handleDelete}>
                  <Trash2 className="h-4 w-4 mr-2" />
                  Supprimer
                </Button>
              </CardContent>
            </Card>
          )}
        </div>
      </div>
    </DashboardLayout>
  );
}
