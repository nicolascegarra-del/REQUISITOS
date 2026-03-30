"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { LayoutDashboard, FolderOpen, CreditCard, LogOut, Settings } from "lucide-react";
import { useAuthStore } from "@/stores/auth-store";
import { apiClient } from "@/lib/api-client";
import { NotificationBell } from "@/components/shared/notification-bell";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Inicio", icon: LayoutDashboard },
  { href: "/dashboard/projects", label: "Proyectos", icon: FolderOpen },
  { href: "/dashboard/billing", label: "Facturación", icon: CreditCard },
];

export function DashboardSidebar() {
  const pathname = usePathname();
  const router = useRouter();
  const { user, logout } = useAuthStore();

  const handleLogout = () => {
    logout();
    // Eliminar cookie de sesión
    document.cookie = "ds_session=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT";
    router.push("/login");
  };

  return (
    <>
      {/* Desktop sidebar */}
      <aside className="hidden w-60 flex-shrink-0 bg-klyp-navy md:flex md:flex-col">
        <div className="flex h-16 items-center justify-between px-6">
          <span className="text-lg font-bold text-white font-display">DataScope</span>
          <NotificationBell />
        </div>

        <nav className="flex-1 space-y-1 px-3 py-4">
          {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
            const active = pathname === href || (href !== "/dashboard" && pathname.startsWith(href));
            return (
              <Link
                key={href}
                href={href}
                className={`flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors ${
                  active
                    ? "bg-klyp-navy-light text-white"
                    : "text-klyp-pale hover:bg-klyp-navy-light/50 hover:text-white"
                }`}
              >
                <Icon className="h-4 w-4 flex-shrink-0" />
                {label}
              </Link>
            );
          })}

          {user?.role === "superadmin" && (
            <Link
              href="/admin"
              className={`flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors ${
                pathname.startsWith("/admin")
                  ? "bg-klyp-navy-light text-white"
                  : "text-klyp-pale hover:bg-klyp-navy-light/50 hover:text-white"
              }`}
            >
              <Settings className="h-4 w-4 flex-shrink-0" />
              Admin
            </Link>
          )}
        </nav>

        <div className="border-t border-klyp-navy-light px-3 py-4">
          {user && (
            <div className="mb-3 px-3">
              <p className="text-sm font-medium text-white truncate">{user.name}</p>
              <p className="text-xs text-klyp-pale/70 truncate">{user.plan?.name ?? "Sin plan"}</p>
            </div>
          )}
          <button
            onClick={handleLogout}
            className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm text-klyp-pale hover:bg-klyp-navy-light/50 hover:text-white transition-colors"
          >
            <LogOut className="h-4 w-4 flex-shrink-0" />
            Cerrar sesión
          </button>
        </div>
      </aside>
    </>
  );
}
