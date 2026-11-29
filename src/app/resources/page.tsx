"use client";

import { useEffect, useState } from "react";
import { DashboardLayout } from "@/components/layout/dashboard-layout";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { getResources, analyzeResource } from "@/services/resource-service";
import { getAllModules } from "@/services/module-service";
import { AcademicModule, Resource, ResourceType, UserRole } from "@/lib/types";
import { FileText, Download, MoreVertical, Search, Filter, X, Sparkles, Loader2, Check, X as XIcon } from "lucide-react";
import { formatResourceType, formatDate, formatFileSize } from "@/lib/utils";
import Link from "next/link";
import { useAuth } from "@/contexts/auth-context";
import { toast } from "sonner";
import apiRequest from "@/lib/api-client";

export default function ResourcesPage() {
  const { user } = useAuth();
  const currentRole = user?.role || "student";
  const [resources, setResources] = useState<Resource[]>([]);
  const [filteredResources, setFilteredResources] = useState<Resource[]>([]);
  const [modules, setModules] = useState<AcademicModule[]>([]);
  const [analyzingId, setAnalyzingId] = useState<string | null>(null);
  const [analysisResult, setAnalysisResult] = useState<{ [key: string]: any }>({});

  const [searchQuery, setSearchQuery] = useState("");
  const [selectedModule, setSelectedModule] = useState("");
  const [selectedType, setSelectedType] = useState("");
  const [selectedFormat, setSelectedFormat] = useState("");
  const [sortBy, setSortBy] = useState<"newest" | "oldest" | "title">("newest");

  useEffect(() => {
    loadResources();
    loadModules();
  }, [currentRole]);

  useEffect(() => {
    applyFilters();
  }, [searchQuery, selectedModule, selectedType, selectedFormat, sortBy, resources]);

  const loadResources = async () => {
    const status = currentRole === "student" ? "published" : undefined;
    const allResources = await getResources({ status });
    setResources(allResources);
  };

  const loadModules = async () => {
    const allModules = await getAllModules();
    setModules(allModules);
  };

  const applyFilters = async () => {
    let filtered = await getResources({
      search: searchQuery,
      moduleId: selectedModule || undefined,
      resourceType: selectedType as ResourceType || undefined,
      fileType: selectedFormat || undefined,
      status: currentRole === "student" ? "published" : undefined,
    });

    if (sortBy === "newest") {
      filtered.sort((a, b) => new Date(b.uploadedAt).getTime() - new Date(a.uploadedAt).getTime());
    } else if (sortBy === "oldest") {
      filtered.sort((a, b) => new Date(a.uploadedAt).getTime() - new Date(b.uploadedAt).getTime());
    } else if (sortBy === "title") {
      filtered.sort((a, b) => a.title.localeCompare(b.title));
    }

    setFilteredResources(filtered);
  };

  const clearFilters = () => {
    setSearchQuery("");
    setSelectedModule("");
    setSelectedType("");
    setSelectedFormat("");
    setSortBy("newest");
  };

  const handleAnalyze = async (resourceId: string) => {
    setAnalyzingId(resourceId);
    try {
      await apiRequest(`/api/v1/resources/${resourceId}/analyze`, { method: "POST" });
      toast.success("Analyse lancée avec succès");
      // Reload resources to show updated analysis
      await loadResources();
    } catch (error: any) {
      toast.error(error.message || "Erreur lors de l'analyse");
    } finally {
      setAnalyzingId(null);
    }
  };

  const handleConfirmClassification = async (resourceId: string) => {
    try {
      // Use the predicted module and type from analysis
      const resource = resources.find(r => r.id === resourceId);
      if (!resource) return;

      await apiRequest(`/api/v1/resources/${resourceId}/approve`, { method: "POST" });
      toast.success("Classification confirmée et publiée");
      await loadResources();
    } catch (error: any) {
      toast.error(error.message || "Erreur lors de la confirmation");
    }
  };

  const handleRejectClassification = async (resourceId: string) => {
    try {
      await apiRequest(`/api/v1/resources/${resourceId}/reject`, { method: "POST" });
      toast.success("Classification rejetée");
      await loadResources();
    } catch (error: any) {
      toast.error(error.message || "Erreur lors du rejet");
    }
  };

  const hasActiveFilters = searchQuery || selectedModule || selectedType || selectedFormat;

  return (
    <DashboardLayout
      title="Ressources pédagogiques"
      subtitle="Retrouvez les cours, TP et autres documents de votre classe."
    >
      <div className="mb-6 flex justify-between items-center">
        {currentRole === "professor" && (
          <Link href="/upload">
            <Button>Déposer un document</Button>
          </Link>
        )}
      </div>

      <Card className="mb-6">
        <CardContent className="p-4">
          <div className="flex flex-col gap-4">
            <div className="flex gap-2">
              <div className="relative flex-1">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-text-secondary" />
                <Input
                  placeholder="Rechercher par titre, description ou nom de fichier..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="pl-10"
                />
              </div>
              {hasActiveFilters && (
                <Button variant="outline" onClick={clearFilters}>
                  <X className="h-4 w-4 mr-2" />
                  Effacer
                </Button>
              )}
            </div>

            <div className="flex flex-wrap gap-3">
              <div className="flex items-center gap-2">
                <Filter className="h-4 w-4 text-text-secondary" />
                <span className="text-sm font-medium">Filtres:</span>
              </div>

              <Select
                value={selectedModule}
                onChange={(e) => setSelectedModule(e.target.value)}
                className="w-48"
              >
                <option value="">Tous les modules</option>
                {modules.map((module) => (
                  <option key={module.id} value={module.id}>
                    {module.name}
                  </option>
                ))}
              </Select>

              <Select
                value={selectedType}
                onChange={(e) => setSelectedType(e.target.value)}
                className="w-40"
              >
                <option value="">Tous les types</option>
                <option value="course">Cours</option>
                <option value="practical">TP</option>
                <option value="tutorial">TD</option>
                <option value="project">Projet</option>
                <option value="mock_exam">Examen blanc</option>
                <option value="other">Autre</option>
              </Select>

              <Select
                value={selectedFormat}
                onChange={(e) => setSelectedFormat(e.target.value)}
                className="w-32"
              >
                <option value="">Tous les formats</option>
                <option value="pdf">PDF</option>
                <option value="docx">DOCX</option>
              </Select>

              <Select
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value as "newest" | "oldest" | "title")}
                className="w-40"
              >
                <option value="newest">Plus récent</option>
                <option value="oldest">Plus ancien</option>
                <option value="title">Titre A-Z</option>
              </Select>
            </div>
          </div>
        </CardContent>
      </Card>

      {filteredResources.length === 0 ? (
        <Card>
          <CardContent className="p-12 text-center">
            <FileText className="h-12 w-12 mx-auto mb-4 text-text-secondary" />
            <h3 className="text-lg font-medium mb-2">
              {hasActiveFilters ? "Aucun résultat" : "Aucune ressource"}
            </h3>
            <p className="text-text-secondary mb-4">
              {hasActiveFilters
                ? "Aucune ressource ne correspond à vos critères de recherche."
                : "Il n'y a encore aucune ressource publiée."}
            </p>
            {hasActiveFilters && (
              <Button variant="outline" onClick={clearFilters}>
                Effacer les filtres
              </Button>
            )}
          </CardContent>
        </Card>
      ) : (
        <Card>
          <CardContent className="p-0">
            <div className="divide-y divide-border">
              {filteredResources.map((resource) => {
                const module = modules.find((m) => m.id === resource.moduleId);
                return (
                  <div
                    key={resource.id}
                    className="p-4 hover:bg-muted transition-colors"
                  >
                    <div className="flex items-start gap-4">
                      <div className="flex-shrink-0">
                        <div className="h-10 w-10 rounded bg-primary/10 flex items-center justify-center">
                          <FileText className="h-5 w-5 text-primary" />
                        </div>
                      </div>

                      <div className="flex-1 min-w-0">
                        <div className="flex items-start justify-between gap-2">
                          <div className="flex-1">
                            <Link
                              href={`/resources/${resource.id}`}
                              className="font-medium hover:text-primary transition-colors"
                            >
                              {resource.title}
                            </Link>
                            {resource.originalFilename !== resource.title && (
                              <p className="text-sm text-text-secondary mt-0.5">
                                {resource.originalFilename}
                              </p>
                            )}
                          </div>
                          <Button variant="ghost" size="icon">
                            <MoreVertical className="h-4 w-4" />
                          </Button>
                        </div>

                        <div className="flex flex-wrap items-center gap-2 mt-2">
                          <Badge variant="secondary" className="text-xs">
                            {module?.name}
                          </Badge>
                          <Badge variant="outline" className="text-xs">
                            {formatResourceType(resource.resourceType)}
                          </Badge>
                          <Badge variant="outline" className="text-xs uppercase">
                            {resource.fileType}
                          </Badge>
                          {(currentRole === "professor" || currentRole === "admin") && (
                            <Badge
                              variant={
                                resource.status === "published"
                                  ? "success"
                                  : resource.status === "pending_review"
                                  ? "warning"
                                  : "default"
                              }
                              className="text-xs"
                            >
                              {resource.status === "published"
                                ? "Publié"
                                : resource.status === "pending_review"
                                ? "En attente"
                                : resource.status}
                            </Badge>
                          )}
                        </div>

                        <div className="flex items-center gap-4 mt-2 text-xs text-text-secondary">
                          <span>{formatDate(resource.uploadedAt)}</span>
                          <span>{formatFileSize(resource.fileSize)}</span>
                        </div>
                      </div>

                      <div className="flex-shrink-0 flex gap-2">
                        {(currentRole === "professor" || currentRole === "admin") && resource.status === "received" && (
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => handleAnalyze(resource.id)}
                            disabled={analyzingId === resource.id}
                          >
                            {analyzingId === resource.id ? (
                              <>
                                <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                                Analyse...
                              </>
                            ) : (
                              <>
                                <Sparkles className="h-4 w-4 mr-2" />
                                Analyser
                              </>
                            )}
                          </Button>
                        )}
                        {(currentRole === "professor" || currentRole === "admin") && resource.status === "awaiting_review" && (
                          <>
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => handleConfirmClassification(resource.id)}
                            >
                              <Check className="h-4 w-4 mr-2" />
                              Confirmer
                            </Button>
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => handleRejectClassification(resource.id)}
                            >
                              <XIcon className="h-4 w-4 mr-2" />
                              Rejeter
                            </Button>
                          </>
                        )}
                        <Button variant="outline" size="sm">
                          <Download className="h-4 w-4 mr-2" />
                          Télécharger
                        </Button>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </CardContent>
        </Card>
      )}
    </DashboardLayout>
  );
}
