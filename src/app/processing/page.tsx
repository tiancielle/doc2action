"use client";

import { useEffect, useState } from "react";
import { DashboardLayout } from "@/components/layout/dashboard-layout";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { getProcessingJobs, retryProcessingJob } from "@/services/processing-service";
import { ProcessingJob, ProcessingStatus } from "@/lib/types";
import { formatProcessingStatus, formatDate } from "@/lib/utils";
import { Activity, Clock, CheckCircle, AlertTriangle, XCircle, Filter } from "lucide-react";
import Link from "next/link";

const STATUS_FILTERS: { value: string; label: string }[] = [
  { value: "all", label: "Tous" },
  { value: "received", label: "Reçu" },
  { value: "extracting", label: "Extraction" },
  { value: "classifying", label: "Classification" },
  { value: "pending_review", label: "En attente" },
  { value: "published_after_review", label: "Validé" },
  { value: "potential_duplicate", label: "Doublon" },
  { value: "error", label: "Erreur" },
];

export default function ProcessingPage() {
  const [jobs, setJobs] = useState<ProcessingJob[]>([]);
  const [filteredJobs, setFilteredJobs] = useState<ProcessingJob[]>([]);
  const [selectedStatus, setSelectedStatus] = useState<string>("all");

  useEffect(() => {
    loadJobs();
  }, []);

  useEffect(() => {
    applyFilters();
  }, [selectedStatus, jobs]);

  const loadJobs = async () => {
    const allJobs = await getProcessingJobs();
    setJobs(allJobs);
  };

  const applyFilters = async () => {
    if (selectedStatus === "all") {
      setFilteredJobs(jobs);
    } else {
      const filtered = await getProcessingJobs(selectedStatus as ProcessingStatus);
      setFilteredJobs(filtered);
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case "auto_published":
      case "published_after_review":
        return <CheckCircle className="h-4 w-4 text-success" />;
      case "pending_review":
        return <Clock className="h-4 w-4 text-warning" />;
      case "potential_duplicate":
        return <AlertTriangle className="h-4 w-4 text-warning" />;
      case "error":
        return <XCircle className="h-4 w-4 text-error" />;
      default:
        return <Activity className="h-4 w-4 text-primary" />;
    }
  };

  const getStatusVariant = (status: string) => {
    switch (status) {
      case "auto_published":
      case "published_after_review":
        return "success";
      case "pending_review":
      case "potential_duplicate":
        return "warning";
      case "error":
        return "error";
      default:
        return "default";
    }
  };

  return (
    <DashboardLayout
      title="Dépôts et traitements"
      subtitle="Suivez le traitement des documents déposés dans votre classe."
    >
      <Card className="mb-6">
        <CardContent className="p-4">
          <div className="flex items-center gap-3">
            <Filter className="h-4 w-4 text-text-secondary" />
            <span className="text-sm font-medium">Filtrer par statut:</span>
            <div className="flex flex-wrap gap-2">
              {STATUS_FILTERS.map((filter) => (
                <Button
                  key={filter.value}
                  variant={selectedStatus === filter.value ? "default" : "outline"}
                  size="sm"
                  onClick={() => setSelectedStatus(filter.value)}
                >
                  {filter.label}
                </Button>
              ))}
            </div>
          </div>
        </CardContent>
      </Card>

      {filteredJobs.length === 0 ? (
        <Card>
          <CardContent className="p-12 text-center">
            <Activity className="h-12 w-12 mx-auto mb-4 text-text-secondary" />
            <h3 className="text-lg font-medium mb-2">Aucun traitement</h3>
            <p className="text-text-secondary">
              {selectedStatus === "all"
                ? "Aucun document n'est en cours de traitement."
                : "Aucun document avec ce statut."}
            </p>
          </CardContent>
        </Card>
      ) : (
        <Card>
          <CardContent className="p-0">
            <div className="divide-y divide-border">
              {filteredJobs.map((job) => (
                <div key={job.id} className="p-4 hover:bg-muted transition-colors">
                  <div className="flex items-start gap-4">
                    <div className="flex-shrink-0">
                      <div className="h-10 w-10 rounded bg-primary/10 flex items-center justify-center">
                        {getStatusIcon(job.status)}
                      </div>
                    </div>

                    <div className="flex-1 min-w-0">
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex-1">
                          <p className="font-medium">{job.currentStep}</p>
                          <div className="flex items-center gap-2 mt-1">
                            <Badge variant={getStatusVariant(job.status)} className="text-xs">
                              {formatProcessingStatus(job.status)}
                            </Badge>
                            {job.confidence && (
                              <Badge variant="outline" className="text-xs">
                                {(job.confidence * 100).toFixed(0)}% confiance
                              </Badge>
                            )}
                            {job.duplicateWarning && (
                              <Badge variant="warning" className="text-xs">
                                Doublon
                              </Badge>
                            )}
                          </div>
                        </div>
                      </div>

                      <div className="flex items-center gap-4 mt-2 text-xs text-text-secondary">
                        <span>{formatDate(job.createdAt)}</span>
                        {job.completedAt && (
                          <span>Terminé: {formatDate(job.completedAt)}</span>
                        )}
                      </div>

                      {job.extractedTextPreview && (
                        <p className="text-sm text-text-secondary mt-2 line-clamp-2">
                          {job.extractedTextPreview}
                        </p>
                      )}
                    </div>

                    <div className="flex-shrink-0">
                      <Link href={`/review/${job.id}`}>
                        <Button variant="outline" size="sm">
                          Voir détails
                        </Button>
                      </Link>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}
    </DashboardLayout>
  );
}
