"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Archive, FolderOpen, Plus } from "lucide-react";
import { apiClient } from "@/lib/api-client";
import type { Project } from "@/lib/types";

const STATUS_LABELS: Record<string, string> = {
  draft: "Borrador",
  in_progress: "En progreso",
  pending_approval: "Pendiente aprobación",
  approved: "Aprobado",
  closed: "Cerrado",
  archived: "Archivado",
};

const STATUS_COLORS: Record<string, string> = {
  draft: "bg-gray-100 text-gray-700",
  in_progress: "bg-blue-100 text-blue-700",
  pending_approval: "bg-yellow-100 text-yellow-700",
  approved: "bg-green-100 text-green-700",
  closed: "bg-red-100 text-red-700",
  archived: "bg-gray-100 text-gray-400",
};

export default function ProjectsPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showArchived, setShowArchived] = useState(false);

  useEffect(() => {
    setLoading(true);
    const archivedParam = showArchived ? "true" : "false";
    apiClient
      .get<Project[]>(`/projects?archived=${archivedParam}`)
      .then((res) => setProjects(res.data))
      .catch(() => setError("Error cargando proyectos"))
      .finally(() => setLoading(false));
  }, [showArchived]);

  return (
    <div>
      <div className="mb-6 flex items-center justify-between gap-4 flex-wrap">
        <h1 className="text-2xl font-bold text-klyp-navy font-display">Proyectos</h1>

        <div className="flex items-center gap-3">
          <button
            onClick={() => setShowArchived((v) => !v)}
            className={`flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-sm transition-colors ${
              showArchived
                ? "border-klyp-accent bg-klyp-pale text-klyp-accent"
                : "border-gray-300 text-klyp-gray hover:bg-gray-50"
            }`}
          >
            <Archive className="h-3.5 w-3.5" />
            {showArchived ? "Ver activos" : "Ver archivados"}
          </button>

          {!showArchived && (
            <Link
              href="/dashboard/projects/new"
              className="flex items-center gap-2 rounded-md bg-klyp-accent px-4 py-2 text-sm font-medium text-white hover:bg-klyp-navy-light transition-colors"
            >
              <Plus className="h-4 w-4" />
              Nuevo proyecto
            </Link>
          )}
        </div>
      </div>

      {loading && <div className="text-sm text-klyp-gray">Cargando proyectos...</div>}

      {error && (
        <div className="rounded-md bg-red-50 p-3 text-sm text-red-700">{error}</div>
      )}

      {!loading && !error && projects.length === 0 && (
        <div className="flex flex-col items-center justify-center rounded-lg border-2 border-dashed border-gray-300 py-16 text-center">
          <FolderOpen className="mb-3 h-10 w-10 text-gray-400" />
          <p className="text-sm font-medium text-klyp-text-dark">
            {showArchived ? "No hay proyectos archivados" : "Sin proyectos aún"}
          </p>
          {!showArchived && (
            <>
              <p className="mt-1 text-xs text-klyp-gray">Crea tu primer proyecto para empezar.</p>
              <Link
                href="/dashboard/projects/new"
                className="mt-4 rounded-md bg-klyp-accent px-4 py-2 text-sm font-medium text-white hover:bg-klyp-navy-light"
              >
                Crear proyecto
              </Link>
            </>
          )}
        </div>
      )}

      {!loading && projects.length > 0 && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {projects.map((project) => (
            <Link
              key={project.id}
              href={`/dashboard/projects/${project.id}`}
              className={`rounded-lg bg-white p-5 shadow-sm hover:shadow-md transition-shadow ${
                project.status === "archived" ? "opacity-70" : ""
              }`}
            >
              <div className="mb-2 flex items-start justify-between gap-2">
                <h3 className="font-medium text-klyp-text-dark line-clamp-1">{project.name}</h3>
                <span
                  className={`shrink-0 rounded-full px-2 py-0.5 text-xs font-medium ${STATUS_COLORS[project.status] ?? ""}`}
                >
                  {STATUS_LABELS[project.status] ?? project.status}
                </span>
              </div>
              {project.description && (
                <p className="text-xs text-klyp-gray line-clamp-2">{project.description}</p>
              )}
              <p className="mt-3 text-xs text-gray-400">
                {new Date(project.created_at).toLocaleDateString("es-ES")}
              </p>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
