"use client";

import { useAuthStore } from "@/stores/auth-store";

export default function DashboardPage() {
  const user = useAuthStore((s) => s.user);

  return (
    <div>
      <h1 className="text-2xl font-bold text-klyp-navy font-display">
        Bienvenido{user?.name ? `, ${user.name}` : ""}
      </h1>
      <p className="mt-1 text-sm text-klyp-gray">
        Plan actual: <span className="font-medium">{user?.plan?.name ?? "Free"}</span>
      </p>
    </div>
  );
}
