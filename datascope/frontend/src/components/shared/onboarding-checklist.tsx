"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { CheckCircle2, Circle, X } from "lucide-react";
import { useAuthStore } from "@/stores/auth-store";

interface ChecklistStep {
  key: string;
  label: string;
  description: string;
  href?: string;
}

const STEPS: ChecklistStep[] = [
  {
    key: "account_created",
    label: "Crea tu cuenta",
    description: "Ya estás registrado en DataScope.",
  },
  {
    key: "project_created",
    label: "Crea tu primer proyecto",
    description: "Define el nombre, tipo y descripción.",
    href: "/dashboard/projects/new",
  },
  {
    key: "wizard_completed",
    label: "Completa el wizard",
    description: "Responde las preguntas sobre tus datos.",
  },
  {
    key: "document_reviewed",
    label: "Revisa el documento",
    description: "Lee y aprueba el documento generado por IA.",
  },
];

const STORAGE_KEY = "ds_onboarding";

function loadProgress(): Record<string, boolean> {
  if (typeof window === "undefined") return {};
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "{}");
  } catch {
    return {};
  }
}

function saveProgress(progress: Record<string, boolean>) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(progress));
}

export function OnboardingChecklist() {
  const router = useRouter();
  const user = useAuthStore((s) => s.user);
  const [progress, setProgress] = useState<Record<string, boolean>>({});
  const [dismissed, setDismissed] = useState(false);
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
    const p = loadProgress();
    // La cuenta siempre está creada
    p.account_created = true;
    setProgress(p);
    saveProgress(p);
  }, []);

  // No mostrar si: no montado, onboarding completado, descartado, o usuario no es nuevo
  if (!mounted) return null;
  if (!user) return null;
  if (user.onboarding_completed) return null;
  if (dismissed) return null;

  // Si todos los pasos están completados
  const allDone = STEPS.every((s) => progress[s.key]);
  if (allDone) return null;

  const completedCount = STEPS.filter((s) => progress[s.key]).length;

  const handleStepClick = (step: ChecklistStep) => {
    if (step.href) router.push(step.href);
  };

  return (
    <div className="fixed bottom-4 right-4 z-40 w-72 rounded-lg bg-white shadow-lg border border-gray-200 overflow-hidden">
      <div className="flex items-center justify-between bg-klyp-navy px-4 py-3">
        <div>
          <p className="text-sm font-semibold text-white">Primeros pasos</p>
          <p className="text-xs text-klyp-pale/70">{completedCount}/{STEPS.length} completados</p>
        </div>
        <button onClick={() => setDismissed(true)} className="text-klyp-pale/70 hover:text-white">
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Progress bar */}
      <div className="h-1 bg-gray-200">
        <div
          className="h-1 bg-klyp-accent transition-all"
          style={{ width: `${(completedCount / STEPS.length) * 100}%` }}
        />
      </div>

      <div className="p-3 space-y-2">
        {STEPS.map((step) => {
          const done = progress[step.key];
          return (
            <button
              key={step.key}
              onClick={() => handleStepClick(step)}
              disabled={!step.href || done}
              className={`flex w-full items-start gap-3 rounded-md px-2 py-2 text-left transition-colors ${
                step.href && !done ? "hover:bg-klyp-pale cursor-pointer" : "cursor-default"
              }`}
            >
              {done ? (
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-green-500" />
              ) : (
                <Circle className="mt-0.5 h-4 w-4 shrink-0 text-gray-400" />
              )}
              <div>
                <p className={`text-xs font-medium ${done ? "text-gray-400 line-through" : "text-klyp-text-dark"}`}>
                  {step.label}
                </p>
                <p className="text-xs text-klyp-gray">{step.description}</p>
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
