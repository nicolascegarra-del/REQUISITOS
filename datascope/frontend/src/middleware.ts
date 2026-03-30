/**
 * Middleware de Next.js — protege rutas del dashboard.
 * Redirige a /login si no hay sesión activa (cookie de sesión ausente).
 * El token JWT real se valida en el servidor — aquí solo comprobamos presencia.
 */
import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

const PUBLIC_PATHS = [
  "/login",
  "/register",
  "/verify-email",
  "/forgot-password",
  "/reset-password",
  "/invite",
];

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  // Permitir rutas públicas, assets y API
  const isPublic =
    PUBLIC_PATHS.some((p) => pathname.startsWith(p)) ||
    pathname.startsWith("/_next") ||
    pathname.startsWith("/api") ||
    pathname === "/";

  if (isPublic) {
    return NextResponse.next();
  }

  // Para rutas protegidas, verificar presencia de cookie de sesión
  // (el token real se valida en cada llamada a la API)
  const hasSession = request.cookies.has("ds_session");

  if (!hasSession) {
    const loginUrl = new URL("/login", request.url);
    loginUrl.searchParams.set("redirect", pathname);
    return NextResponse.redirect(loginUrl);
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/dashboard/:path*", "/admin/:path*"],
};
