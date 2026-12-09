import { useState } from "react";
import { Link } from "@tanstack/react-router";
import { Clock, History, Repeat, Users } from "lucide-react";
import { range } from "@/lib/time";
import { Button } from "@/components/ui/button";
import ChangeDialog from "./ChangeDialog";
import HistoryDialog from "./HistoryDialog";

const STATUS = {
  scheduled: ["Scheduled", "bg-secondary text-secondary-foreground"],
  attended: ["Attended", "bg-accent text-accent-foreground"],
  no_show: ["No-show", "bg-destructive/10 text-destructive"],
  cancelled: ["Cancelled", "bg-muted text-muted-foreground line-through"],
};

export default function AppointmentCard({ appointment: a, onChanged }) {
  const [mode, setMode] = useState(null);
  const [history, setHistory] = useState(false);
  const [label, tone] = STATUS[a.status] || STATUS.scheduled;
  const started = new Date(a.starts_at).getTime() <= Date.now();
  const ask = (next) => () => setMode(next);

  return (
    <li className="rounded-2xl border border-border/70 bg-card p-4" data-testid="appointment">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="flex items-center gap-1.5 text-[13px] font-medium">
            <Clock className="h-3.5 w-3.5 text-muted-foreground" strokeWidth={1.8} />
            {range(a.starts_at, a.ends_at)}
          </p>
          <Link
            to="/patients/$patientId"
            params={{ patientId: String(a.patient_id) }}
            className="mt-1 block font-display text-xl leading-tight hover:underline"
          >
            {a.patient_name}
          </Link>
        </div>
        <span className={`rounded-full px-2.5 py-1 text-[11px] font-medium ${tone}`}>{label}</span>
      </div>

      <p className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-[12px] text-muted-foreground">
        <span>{a.kind === "first" ? "First visit" : "Follow-up"}</span>
        {a.series_id && (
          <span className="inline-flex items-center gap-1"><Repeat className="h-3 w-3" /> Weekly series</span>
        )}
        {a.is_group && (
          <span className="inline-flex items-center gap-1"><Users className="h-3 w-3" /> Group session</span>
        )}
        {a.after_hours && a.status === "scheduled" && <span>Ends after your finishing time</span>}
      </p>
      {a.is_group && a.group_note && <p className="mt-1 text-[12.5px]">Group: {a.group_note}</p>}
      {a.last_reason && a.status !== "scheduled" && (
        <p className="mt-1 text-[12.5px] text-muted-foreground">Reason: {a.last_reason}</p>
      )}

      <div className="mt-3 flex flex-wrap gap-2">
        {a.status === "scheduled" && started && (
          <>
            <Button size="sm" onClick={ask("attended")}>Attended</Button>
            <Button size="sm" variant="outline" onClick={ask("no_show")}>No-show</Button>
          </>
        )}
        {a.status === "scheduled" && (
          <>
            <Button size="sm" variant="outline" onClick={ask("move")}>Move</Button>
            <Button size="sm" variant="ghost" onClick={ask("cancel")}>Cancel</Button>
          </>
        )}
        {a.status === "attended" && <Button size="sm" variant="outline" onClick={ask("no_show")}>Change to no-show</Button>}
        {a.status === "no_show" && <Button size="sm" variant="outline" onClick={ask("attended")}>Change to attended</Button>}
        {(a.status === "attended" || a.status === "no_show") && (
          <Button size="sm" variant="ghost" onClick={ask("cancel")}>Cancel entry</Button>
        )}
        <Button size="sm" variant="ghost" onClick={() => setHistory(true)}>
          <History className="mr-1 h-3.5 w-3.5" /> History
        </Button>
      </div>

      <ChangeDialog appointment={a} mode={mode} open={mode !== null} onOpenChange={(o) => !o && setMode(null)} onDone={onChanged} />
      <HistoryDialog appointment={a} open={history} onOpenChange={setHistory} />
    </li>
  );
}
