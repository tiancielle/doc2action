"use client";

import { useEffect, useState } from "react";
import { DashboardLayout } from "@/components/layout/dashboard-layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { ModuleFormDialog } from "@/components/modules/module-form-dialog";
import { deleteModule, downloadModuleZip, getAllModules } from "@/services/module-service";
import { AcademicModule } from "@/lib/types";
import { BookOpen, Plus, Search, FolderOpen, Download, Pencil, Trash2 } from "lucide-react";
import Link from "next/link";
import { useAuth } from "@/contexts/auth-context";
import { toast } from "sonner";

export default function ModulesPage() {
  const { user } = useAuth();
  const currentRole = user?.role || "student";
  const isAdmin = currentRole === "admin";
  const [modules, setModules] = useState<AcademicModule[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<AcademicModule | undefined>(undefined);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);

  useEffect(() => {
    loadModules();
  }, [currentRole]);

  const loadModules = async () => {
    try {
      setModules(await getAllModules());
    } catch (error: any) {
      toast.error(error.message || "Impossible de charger les modules");
    }
  };

  const openCreate = () => {
    setEditing(undefined);
    setFormOpen(true);
  };

  const openEdit = (module: AcademicModule) => {
    setEditing(module);
    setFormOpen(true);
  };

  const handleDelete = async (module: AcademicModule) => {
    if (!confirm(`Supprimer le module « ${module.name} » ?`)) return;
    try {
      await deleteModule(module.id);
      toast.success("Module supprimé");
      loadModules();
    } catch (error: any) {
      toast.error(error.message || "Suppression impossible");
    }
  };

  const handleDownload = async (module: AcademicModule) => {
    setDownloadingId(module.id);
    try {
      await downloadModuleZip(module);
    } catch (error: any) {
      toast.error(error.message || "Téléchargement impossible");
    } finally {
      setDownloadingId(null);
    }
  };

  const query = searchQuery.toLowerCase();
  const filteredModules = modules.filter(
    (module) =>
      module.name.toLowerCase().includes(query) || (module.code || "").toLowerCase().includes(query)
  );

  return (
    <DashboardLayout
      title="Modules"
      subtitle="Parcourez les modules de votre cursus et accédez aux ressources associées."
    >
      <div className="mb-6 flex justify-between items-center gap-4">
        <div className="relative flex-1 max-w-md">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-text-secondary" />
          <Input
            placeholder="Rechercher un module..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="pl-10"
          />
        </div>
        {isAdmin && (
          <Button onClick={openCreate}>
            <Plus className="h-4 w-4 mr-2" />
            Créer un module
          </Button>
        )}
      </div>

      {filteredModules.length === 0 ? (
        <Card>
          <CardContent className="p-12 text-center">
            <BookOpen className="h-12 w-12 mx-auto mb-4 text-text-secondary" />
            <h3 className="text-lg font-medium mb-2">Aucun module trouvé</h3>
            <p className="text-text-secondary">
              {searchQuery
                ? "Aucun module ne correspond à votre recherche."
                : "Il n'y a encore aucun module configuré."}
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {filteredModules.map((module) => (
            <Card key={module.id} className="hover:border-primary transition-colors flex flex-col">
              <CardHeader>
                <div className="flex items-start justify-between gap-2">
                  <div className="flex-1 min-w-0">
                    <CardTitle className="text-lg">{module.name}</CardTitle>
                    {module.code && <p className="text-sm text-text-secondary mt-1">{module.code}</p>}
                  </div>
                  <div className="h-10 w-10 shrink-0 rounded bg-primary/10 flex items-center justify-center">
                    <BookOpen className="h-5 w-5 text-primary" />
                  </div>
                </div>
                {module.description && (
                  <p className="text-sm text-text-secondary mt-2 line-clamp-2">{module.description}</p>
                )}
              </CardHeader>
              <CardContent className="mt-auto">
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-sm text-text-secondary">Ressources publiées</span>
                    <Badge variant="secondary">{module.resourceCount || 0}</Badge>
                  </div>

                  <div className="flex gap-2">
                    <Link href={`/modules/${module.id}`} className="flex-1">
                      <Button variant="outline" className="w-full">
                        <FolderOpen className="h-4 w-4 mr-2" />
                        Ouvrir
                      </Button>
                    </Link>
                    <Button
                      variant="outline"
                      onClick={() => handleDownload(module)}
                      disabled={!module.resourceCount || downloadingId === module.id}
                      title="Télécharger toutes les ressources publiées (ZIP)"
                    >
                      <Download className="h-4 w-4 mr-2" />
                      {downloadingId === module.id ? "…" : "ZIP"}
                    </Button>
                  </div>

                  {isAdmin && (
                    <div className="flex gap-2">
                      <Button variant="ghost" size="sm" className="flex-1" onClick={() => openEdit(module)}>
                        <Pencil className="h-3 w-3 mr-1" />
                        Modifier
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        className="flex-1 text-error"
                        onClick={() => handleDelete(module)}
                      >
                        <Trash2 className="h-3 w-3 mr-1" />
                        Supprimer
                      </Button>
                    </div>
                  )}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <ModuleFormDialog open={formOpen} onOpenChange={setFormOpen} module={editing} onSaved={() => loadModules()} />
    </DashboardLayout>
  );
}
