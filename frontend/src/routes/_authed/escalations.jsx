import { createFileRoute } from "@tanstack/react-router";
import EscalationCard from "@/components/flags/EscalationCard";
import { useFlags } from "@/lib/FlagsContext";
import { useAuth } from "@/lib/AuthContext";

export const Route = createFileRoute("/_authed/escalations")({
  head: () => ({ meta: [{ title: "Escalations · Nafsi Engine" }] }),
  component: EscalationsPage,
});

function EscalationsPage() {
  const { user } = useAuth();
  const { escalations, loaded, error, refresh } = useFlags();

  if (user?.role !== "supervisor") {
    return (
      <p className="rounded-2xl border border-dashed border-border px-6 py-16 text-center text-[13px] text-muted-foreground">
        This page is for supervising clinicians.
      </p>
    );
  }
  return (
    <div>
      <header className="border-b border-border/60 pb-6">
        <p className="eyebrow">Supervision</p>
        <h1 className="mt-3 font-display text-[2.4rem] leading-tight tracking-tight">Escalations</h1>
        <p className="mt-2 max-w-lg text-[13px] leading-relaxed text-muted-foreground">
          Flags your clinicians ignored or left unanswered. You see a reference number and the
          flagged passage, not the chart. A flag stays here until you close it or reopen it for the
          clinician.
        </p>
      </header>
      <div className="mt-6 space-y-4">
        {!loaded && <div className="h-24 rounded-2xl bg-muted/40" />}
        {loaded && !error && escalations.length === 0 && (
          <p className="rounded-2xl border border-dashed border-border px-6 py-12 text-center text-[13px] text-muted-foreground">
            Nothing is waiting for your decision.
          </p>
        )}
        {escalations.map((flag) => (
          <EscalationCard key={flag.id} flag={flag} onChanged={refresh} />
        ))}
      </div>
    </div>
  );
}
