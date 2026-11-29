"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";
import { AcademicModule, Resource, ResourceType } from "@/lib/types";
import { classifyResource } from "@/services/resource-service";
import { formatResourceType } from "@/lib/utils";
import { Check } from "lucide-react";
import { toast } from "sonner";

export const RESOURCE_TYPES: ResourceType[] = ["course", "tutorial", "practical", "project", "mock_exam", "other"];

interface ClassifyControlsProps {
  resource: Resource;
  modules: AcademicModule[];
  onSaved: () => void;
}

/** Inline controls to move a resource to a module / change its type, and publish it. */
export function ClassifyControls({ resource, modules, onSaved }: ClassifyControlsProps) {
  const [moduleId, setModuleId] = useState(resource.moduleId || "");
  const [resourceType, setResourceType] = useState<ResourceType>(resource.resourceType || "other");
  const [publish, setPublish] = useState(resource.status === "published");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setModuleId(resource.moduleId || "");
    setResourceType(resource.resourceType || "other");
    setPublish(resource.status === "published");
  }, [resource]);

  const isPublished = resource.status === "published";
  const changed =
    moduleId !== (resource.moduleId || "") ||
    resourceType !== (resource.resourceType || "other") ||
    publish !== isPublished;

  const handleSave = async () => {
    if (publish && !moduleId) {
      toast.error("Choisissez un module avant de publier");
      return;
    }
    setSaving(true);
    try {
      await classifyResource(resource.id, { moduleId: moduleId || null, resourceType, publish: publish && !isPublished });
      toast.success("Classement enregistré");
      onSaved();
    } catch (error: any) {
      toast.error(error.message || "Erreur lors du classement");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="flex flex-wrap items-center gap-2">
      <Select value={moduleId} onChange={(e) => setModuleId(e.target.value)} className="w-48" aria-label="Module">
        <option value="">— Non classée —</option>
        {modules.map((m) => (
          <option key={m.id} value={m.id}>
            {m.code ? `${m.code} · ${m.name}` : m.name}
          </option>
        ))}
      </Select>
      <Select
        value={resourceType}
        onChange={(e) => setResourceType(e.target.value as ResourceType)}
        className="w-36"
        aria-label="Type"
      >
        {RESOURCE_TYPES.map((t) => (
          <option key={t} value={t}>
            {formatResourceType(t)}
          </option>
        ))}
      </Select>
      {!isPublished && (
        <label className="flex items-center gap-1 text-sm">
          <input type="checkbox" checked={publish} onChange={(e) => setPublish(e.target.checked)} />
          Publier
        </label>
      )}
      <Button size="sm" onClick={handleSave} disabled={!changed || saving}>
        <Check className="h-3 w-3 mr-1" />
        {saving ? "…" : "Enregistrer"}
      </Button>
    </div>
  );
}
