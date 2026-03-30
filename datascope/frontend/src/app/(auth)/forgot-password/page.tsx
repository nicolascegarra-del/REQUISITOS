"use client";

import { useState } from "react";
import Link from "next/link";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { apiClient } from "@/lib/api-client";

const schema = z.object({ email: z.string().email("Email inválido") });
type FormData = z.infer<typeof schema>;

export default function ForgotPasswordPage() {
  const [sent, setSent] = useState(false);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<FormData>({
    resolver: zodResolver(schema),
  });

  const onSubmit = async (data: FormData) => {
    await apiClient.post("/auth/forgot-password", data).catch(() => {});
    setSent(true); // Siempre mostrar mensaje genérico
  };

  if (sent) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-klyp-navy px-4">
        <div className="w-full max-w-sm rounded-lg bg-white p-8 text-center shadow-md">
          <div className="mb-4 text-4xl">✉️</div>
          <h2 className="mb-2 text-xl font-bold text-klyp-navy font-display">Email enviado</h2>
          <p className="text-sm text-klyp-gray">
            Si el email existe en nuestro sistema, recibirás instrucciones para restablecer tu contraseña.
          </p>
          <Link href="/login" className="mt-4 inline-block text-sm text-klyp-accent hover:underline">
            Volver al inicio de sesión
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-klyp-navy px-4">
      <div className="w-full max-w-sm rounded-lg bg-white p-8 shadow-md">
        <h1 className="mb-2 text-center text-2xl font-bold text-klyp-navy font-display">
          Recuperar contraseña
        </h1>
        <p className="mb-6 text-center text-sm text-klyp-gray">
          Introduce tu email y te enviaremos un enlace de recuperación.
        </p>

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label className="mb-1 block text-sm font-medium text-klyp-text-dark">Email</label>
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

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full rounded-md bg-klyp-accent px-4 py-2 text-sm font-medium text-white hover:bg-klyp-navy-light disabled:opacity-60"
          >
            {isSubmitting ? "Enviando..." : "Enviar enlace"}
          </button>
        </form>

        <p className="mt-4 text-center text-sm text-klyp-gray">
          <Link href="/login" className="text-klyp-accent hover:underline">Volver al inicio de sesión</Link>
        </p>
      </div>
    </div>
  );
}
