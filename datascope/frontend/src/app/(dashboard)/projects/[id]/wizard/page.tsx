"use client";

import { useEffect, useState, useCallback } from "react";
import { useParams, useRouter } from "next/navigation";
import { apiClient } from "@/lib/api-client";

interface Question {
  key: string;
  label: string;
  type: "text" | "textarea" | "select" | "multiselect" | "image_upload";
  options?: string[];
  placeholder?: string;
  required?: boolean;
  hint?: string;
  max_files?: number;
}

interface WizardStep {
  step_order: number;
  title: string;
  description: string;
  questions_json: Question[];
}

function QuestionField({
  question,
  value,
  onChange,
  projectId,
}: {
  question: Question;
  value: unknown;
  onChange: (val: unknown) => void;
  projectId: string;
}) {
  const base = "w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-klyp-accent focus:outline-none focus:ring-1 focus:ring-klyp-accent";

  if (question.type === "textarea") {
    return (
      <textarea
        rows={4}
        className={`${base} resize-none`}
        placeholder={question.placeholder}
        value={(value as string) ?? ""}
        onChange={(e) => onChange(e.target.value)}
      />
    );
  }

  if (question.type === "select") {
    return (
      <select className={base} value={(value as string) ?? ""} onChange={(e) => onChange(e.target.value)}>
        <option value="">Selecciona una opción...</option>
        {question.options?.map((opt) => (
          <option key={opt} value={opt}>{opt}</option>
        ))}
      </select>
    );
  }

  if (question.type === "multiselect") {
    const selected = (value as string[]) ?? [];
    return (
      <div className="space-y-2">
        {question.options?.map((opt) => (
          <label key={opt} className="flex items-center gap-2 text-sm cursor-pointer">
            <input
              type="checkbox"
              checked={selected.includes(opt)}
              className="rounded border-gray-300 text-klyp-accent"
              onChange={(e) => {
                if (e.target.checked) onChange([...selected, opt]);
                else onChange(selected.filter((s) => s !== opt));
              }}
            />
            {opt}
          </label>
        ))}
      </div>
    );
  }

  if (question.type === "image_upload") {
    return (
      <ImageUploadField
        projectId={projectId}
        maxFiles={question.max_files ?? 5}
        hint={question.hint}
        onUploaded={(ids) => onChange(ids)}
      />
    );
  }

  return (
    <input
      type="text"
      className={base}
      placeholder={question.placeholder}
      value={(value as string) ?? ""}
      onChange={(e) => onChange(e.target.value)}
    />
  );
}

function ImageUploadField({
  projectId,
  maxFiles,
  hint,
  onUploaded,
}: {
  projectId: string;
  maxFiles: number;
  hint?: string;
  onUploaded: (ids: string[]) => void;
}) {
  const [uploadedIds, setUploadedIds] = useState<string[]>([]);
  const [uploading, setUploading] = useState(false);

  const handleFiles = async (files: FileList | null) => {
    if (!files) return;
    const remaining = maxFiles - uploadedIds.length;
    const toUpload = Array.from(files).slice(0, remaining);

    setUploading(true);
    try {
      const newIds: string[] = [];
      for (const file of toUpload) {
        const form = new FormData();
        form.append("file", file);
        const res = await apiClient.post<{ id: string }>(`/projects/${projectId}/images`, form, {
          headers: { "Content-Type": "multipart/form-data" },
        });
        newIds.push(res.data.id);
      }
      const all = [...uploadedIds, ...newIds];
      setUploadedIds(all);
      onUploaded(all);
    } catch {
      // Si falla el upload, no bloqueamos el wizard
    } finally {
      setUploading(false);
    }
  };

  return (
    <div>
      {hint && <p className="mb-2 text-xs text-klyp-gray">{hint}</p>}
      <label className="flex cursor-pointer flex-col items-center justify-center rounded-md border-2 border-dashed border-gray-300 p-6 hover:border-klyp-accent transition-colors">
        <p className="text-sm text-klyp-gray">
          {uploading ? "Subiendo..." : `Arrastra o haz clic para subir imágenes (máx. ${maxFiles})`}
        </p>
        <input
          type="file"
          accept="image/png,image/jpeg,image/webp"
          multiple
          className="hidden"
          onChange={(e) => handleFiles(e.target.files)}
          disabled={uploading || uploadedIds.length >= maxFiles}
        />
      </label>
      {uploadedIds.length > 0 && (
        <p className="mt-2 text-xs text-green-600">{uploadedIds.length} imagen(es) subida(s) correctamente</p>
      )}
    </div>
  );
}

