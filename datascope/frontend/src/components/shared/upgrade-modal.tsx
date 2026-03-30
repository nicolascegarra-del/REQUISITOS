"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import type { FeatureGateError } from "@/lib/types";

const FEATURE_LABELS: Record<string, string> = {
  max_projects: "Límite de proyectos",
  max_invites_per_project: "Límite de invitados",
  pdf_export: "Exportar PDF",
  quality_contracts: "Módulo de calidad",
  advanced_exports: "Exports avanzados",
  ai_generations_per_month: "Generaciones IA mensuales",
  lineage_module: "Módulo de linaje",
  glossary_module: "Módulo de glosario",
  templates_access: "Plantillas de proyecto",
  api_keys_access: "API Keys",
};

export function UpgradeModal() {
  const router = useRouter();
  const [error, setError] = useState<FeatureGateError | null>(null);

  useEffect(() => {
    const handler = (e: Event) => {
      const detail = (e as CustomEvent<FeatureGateError>).detail;
      setError(detail);
    };
    window.addEventListener("upgrade-required", handler);
    return () => window.removeEventListener("upgrade-required", handler);
  }, []);

  if (!error) return null;

  const featureLabel = FEATURE_LABELS[error.feature] ?? error.feature;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 px-4">
      <div className="w-full max-w-sm rounded-lg bg-white p-6 shadow-xl">
        <h2 className="mb-2 text-lg font-bold text-klyp-navy font-display">
          Límite alcanzado
        </h2>

        {error.code === "LIMIT_REACHED" ? (
          <p className="mb-4 text-sm text-klyp-gray">
            Has alcanzado el límite de <strong>{featureLabel}</strong> de tu plan actual
            ({error.current}/{error.limit}).
          </p>
        ) : (
          <p className="mb-4 text-sm text-klyp-gray">
            La función <strong>{featureLabel}</strong> no está disponible en tu plan actual.
          </p>
        )}

        <p className="mb-6 text-sm text-klyp-gray">
          Actualiza tu plan para desbloquear esta función.
        </p>

        <div className="flex gap-3">
          <button
            onClick={() => setError(null)}
            className="flex-1 rounded-md border border-gray-300 px-4 py-2 text-sm text-klyp-gray hover:bg-gray-50"
          >
            Cancelar
          </button>
          <button
            onClick={() => {
              setError(null);
              router.push("/dashboard/billing");
            }}
            className="flex-1 rounded-md bg-klyp-accent px-4 py-2 text-sm font-medium text-white hover:bg-klyp-navy-light"
          >
            Ver planes
          </button>
        </div>
      </div>
    </div>
  );
}
