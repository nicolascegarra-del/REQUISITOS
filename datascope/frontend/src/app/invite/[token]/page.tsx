"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { apiClient } from "@/lib/api-client";

interface InvitationInfo {
  project_name: string;
  inviter_name: string;
  valid: boolean;
  already_has_account: boolean;
}

interface AcceptResponse {
  project_id: string;
  redirect_to: string;
}

export default function InvitePage() {
  const { token } = useParams<{ token: string }>();
  const router = useRouter();

  const [info, setInfo] = useState<InvitationInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Formulario de registro (si no tiene cuenta)
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    apiClient
      .get<InvitationInfo>(`/invitations/${token}`)
      .then((res) => setInfo(res.data))
      .catch(() => setError("Invitación no válida o expirada"))
      .finally(() => setLoading(false));
  }, [token]);

  async function handleAccept() {
    if (!info) return;

    if (!info.already_has_account && (!name.trim() || !password)) {
      setFormError("Todos los campos son obligatorios");
      return;
    }

    setSubmitting(true);
    setFormError(null);

    try {
      const res = await apiClient.post<AcceptResponse>(`/invitations/${token}/accept`, {
        name: name.trim() || "Cliente",
        password: password || "placeholder",
      });
      // Redirigir al documento del proyecto
      router.push(res.data.redirect_to);
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setFormError(msg ?? "Error al procesar la invitación");
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-klyp-pale">
        <p className="text-sm text-klyp-gray">Verificando invitación...</p>
      </div>
    );
  }

  if (error || !info || !info.valid) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-klyp-pale">
        <div className="w-full max-w-sm rounded-lg bg-white p-8 shadow-sm text-center">
          <h1 className="mb-3 text-xl font-bold text-klyp-navy font-display">
            Invitación no válida
          </h1>
          <p className="text-sm text-klyp-gray">
            {error ?? "Esta invitación ha expirado o ya fue utilizada."}
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-klyp-pale">
      <div className="w-full max-w-sm rounded-lg bg-white p-8 shadow-sm">
        {/* Header */}
        <div className="mb-6 text-center">
          <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-klyp-pale">
            <span className="text-2xl">📋</span>
          </div>
          <h1 className="text-xl font-bold text-klyp-navy font-display">
            Invitación a proyecto
          </h1>
          <p className="mt-2 text-sm text-klyp-gray">
            <strong>{info.inviter_name}</strong> te ha invitado a revisar el proyecto{" "}
            <strong>{info.project_name}</strong>.
          </p>
        </div>

        {info.already_has_account ? (
          /* Usuario ya registrado */
          <div className="text-center">
            <p className="mb-4 text-sm text-klyp-text-dark">
              Ya tienes una cuenta en DataScope. Haz clic para acceder al proyecto.
            </p>
            {formError && <p className="mb-3 text-sm text-red-600">{formError}</p>}
            <button
              onClick={handleAccept}
              disabled={submitting}
              className="w-full rounded-md bg-klyp-accent py-2.5 text-sm font-medium text-white hover:bg-klyp-navy-light disabled:opacity-50 transition-colors"
            >
              {submitting ? "Accediendo..." : "Acceder al proyecto"}
            </button>
          </div>
        ) : (
          /* Registro simplificado */
          <div>
            <p className="mb-4 text-sm text-klyp-text-dark">
              Crea tu cuenta para acceder al documento:
            </p>
            <div className="space-y-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-klyp-text-dark">
                  Tu nombre
                </label>
                <input
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Ana García"
                  className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm outline-none focus:border-klyp-accent"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-klyp-text-dark">
                  Contraseña
                </label>
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Mínimo 8 caracteres"
                  className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm outline-none focus:border-klyp-accent"
                />
              </div>
            </div>
            {formError && <p className="mt-2 text-sm text-red-600">{formError}</p>}
            <button
              onClick={handleAccept}
              disabled={submitting}
              className="mt-4 w-full rounded-md bg-klyp-accent py-2.5 text-sm font-medium text-white hover:bg-klyp-navy-light disabled:opacity-50 transition-colors"
            >
              {submitting ? "Creando cuenta..." : "Crear cuenta y acceder"}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
