import { useState } from "react";
import { Outlet } from "@tanstack/react-router";
import { Menu, X } from "lucide-react";
import Brand from "@/components/Brand";
import Sidebar from "@/components/Sidebar";
import { WorkspaceChromeProvider, useWorkspaceChrome } from "@/lib/WorkspaceChrome";
import UrgentBanner from "@/components/flags/UrgentBanner";
import { FlagsProvider } from "@/lib/FlagsContext";
import { cn } from "@/lib/utils";

export default function AppShell() {
  return (
    <WorkspaceChromeProvider>
      <FlagsProvider>
        <AppShellFrame />
      </FlagsProvider>
    </WorkspaceChromeProvider>
  );
}

function AppShellFrame() {
  const { compact } = useWorkspaceChrome();
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="min-h-screen bg-background">
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-30 hidden overflow-hidden border-r border-sidebar-border transition-[width] duration-300 ease-out lg:block",
          compact ? "w-[72px]" : "w-[258px]",
        )}
      >
        <Sidebar compact={compact} />
      </aside>

      <header className="sticky top-0 z-20 flex items-center justify-between border-b border-border/70 bg-background/90 px-5 py-3.5 backdrop-blur-md lg:hidden">
        <Brand size="sm" />
        <button
          type="button"
          onClick={() => setMobileOpen(true)}
          aria-label="Open menu"
          className="rounded-lg border border-border/70 p-2 text-muted-foreground"
        >
          <Menu className="h-4 w-4" />
        </button>
      </header>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <button
            type="button"
            aria-label="Close menu"
            onClick={() => setMobileOpen(false)}
            className="absolute inset-0 bg-foreground/25 backdrop-blur-sm"
          />
          <div className="absolute inset-y-0 left-0 w-[278px] border-r border-sidebar-border shadow-2xl">
            <Sidebar onNavigate={() => setMobileOpen(false)} />
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              aria-label="Close menu"
              className="absolute right-3 top-3 rounded-lg p-1.5 text-muted-foreground hover:bg-card"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}

      <main
        className={cn(
          "transition-[padding] duration-300 ease-out",
          compact ? "lg:pl-[72px]" : "lg:pl-[258px]",
        )}
      >
        <div className="mx-auto w-full max-w-[1120px] px-5 pb-24 pt-8 sm:px-8 lg:px-12 lg:pt-14">
          <div className="sticky top-14 z-10 mb-4 empty:hidden lg:top-4">
            <UrgentBanner />
          </div>
          <Outlet />
        </div>
      </main>
    </div>
  );
}