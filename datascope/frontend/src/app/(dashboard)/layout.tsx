import { UpgradeModal } from "@/components/shared/upgrade-modal";
import { DashboardSidebar } from "@/components/shared/dashboard-sidebar";
import { OnboardingChecklist } from "@/components/shared/onboarding-checklist";

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="flex min-h-screen bg-klyp-pale">
      <DashboardSidebar />
      <main className="flex-1 overflow-auto p-6 md:p-8">{children}</main>
      <UpgradeModal />
      <OnboardingChecklist />
    </div>
  );
}
