"use client";

import { useEffect, useState } from "react";
import { DashboardLayout } from "@/components/layout/dashboard-layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { getResources, getRecentResources } from "@/services/resource-service";
import { getAllModules } from "@/services/module-service";
import { getProcessingJobs } from "@/services/processing-service";
import { getActions } from "@/services/action-service";
import { ActionItem } from "@/components/actions/action-item";
import { MOCK_ACTIVITY_EVENTS } from "@/lib/mock-data";
import { Resource, ProcessingJob, ActivityEvent, UserRole, AcademicModule, DeadlineAction } from "@/lib/types";
import { FileText, BookOpen, Clock, AlertTriangle, TrendingUp, CheckCircle, CalendarClock } from "lucide-react";
import { formatResourceType, formatDate } from "@/lib/utils";
import Link from "next/link";
import { useAuth } from "@/contexts/auth-context";

export default function DashboardPage() {
  const { user } = useAuth();
  const currentRole = user?.role || "student";
  const [resources, setResources] = useState<Resource[]>([]);
  const [recentResources, setRecentResources] = useState<Resource[]>([]);
  const [processingJobs, setProcessingJobs] = useState<ProcessingJob[]>([]);
  const [activities, setActivities] = useState<ActivityEvent[]>(MOCK_ACTIVITY_EVENTS);
  const [modules, setModules] = useState<AcademicModule[]>([]);
  const [upcoming, setUpcoming] = useState<DeadlineAction[]>([]);

  useEffect(() => {
    // Wait for the session: before it is known (or when logged out) the API answers 401
    if (!user) return;
    loadData().catch(() => undefined); // DashboardLayout redirects to /login when the session is gone
  }, [user, currentRole]);

  const loadData = async () => {
    getActions("a_venir", 3).then(setUpcoming).catch(() => setUpcoming([]));

    const allResources = await getResources({ status: "published" });
    setResources(allResources);

    const recent = await getRecentResources(5);
    setRecentResources(recent);

    const jobs = await getProcessingJobs();
    setProcessingJobs(jobs);

    const allModules = await getAllModules();
    setModules(allModules);
  };

  const stats = {
    published: resources.length,
    modules: modules.length,
    pending: processingJobs.filter((j) => j.status === "pending_review").length,
    duplicates: processingJobs.filter((j) => j.duplicateWarning).length,
  };

  const getPrimaryAction = () => {
    switch (currentRole) {
      case "professor":
        return (
          <Link href="/upload">
            <Button>Déposer un document</Button>
          </Link>
        );
      case "student":
        return (
          <Link href="/resources">
            <Button>Explorer les ressources</Button>
          </Link>
        );
      case "admin":
        return (
          <Link href="/modules">
            <Button>Gérer les modules</Button>
          </Link>
        );
    }
  };

  return (
    <DashboardLayout
      title="Tableau de bord"
      subtitle="Toutes les ressources pédagogiques de votre classe, au même endroit."
    >
      <div className="mb-6 flex justify-between items-center">
        <div>
          <h2 className="text-2xl font-bold">Bienvenue sur Smart Academic Hub</h2>
          <p className="text-text-secondary">Gérez et accédez à vos ressources pédagogiques</p>
        </div>
        {getPrimaryAction()}
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4 mb-6">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Ressources publiées</CardTitle>
            <FileText className="h-4 w-4 text-text-secondary" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{stats.published}</div>
            <p className="text-xs text-text-secondary">Documents disponibles</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Modules disponibles</CardTitle>
            <BookOpen className="h-4 w-4 text-text-secondary" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{stats.modules}</div>
            <p className="text-xs text-text-secondary">Modules actifs</p>
          </CardContent>
        </Card>

        {(currentRole === "professor" || currentRole === "admin") && (
          <>
            <Card>
              <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                <CardTitle className="text-sm font-medium">En attente de validation</CardTitle>
                <Clock className="h-4 w-4 text-warning" />
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold">{stats.pending}</div>
                <p className="text-xs text-text-secondary">Documents à vérifier</p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                <CardTitle className="text-sm font-medium">Doublons potentiels</CardTitle>
                <AlertTriangle className="h-4 w-4 text-error" />
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold">{stats.duplicates}</div>
                <p className="text-xs text-text-secondary">À vérifier</p>
              </CardContent>
            </Card>
          </>
        )}
      </div>

      <Card className="mb-6">
        <CardHeader className="flex flex-row items-center justify-between space-y-0">
          <CardTitle className="flex items-center gap-2">
            <CalendarClock className="h-5 w-5 text-primary" />
            Prochaines échéances
          </CardTitle>
          <Link href="/echeances" className="text-sm text-primary hover:underline">
            Tout voir
          </Link>
        </CardHeader>
        <CardContent>
          {upcoming.length === 0 ? (
            <p className="text-sm text-text-secondary">
              Aucune échéance à venir. Elles sont détectées automatiquement lors de l'analyse des documents.
            </p>
          ) : (
            <div className="grid gap-3 md:grid-cols-3">
              {upcoming.map((action) => (
                <ActionItem key={action.id} action={action} showSource compact />
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2 mb-6">
        <Card>
          <CardHeader>
            <CardTitle>Ressources récemment publiées</CardTitle>
          </CardHeader>
          <CardContent>
            {recentResources.length === 0 ? (
              <p className="text-sm text-text-secondary">Aucune ressource publiée</p>
            ) : (
              <div className="space-y-3">
                {recentResources.map((resource) => {
                  const module = modules.find((m) => m.id === resource.moduleId);
                  return (
                    <Link
                      key={resource.id}
                      href={`/resources/${resource.id}`}
                      className="block p-3 rounded-md border border-border hover:bg-muted transition-colors"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex-1 min-w-0">
                          <p className="font-medium text-sm truncate">{resource.title}</p>
                          <div className="flex items-center gap-2 mt-1">
                            <Badge variant="secondary" className="text-xs">
                              {module?.name}
                            </Badge>
                            <Badge variant="outline" className="text-xs">
                              {formatResourceType(resource.resourceType)}
                            </Badge>
                          </div>
                        </div>
                        <p className="text-xs text-text-secondary whitespace-nowrap">
                          {formatDate(resource.publishedAt || resource.uploadedAt)}
                        </p>
                      </div>
                    </Link>
                  );
                })}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Activité récente</CardTitle>
          </CardHeader>
          <CardContent>
            {activities.length === 0 ? (
              <p className="text-sm text-text-secondary">Aucune activité récente</p>
            ) : (
              <div className="space-y-3">
                {activities.slice(0, 5).map((activity) => (
                  <div key={activity.id} className="flex items-start gap-3 text-sm">
                    <div className="mt-0.5">
                      {activity.eventType === "upload" && <UploadIcon className="h-4 w-4 text-primary" />}
                      {activity.eventType === "classification" && <TrendingUp className="h-4 w-4 text-accent" />}
                      {activity.eventType === "publication" && <CheckCircle className="h-4 w-4 text-success" />}
                      {activity.eventType === "validation" && <CheckCircle className="h-4 w-4 text-success" />}
                    </div>
                    <div className="flex-1">
                      <p className="text-text-secondary">{activity.description}</p>
                      <p className="text-xs text-text-secondary mt-1">
                        {formatDate(activity.timestamp)}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {(currentRole === "professor" || currentRole === "admin") && (
        <Card>
          <CardHeader>
            <CardTitle>État des traitements</CardTitle>
          </CardHeader>
          <CardContent>
            {processingJobs.length === 0 ? (
              <p className="text-sm text-text-secondary">Aucun traitement en cours</p>
            ) : (
              <div className="space-y-3">
                {processingJobs.slice(0, 5).map((job) => (
                  <div key={job.id} className="flex items-center justify-between p-3 rounded-md border border-border">
                    <div className="flex-1">
                      <p className="text-sm font-medium">{job.currentStep}</p>
                      <p className="text-xs text-text-secondary">
                        {formatDate(job.createdAt)}
                      </p>
                    </div>
                    <Badge
                      variant={
                        job.status === "auto_published" || job.status === "published_after_review"
                          ? "success"
                          : job.status === "error"
                          ? "error"
                          : job.status === "pending_review"
                          ? "warning"
                          : "default"
                      }
                    >
                      {job.status === "auto_published"
                        ? "Publié"
                        : job.status === "pending_review"
                        ? "En attente"
                        : job.status === "error"
                        ? "Erreur"
                        : job.status}
                    </Badge>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}

      <Card className="mt-6">
        <CardHeader>
          <CardTitle>Modules</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {modules.map((module) => {
              const moduleResources = resources.filter((r) => r.moduleId === module.id).length;
              return (
                <Link
                  key={module.id}
                  href={`/resources?moduleId=${module.id}`}
                  className="p-4 rounded-md border border-border hover:border-primary hover:bg-primary/5 transition-colors"
                >
                  <h3 className="font-medium mb-1">{module.name}</h3>
                  <p className="text-sm text-text-secondary">{moduleResources} ressources</p>
                </Link>
              );
            })}
          </div>
        </CardContent>
      </Card>
    </DashboardLayout>
  );
}

function UploadIcon({ className }: { className?: string }) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
    >
      <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
      <polyline points="17 8 12 3 7 8" />
      <line x1="12" x2="12" y1="3" y2="15" />
    </svg>
  );
}
