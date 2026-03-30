"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Bell } from "lucide-react";
import { apiClient } from "@/lib/api-client";
import { useAuthStore } from "@/stores/auth-store";

interface Notification {
  id: string;
  type: string;
  title: string;
  body: string;
  resource_type: string;
  resource_id: string | null;
  is_read: boolean;
  created_at: string;
}

export function NotificationBell() {
  const router = useRouter();
  const user = useAuthStore((s) => s.user);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [open, setOpen] = useState(false);
  const [mounted, setMounted] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);
  const eventSourceRef = useRef<EventSource | null>(null);

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  // Cargar notificaciones iniciales
  async function fetchNotifications() {
    try {
      const res = await apiClient.get<Notification[]>("/notifications");
      setNotifications(res.data);
    } catch {
      // silently ignore
    }
  }

  // Configurar SSE
  function setupSSE() {
    if (eventSourceRef.current) return;

    // Obtener el token del store para incluirlo en la URL
    // (SSE no soporta headers, así que usamos cookie ds_session que ya está disponible)
    const es = new EventSource(
      `${process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"}/notifications/stream`,
      { withCredentials: true }
    );

    es.addEventListener("notification", (e) => {
      try {
        const notification: Notification = JSON.parse(e.data);
        setNotifications((prev) => {
          // Evitar duplicados
          if (prev.some((n) => n.id === notification.id)) return prev;
          return [notification, ...prev].slice(0, 50);
        });
      } catch {
        // ignore parse errors
      }
    });

    es.onerror = () => {
      es.close();
      eventSourceRef.current = null;
      // Reintentar en 10s
      setTimeout(setupSSE, 10000);
    };

    eventSourceRef.current = es;
  }

  useEffect(() => {
    setMounted(true);
    if (user) {
      fetchNotifications();
      setupSSE();
    }
    return () => {
      eventSourceRef.current?.close();
      eventSourceRef.current = null;
    };
  }, [user?.id]);

  // Cerrar dropdown al hacer click fuera
  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  async function markRead(id: string) {
    try {
      await apiClient.patch(`/notifications/${id}/read`);
      setNotifications((prev) =>
        prev.map((n) => (n.id === id ? { ...n, is_read: true } : n))
      );
    } catch {
      // ignore
    }
  }

  async function markAllRead() {
    try {
      await apiClient.post("/notifications/read-all");
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
    } catch {
      // ignore
    }
  }

  function handleNotificationClick(n: Notification) {
    markRead(n.id);
    if (n.resource_id && n.resource_type === "project") {
      router.push(`/dashboard/projects/${n.resource_id}`);
    } else if (n.resource_id && n.resource_type === "requirement_document") {
      // Si hay resource_id pero no sabemos el project_id, ir al dashboard
      router.push("/dashboard");
    }
    setOpen(false);
  }

  if (!mounted || !user) return null;

  return (
    <div className="relative" ref={dropdownRef}>
      <button
        onClick={() => setOpen((v) => !v)}
        className="relative flex h-8 w-8 items-center justify-center rounded-md text-klyp-pale/70 hover:bg-klyp-navy-light hover:text-white transition-colors"
        aria-label="Notificaciones"
      >
        <Bell className="h-4 w-4" />
        {unreadCount > 0 && (
          <span className="absolute -right-0.5 -top-0.5 flex h-4 w-4 items-center justify-center rounded-full bg-red-500 text-[10px] font-bold text-white">
            {unreadCount > 9 ? "9+" : unreadCount}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 top-10 z-50 w-80 rounded-lg bg-white shadow-lg border border-gray-200 overflow-hidden">
          <div className="flex items-center justify-between bg-klyp-navy px-4 py-3">
            <p className="text-sm font-semibold text-white">Notificaciones</p>
            {unreadCount > 0 && (
              <button
                onClick={markAllRead}
                className="text-xs text-klyp-pale/70 hover:text-white"
              >
                Marcar todas como leídas
              </button>
            )}
          </div>

          <div className="max-h-80 overflow-y-auto">
            {notifications.length === 0 ? (
              <p className="py-6 text-center text-sm text-klyp-gray">
                No hay notificaciones
              </p>
            ) : (
              <ul>
                {notifications.map((n) => (
                  <li key={n.id}>
                    <button
                      onClick={() => handleNotificationClick(n)}
                      className={`w-full px-4 py-3 text-left transition-colors hover:bg-klyp-pale ${
                        !n.is_read ? "border-l-2 border-klyp-accent bg-blue-50/30" : ""
                      }`}
                    >
                      <p className="text-xs font-medium text-klyp-text-dark">{n.title}</p>
                      <p className="mt-0.5 text-xs text-klyp-gray line-clamp-2">{n.body}</p>
                      <p className="mt-1 text-[10px] text-gray-400">
                        {new Date(n.created_at).toLocaleString("es-ES", {
                          day: "numeric",
                          month: "short",
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </p>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
