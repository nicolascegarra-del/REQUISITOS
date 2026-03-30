"use client";

import { useEffect, useRef, useState } from "react";
import { useParams, useSearchParams } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeft,
  CheckCircle2,
  AlertCircle,
  Clock,
  Download,
  MessageSquare,
  RefreshCw,
  RotateCcw,
  Send,
  X,
} from "lucide-react";
import { apiClient } from "@/lib/api-client";
import { useAuthStore } from "@/stores/auth-store";
import type { Project } from "@/lib/types";

// ── Types ────────────────────────────────────────────────────────────────────

type SectionStatus = "pending" | "approved" | "needs_revision";
type DocStatus = "draft" | "pending_review" | "approved" | "rejected";

interface DocSection {
  id: string;
  section_key: string;
  status: SectionStatus;
  updated_at: string;
}

interface Comment {
  id: string;
  section_key: string;
  content: string;
  parent_id: string | null;
  is_resolved: boolean;
  resolved_at: string | null;
  author_id: string | null;
  author_name: string | null;
  created_at: string;
}

interface Document {
  id: string;
  version: number;
  status: DocStatus;
  generated_doc_json: Record<string, unknown> | null;
  generated_doc_url: string | null;
  change_summary: string | null;
  approved_by_email: string | null;
  approved_at: string | null;
  created_at: string;
  sections: DocSection[];
}

// ── Constants ────────────────────────────────────────────────────────────────

const SECTION_TITLES: Record<string, string> = {
  executive_summary: "Resumen Ejecutivo",
  business_objective: "Objetivo de Negocio",
  data_sources: "Fuentes de Datos",
  data_specification: "Especificación de Datos",
  business_rules: "Reglas de Negocio",
  update_frequency_and_sla: "Frecuencia y SLA",
  risks_and_dependencies: "Riesgos y Dependencias",
  acceptance_criteria: "Criterios de Aceptación",
  next_steps: "Próximos Pasos",
};

const DOC_STATUS_COLORS: Record<DocStatus, string> = {
  draft: "bg-gray-100 text-gray-700",
  pending_review: "bg-yellow-100 text-yellow-700",
  approved: "bg-green-100 text-green-700",
  rejected: "bg-red-100 text-red-700",
};

const DOC_STATUS_LABELS: Record<DocStatus, string> = {
  draft: "Borrador",
  pending_review: "En revisión",
  approved: "Aprobado",
  rejected: "Rechazado",
};

// ── Render helpers ────────────────────────────────────────────────────────────

