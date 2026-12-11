// Plain helpers for the differential screens. No decisions are made here; the backend decides
// what is met, not met, unknown or conflicting.

export const STATUS = { met: "Met", not_met: "Not met", unknown: "Unknown", conflicting: "Conflicting" };
export const THRESHOLD = {
  reached: "Checklist threshold reached",
  undetermined: "Not yet determined",
  not_reached: "Checklist threshold not reached",
};
export const FRAMEWORK = { dsm: "DSM-style checklist", icd: "ICD-style checklist" };
export const PRESENCE = { present: "Present", absent: "Absent", uncertain: "Uncertain" };
export const SUBJECT = { client: "About the client", other: "About someone else" };
export const TIMING = { current: "Current", past: "In the past", hypothetical: "Hypothetical" };

// Every label a finding may use, with the criterion it belongs to, in checklist order.
export function labelOptions(differential) {
  const seen = new Set();
  const options = [];
  for (const group of differential?.diagnoses ?? []) {
    for (const result of group.results) {
      for (const criterion of result.criteria) {
        for (const label of criterion.finding_labels ?? []) {
          if (seen.has(label)) continue;
          seen.add(label);
          options.push({ label, text: `${criterion.label} (${result.checklist.title})` });
        }
      }
    }
  }
  return options;
}

// The server is the judge. This only saves a round trip for an obvious mistake.
export function quoteInNote(quote, content) {
  const q = (quote ?? "").normalize("NFC");
  return q.length > 0 && (content ?? "").normalize("NFC").includes(q);
}

export function coverageText(coverage) {
  return `${coverage.met} met · ${coverage.not_met} not met · ${coverage.unknown} unknown · ${coverage.conflicting} conflicting. ${coverage.needed} of ${coverage.total} needed.`;
}

export function durationText(duration) {
  if (duration.status === "not_required") return "No minimum duration on this checklist.";
  if (duration.status === "unknown") return `Needs ${duration.needed_days} days. Not enough recorded to tell how long.`;
  const verdict = duration.status === "met" ? "long enough" : "not long enough yet";
  return `Needs ${duration.needed_days} days. Recorded span is ${duration.days} days (${verdict}).`;
}

// Plain sentences for "what to ask next".
export function missingText(item, criteria) {
  const label = criteria.find((c) => c.id === item.criterion)?.label ?? "";
  if (item.kind === "unknown") return `Nothing is recorded about: ${label}.`;
  if (item.kind === "conflict") return `Findings disagree on the same date: ${label}.`;
  if (item.kind === "essential") return `An essential item is not met: ${label}.`;
  if (item.kind === "duration") return "How long this has lasted is not established.";
  return "";
}

// Why a finding is shown but does not count towards a checklist.
export function notCounted(finding) {
  if (finding.rejected) return `Rejected: ${finding.reject_reason}`;
  if (finding.note_marked_wrong) return "Its note was marked wrong.";
  if (finding.subject !== "client") return "About someone else.";
  if (finding.timing !== "current") return finding.timing === "past" ? "About the past." : "Hypothetical.";
  return null;
}

export function indexById(findings) {
  return new Map(findings.map((f) => [f.id, f]));
}
