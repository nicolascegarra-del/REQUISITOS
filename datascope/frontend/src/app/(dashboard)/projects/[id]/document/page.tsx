"use client";

import { useEffect, useState } from "react";
import { useParams, useSearchParams } from "next/navigation";
import Link from "next/link";
import { Download, ArrowLeft, RefreshCw } from "lucide-react";
import { apiClient } from "@/lib/api-client";

interface DocumentSection {
  section_key: string;
  status: "pending" | "approved" | "needs_revision";
}

interface Document {
  id: string;
  version: number;
  status: "draft" | "pending_review" | "approved" | "rejected";
  generated_doc_json: Record<string, unknown> | null;
  generated_doc_url: string | null;
  change_summary: string | null;
  approved_by_email: string | null;
  approved_at: string | null;
  created_at: string;
  sections: DocumentSection[];
}

const SECTION_TITLES: Record<string, string> = {
  executive_summary: "Resumen Ejecutivo",
  business_objective: "Objetivo de Negocio",
  data_sources: "Fuentes de Datos",
  data_specification: "Especificación de Datos",
  business_rules: "Reglas de Negocio",
  update_frequency_and_sla: "Frecuencia de Actualización y SLA",
  risks_and_dependencies: "Riesgos y Dependencias",
  acceptance_criteria: "Criterios de Aceptación",
  next_steps: "Próximos Pasos",
};

const STATUS_COLORS = {
  draft: "bg-gray-100 text-gray-700",
  pending_review: "bg-yellow-100 text-yellow-700",
  approved: "bg-green-100 text-green-700",
  rejected: "bg-red-100 text-red-700",
};

const STATUS_LABELS = {
  draft: "Borrador",
  pending_review: "En revisión",
  approved: "Aprobado",
  rejected: "Rechazado",
};

function renderValue(value: unknown): React.ReactNode {
  if (Array.isArray(value)) {
    return (
      <ul className="list-disc pl-5 space-y-1">
        {value.map((item, i) => (
          <li key={i} className="text-sm text-klyp-text-dark">{renderValue(item)}</li>
        ))}
      </ul>
    );
  }
  if (typeof value === "object" && value !== null) {
    return (
      <div className="space-y-1">
        {Object.entries(value).map(([k, v]) => (
          <div key={k}>
            <span className="font-medium text-klyp-text-dark">{k}:</span>{" "}
            <span className="text-klyp-gray">{renderValue(v)}</span>
          </div>
        ))}
      </div>
    );
  }
  return <span>{String(value)}</span>;
}

export default function DocumentPage() {
  const { id: projectId } = useParams<{ id: string }>();
  const searchParams = useSearchParams();
  const isGenerating = searchParams.get("generating") === "1";

  const [document, setDocument] = useState<Document | null>(null);
  const [loading, setLoading] = useState(true);
  const [polling, setPolling] = useState(isGenerating);

  const fetchDocument = async () => {
    try {
      const res = await apiClient.get<Document>(`/projects/${projectId}/documents/current`);
      setDocument(res.data);
      if (res.data.status !== "draft") setPolling(false);
    } catch {
      setPolling(false);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDocument();
  }, [projectId]);

  // Polling mientras está generando
  useEffect(() => {
    if (!polling) return;
    const interval = setInterval(fetchDocument, 3000);
    return () => clearInterval(interval);
  }, [polling, projectId]);

  const handleDownloadPdf = async () => {
    if (!document?.generated_doc_url) return;
    try {
      const res = await apiClient.get<{ url: string }>(`/projects/${projectId}/documents/${document.id}/pdf`);
      window.open(res.data.url, "_blank");
    } catch {
      // Si 403 → UpgradeModal se dispara automáticamente
    }
  };

  if (loading) {
    return <div className="text-sm text-klyp-gray">Cargando documento...</div>;
  }

  if (polling || document?.status === "draft") {
    return (
      <div className="flex flex-col items-center justify-center py-20">
        <RefreshCw className="mb-4 h-10 w-10 animate-spin text-klyp-accent" />
        <h2 className="text-lg font-bold text-klyp-navy font-display">Generando documento...</h2>
        <p className="mt-2 text-sm text-klyp-gray">
          Claude está analizando tus respuestas. Esto puede tardar unos segundos.
        </p>
      </div>
    );
  }

  if (!document || !document.generated_doc_json) {
    return (
      <div className="text-center py-16">
        <p className="text-sm text-klyp-gray mb-4">No hay documento generado todavía.</p>
        <Link
          href={`/dashboard/projects/${projectId}/wizard`}
          className="rounded-md bg-klyp-accent px-4 py-2 text-sm font-medium text-white hover:bg-klyp-navy-light"
        >
          Completar wizard
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-6 flex items-center justify-between gap-4">
        <Link
          href={`/dashboard/projects/${projectId}`}
          className="inline-flex items-center gap-1 text-sm text-klyp-gray hover:text-klyp-accent"
        >
          <ArrowLeft className="h-3 w-3" /> Proyecto
        </Link>

        <div className="flex items-center gap-3">
          <span className={`rounded-full px-3 py-1 text-xs font-medium ${STATUS_COLORS[document.status]}`}>
            {STATUS_LABELS[document.status]}
          </span>
          <span className="text-xs text-klyp-gray">v{document.version}</span>

          <button
            onClick={handleDownloadPdf}
            className="flex items-center gap-1.5 rounded-md border border-gray-300 px-3 py-1.5 text-xs text-klyp-gray hover:bg-gray-50 transition-colors"
          >
            <Download className="h-3 w-3" />
            PDF
          </button>
        </div>
      </div>

      <div className="space-y-4">
        {Object.entries(SECTION_TITLES).map(([key, title]) => {
          const content = document.generated_doc_json?.[key];
          if (!content) return null;

          return (
            <div key={key} className="rounded-lg bg-white p-5 shadow-sm">
              <h3 className="mb-3 font-semibold text-klyp-navy border-l-4 border-klyp-accent pl-3">
                {title}
              </h3>
              <div className="text-sm">{renderValue(content)}</div>
            </div>
          );
        })}
      </div>

      {document.approved_by_email && document.approved_at && (
        <div className="mt-6 rounded-md bg-green-50 p-4 text-sm text-green-800">
          Aprobado por <strong>{document.approved_by_email}</strong> el{" "}
          {new Date(document.approved_at).toLocaleDateString("es-ES", {
            day: "numeric", month: "long", year: "numeric",
          })}
        </div>
      )}
    </div>
  );
}
