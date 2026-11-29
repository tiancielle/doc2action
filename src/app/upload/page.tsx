"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { DashboardLayout } from "@/components/layout/dashboard-layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { createResource } from "@/services/resource-service";
import { getAllModules } from "@/services/module-service";
import { AcademicModule, Resource, ResourceType, ResourceStatus } from "@/lib/types";
import { Upload as UploadIcon, FileText, X, CheckCircle, AlertTriangle, Loader2, Sparkles, Check, X as XIcon } from "lucide-react";
import { formatFileSize } from "@/lib/utils";
import { toast } from "sonner";
import apiRequest from "@/lib/api-client";

const PROCESSING_STEPS = [
  { key: "received", label: "Fichier reçu" },
  { key: "uploading", label: "Upload en cours" },
  { key: "done", label: "Terminé" },
];

export default function UploadPage() {
  const router = useRouter();
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [modules, setModules] = useState<AcademicModule[]>([]);
  const [selectedModule, setSelectedModule] = useState("");
  const [selectedType, setSelectedType] = useState("");
  const [description, setDescription] = useState("");
  const [isUploading, setIsUploading] = useState(false);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [uploadedResourceId, setUploadedResourceId] = useState<string | null>(null);
  const [analysisResult, setAnalysisResult] = useState<{
    predictedModule?: string;
    predictedModuleName?: string;
    predictedType?: string;
    confidence?: number;
    description?: string;
    topics?: string[];
  } | null>(null);

  useEffect(() => {
    loadModules();
  }, []);

  const loadModules = async () => {
    const allModules = await getAllModules();
    setModules(allModules);
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      if (file.type !== "application/pdf" && !file.name.endsWith(".docx")) {
        toast.error("Format non supporté. Veuillez déposer un fichier PDF ou DOCX.");
        return;
      }
      setSelectedFile(file);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    const file = e.dataTransfer.files[0];
    if (file) {
      if (file.type !== "application/pdf" && !file.name.endsWith(".docx")) {
        toast.error("Format non supporté. Veuillez déposer un fichier PDF ou DOCX.");
        return;
      }
      setSelectedFile(file);
    }
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
  };

  const handleUpload = async () => {
    if (!selectedFile) {
      toast.error("Veuillez sélectionner un fichier");
      return;
    }

    setIsUploading(true);

    try {
      const resource = await createResource(
        {
          title: selectedFile.name.replace(/\.[^/.]+$/, ""),
          description: description || undefined,
          resourceType: (selectedType as ResourceType) || undefined,
          moduleId: selectedModule || "",
          fileType: selectedFile.name.endsWith(".pdf") ? "pdf" : "docx",
          originalFilename: selectedFile.name,
          fileSize: selectedFile.size,
          status: "received" as ResourceStatus,
          uploadedBy: "current",
        },
        selectedFile
      );

      setUploadedResourceId(resource.id);
      toast.success("Document uploadé avec succès");
    } catch (error: any) {
      toast.error(error.message || "Erreur lors de l'upload");
    } finally {
      setIsUploading(false);
    }
  };

  const handleAnalyze = async () => {
    if (!uploadedResourceId) return;

    setIsAnalyzing(true);
    try {
      await apiRequest(`/api/v1/resources/${uploadedResourceId}/analyze`, { method: "POST" });

      // Wait a moment for processing to complete
      await new Promise(resolve => setTimeout(resolve, 2000));

      // Fetch the updated resource to get analysis results
      const updatedResource = await apiRequest<any>(`/api/v1/resources/${uploadedResourceId}`);

      setAnalysisResult({
        predictedModule: updatedResource.predicted_module_id?.toString(),
        predictedModuleName: modules.find((m) => m.id === updatedResource.predicted_module_id?.toString())?.name,
        predictedType: updatedResource.document_type,
        confidence: updatedResource.classification_confidence,
        description: updatedResource.description,
        topics: [],
      });

      toast.success("Analyse terminée");
    } catch (error: any) {
      toast.error(error.message || "Erreur lors de l'analyse");
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleConfirmAnalysis = async () => {
    if (!uploadedResourceId) return;

    try {
      // Apply the AI suggestions
      await apiRequest(`/api/v1/resources/${uploadedResourceId}`, {
        method: "PATCH",
        body: JSON.stringify({
          module_id: analysisResult?.predictedModule ? parseInt(analysisResult.predictedModule) : null,
          document_type: analysisResult?.predictedType,
          status: "published",
        }),
      });

      toast.success("Document publié avec succès");
      router.push("/resources");
    } catch (error: any) {
      toast.error(error.message || "Erreur lors de la confirmation");
    }
  };

  const handleRejectAnalysis = async () => {
    if (!uploadedResourceId) return;

    try {
      // Keep user's manual selections or mark for manual review
      await apiRequest(`/api/v1/resources/${uploadedResourceId}`, {
        method: "PATCH",
        body: JSON.stringify({
          module_id: selectedModule ? parseInt(selectedModule) : null,
          document_type: selectedType || null,
          status: "published",
        }),
      });

      toast.success("Document publié avec vos choix");
      router.push("/resources");
    } catch (error: any) {
      toast.error(error.message || "Erreur lors de la confirmation");
    }
  };

  const handleReset = () => {
    setSelectedFile(null);
    setSelectedModule("");
    setSelectedType("");
    setDescription("");
    setUploadedResourceId(null);
    setAnalysisResult(null);
  };

  return (
    <DashboardLayout
      title="Déposer un document"
      subtitle="Importez une ressource pédagogique. Smart Academic Hub préparera automatiquement son classement."
    >
      <div className="max-w-3xl mx-auto">
        <Card>
          <CardContent className="p-6">
            <div
              className={`border-2 border-dashed rounded-lg p-8 text-center transition-colors ${
                selectedFile ? "border-primary bg-primary/5" : "border-border hover:border-primary"
              }`}
              onDrop={handleDrop}
              onDragOver={handleDragOver}
            >
              {selectedFile ? (
                <div className="space-y-4">
                  <div className="flex items-center justify-center gap-3">
                    <FileText className="h-8 w-8 text-primary" />
                    <div className="text-left">
                      <p className="font-medium">{selectedFile.name}</p>
                      <p className="text-sm text-text-secondary">
                        {formatFileSize(selectedFile.size)}
                      </p>
                    </div>
                    <Button
                      variant="ghost"
                      size="icon"
                      onClick={() => setSelectedFile(null)}
                    >
                      <X className="h-4 w-4" />
                    </Button>
                  </div>
                </div>
              ) : (
                <div className="space-y-4">
                  <UploadIcon className="h-12 w-12 mx-auto text-text-secondary" />
                  <div>
                    <p className="font-medium">Glissez-déposez votre fichier ici</p>
                    <p className="text-sm text-text-secondary">ou</p>
                  </div>
                  <Input
                    type="file"
                    accept=".pdf,.docx"
                    onChange={handleFileSelect}
                    className="max-w-xs mx-auto"
                  />
                  <p className="text-xs text-text-secondary">
                    Formats acceptés: PDF, DOCX (max 10 Mo)
                  </p>
                </div>
              )}
            </div>

            {selectedFile && !uploadedResourceId && (
              <div className="mt-6 space-y-4">
                <div>
                  <label className="block text-sm font-medium mb-2">
                    Module (optionnel)
                  </label>
                  <Select
                    value={selectedModule}
                    onChange={(e) => setSelectedModule(e.target.value)}
                  >
                    <option value="">Laisser l'IA décider</option>
                    {modules.map((module) => (
                      <option key={module.id} value={module.id}>
                        {module.name}
                      </option>
                    ))}
                  </Select>
                </div>

                <div>
                  <label className="block text-sm font-medium mb-2">
                    Type de ressource (optionnel)
                  </label>
                  <Select
                    value={selectedType}
                    onChange={(e) => setSelectedType(e.target.value)}
                  >
                    <option value="">Laisser l'IA décider</option>
                    <option value="course">Cours</option>
                    <option value="practical">TP</option>
                    <option value="tutorial">TD</option>
                    <option value="project">Projet</option>
                    <option value="mock_exam">Examen blanc</option>
                    <option value="other">Autre</option>
                  </Select>
                </div>

                <div>
                  <label className="block text-sm font-medium mb-2">
                    Description (optionnel)
                  </label>
                  <Input
                    placeholder="Une brève description du document..."
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                  />
                </div>

                <div className="flex gap-2">
                  <Button onClick={handleUpload} disabled={isUploading} className="flex-1">
                    {isUploading ? (
                      <>
                        <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                        Upload en cours...
                      </>
                    ) : (
                      "Uploader le fichier"
                    )}
                  </Button>
                  <Button variant="outline" onClick={handleReset}>
                    Annuler
                  </Button>
                </div>
              </div>
            )}

            {uploadedResourceId && !analysisResult && (
              <div className="mt-6 p-6 bg-primary/5 rounded-lg">
                <div className="flex items-center gap-3 mb-4">
                  <CheckCircle className="h-6 w-6 text-success" />
                  <div>
                    <p className="font-medium">Fichier uploadé avec succès</p>
                    <p className="text-sm text-text-secondary">Vous pouvez maintenant lancer l'analyse IA</p>
                  </div>
                </div>
                <Button onClick={handleAnalyze} disabled={isAnalyzing} className="w-full">
                  {isAnalyzing ? (
                    <>
                      <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                      Analyse en cours...
                    </>
                  ) : (
                    <>
                      <Sparkles className="h-4 w-4 mr-2" />
                      Analyser avec l'IA
                    </>
                  )}
                </Button>
              </div>
            )}

            {analysisResult && (
              <div className="mt-6 space-y-4">
                <div className="p-6 bg-muted rounded-lg">
                  <h3 className="font-medium mb-4 flex items-center gap-2">
                    <Sparkles className="h-5 w-5 text-primary" />
                    Résultats de l'analyse IA
                  </h3>

                  <div className="space-y-3">
                    <div className="flex justify-between items-center">
                      <span className="text-sm text-text-secondary">Module suggéré:</span>
                      <Badge variant="secondary">{analysisResult.predictedModuleName || "Non détecté"}</Badge>
                    </div>

                    <div className="flex justify-between items-center">
                      <span className="text-sm text-text-secondary">Type de document:</span>
                      <Badge variant="outline">{analysisResult.predictedType || "Non détecté"}</Badge>
                    </div>

                    {analysisResult.confidence && (
                      <div className="flex justify-between items-center">
                        <span className="text-sm text-text-secondary">Confiance:</span>
                        <Badge variant="secondary">{(analysisResult.confidence * 100).toFixed(0)}%</Badge>
                      </div>
                    )}

                    {analysisResult.description && (
                      <div>
                        <span className="text-sm text-text-secondary block mb-1">Description:</span>
                        <p className="text-sm">{analysisResult.description}</p>
                      </div>
                    )}
                  </div>
                </div>

                <div className="flex gap-2">
                  <Button onClick={handleConfirmAnalysis} className="flex-1">
                    <Check className="h-4 w-4 mr-2" />
                    Confirmer et publier
                  </Button>
                  <Button variant="outline" onClick={handleRejectAnalysis} className="flex-1">
                    <XIcon className="h-4 w-4 mr-2" />
                    Utiliser mes choix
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
