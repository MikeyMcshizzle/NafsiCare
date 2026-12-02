import { useEffect, useState } from "react";
import { Link } from "@tanstack/react-router";
import { AlertTriangle } from "lucide-react";
import { useFlags } from "@/lib/FlagsContext";
import { waitingSince } from "@/lib/clinicalApi";

function minutes(since) {
  const seconds = Math.max(0, Math.floor((Date.now() - since) / 1000));
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

// Shown on every screen. A failed check is shown too: silence must never look like safety.
export default function UrgentBanner() {
  const { waiting, escalations, error } = useFlags();
  const [, tick] = useState(0);

  useEffect(() => {
    if (!waiting.length) return undefined;
    const timer = setInterval(() => tick((n) => n + 1), 1000);
    return () => clearInterval(timer);
  }, [waiting.length]);

  const oldest = waiting.map(waitingSince).filter(Boolean).sort((a, b) => a - b)[0];
  return (
    <div className="space-y-2">
      {escalations.length > 0 && (
        <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-destructive/60 bg-destructive/10 px-4 py-3">
          <p className="flex items-center gap-2 text-[13.5px] font-medium text-destructive">
            <AlertTriangle className="h-4 w-4 shrink-0" />
            {escalations.length === 1
              ? "1 escalated flag needs your decision."
              : `${escalations.length} escalated flags need your decision.`}
            {escalations.some((flag) => flag.overdue) && " Some are overdue."}
          </p>
          <Link
            to="/escalations"
            className="rounded-lg bg-destructive px-3 py-1.5 text-[12.5px] font-medium text-destructive-foreground"
          >
            Review now
          </Link>
        </div>
      )}
      {error && (
        <p role="alert" className="rounded-xl border border-destructive/50 px-4 py-3 text-[13px] text-destructive">
          Cannot check for urgent flags right now, so one may be waiting that you cannot see. {error}
        </p>
      )}
      {waiting.length > 0 && (
        <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-destructive/60 bg-destructive/10 px-4 py-3">
          <p className="flex items-center gap-2 text-[13.5px] font-medium text-destructive">
            <AlertTriangle className="h-4 w-4 shrink-0" />
            {waiting.length === 1
              ? "1 urgent flag needs your response."
              : `${waiting.length} urgent flags need your response.`}
            {oldest && (
              <span className="font-mono text-[12px] font-normal">Waiting {minutes(oldest)}</span>
            )}
          </p>
          <Link
            to="/flags"
            className="rounded-lg bg-destructive px-3 py-1.5 text-[12.5px] font-medium text-destructive-foreground"
          >
            Respond now
          </Link>
        </div>
      )}
    </div>
  );
}
