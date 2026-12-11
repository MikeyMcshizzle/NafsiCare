import { Link } from "@tanstack/react-router";
import { AlertTriangle } from "lucide-react";
import { formatDate } from "@/lib/patient";
import {
  FRAMEWORK, PRESENCE, STATUS, SUBJECT, THRESHOLD, TIMING,
  coverageText, durationText, missingText, notCounted,
} from "@/lib/engine";

function Approval({ result }) {
  if (result.checklist.placeholder) {
    return (
      <p className="flex items-center gap-1.5 rounded-lg border border-amber-500/40 bg-amber-500/10 px-2.5 py-1.5 text-[11.5px] font-medium">
        <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
        TEST CONTENT ONLY. Invented, not clinical, not approved.
      </p>
    );
  }
  if (!result.approved) {
    return (
      <p className="flex items-center gap-1.5 rounded-lg border border-amber-500/40 bg-amber-500/10 px-2.5 py-1.5 text-[11.5px] font-medium">
        <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
        Not approved by a clinician. Do not rely on it.
      </p>
    );
  }
  return <p className="text-[11.5px] text-muted-foreground">Approved by {result.checklist.approved_by}.</p>;
}

function FindingLine({ finding, patientId, onReject }) {
  const reason = notCounted(finding);
  return (
    <li className={reason ? "opacity-70" : ""}>
      <p className="font-mono text-[10.5px] text-muted-foreground">
        {formatDate(finding.session_date)} · {PRESENCE[finding.presence]} · {SUBJECT[finding.subject]} · {TIMING[finding.timing]}
      </p>
      <p className={`text-[12px] italic ${finding.rejected ? "line-through" : ""}`}>“{finding.quote}”</p>
      <p className="mt-0.5 flex flex-wrap items-center gap-x-3 text-[11px] text-muted-foreground">
        {reason && <span>Not counted. {reason}</span>}
        <Link to="/patients/$patientId" params={{ patientId }} hash={`note-${finding.note_id}`} className="underline underline-offset-2">
          Open the note
        </Link>
        {!finding.rejected && (
          <button type="button" onClick={() => onReject(finding)} className="underline underline-offset-2">
            Reject
          </button>
        )}
      </p>
    </li>
  );
}

function Criterion({ criterion, byId, patientId, onReject }) {
  const mine = criterion.finding_ids.map((id) => byId.get(id)).filter(Boolean);
  return (
    <li className="px-4 py-3">
      <div className="flex items-start justify-between gap-3">
        <p className="text-[12.5px] font-medium">
          {criterion.label}
          {criterion.essential && <span className="ml-2 text-[10.5px] font-normal uppercase tracking-[0.1em] text-muted-foreground">essential</span>}
        </p>
        <span
          data-status={criterion.status}
          className="shrink-0 rounded-md border border-border/70 px-2 py-0.5 text-[11px] font-medium"
        >
          {STATUS[criterion.status]}
        </span>
      </div>
      <p className="mt-0.5 text-[11px] text-muted-foreground">{criterion.reason}</p>
      {mine.length > 0 && (
        <ul className="mt-2 space-y-2 border-l border-border/70 pl-3">
          {mine.map((finding) => (
            <FindingLine key={finding.id} finding={finding} patientId={patientId} onReject={onReject} />
          ))}
        </ul>
      )}
    </li>
  );
}

// One checklist, evaluated. It shows what the recorded findings cover. It is not a diagnosis.
export default function ChecklistCard({ result, findings, patientId, onReject }) {
  const { checklist } = result;
  const asked = result.missing.map((item) => missingText(item, result.criteria)).filter(Boolean);
  return (
    <section className="surface overflow-hidden" aria-label={checklist.title}>
      <div className="space-y-2 border-b border-border/60 px-4 py-4">
        <p className="eyebrow">{FRAMEWORK[checklist.framework]}</p>
        <h3 className="text-[13.5px] font-medium tracking-tight">{checklist.title}</h3>
        <p className="font-mono text-[10.5px] text-muted-foreground">version {checklist.version}</p>
        <Approval result={result} />
        <p className="text-[12.5px] font-medium">{THRESHOLD[result.threshold]}</p>
        <p className="text-[11.5px] text-muted-foreground">{coverageText(result.coverage)}</p>
        <p className="text-[11.5px] text-muted-foreground">{durationText(result.duration)}</p>
      </div>
      <ul className="divide-y divide-border/50">
        {result.criteria.map((criterion) => (
          <Criterion key={criterion.id} criterion={criterion} byId={findings} patientId={patientId} onReject={onReject} />
        ))}
      </ul>
      {asked.length > 0 && (
        <div className="border-t border-border/60 px-4 py-3">
          <p className="eyebrow">What to ask next</p>
          <ul className="mt-1.5 list-disc space-y-1 pl-4 text-[12px]">
            {asked.map((text) => <li key={text}>{text}</li>)}
          </ul>
        </div>
      )}
      {result.rule_outs.length > 0 && (
        <div className="border-t border-border/60 px-4 py-3">
          <p className="eyebrow">Consider ruling out</p>
          <ul className="mt-1.5 list-disc space-y-1 pl-4 text-[12px]">
            {result.rule_outs.map((text) => <li key={text}>{text}</li>)}
          </ul>
        </div>
      )}
    </section>
  );
}
