"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { apiClient } from "@/lib/api-client";
import type { Project } from "@/lib/types";

const TYPE_LABELS: Record<string, string> = {
  dashboard: "Dashboard",
  pipeline: "Pipeline de datos",
  ml_model: "Modelo ML",
  integration: "Integración",
  report: "Reporte",
};

const STATUS_LABELS: Record<string, string> = {
  draft: "Borrador",
  in_progress: "En progreso",
  pending_approval: "Pendiente aprobación",
  approved: "Aprobado",
  closed: "Cerrado",
  archived: "Archivado",
};

export default function ProjectDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [project, setProject] = useState<Project | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiClient
      .get<Project>(`/projects/${id}`)
      .then((res) => setProject(res.data))
      .catch((err) => {
        const status = err?.response?.status;
        if (status === 404) setError("Proyecto no encontrado");
        else if (status === 403) setError("Sin acceso a este proyecto");
        else setError("Error cargando el proyecto");
      })
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <p className="text-sm text-klyp-gray">Cargando...</p>;
  if (error) return <p className="text-sm text-red-600">{error}</p>;
  if (!project) return null;

  return (
    <div>
      <Link
        href="/dashboard/projects"
        className="mb-4 inline-flex items-center gap-1 text-sm text-klyp-gray hover:text-klyp-accent"
      >
        <ArrowLeft className="h-3 w-3" /> Proyectos
      </Link>

      <div className="rounded-lg bg-white p-6 shadow-sm">
        <div className="mb-4 flex items-start justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold text-klyp-navy font-display">{project.name}</h1>
            <p className="mt-1 text-sm text-klyp-gray">
              {TYPE_LABELS[project.type]} · {STATUS_LABELS[project.status]}
            </p>
          </div>
        </div>

        {project.description && (
          <p className="text-sm text-klyp-text-dark">{project.description}</p>
        )}

        <div className="mt-6 flex flex-wrap gap-3">
          <Link
            href={`/dashboard/projects/${project.id}/wizard`}
            className="rounded-md bg-klyp-accent px-4 py-2 text-sm font-medium text-white hover:bg-klyp-navy-light transition-colors"
          >
            Completar Wizard
          </Link>
          <Link
            href={`/dashboard/projects/${project.id}/document`}
            className="rounded-md border border-gray-300 px-4 py-2 text-sm text-klyp-gray hover:bg-gray-50 transition-colors"
          >
            Ver Documento
          </Link>
        </div>

        <p className="mt-6 text-xs text-gray-400">
          Creado el {new Date(project.created_at).toLocaleDateString("es-ES", { day: "numeric", month: "long", year: "numeric" })}
        </p>
      </div>
    </div>
  );
}
