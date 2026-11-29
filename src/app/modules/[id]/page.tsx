"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { DashboardLayout } from "@/components/layout/dashboard-layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { ClassifyControls, RESOURCE_TYPES } from "@/components/resources/classify-controls";
import { downloadModuleZip, getAllModules, getModuleById } from "@/services/module-service";
import { downloadResource, getResources } from "@/services/resource-service";
import { AcademicModule, Resource } from "@/lib/types";
import { formatDate, formatFileSize, formatResourceType } from "@/lib/utils";
import { useAuth } from "@/contexts/auth-context";
import { ArrowLeft, BookOpen, Download, Eye, FileText, FolderTree } from "lucide-react";
import { toast } from "sonner";

export default function ModuleDetailPage() {
  const params = useParams<{ id: string }>();
  const moduleId = params.id;
  const { user } = useAuth();
  const isStaff = user?.role === "professor" || user?.role === "admin";

  const [module, setModule] = useState<AcademicModule | null | undefined>(undefined);
  const [modules, setModules] = useState<AcademicModule[]>([]);
  const [resources, setResources] = useState<Resource[]>([]);
  const [classifyingId, setClassifyingId] = useState<string | null>(null);
  const [zipLoading, setZipLoading] = useState(false);

  useEffect(() => {
    load();
  }, [moduleId, user?.role]);

  const load = async () => {
    const [mod, allModules] = await Promise.all([getModuleById(moduleId), getAllModules().catch(() => [])]);
    setModule(mod || null);
    setModules(allModules);
    if (mod) {
      try {
        // Students only receive published resources from the API; staff see every status
        setResources(await getResources({ moduleId }, "title"));
      } catch (error: any) {
        toast.error(error.message || "Impossible de charger les ressources");
      }
    }
  };

  const handleZip = async () => {
    if (!module) return;
    setZipLoading(true);
    try {
      await downloadModuleZip(module);
    } catch (error: any) {
      toast.error(error.message || "Téléchargement impossible");
    } finally {
      setZipLoading(false);
    }
  };

  const handleDownload = async (resource: Resource) => {
    try {
      await downloadResource(resource);
    } catch (error: any) {
      toast.error(error.message || "Téléchargement impossible");
    }
  };

  const afterClassify = () => {
    setClassifyingId(null);
    load();
  };

  if (module === undefined) {
    return <DashboardLayout title="Module" subtitle="Chargement…">{null}</DashboardLayout>;
  }

  if (module === null) {
    return (
      <DashboardLayout title="Module introuvable" subtitle="">
        <Card>
          <CardContent className="p-12 text-center">
            <BookOpen className="h-12 w-12 mx-auto mb-4 text-text-secondary" />
            <p className="text-text-secondary mb-4">Ce module n'existe pas ou a été supprimé.</p>
            <Link href="/modules">
              <Button variant="outline">
                <ArrowLeft className="h-4 w-4 mr-2" />
                Retour aux modules
              </Button>
            </Link>
          </CardContent>
        </Card>
      </DashboardLayout>
    );
  }

  const published = resources.filter((r) => r.status === "published");
  const notPublished = resources.filter((r) => r.status !== "published");
  const groups = RESOURCE_TYPES.map((type) => ({
    type,
    items: published.filter((r) => (r.resourceType || "other") === type),
  })).filter((g) => g.items.length > 0);

  const renderRow = (resource: Resource) => (
    <div key={resource.id} className="p-3 border border-border rounded-md space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3 min-w-0">
          <FileText className="h-5 w-5 shrink-0 text-primary" />
          <div className="min-w-0">
            <Link href={`/resources/${resource.id}`} className="font-medium hover:text-primary block truncate">
              {resource.title}
            </Link>
            <p className="text-xs text-text-secondary truncate">
              {resource.originalFilename} · {formatFileSize(resource.fileSize)} · {formatDate(resource.uploadedAt)}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {resource.status !== "published" && <Badge variant="warning">En attente</Badge>}
          <Link href={`/resources/${resource.id}`}>
            <Button variant="outline" size="sm">
              <Eye className="h-3 w-3 mr-1" />
              Voir
            </Button>
          </Link>
          <Button variant="outline" size="sm" onClick={() => handleDownload(resource)}>
            <Download className="h-3 w-3 mr-1" />
            Télécharger
          </Button>
          {isStaff && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setClassifyingId(classifyingId === resource.id ? null : resource.id)}
            >
              <FolderTree className="h-3 w-3 mr-1" />
              Classer
            </Button>
          )}
        </div>
      </div>
      {isStaff && classifyingId === resource.id && (
        <ClassifyControls resource={resource} modules={modules} onSaved={afterClassify} />
      )}
    </div>
  );

  return (
    <DashboardLayout title={module.name} subtitle={module.description || module.code || ""}>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <Link href="/modules">
          <Button variant="ghost" size="sm">
            <ArrowLeft className="h-4 w-4 mr-2" />
            Retour aux modules
          </Button>
        </Link>
        <Button onClick={handleZip} disabled={published.length === 0 || zipLoading}>
          <Download className="h-4 w-4 mr-2" />
          {zipLoading ? "Préparation du ZIP…" : `Télécharger le module (${published.length} fichier${published.length > 1 ? "s" : ""})`}
        </Button>
      </div>

      {groups.length === 0 && notPublished.length === 0 && (
        <Card>
          <CardContent className="p-12 text-center">
            <FileText className="h-12 w-12 mx-auto mb-4 text-text-secondary" />
            <p className="text-text-secondary">Aucune ressource dans ce module pour l'instant.</p>
          </CardContent>
        </Card>
      )}

      <div className="space-y-6">
        {groups.map((group) => (
          <Card key={group.type}>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                {formatResourceType(group.type)}
                <Badge variant="secondary">{group.items.length}</Badge>
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">{group.items.map(renderRow)}</CardContent>
          </Card>
        ))}

        {isStaff && notPublished.length > 0 && (
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                Non publiées
                <Badge variant="warning">{notPublished.length}</Badge>
              </CardTitle>
              <p className="text-sm text-text-secondary">
                Invisibles pour les étudiants. Utilisez « Classer » pour corriger le module ou le type et publier.
              </p>
            </CardHeader>
            <CardContent className="space-y-2">{notPublished.map(renderRow)}</CardContent>
          </Card>
        )}
      </div>
    </DashboardLayout>
  );
}
