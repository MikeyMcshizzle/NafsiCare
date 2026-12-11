# Checklist engine (slice C1)

No AI. Findings in, same answer out. The engine never diagnoses; it shows what the clinician's
own recorded findings do and do not cover.

## Findings
A finding is a small dated fact: `label`, `presence` (present, absent, uncertain), `subject`
(client, other), `timing` (current, past, hypothetical), optional period dates, and a `quote`
that must appear word for word in the note. Findings cannot be changed or deleted. A clinician
rejects one with a reason; the finding stays. Findings from a note marked wrong stop counting.
Only labels used by a checklist are accepted.

## Checklist files (`backend/app/engine/checklists/*.json`)
Fields: `id`, `title`, `framework` (dsm or icd), `diagnosis`, `version`, `placeholder`,
`icd11_code` (a code only), `min_met`, `duration_days`, `criteria` (`id`, `label`,
`finding_labels`, `essential`), `rule_outs`. Wording is the consulting psychologist's own.

Approval: a sibling `<name>.approval.json` with `approved_by`, `approved_on`, `sha256` of the
checklist file. Any edit to the file removes the approval. Check with
`python -m app.manage check-checklists`.

## Rules
Only active, client-about, current findings count. Per criterion, the latest settled
(present/absent) finding by session date wins; present and absent on that date is "conflicting";
"uncertain" never settles; nothing recorded is "unknown", never "absent". Threshold is
reached / undetermined / not_reached with a list of what is missing. No scores or percentages.

## Question bank and ledger (slice C2)
Bank files: `backend/app/engine/questions/*.json` with `id`, `title`, `version`, `placeholder`,
`questions` (`id`, `text`, `category` safety|diagnostic|reflection, `trigger`). Triggers:
`always`, `criterion_unknown`, `criterion_conflict` (checklist + criterion), `duration_unknown`
(checklist). Approval works as for checklists. Check with `python -m app.manage check-questions`.

The software never writes a question; it only decides when one applies. Each change to a question
is a new row. States: raised, asked, parked, resumed (open); answered, not_relevant, dropped
(final). Not asking in a session changes nothing; the question stays and its age shows.
A diagnostic or reflection question linked to a criterion closes itself when later findings settle it.
Safety questions never self-close and cannot be parked or dropped.
`GET /patients/{id}/next-session` returns at most 7 (default 6), ordered safety, diagnostic,
reflection, oldest first. Parked questions return on their revisit date.
