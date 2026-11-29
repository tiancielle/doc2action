"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { DashboardLayout } from "@/components/layout/dashboard-layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { ModuleFormDialog } from "@/components/modules/module-form-dialog";
import { ClassifyControls } from "@/components/resources/classify-controls";
import { MOCK_PROCESSING_SETTINGS } from "@/lib/mock-data";
import { AcademicModule, AppUser, ProcessingSettings, Resource, UserRole } from "@/lib/types";
import { formatResourceType, getRoleLabel } from "@/lib/utils";
import { deleteModule, downloadModuleZip, getAllModules } from "@/services/module-service";
import { getResources } from "@/services/resource-service";
import { createUser, deleteUser, getUsers } from "@/services/user-service";
import { Users, Settings, Shield, Save, FolderTree, Plus, Download, Pencil, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { useAuth } from "@/contexts/auth-context";

type Tab = "users" | "modules" | "classification" | "settings";
type ClassFilter = "all" | "unassigned" | "pending" | "published";

export default function AdminPage() {
  const { user } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (user && user.role !== "admin") {
      router.push("/dashboard");
    }
  }, [user, router]);

  const [activeTab, setActiveTab] = useState<Tab>("modules");
  const [users, setUsers] = useState<AppUser[]>([]);
  const [modules, setModules] = useState<AcademicModule[]>([]);
  const [resources, setResources] = useState<Resource[]>([]);
  const [settings, setSettings] = useState<ProcessingSettings>(MOCK_PROCESSING_SETTINGS);

  // modules
  const [moduleFormOpen, setModuleFormOpen] = useState(false);
  const [editingModule, setEditingModule] = useState<AcademicModule | undefined>(undefined);

  // users
  const [userFormOpen, setUserFormOpen] = useState(false);
  const [newUser, setNewUser] = useState({ fullName: "", email: "", role: "student" as UserRole, password: "" });

  // classification
  const [classFilter, setClassFilter] = useState<ClassFilter>("unassigned");
  const [classSearch, setClassSearch] = useState("");

  useEffect(() => {
    if (user?.role !== "admin") return;
    loadModules();
    loadUsers();
    loadResources();
  }, [user?.role]);

  const loadModules = () =>
    getAllModules()
      .then(setModules)
      .catch((e) => toast.error(e.message || "Impossible de charger les modules"));
  const loadUsers = () =>
    getUsers()
      .then(setUsers)
      .catch((e) => toast.error(e.message || "Impossible de charger les utilisateurs"));
  const loadResources = () =>
    getResources(undefined, "newest")
      .then(setResources)
      .catch((e) => toast.error(e.message || "Impossible de charger les ressources"));

  const handleDeleteModule = async (module: AcademicModule) => {
    if (!confirm(`Supprimer le module « ${module.name} » ?`)) return;
    try {
      await deleteModule(module.id);
      toast.success("Module supprimé");
      loadModules();
    } catch (error: any) {
      toast.error(error.message || "Suppression impossible");
    }
  };

  const handleZip = async (module: AcademicModule) => {
    try {
      await downloadModuleZip(module);
    } catch (error: any) {
      toast.error(error.message || "Téléchargement impossible");
    }
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await createUser(newUser);
      toast.success("Utilisateur créé");
      setUserFormOpen(false);
      setNewUser({ fullName: "", email: "", role: "student", password: "" });
      loadUsers();
    } catch (error: any) {
      toast.error(typeof error.message === "string" ? error.message : "Création impossible (email invalide ?)");
    }
  };

  const handleDeleteUser = async (target: AppUser) => {
    if (!confirm(`Supprimer ${target.fullName} ?`)) return;
    try {
      toast.success(await deleteUser(target.id));
      loadUsers();
    } catch (error: any) {
      toast.error(error.message || "Suppression impossible");
    }
  };

  const afterClassify = () => {
    loadResources();
    loadModules();
  };

  const filteredResources = resources.filter((r) => {
    if (classFilter === "unassigned" && r.moduleId) return false;
    if (classFilter === "pending" && r.status === "published") return false;
    if (classFilter === "published" && r.status !== "published") return false;
    const q = classSearch.toLowerCase();
    return !q || r.title.toLowerCase().includes(q) || r.originalFilename.toLowerCase().includes(q);
  });
  const unassignedCount = resources.filter((r) => !r.moduleId).length;

  const tabButton = (tab: Tab, label: string, Icon: typeof Users, badge?: number) => (
    <Button variant={activeTab === tab ? "default" : "outline"} onClick={() => setActiveTab(tab)}>
      <Icon className="h-4 w-4 mr-2" />
      {label}
      {!!badge && (
        <Badge variant="warning" className="ml-2">
          {badge}
        </Badge>
      )}
    </Button>
  );

  return (
    <DashboardLayout
      title="Administration"
      subtitle="Gérez les utilisateurs, les modules, le classement des ressources et les paramètres."
    >
      <div className="mb-6 flex flex-wrap gap-2">
        {tabButton("modules", "Modules", Shield)}
        {tabButton("classification", "Classement", FolderTree, unassignedCount)}
        {tabButton("users", "Utilisateurs", Users)}
        {tabButton("settings", "Paramètres", Settings)}
      </div>

      {activeTab === "modules" && (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Gestion des modules</CardTitle>
            <Button
              onClick={() => {
                setEditingModule(undefined);
                setModuleFormOpen(true);
              }}
            >
              <Plus className="h-4 w-4 mr-2" />
              Créer un module
            </Button>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              {modules.length === 0 && <p className="text-sm text-text-secondary">Aucun module.</p>}
              {modules.map((module) => (
                <div
                  key={module.id}
                  className="flex flex-wrap items-center justify-between gap-3 p-4 border border-border rounded-md"
                >
                  <div className="min-w-0">
                    <Link href={`/modules/${module.id}`} className="font-medium hover:text-primary">
                      {module.name}
                    </Link>
                    <p className="text-sm text-text-secondary">
                      {module.code || "Sans code"} · {module.resourceCount || 0} ressource(s) publiée(s)
                    </p>
                    {module.description && (
                      <p className="text-xs text-text-secondary mt-1 line-clamp-1">{module.description}</p>
                    )}
                  </div>
                  <div className="flex gap-2">
                    <Button variant="outline" size="sm" onClick={() => handleZip(module)} disabled={!module.resourceCount}>
                      <Download className="h-3 w-3 mr-1" />
                      ZIP
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => {
                        setEditingModule(module);
                        setModuleFormOpen(true);
                      }}
                    >
                      <Pencil className="h-3 w-3 mr-1" />
                      Modifier
                    </Button>
                    <Button variant="outline" size="sm" className="text-error" onClick={() => handleDeleteModule(module)}>
                      <Trash2 className="h-3 w-3 mr-1" />
                      Supprimer
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {activeTab === "classification" && (
        <Card>
          <CardHeader>
            <CardTitle>Classer les ressources dans les modules</CardTitle>
            <p className="text-sm text-text-secondary">
              Choisissez le module et le type de chaque document, cochez « Publier » pour le rendre visible aux
              étudiants, puis cliquez sur « Enregistrer ».
            </p>
          </CardHeader>
          <CardContent>
            <div className="flex flex-wrap gap-2 mb-4">
              <Select
                value={classFilter}
                onChange={(e) => setClassFilter(e.target.value as ClassFilter)}
                className="w-56"
                aria-label="Filtre"
              >
                <option value="unassigned">Non classées ({unassignedCount})</option>
                <option value="pending">Non publiées</option>
                <option value="published">Publiées</option>
                <option value="all">Toutes ({resources.length})</option>
              </Select>
              <Input
                placeholder="Rechercher un document…"
                value={classSearch}
                onChange={(e) => setClassSearch(e.target.value)}
                className="max-w-xs"
              />
            </div>

            <div className="space-y-3">
              {filteredResources.length === 0 && (
                <p className="text-sm text-text-secondary">Aucune ressource pour ce filtre.</p>
              )}
              {filteredResources.map((resource) => {
                const module = modules.find((m) => m.id === resource.moduleId);
                return (
                  <div key={resource.id} className="p-4 border border-border rounded-md space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="min-w-0">
                        <Link href={`/resources/${resource.id}`} className="font-medium hover:text-primary">
                          {resource.title}
                        </Link>
                        <p className="text-xs text-text-secondary">
                          {resource.originalFilename}
                          {resource.uploaderName ? ` · déposé par ${resource.uploaderName}` : ""}
                        </p>
                      </div>
                      <div className="flex gap-2">
                        <Badge variant={resource.status === "published" ? "success" : "warning"}>
                          {resource.status === "published" ? "Publiée" : "Non publiée"}
                        </Badge>
                        <Badge variant="outline">{module?.name || "Sans module"}</Badge>
                        <Badge variant="outline">{formatResourceType(resource.resourceType)}</Badge>
                        {resource.classificationConfidence != null && (
                          <Badge variant="secondary">IA {(resource.classificationConfidence * 100).toFixed(0)}%</Badge>
                        )}
                      </div>
                    </div>
                    <ClassifyControls resource={resource} modules={modules} onSaved={afterClassify} />
                  </div>
                );
              })}
            </div>
          </CardContent>
        </Card>
      )}

      {activeTab === "users" && (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Gestion des utilisateurs</CardTitle>
            <Button onClick={() => setUserFormOpen(true)}>
              <Plus className="h-4 w-4 mr-2" />
              Ajouter un utilisateur
            </Button>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              {users.map((u) => (
                <div key={u.id} className="flex items-center justify-between p-4 border border-border rounded-md">
                  <div className="flex items-center gap-4">
                    <div className="h-10 w-10 rounded-full bg-primary/10 flex items-center justify-center">
                      <span className="text-sm font-medium text-primary">{u.fullName.charAt(0)}</span>
                    </div>
                    <div>
                      <p className="font-medium">
                        {u.fullName} {!u.isActive && <span className="text-xs text-error">(désactivé)</span>}
                      </p>
                      <p className="text-sm text-text-secondary">{u.email}</p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge variant="secondary">{getRoleLabel(u.role)}</Badge>
                    {u.email !== user?.email && u.isActive && (
                      <Button variant="ghost" size="sm" className="text-error" onClick={() => handleDeleteUser(u)}>
                        <Trash2 className="h-3 w-3" />
                      </Button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {activeTab === "settings" && (
        <Card>
          <CardHeader>
            <CardTitle>Paramètres de traitement</CardTitle>
          </CardHeader>
          <CardContent className="space-y-6">
            <div>
              <label className="block text-sm font-medium mb-2">Seuil de confiance pour la classification</label>
              <div className="flex items-center gap-2">
                <Input
                  type="number"
                  step="0.01"
                  min="0"
                  max="1"
                  value={settings.classificationConfidenceThreshold}
                  onChange={(e) =>
                    setSettings({ ...settings, classificationConfidenceThreshold: parseFloat(e.target.value) })
                  }
                  className="w-32"
                />
              </div>
              <p className="text-xs text-text-secondary mt-1">
                Au-dessus de ce seuil, les documents sont publiés automatiquement.
              </p>
            </div>

            <div>
              <label className="block text-sm font-medium mb-2">Publication automatique</label>
              <Select
                value={settings.automaticPublicationEnabled ? "true" : "false"}
                onChange={(e) => setSettings({ ...settings, automaticPublicationEnabled: e.target.value === "true" })}
              >
                <option value="true">Activée</option>
                <option value="false">Désactivée</option>
              </Select>
            </div>

            <div className="pt-4 border-t border-border">
              <Button onClick={() => toast.success("Paramètres sauvegardés (démo)")}>
                <Save className="h-4 w-4 mr-2" />
                Sauvegarder les paramètres
              </Button>
            </div>

            <div className="p-4 bg-warning/10 rounded-md">
              <p className="text-sm text-warning">
                <strong>Note :</strong> ces paramètres sont encore une démo. Les valeurs réelles se règlent dans{" "}
                <code>backend/.env</code> (AI_CONFIDENCE_THRESHOLD, AI_AUTO_PUBLISH_ENABLED).
              </p>
            </div>
          </CardContent>
        </Card>
      )}

      <ModuleFormDialog
        open={moduleFormOpen}
        onOpenChange={setModuleFormOpen}
        module={editingModule}
        onSaved={() => loadModules()}
      />

      <Dialog open={userFormOpen} onOpenChange={setUserFormOpen}>
        <DialogContent className="w-full max-w-md">
          <form onSubmit={handleCreateUser} className="space-y-4">
            <DialogHeader>
              <DialogTitle>Ajouter un utilisateur</DialogTitle>
            </DialogHeader>
            <Input
              placeholder="Nom complet"
              value={newUser.fullName}
              onChange={(e) => setNewUser({ ...newUser, fullName: e.target.value })}
              required
            />
            <Input
              type="email"
              placeholder="Email"
              value={newUser.email}
              onChange={(e) => setNewUser({ ...newUser, email: e.target.value })}
              required
            />
            <Select value={newUser.role} onChange={(e) => setNewUser({ ...newUser, role: e.target.value as UserRole })}>
              <option value="student">Étudiant</option>
              <option value="professor">Professeur</option>
              <option value="admin">Administrateur</option>
            </Select>
            <Input
              type="password"
              placeholder="Mot de passe (6 caractères min.)"
              value={newUser.password}
              onChange={(e) => setNewUser({ ...newUser, password: e.target.value })}
              minLength={6}
              required
            />
            <DialogFooter className="gap-2">
              <Button type="button" variant="outline" onClick={() => setUserFormOpen(false)}>
                Annuler
              </Button>
              <Button type="submit">Créer</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </DashboardLayout>
  );
}
