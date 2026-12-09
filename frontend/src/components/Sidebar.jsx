import { Link, useRouterState } from "@tanstack/react-router";
import { AlertTriangle, CalendarDays, Users, LogOut, ShieldCheck } from "lucide-react";
import { useFlags } from "@/lib/FlagsContext";
import Brand from "@/components/Brand";
import NafsiLogo from "@/components/NafsiLogo";
import { useAuth } from "@/lib/AuthContext";
import { cn } from "@/lib/utils";
import { initials } from "@/lib/patient";

const NAV = [
  { to: "/patients", label: "Patients", icon: Users },
  { to: "/diary", label: "Diary", icon: CalendarDays },
  { to: "/flags", label: "Urgent flags", icon: AlertTriangle },
  { to: "/escalations", label: "Escalations", icon: ShieldCheck, supervisorOnly: true },
];

export default function Sidebar({ onNavigate, compact = false }) {
  const { user, logout } = useAuth();
  const { waiting, escalations } = useFlags();
  const pathname = useRouterState({ select: (s) => s.location.pathname });
  const count = (item) =>
    item.to === "/flags" ? waiting.length : item.to === "/escalations" ? escalations.length : 0;
  const signOut = () =>
    logout().catch(() => window.alert("Sign-out failed. You are still signed in. Try again."));

  return (
    <div
      className={cn(
        "flex h-full flex-col bg-sidebar py-6 transition-[padding] duration-300 ease-out",
        compact ? "px-2" : "px-4",
      )}
    >
      <Link
        to="/patients"
        onClick={onNavigate}
        aria-label="Patients"
        className={cn("flex items-center", compact ? "justify-center" : "px-2")}
      >
        {compact ? <NafsiLogo className="h-9 w-9" /> : <Brand />}
      </Link>

      <nav className="mt-9 flex flex-col gap-1">
        {!compact && <p className="eyebrow px-3 pb-2">Workspace</p>}
        {NAV.filter((item) => !item.supervisorOnly || user?.role === "supervisor").map((item) => {
          const active = pathname.startsWith(item.to);
          const Icon = item.icon;
          return (
            <Link
              key={item.to}
              to={item.to}
              onClick={onNavigate}
              title={compact ? item.label : undefined}
              aria-label={item.label}
              className={cn(
                "flex items-center rounded-xl text-sm transition-colors",
                compact ? "justify-center p-2.5" : "gap-3 px-3 py-2.5",
                active
                  ? "bg-card font-medium text-foreground shadow-[0_1px_2px_rgba(23,42,44,0.05)]"
                  : "text-muted-foreground hover:bg-card/60 hover:text-foreground",
              )}
            >
              <Icon
                className={cn("h-4 w-4 shrink-0", active ? "text-primary" : "text-muted-foreground")}
                strokeWidth={1.8}
              />
              {!compact && <span className="whitespace-nowrap">{item.label}</span>}
              {count(item) > 0 && (
                <span className="ml-auto rounded-full bg-destructive px-2 py-0.5 text-[10.5px] font-semibold text-destructive-foreground">
                  {count(item)}
                </span>
              )}
            </Link>
          );
        })}
      </nav>

      <div className="mt-auto space-y-4">
        {compact ? (
          <div className="flex flex-col items-center gap-2.5 border-t border-sidebar-border pt-4">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-accent text-[11px] font-semibold text-accent-foreground">
              {initials(user?.full_name || user?.email)}
            </span>
            <button
              type="button"
              onClick={signOut}
              aria-label="Sign out"
              title="Sign out"
              className="rounded-lg p-1.5 text-muted-foreground transition-colors hover:bg-card hover:text-foreground"
            >
              <LogOut className="h-4 w-4" strokeWidth={1.8} />
            </button>
          </div>
        ) : (
          <>
            <div className="rounded-xl border border-border/70 bg-card/70 px-3 py-3">
              <div className="flex items-center gap-2 text-[11px] font-medium text-muted-foreground">
                <ShieldCheck className="h-3.5 w-3.5 text-primary" strokeWidth={1.8} />
                Prototype
              </div>
              <p className="mt-1.5 text-[11px] leading-relaxed text-muted-foreground/80">
                Synthetic data only. Patients and session notes are kept by the backend, per clinician. Documents and questions are still stored in this browser.
              </p>
            </div>

            <div className="flex items-center gap-3 border-t border-sidebar-border pt-4">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-accent text-[11px] font-semibold text-accent-foreground">
                {initials(user?.full_name || user?.email)}
              </span>
              <div className="min-w-0 flex-1">
                <p className="truncate text-[13px] font-medium leading-tight">{user?.full_name || "Clinician"}</p>
                <p className="truncate text-[11px] leading-tight text-muted-foreground">{user?.email}</p>
              </div>
              <button
                type="button"
                onClick={signOut}
                aria-label="Sign out"
                className="rounded-lg p-1.5 text-muted-foreground transition-colors hover:bg-card hover:text-foreground"
              >
                <LogOut className="h-4 w-4" strokeWidth={1.8} />
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}