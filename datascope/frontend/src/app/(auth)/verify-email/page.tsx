"use client";

import { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { apiClient } from "@/lib/api-client";
import { useAuthStore } from "@/stores/auth-store";
import type { LoginResponse } from "@/lib/types";

export default function VerifyEmailPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const login = useAuthStore((s) => s.login);
  const [status, setStatus] = useState<"loading" | "success" | "error">("loading");
  const [errorMsg, setErrorMsg] = useState("");

  useEffect(() => {
    const token = searchParams.get("token");
    if (!token) {
      setStatus("error");
      setErrorMsg("Token de verificación ausente.");
      return;
    }

    apiClient
      .post<LoginResponse>("/auth/verify-email", { token })
      .then((res) => {
        login(res.data.access_token, res.data.user);
        document.cookie = "ds_session=1; path=/; SameSite=Strict";
        setStatus("success");
        setTimeout(() => router.push("/dashboard"), 2000);
      })
      .catch((err) => {
        const detail = err?.response?.data?.detail;
        setErrorMsg(typeof detail === "string" ? detail : "Token inválido o ya utilizado.");
        setStatus("error");
      });
  }, [searchParams, login, router]);

  return (
    <div className="flex min-h-screen items-center justify-center bg-klyp-navy px-4">
      <div className="w-full max-w-sm rounded-lg bg-white p-8 text-center shadow-md">
        {status === "loading" && (
          <>
            <div className="mb-4 text-4xl">⏳</div>
            <p className="text-sm text-klyp-gray">Verificando tu email...</p>
          </>
        )}
        {status === "success" && (
          <>
            <div className="mb-4 text-4xl">✅</div>
            <h2 className="mb-2 text-xl font-bold text-klyp-navy font-display">Email verificado</h2>
            <p className="text-sm text-klyp-gray">Redirigiendo al dashboard...</p>
          </>
        )}
        {status === "error" && (
          <>
            <div className="mb-4 text-4xl">❌</div>
            <h2 className="mb-2 text-xl font-bold text-klyp-navy font-display">Error de verificación</h2>
            <p className="mb-4 text-sm text-klyp-gray">{errorMsg}</p>
            <Link
              href="/login"
              className="block rounded-md bg-klyp-accent px-4 py-2 text-sm font-medium text-white hover:bg-klyp-navy-light"
            >
              Volver al inicio de sesión
            </Link>
          </>
        )}
      </div>
    </div>
  );
}
