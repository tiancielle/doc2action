"use client";

import { useEffect, useState } from "react";
import { DashboardLayout } from "@/components/layout/dashboard-layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Select } from "@/components/ui/select";
import { getReviewQueue, approveResource, rejectResource } from "@/services/processing-service";
import { getAllModules } from "@/services/module-service";
import { Resource, ResourceType, AcademicModule } from "@/lib/types";
import { CheckCircle, XCircle, AlertTriangle, FileText } from "lucide-react";
import { formatResourceType, formatDate } from "@/lib/utils";
import { toast } from "sonner";

export default function ReviewPage() {
  const [resources, setResources] = useState<Resource[]>([]);
  const [modules, setModules] = useState<AcademicModule[]>([]);
  const [selectedResource, setSelectedResource] = useState<Resource | null>(null);
  const [correctedModule, setCorrectedModule] = useState("");
  const [correctedType, setCorrectedType] = useState<ResourceType | "">("");
  const [isProcessing, setIsProcessing] = useState(false);

  useEffect(() => {
    loadResources();
    loadModules();
  }, []);

  const loadResources = async () => {
    const queue = await getReviewQueue();
    setResources(queue);
    if (queue.length > 0) {
      setSelectedResource(queue[0]);
      setCorrectedModule(queue[0].moduleId || "");
      setCorrectedType(queue[0].resourceType || "");
    }
  };

  const loadModules = async () => {
    const allModules = await getAllModules();
    setModules(allModules);
  };

  const handleApprove = async () => {
    if (!selectedResource) return;

    setIsProcessing(true);
    try {
      await approveResource(selectedResource.id);
      toast.success("Ressource approuvée et publiée");
      await loadResources();
      setSelectedResource(null);
    } catch (error) {
      toast.error("Erreur lors de l'approbation");
    } finally {
      setIsProcessing(false);
    }
  };

  const handleReject = async () => {
    if (!selectedResource) return;

    setIsProcessing(true);
    try {
      await rejectResource(selectedResource.id);
      toast.success("Ressource rejetée");
      await loadResources();
      setSelectedResource(null);
    } catch (error) {
      toast.error("Erreur lors du rejet");
    } finally {
      setIsProcessing(false);
    }
  };

  return (
    <DashboardLayout
      title="Validation des documents"
      subtitle="Vérifiez les classifications incertaines avant publication."
    >
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-1">
          <CardHeader>
            <CardTitle>File d'attente</CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            {resources.length === 0 ? (
              <div className="p-6 text-center text-sm text-text-secondary">
                Aucun document en attente de validation
              </div>
            ) : (
              <div className="divide-y divide-border">
                {resources.map((resource) => (
                  <button
                    key={resource.id}
                    onClick={() => {
                      setSelectedResource(resource);
                      setCorrectedModule(resource.moduleId || "");
                      setCorrectedType(resource.resourceType || "");
                    }}
                    className={`w-full text-left p-4 hover:bg-background/50 transition-colors ${
                      selectedResource?.id === resource.id ? "bg-background/50" : ""
                    }`}
                  >
                    <div className="font-medium text-sm">{resource.title}</div>
                    <div className="text-xs text-text-secondary mt-1">
                      {formatResourceType(resource.resourceType)}
                    </div>
                  </button>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Détails du document</CardTitle>
          </CardHeader>
          <CardContent>
            {!selectedResource ? (
              <div className="p-12 text-center text-sm text-text-secondary">
                Sélectionnez un document pour voir les détails
              </div>
            ) : (
              <div className="space-y-6">
                <div>
                  <h3 className="text-lg font-medium">{selectedResource.title}</h3>
                  <p className="text-sm text-text-secondary mt-1">
                    {selectedResource.description || "Pas de description"}
                  </p>
                </div>

                <div className="space-y-4">
                  <div>
                    <label className="block text-sm font-medium mb-2">
                      Classification proposée par l'IA
                    </label>
                    <div className="flex gap-2 flex-wrap">
                      <Badge variant="secondary">
                        {formatResourceType(selectedResource.resourceType)}
                      </Badge>
                      {selectedResource.classificationConfidence && (
                        <Badge variant="warning">
                          {(selectedResource.classificationConfidence * 100).toFixed(0)}% confiance
                        </Badge>
                      )}
                    </div>
                  </div>

                  <div>
                    <label className="block text-sm font-medium mb-2">
                      Module suggéré
                    </label>
                    <select
                      value={correctedModule}
                      onChange={(e) => setCorrectedModule(e.target.value)}
                      className="w-full px-3 py-2 border border-border rounded-md bg-background"
                    >
                      <option value="">Sélectionner un module</option>
                      {modules.map((m) => (
                        <option key={m.id} value={m.id}>
                          {m.name}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="block text-sm font-medium mb-2">
                      Type de document
                    </label>
                    <select
                      value={correctedType}
                      onChange={(e) => setCorrectedType(e.target.value as ResourceType)}
                      className="w-full px-3 py-2 border border-border rounded-md bg-background"
                    >
                      <option value="">Sélectionner un type</option>
                      <option value="course">Cours</option>
                      <option value="tutorial">TD</option>
                      <option value="practical">TP</option>
                      <option value="project">Projet</option>
                      <option value="mock_exam">Examen blanc</option>
                      <option value="other">Autre</option>
                    </select>
                  </div>
                </div>

                <div className="flex gap-3 pt-4 border-t">
                  <Button
                    onClick={handleApprove}
                    disabled={isProcessing}
                    className="flex-1"
                  >
                    <CheckCircle className="h-4 w-4 mr-2" />
                    Approuver et publier
                  </Button>
                  <Button
                    onClick={handleReject}
                    disabled={isProcessing}
                    variant="destructive"
                    className="flex-1"
                  >
                    <XCircle className="h-4 w-4 mr-2" />
                    Rejeter
                  </Button>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </DashboardLayout>
  );
}
