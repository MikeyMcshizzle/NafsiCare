import { createFileRoute } from "@tanstack/react-router";
import FlagCard from "@/components/flags/FlagCard";
import WorkingHours from "@/components/flags/WorkingHours";
import { useFlags } from "@/lib/FlagsContext";
import { needsResponse } from "@/lib/clinicalApi";

export const Route = createFileRoute("/_authed/flags")({
  head: () => ({ meta: [{ title: "Urgent flags · Nafsi Engine" }] }),
  component: FlagsPage,
});

function FlagsPage() {
  const { flags, loaded, error, refresh } = useFlags();
  const waiting = flags.filter(needsResponse).length;
  return (
    <div>
      <header className="border-b border-border/60 pb-6">
        <p className="eyebrow">Safety</p>
        <h1 className="mt-3 font-display text-[2.4rem] leading-tight tracking-tight">Urgent flags</h1>
        <p className="mt-2 max-w-lg text-[13px] leading-relaxed text-muted-foreground">
          A flag is raised when a note contains language on the risk list, or when a note could not
          be screened. Acknowledge it and record what you did, or ignore it with a reason that goes
          to your supervisor. Not seeing a flag here does not mean a person is safe.
        </p>
      </header>

      <div className="mt-6">
        <WorkingHours />
      </div>

      <div className="mt-6 space-y-4">
        {!loaded && <div className="h-24 rounded-2xl bg-muted/40" />}
        {loaded && !error && flags.length === 0 && (
          <p className="rounded-2xl border border-dashed border-border px-6 py-12 text-center text-[13px] text-muted-foreground">
            No flags. Flags appear here when a saved note matches the risk list.
          </p>
        )}
        {flags.map((flag) => (
          <FlagCard key={flag.id} flag={flag} onChanged={refresh} />
        ))}
        {waiting > 0 && <p className="sr-only">{waiting} flags waiting</p>}
      </div>
    </div>
  );
}