function renderValue(value: unknown): React.ReactNode {
  if (Array.isArray(value)) {
    return (
      <ul className="list-disc pl-5 space-y-1">
        {value.map((item, i) => (
          <li key={i} className="text-sm text-klyp-text-dark">
            {renderValue(item)}
          </li>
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

// ── VersionTimeline ───────────────────────────────────────────────────────────

function VersionTimeline({
  versions,
  activeId,
  onSelect,
}: {
  versions: Document[];
  activeId: string;
  onSelect: (doc: Document) => void;
}) {
  return (
    <div className="w-48 shrink-0">
      <p className="mb-3 text-xs font-semibold uppercase tracking-wider text-klyp-gray">
        Versiones
      </p>
      <ul className="space-y-1">
        {versions.map((v) => (
          <li key={v.id}>
            <button
              onClick={() => onSelect(v)}
              className={`w-full rounded-md px-3 py-2 text-left text-sm transition-colors ${
                v.id === activeId
                  ? "bg-klyp-navy text-white"
                  : "text-klyp-text-dark hover:bg-klyp-pale"
              }`}
            >
              <span className="font-medium">v{v.version}</span>
              {v.id === versions[0].id && (
                <span className="ml-1 text-xs opacity-70">(actual)</span>
              )}
              <span
                className={`ml-2 inline-block rounded-full px-1.5 py-0.5 text-xs ${
                  v.id === activeId
                    ? "bg-white/20 text-white"
                    : DOC_STATUS_COLORS[v.status]
                }`}
              >
                {DOC_STATUS_LABELS[v.status]}
              </span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

// ── SectionBlock ──────────────────────────────────────────────────────────────

function SectionBlock({
  projectId,
  docId,
  sectionKey,
  title,
  content,
  section,
  comments,
  isClient,
  isReadOnly,
  onSectionUpdate,
  onCommentsUpdate,
}: {
  projectId: string;
  docId: string;
  sectionKey: string;
  title: string;
  content: unknown;
  section: DocSection | undefined;
  comments: Comment[];
  isClient: boolean;
  isReadOnly: boolean;
  onSectionUpdate: (s: DocSection) => void;
  onCommentsUpdate: () => void;
}) {
  const [showComments, setShowComments] = useState(false);
  const [newComment, setNewComment] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const status: SectionStatus = section?.status ?? "pending";

  const statusIcon = {
    approved: <CheckCircle2 className="h-4 w-4 text-green-500" />,
    needs_revision: <AlertCircle className="h-4 w-4 text-orange-500" />,
    pending: <Clock className="h-4 w-4 text-gray-400" />,
  }[status];

  const sectionComments = comments.filter((c) => c.section_key === sectionKey);
  const unresolvedCount = sectionComments.filter((c) => !c.is_resolved).length;

  async function changeStatus(newStatus: "approved" | "needs_revision") {
    try {
      const res = await apiClient.patch<DocSection>(
        `/projects/${projectId}/documents/${docId}/sections/${sectionKey}`,
        { status: newStatus }
      );
      onSectionUpdate(res.data);
    } catch {
      // error handled by api-client
    }
  }

  async function submitComment() {
    if (!newComment.trim()) return;
    setSubmitting(true);
    try {
      await apiClient.post(`/projects/${projectId}/documents/${docId}/comments`, {
        section_key: sectionKey,
        content: newComment.trim(),
      });
      setNewComment("");
      onCommentsUpdate();
    } catch {
      // error handled
    } finally {
      setSubmitting(false);
    }
  }

  async function resolveComment(commentId: string) {
    try {
      await apiClient.post(
        `/projects/${projectId}/documents/${docId}/comments/${commentId}/resolve`
      );
      onCommentsUpdate();
    } catch {
      // error handled
    }
  }

  return (
    <div className="rounded-lg bg-white shadow-sm overflow-hidden">
      <div className="flex items-center justify-between border-b border-gray-100 px-5 py-3">
        <div className="flex items-center gap-2">
          {statusIcon}
          <h3 className="font-semibold text-klyp-navy border-l-4 border-klyp-accent pl-3">
            {title}
          </h3>
        </div>

        <div className="flex items-center gap-2">
          {/* Botón de comentarios */}
          <button
            onClick={() => setShowComments((v) => !v)}
            className="flex items-center gap-1 rounded-md px-2 py-1 text-xs text-klyp-gray hover:bg-klyp-pale transition-colors"
          >
            <MessageSquare className="h-3 w-3" />
            {unresolvedCount > 0 && (
              <span className="rounded-full bg-orange-500 px-1.5 text-white text-[10px]">
                {unresolvedCount}
              </span>
            )}
          </button>

          {/* Botones de estado (solo cliente, solo si no es read-only) */}
          {isClient && !isReadOnly && (
            <div className="flex gap-1">
              <button
                onClick={() => changeStatus("approved")}
                className={`rounded px-2 py-1 text-xs transition-colors ${
                  status === "approved"
                    ? "bg-green-100 text-green-700"
                    : "text-klyp-gray hover:bg-green-50 hover:text-green-700"
                }`}
              >
                Aprobar
              </button>
              <button
                onClick={() => changeStatus("needs_revision")}
                className={`rounded px-2 py-1 text-xs transition-colors ${
                  status === "needs_revision"
                    ? "bg-orange-100 text-orange-700"
                    : "text-klyp-gray hover:bg-orange-50 hover:text-orange-700"
                }`}
              >
                Revisar
              </button>
            </div>
          )}
        </div>
      </div>

      <div className="p-5">
        <div className="text-sm">{renderValue(content)}</div>
      </div>

      {/* Comentarios */}
      {showComments && (
        <div className="border-t border-gray-100 bg-gray-50 px-5 py-3">
          {sectionComments.length === 0 && (
            <p className="text-xs text-klyp-gray mb-2">Sin comentarios en esta sección.</p>
          )}
          <div className="space-y-2 mb-3">
            {sectionComments.map((c) => (
              <div
                key={c.id}
                className={`rounded-md p-2 text-xs ${
                  c.is_resolved ? "opacity-50" : "bg-white border border-gray-200"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="font-medium text-klyp-text-dark">
                      {c.author_name ?? "Usuario"}
                    </span>
                    <span className="ml-2 text-klyp-gray">
                      {new Date(c.created_at).toLocaleDateString("es-ES")}
                    </span>
                    {c.is_resolved && (
                      <span className="ml-2 text-green-600">(resuelto)</span>
                    )}
                    <p className="mt-0.5 text-klyp-text-dark">{c.content}</p>
                  </div>
                  {!c.is_resolved && !isClient && (
                    <button
                      onClick={() => resolveComment(c.id)}
                      className="shrink-0 text-klyp-gray hover:text-green-600"
                      title="Resolver comentario"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>

          {!isReadOnly && (
            <div className="flex gap-2">
              <input
                value={newComment}
                onChange={(e) => setNewComment(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && submitComment()}
                placeholder="Escribe un comentario..."
                className="flex-1 rounded-md border border-gray-200 bg-white px-2 py-1.5 text-xs text-klyp-text-dark outline-none focus:border-klyp-accent"
              />
              <button
                onClick={submitComment}
                disabled={submitting || !newComment.trim()}
                className="rounded-md bg-klyp-accent px-2 py-1.5 text-white hover:bg-klyp-navy-light disabled:opacity-50"
              >
                <Send className="h-3 w-3" />
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// ── ApproveDialog ─────────────────────────────────────────────────────────────

function ApproveDialog({
  projectId,
  docId,
  onClose,
  onApproved,
}: {
  projectId: string;
  docId: string;
  onClose: () => void;
  onApproved: () => void;
}) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleApprove() {
    setLoading(true);
    setError(null);
    try {
      await apiClient.post(`/projects/${projectId}/documents/${docId}/approve`);
      onApproved();
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(msg ?? "Error al aprobar el documento");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
      <div className="w-full max-w-sm rounded-lg bg-white p-6 shadow-xl">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-base font-bold text-klyp-navy font-display">Aprobar documento</h2>
          <button onClick={onClose} className="text-klyp-gray hover:text-klyp-navy">
            <X className="h-4 w-4" />
          </button>
        </div>
        <p className="mb-4 text-sm text-klyp-text-dark">
          Al aprobar, confirmas que el documento cumple con todos los requisitos. Se guardará
          tu firma digital (email, IP y timestamp).
        </p>
        {error && <p className="mb-3 text-sm text-red-600">{error}</p>}
        <div className="flex justify-end gap-3">
          <button
            onClick={onClose}
            className="rounded-md border border-gray-300 px-4 py-2 text-sm text-klyp-gray hover:bg-gray-50"
          >
            Cancelar
          </button>
          <button
            onClick={handleApprove}
            disabled={loading}
            className="rounded-md bg-green-600 px-4 py-2 text-sm font-medium text-white hover:bg-green-700 disabled:opacity-50"
          >
            {loading ? "Aprobando..." : "Aprobar"}
          </button>
        </div>
      </div>
    </div>
  );
}

// ── RegenerateDialog ──────────────────────────────────────────────────────────

function RegenerateDialog({
  projectId,
  onClose,
  onRegenerated,
}: {
  projectId: string;
  onClose: () => void;
  onRegenerated: () => void;
}) {
  const [changeSummary, setChangeSummary] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleRegenerate() {
    if (!changeSummary.trim()) {
      setError("Describe los cambios que quieres incorporar");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      await apiClient.post(`/projects/${projectId}/documents/regenerate`, {
        change_summary: changeSummary.trim(),
      });
      onRegenerated();
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(msg ?? "Error al regenerar el documento");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
      <div className="w-full max-w-sm rounded-lg bg-white p-6 shadow-xl">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-base font-bold text-klyp-navy font-display">
            Generar nueva versión
          </h2>
          <button onClick={onClose} className="text-klyp-gray hover:text-klyp-navy">
            <X className="h-4 w-4" />
          </button>
        </div>
        <p className="mb-3 text-sm text-klyp-text-dark">
          Se creará una nueva versión del documento incorporando los comentarios del cliente y
          los cambios que describes a continuación.
        </p>
        <textarea
          value={changeSummary}
          onChange={(e) => setChangeSummary(e.target.value)}
          placeholder="Describe los cambios principales a incorporar..."
          rows={4}
          className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm text-klyp-text-dark outline-none focus:border-klyp-accent resize-none"
        />
        {error && <p className="mt-2 text-sm text-red-600">{error}</p>}
        <div className="mt-4 flex justify-end gap-3">
          <button
            onClick={onClose}
            className="rounded-md border border-gray-300 px-4 py-2 text-sm text-klyp-gray hover:bg-gray-50"
          >
            Cancelar
          </button>
          <button
            onClick={handleRegenerate}
            disabled={loading}
            className="rounded-md bg-klyp-accent px-4 py-2 text-sm font-medium text-white hover:bg-klyp-navy-light disabled:opacity-50"
          >
            {loading ? "Enviando..." : "Generar v2"}
          </button>
        </div>
      </div>
    </div>
  );
}

// ── Main Page ─────────────────────────────────────────────────────────────────

export default function DocumentPage() {
  const { id: projectId } = useParams<{ id: string }>();
  const searchParams = useSearchParams();
  const isGenerating = searchParams.get("generating") === "1";
  const currentUser = useAuthStore((s) => s.user);

  const [versions, setVersions] = useState<Document[]>([]);
  const [activeDoc, setActiveDoc] = useState<Document | null>(null);
  const [project, setProject] = useState<Project | null>(null);
  const [comments, setComments] = useState<Comment[]>([]);
  const [loading, setLoading] = useState(true);
  const [polling, setPolling] = useState(isGenerating);
  const [showApprove, setShowApprove] = useState(false);
  const [showRegenerate, setShowRegenerate] = useState(false);

  const isOwner = project?.owner_id === currentUser?.id;
  const isClient = project?.client_id === currentUser?.id;
  const isCurrent = activeDoc?.id === versions[0]?.id;
  const isReadOnly = !isCurrent || activeDoc?.status === "approved";
  const canApprove =
    isClient &&
    isCurrent &&
    activeDoc?.status !== "approved" &&
    activeDoc?.status !== "rejected";
  const canRegenerate = isOwner && isCurrent && activeDoc?.status !== "draft";

  async function fetchVersions() {
    try {
      const [versionsRes, projectRes] = await Promise.all([
        apiClient.get<Document[]>(`/projects/${projectId}/documents`),
        apiClient.get<Project>(`/projects/${projectId}`),
      ]);
      const docs = versionsRes.data;
      setVersions(docs);
      setProject(projectRes.data);

      const current = docs[0] ?? null;
      setActiveDoc(current);
      if (current?.status !== "draft") setPolling(false);
    } catch {
      setPolling(false);
    } finally {
      setLoading(false);
    }
  }

  async function fetchComments(docId: string) {
    try {
      const res = await apiClient.get<Comment[]>(
        `/projects/${projectId}/documents/${docId}/comments`
      );
      setComments(res.data);
    } catch {
      // silently ignore
    }
  }

  useEffect(() => {
    fetchVersions();
  }, [projectId]);

  useEffect(() => {
    if (activeDoc) fetchComments(activeDoc.id);
  }, [activeDoc?.id]);

  // Polling mientras el doc está en draft
  useEffect(() => {
    if (!polling) return;
    const interval = setInterval(fetchVersions, 3000);
    return () => clearInterval(interval);
  }, [polling, projectId]);

  function handleSectionUpdate(updated: DocSection) {
    setActiveDoc((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        sections: prev.sections.map((s) =>
          s.section_key === updated.section_key ? updated : s
        ),
      };
    });
  }

  function handleDownloadPdf() {
    if (!activeDoc?.generated_doc_url) return;
    apiClient
      .get<{ url: string }>(`/projects/${projectId}/documents/${activeDoc.id}/pdf`)
      .then((res) => window.open(res.data.url, "_blank"))
      .catch(() => {});
  }

  if (loading) {
    return <div className="text-sm text-klyp-gray">Cargando documento...</div>;
  }

  if (polling || activeDoc?.status === "draft") {
    return (
      <div className="flex flex-col items-center justify-center py-20">
        <RefreshCw className="mb-4 h-10 w-10 animate-spin text-klyp-accent" />
        <h2 className="text-lg font-bold text-klyp-navy font-display">
          Generando documento...
        </h2>
        <p className="mt-2 text-sm text-klyp-gray">
          Claude está analizando tus respuestas. Esto puede tardar unos segundos.
        </p>
      </div>
    );
  }

  if (!activeDoc || !activeDoc.generated_doc_json) {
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
    <>
      {showApprove && (
        <ApproveDialog
          projectId={projectId}
          docId={activeDoc.id}
          onClose={() => setShowApprove(false)}
          onApproved={() => {
            setShowApprove(false);
            fetchVersions();
          }}
        />
      )}
      {showRegenerate && (
        <RegenerateDialog
          projectId={projectId}
          onClose={() => setShowRegenerate(false)}
          onRegenerated={() => {
            setShowRegenerate(false);
            setPolling(true);
            fetchVersions();
          }}
        />
      )}

      <div className="mb-4 flex items-center justify-between gap-4">
        <Link
          href={`/dashboard/projects/${projectId}`}
          className="inline-flex items-center gap-1 text-sm text-klyp-gray hover:text-klyp-accent"
        >
          <ArrowLeft className="h-3 w-3" /> Proyecto
        </Link>

        <div className="flex items-center gap-2">
          <span
            className={`rounded-full px-3 py-1 text-xs font-medium ${DOC_STATUS_COLORS[activeDoc.status]}`}
          >
            {DOC_STATUS_LABELS[activeDoc.status]}
          </span>
          <span className="text-xs text-klyp-gray">v{activeDoc.version}</span>

          <button
            onClick={handleDownloadPdf}
            className="flex items-center gap-1.5 rounded-md border border-gray-300 px-3 py-1.5 text-xs text-klyp-gray hover:bg-gray-50 transition-colors"
          >
            <Download className="h-3 w-3" /> PDF
          </button>

          {canRegenerate && (
            <button
              onClick={() => setShowRegenerate(true)}
              className="flex items-center gap-1.5 rounded-md border border-gray-300 px-3 py-1.5 text-xs text-klyp-gray hover:bg-gray-50 transition-colors"
            >
              <RotateCcw className="h-3 w-3" /> Regenerar
            </button>
          )}

          {canApprove && (
            <button
              onClick={() => setShowApprove(true)}
              className="flex items-center gap-1.5 rounded-md bg-green-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-green-700 transition-colors"
            >
              <CheckCircle2 className="h-3 w-3" /> Aprobar documento
            </button>
          )}
        </div>
      </div>

      {/* Layout: versiones + contenido */}
      <div className="flex gap-6 items-start">
        {versions.length > 1 && (
          <VersionTimeline
            versions={versions}
            activeId={activeDoc.id}
            onSelect={(doc) => {
              setActiveDoc(doc);
            }}
          />
        )}

        <div className="flex-1 space-y-4 min-w-0">
          {/* Indicador de versión no actual */}
          {!isCurrent && (
            <div className="rounded-md bg-yellow-50 border border-yellow-200 px-4 py-2 text-sm text-yellow-800">
              Estás viendo la versión {activeDoc.version} (no es la actual).{" "}
              <button
                onClick={() => setActiveDoc(versions[0])}
                className="underline hover:text-yellow-900"
              >
                Ver versión actual
              </button>
            </div>
          )}

          {/* Secciones */}
          {Object.entries(SECTION_TITLES).map(([key, title]) => {
            const content = activeDoc.generated_doc_json?.[key];
            if (!content) return null;

            const section = activeDoc.sections.find((s) => s.section_key === key);

            return (
              <SectionBlock
                key={key}
                projectId={projectId}
                docId={activeDoc.id}
                sectionKey={key}
                title={title}
                content={content}
                section={section}
                comments={comments}
                isClient={isClient}
                isReadOnly={isReadOnly}
                onSectionUpdate={handleSectionUpdate}
                onCommentsUpdate={() => fetchComments(activeDoc.id)}
              />
            );
          })}

          {/* Firma de aprobación */}
          {activeDoc.approved_by_email && activeDoc.approved_at && (
            <div className="rounded-md bg-green-50 p-4 text-sm text-green-800">
              Aprobado por <strong>{activeDoc.approved_by_email}</strong> el{" "}
              {new Date(activeDoc.approved_at).toLocaleDateString("es-ES", {
                day: "numeric",
                month: "long",
                year: "numeric",
              })}
            </div>
          )}

          {/* Resumen de cambios */}
          {activeDoc.change_summary && (
            <div className="rounded-md bg-blue-50 p-4 text-sm text-blue-800">
              <strong>Cambios v{activeDoc.version}:</strong> {activeDoc.change_summary}
            </div>
          )}
        </div>
      </div>
    </>
  );
}
