"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { apiClient } from "@/lib/api-client";
import { useAuthStore } from "@/stores/auth-store";
import type { LoginResponse } from "@/lib/types";

const schema = z.object({
  email: z.string().email("Email inválido"),
  password: z.string().min(1, "La contraseña es obligatoria"),
});
type FormData = z.infer<typeof schema>;

export default function LoginPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const login = useAuthStore((s) => s.login);
  const [serverError, setServerError] = useState<string | null>(null);
  const [showResend, setShowResend] = useState(false);

  const { register, handleSubmit, formState: { errors, isSubmitting }, getValues } = useForm<FormData>({
    resolver: zodResolver(schema),
  });

  const onSubmit = async (data: FormData) => {
    setServerError(null);
    setShowResend(false);
    try {
      const res = await apiClient.post<LoginResponse>("/auth/login", data);
      login(res.data.access_token, res.data.user);
      // Guardar cookie de sesión ligera para el middleware
      document.cookie = "ds_session=1; path=/; SameSite=Strict";
      const redirect = searchParams.get("redirect") ?? "/dashboard";
      router.push(redirect);
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      if (typeof detail === "string" && detail.includes("Verifica tu email")) {
        setShowResend(true);
      }
      setServerError(typeof detail === "string" ? detail : "Error al iniciar sesión");
    }
  };

  const handleResend = async () => {
    try {
      await apiClient.post("/auth/resend-verification", { email: getValues("email") });
      setServerError("Hemos reenviado el email de verificación.");
      setShowResend(false);
    } catch {
      setServerError("No se pudo reenviar. Inténtalo más tarde.");
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-klyp-navy px-4">
      <div className="w-full max-w-sm rounded-lg bg-white p-8 shadow-md">
        <h1 className="mb-6 text-center text-2xl font-bold text-klyp-navy font-display">
          DataScope
        </h1>

        {serverError && (
          <div className="mb-4 rounded-md bg-red-50 p-3 text-sm text-red-700">
            {serverError}
            {showResend && (
              <button
                onClick={handleResend}
                className="ml-2 underline font-medium"
              >
                Reenviar email
              </button>
            )}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label className="mb-1 block text-sm font-medium text-klyp-text-dark">
              Email
            </label>
            <input
              {...register("email")}
              type="email"
              autoComplete="email"
              className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-klyp-accent focus:outline-none focus:ring-1 focus:ring-klyp-accent"
            />
            {errors.email && (
              <p className="mt-1 text-xs text-red-600">{errors.email.message}</p>
            )}
          </div>

          <div>
            <label className="mb-1 block text-sm font-medium text-klyp-text-dark">
              Contraseña
            </label>
            <input
              {...register("password")}
              type="password"
              autoComplete="current-password"
              className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-klyp-accent focus:outline-none focus:ring-1 focus:ring-klyp-accent"
            />
            {errors.password && (
              <p className="mt-1 text-xs text-red-600">{errors.password.message}</p>
            )}
          </div>

          <div className="text-right">
            <Link
              href="/forgot-password"
              className="text-xs text-klyp-accent hover:underline"
            >
              ¿Olvidaste tu contraseña?
            </Link>
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full rounded-md bg-klyp-accent px-4 py-2 text-sm font-medium text-white hover:bg-klyp-navy-light disabled:opacity-60"
          >
            {isSubmitting ? "Entrando..." : "Entrar"}
          </button>
        </form>

        <p className="mt-4 text-center text-sm text-klyp-gray">
          ¿No tienes cuenta?{" "}
          <Link href="/register" className="text-klyp-accent hover:underline">
            Regístrate
          </Link>
        </p>
      </div>
    </div>
  );
}
