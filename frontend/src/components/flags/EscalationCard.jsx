import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { supervisorApi } from "@/lib/clinicalApi";
import { formatDateTime } from "@/lib/patient";
import { EVENTS, REASONS } from "@/components/flags/flagText";

// A flag waiting for its supervisor. It shows a reference number and the flagged passage,
// not the patient's name or chart.
export default function EscalationCard({ flag, onChanged }) {
  const [detail, setDetail] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const decide = async (decision) => {
    if (!detail.trim()) {
      setError("Write your decision in a sentence first.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await supervisorApi.decide(flag.id, decision, detail.trim());
      toast.success(decision === "close" ? "Flag closed" : "Flag reopened for the clinician");
      onChanged();
    } catch (failure) {
      setError(failure?.message || "Could not record your decision.");
    } finally {
      setBusy(false);
    }
  };

  const notScreened = flag.cause === "failed";
  return (
    <article className={`surface overflow-hidden ${flag.overdue ? "border-destructive/60" : ""}`} aria-label={`Escalated flag ${flag.id}`}>
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border/60 px-5 py-3">
        <p className="text-[13px] font-semibold text-destructive">
          {flag.overdue ? "OVERDUE: waiting for your decision" : "Waiting for your decision"}
        </p>
        <p className="font-mono text-[11px] text-muted-foreground">
          {flag.patient_reference} · {flag.clinician_name}
        </p>
      </div>

      <div className="space-y-3 px-5 py-4">
        {notScreened ? (
          <p className="text-[13px]">
            The note was never screened, so there is no passage to show. Ask the clinician.
          </p>
        ) : (
          flag.passages.map((passage, index) => (
            <p key={index} className="whitespace-pre-line rounded-lg bg-muted/60 px-3 py-2 text-[12.5px] italic">
              “{passage}”
            </p>
          ))
        )}
        {!flag.list_approved && !notScreened && (
          <p className="text-[11px] text-muted-foreground">
            The term list is a placeholder and has not been approved by a clinician.
          </p>
        )}
        {flag.note_marked_wrong && (
          <p className="text-[12px] text-muted-foreground">The clinician marked this note as wrong.</p>
        )}

        <Textarea
          value={detail}
          onChange={(event) => setDetail(event.target.value)}
          maxLength={1000}
          aria-label="Your decision"
          placeholder="Your decision, in a sentence. For example: spoke to the clinician, patient seen today."
        />
        <div className="flex flex-wrap gap-2">
          <Button size="sm" disabled={busy} onClick={() => decide("close")}>
            Close flag
          </Button>
          <Button size="sm" variant="outline" disabled={busy} onClick={() => decide("reopen")}>
            Reopen for the clinician
          </Button>
        </div>
        {error && (
          <p role="alert" className="text-[12.5px] text-destructive">
            {error}
          </p>
        )}
      </div>

      <ol className="divide-y divide-border/40 border-t border-border/60">
        {flag.events.map((entry, index) => (
          <li key={index} className="px-5 py-2 text-[11.5px]">
            <span className="font-medium">{EVENTS[entry.event] ?? entry.event}</span>
            <span className="text-muted-foreground">
              {" "}
              · {entry.actor_name} · {formatDateTime(entry.created_at)}
            </span>
            {(entry.reason || entry.detail) && (
              <p className="mt-0.5 text-muted-foreground">
                {entry.reason ? `${REASONS[entry.reason]}. ` : ""}
                {entry.detail}
              </p>
            )}
          </li>
        ))}
      </ol>
    </article>
  );
}
