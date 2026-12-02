import { useState } from "react";
import { Link } from "@tanstack/react-router";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { flagsApi, needsResponse, wasReopened } from "@/lib/clinicalApi";
import { formatDateTime } from "@/lib/patient";
import { EVENTS, REASONS } from "@/components/flags/flagText";

const STATUS = {
  open: "Waiting for you",
  escalation_failed: "Escalation failed: no supervisor available",
  escalated: "With your supervisor",
  closed: "Closed",
};

export default function FlagCard({ flag, onChanged }) {
  const [mode, setMode] = useState(null);
  const [action, setAction] = useState("");
  const [reason, setReason] = useState("already_managed");
  const [detail, setDetail] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const waiting = needsResponse(flag);
  const withSupervisor = flag.status === "escalated";
  const notScreened = flag.cause === "failed";
  const reopened = wasReopened(flag);

  const send = async (event, call, text) => {
    event.preventDefault();
    if (!text.trim()) {
      setError("This is required.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await call();
      toast.success(withSupervisor ? "Action recorded" : "Response recorded");
      setMode(null);
      setAction("");
      setDetail("");
      onChanged();
    } catch (failure) {
      setError(failure?.message || "Could not record your response.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <article className="surface overflow-hidden" aria-label={`Flag ${flag.id}`}>
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border/60 px-5 py-3">
        <p className={waiting ? "text-[13px] font-semibold text-destructive" : "text-[13px] font-medium"}>
          {STATUS[flag.status]}
        </p>
        <p className="font-mono text-[11px] text-muted-foreground">{flag.patient_reference}</p>
      </div>

      <div className="space-y-3 px-5 py-4">
        {notScreened ? (
          <p className="text-[13px]">This note could not be screened. Read it for risk yourself.</p>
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
          <p className="text-[12px] text-muted-foreground">
            This note was marked as wrong. The flag stays open until you respond.
          </p>
        )}
        {flag.patient_id && (
          <Link
            to="/patients/$patientId"
            params={{ patientId: String(flag.patient_id) }}
            hash={`note-${flag.note_id}`}
            className="inline-block text-[12.5px] font-medium text-primary underline-offset-2 hover:underline"
          >
            Open the note
          </Link>
        )}

        {withSupervisor && (
          <p
            role={flag.overdue ? "alert" : undefined}
            className={
              flag.overdue
                ? "rounded-lg border border-destructive/50 px-3 py-2 text-[12.5px] font-medium text-destructive"
                : "text-[12.5px] text-muted-foreground"
            }
          >
            {flag.overdue
              ? "Your supervisor has not responded yet. Consider acting yourself and recording it below. "
              : "This flag has gone to your supervisor, and only they can close it. "}
            You can still record what you did.
          </p>
        )}
        {waiting && reopened && (
          <p className="text-[12.5px] text-muted-foreground">
            A supervisor reopened this flag, so it cannot be ignored again. Acknowledge it and
            record what you did.
          </p>
        )}

        {(waiting || withSupervisor) && mode === null && (
          <div className="flex flex-wrap gap-2 pt-1">
            <Button size="sm" onClick={() => setMode("act")}>
              {withSupervisor ? "Record what I did" : "Acknowledge and record action"}
            </Button>
            {waiting && !reopened && (
              <Button size="sm" variant="outline" onClick={() => setMode("ignore")}>
                Ignore with a reason
              </Button>
            )}
          </div>
        )}

        {mode === "act" && (
          <form onSubmit={(e) => send(e, () => flagsApi.acknowledge(flag.id, action.trim()), action)} className="space-y-2">
            <Textarea
              value={action}
              onChange={(e) => setAction(e.target.value)}
              maxLength={1000}
              aria-label="What did you do?"
              placeholder="What did you do? For example: called the patient, reviewed the safety plan."
              autoFocus
            />
            <Buttons busy={busy} cancel={() => setMode(null)} label="Save action" />
          </form>
        )}

        {mode === "ignore" && (
          <form onSubmit={(e) => send(e, () => flagsApi.ignore(flag.id, reason, detail.trim()), detail)} className="space-y-2">
            <p className="text-[12px] text-muted-foreground">
              Ignoring sends this flag to your supervisor at once, with your reason.
            </p>
            <Select value={reason} onValueChange={setReason}>
              <SelectTrigger aria-label="Reason">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {Object.entries(REASONS)
                  .filter(([value]) => !(notScreened && value === "false_match"))
                  .map(([value, label]) => (
                    <SelectItem key={value} value={value}>
                      {label}
                    </SelectItem>
                  ))}
              </SelectContent>
            </Select>
            <Textarea
              value={detail}
              onChange={(e) => setDetail(e.target.value)}
              maxLength={500}
              aria-label="Explain your reason"
              placeholder="Explain your reason in a sentence."
              autoFocus
            />
            <Buttons busy={busy} cancel={() => setMode(null)} label="Ignore and send to supervisor" />
          </form>
        )}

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

function Buttons({ busy, cancel, label }) {
  return (
    <div className="flex gap-2">
      <Button type="submit" size="sm" disabled={busy}>
        {busy ? "Saving…" : label}
      </Button>
      <Button type="button" size="sm" variant="ghost" onClick={cancel} disabled={busy}>
        Cancel
      </Button>
    </div>
  );
}