export default function WizardPage() {
  const { id: projectId } = useParams<{ id: string }>();
  const router = useRouter();

  const [steps, setSteps] = useState<WizardStep[]>([]);
  const [currentStep, setCurrentStep] = useState(0);
  const [answers, setAnswers] = useState<Record<string, unknown>>({});
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiClient
      .get<WizardStep[]>(`/projects/${projectId}/wizard`)
      .then((res) => {
        setSteps(res.data);
        // Pre-fill answers from template if available
        const prefillKey = `wizard_prefill_${projectId}`;
        const stored = localStorage.getItem(prefillKey);
        if (stored) {
          try {
            const prefill = JSON.parse(stored) as Record<string, unknown>;
            setAnswers(prefill);
          } catch {
            // ignore parse errors
          }
          localStorage.removeItem(prefillKey);
        }
      })
      .catch(() => setError("Error cargando el wizard"))
      .finally(() => setLoading(false));
  }, [projectId]);

  const setAnswer = useCallback((key: string, value: unknown) => {
    setAnswers((prev) => ({ ...prev, [key]: value }));
  }, []);

  const handleNext = () => {
    if (currentStep < steps.length - 1) setCurrentStep((s) => s + 1);
  };

  const handlePrev = () => {
    if (currentStep > 0) setCurrentStep((s) => s - 1);
  };

  const handleSubmit = async () => {
    setSubmitting(true);
    setError(null);
    try {
      const res = await apiClient.post<{ document_id: string }>(`/projects/${projectId}/wizard/submit`, { answers });
      router.push(`/dashboard/projects/${projectId}/document?generating=1&doc=${res.data.document_id}`);
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
      if (typeof detail === "object" && detail !== null && "code" in detail) return; // UpgradeModal
      setError(typeof detail === "string" ? detail : "Error al enviar el wizard");
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <div className="text-sm text-klyp-gray">Cargando wizard...</div>;
  if (error && steps.length === 0) return <div className="text-sm text-red-600">{error}</div>;

  const step = steps[currentStep];
  const isLast = currentStep === steps.length - 1;
  const progress = ((currentStep + 1) / steps.length) * 100;

  return (
    <div className="mx-auto max-w-2xl">
      {/* Progress */}
      <div className="mb-6">
        <div className="mb-2 flex justify-between text-xs text-klyp-gray">
          <span>Paso {currentStep + 1} de {steps.length}</span>
          <span>{step.title}</span>
        </div>
        <div className="h-2 rounded-full bg-gray-200">
          <div
            className="h-2 rounded-full bg-klyp-accent transition-all"
            style={{ width: `${progress}%` }}
          />
        </div>
        <div className="mt-3 flex gap-1">
          {steps.map((s, i) => (
            <button
              key={s.step_order}
              onClick={() => setCurrentStep(i)}
              className={`h-2 flex-1 rounded-full transition-colors ${i <= currentStep ? "bg-klyp-accent" : "bg-gray-200"}`}
            />
          ))}
        </div>
      </div>

      {/* Step content */}
      <div className="rounded-lg bg-white p-6 shadow-sm">
        <h2 className="mb-1 text-xl font-bold text-klyp-navy font-display">{step.title}</h2>
        <p className="mb-6 text-sm text-klyp-gray">{step.description}</p>

        <div className="space-y-6">
          {step.questions_json.map((q) => (
            <div key={q.key}>
              <label className="mb-1.5 block text-sm font-medium text-klyp-text-dark">
                {q.label}
                {q.required && <span className="ml-1 text-red-500">*</span>}
              </label>
              <QuestionField
                question={q}
                value={answers[q.key]}
                onChange={(val) => setAnswer(q.key, val)}
                projectId={projectId}
              />
            </div>
          ))}
        </div>
      </div>

      {error && (
        <div className="mt-4 rounded-md bg-red-50 p-3 text-sm text-red-700">{error}</div>
      )}

      {/* Navigation */}
      <div className="mt-6 flex gap-3">
        <button
          onClick={handlePrev}
          disabled={currentStep === 0}
          className="flex-1 rounded-md border border-gray-300 px-4 py-2 text-sm text-klyp-gray hover:bg-gray-50 disabled:opacity-40"
        >
          Anterior
        </button>

        {isLast ? (
          <button
            onClick={handleSubmit}
            disabled={submitting}
            className="flex-1 rounded-md bg-klyp-accent px-4 py-2 text-sm font-medium text-white hover:bg-klyp-navy-light disabled:opacity-60"
          >
            {submitting ? "Generando documento..." : "Enviar y generar documento"}
          </button>
        ) : (
          <button
            onClick={handleNext}
            className="flex-1 rounded-md bg-klyp-accent px-4 py-2 text-sm font-medium text-white hover:bg-klyp-navy-light"
          >
            Siguiente
          </button>
        )}
      </div>
    </div>
  );
}
