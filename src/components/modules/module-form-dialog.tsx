"use client";

import { useEffect, useState } from "react";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { AcademicModule } from "@/lib/types";
import { createModule, updateModule } from "@/services/module-service";
import { toast } from "sonner";

interface ModuleFormDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** Module to edit; undefined = create a new module */
  module?: AcademicModule;
  onSaved: (module: AcademicModule) => void;
}

export function ModuleFormDialog({ open, onOpenChange, module, onSaved }: ModuleFormDialogProps) {
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const [description, setDescription] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (open) {
      setName(module?.name || "");
      setCode(module?.code || "");
      setDescription(module?.description || "");
    }
  }, [open, module]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      toast.error("Le nom du module est obligatoire");
      return;
    }
    setSaving(true);
    try {
      const data = { name, code, description };
      const saved = module ? await updateModule(module.id, data) : await createModule(data);
      toast.success(module ? "Module modifié" : "Module créé");
      onSaved(saved);
      onOpenChange(false);
    } catch (error: any) {
      toast.error(error.message || "Erreur lors de l'enregistrement");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="w-full max-w-md">
        <form onSubmit={handleSubmit} className="space-y-4">
          <DialogHeader>
            <DialogTitle>{module ? "Modifier le module" : "Créer un module"}</DialogTitle>
            <DialogDescription>
              La description aide l'IA à classer automatiquement les documents dans ce module.
            </DialogDescription>
          </DialogHeader>

          <div>
            <label className="block text-sm font-medium mb-1">Nom *</label>
            <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Ex : Big Data" autoFocus />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Code</label>
            <Input value={code} onChange={(e) => setCode(e.target.value)} placeholder="Ex : BD501" />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Description</label>
            <textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              rows={3}
              placeholder="Thèmes abordés : Spark, Hadoop, RDD…"
              className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-primary"
            />
          </div>

          <DialogFooter className="gap-2">
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              Annuler
            </Button>
            <Button type="submit" disabled={saving}>
              {saving ? "Enregistrement…" : module ? "Enregistrer" : "Créer"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
