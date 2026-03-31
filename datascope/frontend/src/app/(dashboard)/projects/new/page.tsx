"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { apiClient } from "@/lib/api-client";
import { LayoutTemplate, X, Check } from "lucide-react";
import type { Project } from "@/lib/types";

const PROJECT_TYPES = [
  { value: "dashboard", label: "Dashboard" },
  { value: "pipeline", label: "Pipeline de datos" },
  { value: "ml_model", label: "Modelo ML" },
  { value: "integration", label: "Integración" },
  { value: "report", label: "Reporte" },
] as const;

const schema = z.object({
  name: z.string().min(2, "El nombre debe tener al menos 2 caracteres").max(255),
  type: z.enum(["dashboard", "pipeline", "ml_model", "integration", "report"]),
  description: z.string().max(2000).default(""),
});
type FormData = z.infer<typeof schema>;

interface Template {
  id: string;
  name: string;
  description: string;
  project_type: string;
  is_global: boolean;
  wizard_answers_json: Record<string, unknown>;
}

function TemplateModal({
  onClose,
  onSelect,
}: {
  onClose: () => void;
  onSelect: (t: Template) => void;
}) {
  const [templates, setTemplates] = useState<Template[]>([]);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState<string | null>(null);

  useEffect(() => {
    apiClient
      .get<Template[]>("/templates")
      .then((res) => setTemplates(res.data))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const globalTemplates = templates.filter((t) => t.is_global);
  const myTemplates = templates.filter((t) => !t.is_global);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4">
      <div className="w-full max-w-lg rounded-xl bg-white shadow-xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-gray-200 px-5 py-4">
          <div className="flex items-center gap-2">
            <LayoutTemplate size={18} className="text-klyp-accent" />
            <h2 className="text-base font-semibold text-klyp-navy">Empezar desde plantilla</h2>
          </div>
          <button
            onClick={onClose}
            className="rounded-md p-1 text-klyp-gray hover:bg-gray-100"
          >
            <X size={18} />
          </button>
        </div>

        {/* Body */}
        <div className="max-h-[420px] overflow-y-auto px-5 py-4">
          {loading ? (
            <p className="py-8 text-center text-sm text-klyp-gray">Cargando plantillas...</p>
          ) : templates.length === 0 ? (
            <div className="py-8 text-center">
              <p className="text-sm text-klyp-gray">No hay plantillas disponibles aún.</p>
              <p className="mt-1 text-xs text-gray-400">
                Puedes guardar un proyecto como plantilla desde su página de detalle.
              </p>
            </div>
          ) : (
            <div className="space-y-4">
              {globalTemplates.length > 0 && (
                <div>
                  <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-klyp-gray">
                    Plantillas globales
                  </p>
                  <div className="space-y-2">
                    {globalTemplates.map((t) => (
                      <TemplateCard
                        key={t.id}
                        template={t}
                        isSelected={selected === t.id}
                        onSelect={() => setSelected(t.id)}
                      />
                    ))}
                  </div>
                </div>
              )}
              {myTemplates.length > 0 && (
                <div>
                  <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-klyp-gray">
                    Mis plantillas
                  </p>
                  <div className="space-y-2">
                    {myTemplates.map((t) => (
                      <TemplateCard
                        key={t.id}
                        template={t}
                        isSelected={selected === t.id}
                        onSelect={() => setSelected(t.id)}
                      />
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex gap-3 border-t border-gray-200 px-5 py-4">
          <button
            onClick={onClose}
            className="flex-1 rounded-md border border-gray-300 px-4 py-2 text-sm text-klyp-gray hover:bg-gray-50"
          >
            Cancelar
          </button>
          <button
            disabled={!selected}
            onClick={() => {
              const t = templates.find((t) => t.id === selected);
              if (t) onSelect(t);
            }}
            className="flex-1 rounded-md bg-klyp-accent px-4 py-2 text-sm font-medium text-white hover:bg-klyp-navy-light disabled:opacity-50"
          >
            Usar esta plantilla
          </button>
        </div>
      </div>
    </div>
  );
}

function TemplateCard({
  template,
  isSelected,
  onSelect,
}: {
  template: Template;
  isSelected: boolean;
  onSelect: () => void;
}) {
  const typeLabel = {
    dashboard: "Dashboard",
    pipeline: "Pipeline",
    ml_model: "Modelo ML",
    integration: "Integración",
    report: "Reporte",
  }[template.project_type] ?? template.project_type;

  return (
    <button
      onClick={onSelect}
      className={`w-full rounded-lg border-2 px-4 py-3 text-left transition-colors ${
        isSelected
          ? "border-klyp-accent bg-blue-50"
          : "border-gray-200 hover:border-gray-300 hover:bg-gray-50"
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="truncate font-medium text-klyp-navy text-sm">{template.name}</p>
          {template.description && (
            <p className="mt-0.5 text-xs text-klyp-gray line-clamp-2">{template.description}</p>
          )}
          <span className="mt-1.5 inline-block rounded-full bg-klyp-pale px-2 py-0.5 text-xs text-klyp-navy">
            {typeLabel}
          </span>
        </div>
        {isSelected && (
          <div className="mt-0.5 shrink-0 rounded-full bg-klyp-accent p-0.5">
            <Check size={12} className="text-white" />
          </div>
        )}
      </div>
    </button>
  );
}

export default function NewProjectPage() {
  const router = useRouter();
  const [serverError, setServerError] = useState<string | null>(null);
  const [showTemplateModal, setShowTemplateModal] = useState(false);
  const [appliedTemplate, setAppliedTemplate] = useState<Template | null>(null);

  const { register, handleSubmit, setValue, watch, formState: { errors, isSubmitting } } = useForm<FormData>({
    resolver: zodResolver(schema),
    defaultValues: { description: "", type: "dashboard" },
  });

  const handleTemplateSelect = (template: Template) => {
    setAppliedTemplate(template);
    setShowTemplateModal(false);
    // Pre-fill type from template
    const validTypes = ["dashboard", "pipeline", "ml_model", "integration", "report"] as const;
    if (validTypes.includes(template.project_type as (typeof validTypes)[number])) {
      setValue("type", template.project_type as FormData["type"]);
    }
  };

  const onSubmit = async (data: FormData) => {
    setServerError(null);
    try {
      const res = await apiClient.post<Project>("/projects", data);
      const projectId = res.data.id;

      // Store template answers in localStorage so wizard can pre-fill them
      if (appliedTemplate && Object.keys(appliedTemplate.wizard_answers_json).length > 0) {
        localStorage.setItem(
          `wizard_prefill_${projectId}`,
          JSON.stringify(appliedTemplate.wizard_answers_json)
        );
      }

      router.push(`/projects/${projectId}`);
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: string | object } } })?.response?.data?.detail;
      if (typeof detail === "object" && detail !== null && "code" in detail) {
        return;
      }
      setServerError(typeof detail === "string" ? detail : "Error al crear el proyecto");
    }
  };

  return (
    <>
      {showTemplateModal && (
        <TemplateModal
          onClose={() => setShowTemplateModal(false)}
          onSelect={handleTemplateSelect}
        />
      )}

      <div className="mx-auto max-w-xl">
        <h1 className="mb-6 text-2xl font-bold text-klyp-navy font-display">Nuevo proyecto</h1>

        {serverError && (
          <div className="mb-4 rounded-md bg-red-50 p-3 text-sm text-red-700">{serverError}</div>
        )}

        {/* Template selector banner */}
        {appliedTemplate ? (
          <div className="mb-4 flex items-center justify-between rounded-lg border border-klyp-accent bg-blue-50 px-4 py-3">
            <div className="flex items-center gap-2">
              <LayoutTemplate size={16} className="text-klyp-accent shrink-0" />
              <div>
                <p className="text-sm font-medium text-klyp-navy">
                  Plantilla: {appliedTemplate.name}
                </p>
                <p className="text-xs text-klyp-gray">
                  El wizard se pre-rellenará con los datos de esta plantilla
                </p>
              </div>
            </div>
            <button
              onClick={() => setAppliedTemplate(null)}
              className="rounded-md p-1 text-klyp-gray hover:bg-blue-100"
              title="Quitar plantilla"
            >
              <X size={16} />
            </button>
          </div>
        ) : (
          <button
            type="button"
            onClick={() => setShowTemplateModal(true)}
            className="mb-4 flex w-full items-center justify-center gap-2 rounded-lg border-2 border-dashed border-gray-300 px-4 py-3 text-sm text-klyp-gray hover:border-klyp-accent hover:text-klyp-accent transition-colors"
          >
            <LayoutTemplate size={16} />
            ¿Empezar desde una plantilla?
          </button>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-5 rounded-lg bg-white p-6 shadow-sm">
          <div>
            <label className="mb-1 block text-sm font-medium text-klyp-text-dark">
              Nombre del proyecto *
            </label>
            <input
              {...register("name")}
              type="text"
              placeholder="ej. Dashboard de ventas Q1"
              className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-klyp-accent focus:outline-none focus:ring-1 focus:ring-klyp-accent"
            />
            {errors.name && (
              <p className="mt-1 text-xs text-red-600">{errors.name.message}</p>
            )}
          </div>

          <div>
            <label className="mb-1 block text-sm font-medium text-klyp-text-dark">
              Tipo de proyecto *
            </label>
            <select
              {...register("type")}
              className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-klyp-accent focus:outline-none focus:ring-1 focus:ring-klyp-accent"
            >
              {PROJECT_TYPES.map(({ value, label }) => (
                <option key={value} value={value}>{label}</option>
              ))}
            </select>
            {errors.type && (
              <p className="mt-1 text-xs text-red-600">{errors.type.message}</p>
            )}
          </div>

          <div>
            <label className="mb-1 block text-sm font-medium text-klyp-text-dark">
              Descripción
            </label>
            <textarea
              {...register("description")}
              rows={3}
              placeholder="Descripción opcional del proyecto..."
              className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-klyp-accent focus:outline-none focus:ring-1 focus:ring-klyp-accent resize-none"
            />
          </div>

          <div className="flex gap-3 pt-2">
            <button
              type="button"
              onClick={() => router.back()}
              className="flex-1 rounded-md border border-gray-300 px-4 py-2 text-sm text-klyp-gray hover:bg-gray-50"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="flex-1 rounded-md bg-klyp-accent px-4 py-2 text-sm font-medium text-white hover:bg-klyp-navy-light disabled:opacity-60"
            >
              {isSubmitting ? "Creando..." : "Crear proyecto"}
            </button>
          </div>
        </form>
      </div>
    </>
  );
}
