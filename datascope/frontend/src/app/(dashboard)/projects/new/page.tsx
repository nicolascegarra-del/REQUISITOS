"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { apiClient } from "@/lib/api-client";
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

export default function NewProjectPage() {
  const router = useRouter();
  const [serverError, setServerError] = useState<string | null>(null);

  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<FormData>({
    resolver: zodResolver(schema),
    defaultValues: { description: "" },
  });

  const onSubmit = async (data: FormData) => {
    setServerError(null);
    try {
      const res = await apiClient.post<Project>("/projects", data);
      router.push(`/dashboard/projects/${res.data.id}`);
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: string | object } } })?.response?.data?.detail;
      if (typeof detail === "object" && detail !== null && "code" in detail) {
        // Feature gate error — UpgradeModal se dispara automáticamente via api-client interceptor
        return;
      }
      setServerError(typeof detail === "string" ? detail : "Error al crear el proyecto");
    }
  };

  return (
    <div className="mx-auto max-w-xl">
      <h1 className="mb-6 text-2xl font-bold text-klyp-navy font-display">Nuevo proyecto</h1>

      {serverError && (
        <div className="mb-4 rounded-md bg-red-50 p-3 text-sm text-red-700">{serverError}</div>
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
  );
}
