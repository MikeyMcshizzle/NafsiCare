# Status

## Done
- Diary: book appointments (one-off, weekly repeats, group sessions with an explanation), move, cancel,
  mark attended or no-show. Changes are added to a history, never overwritten. Overlaps are refused
  unless it is a group session. Day and week views, today's sessions on the patient list, next
  appointment on the chart. Times are Nairobi time.
- Combined repository; frontend builds.
- Password sign-in checked by the backend, with admin-created accounts.
- Landing page at `/`; patient list at `/patients`.

- Injection tests, a check that fails on SQL built from variable text, and `docs/SECURITY.md`.
- Audit log: sign-ins, chart and note access, note and flag actions, supervisor views, denied
  attempts and admin changes. Append-only, hash-chained, no note text. Read it with
  `python -m app.manage show-log`, check it with `verify-log`, and copy `log-head` somewhere
  outside the server now and then. If the log cannot be written, the action is refused.
- Screens: urgent banner on every page, Urgent flags page (acknowledge, ignore with a reason,
  record a late action). The banner checks every 10 seconds; checking is not counted as activity.
- Screens: supervisors get an Escalations page (close or reopen, reference number and passage only)
  and a banner; clinicians set their end of working day on the Urgent flags page.
- Screens: create patients, save notes, see risk-screen results, mark a wrong note.
- Backend database for patients and notes, owned by one clinician; supervisor roles.
- A note's author can mark it as wrong, with a reason. The note stays; the mark is permanent.

- Risk term screen runs when a note is saved. It uses **placeholder test terms only**;
  no clinician-approved list is installed, so it detects no real risk language.

- A matched note, or one whose screen failed, raises a flag. Clinicians acknowledge it or ignore it with a reason; ignored
  flags go to the supervisor. Backend only.
- A supervisor who has not decided gets reminders every 5 minutes and the flag is overdue after 30.
  A reopened flag cannot be ignored again. A supervisor with clinicians cannot be disabled.
- Unanswered flags get reminders, then escalate at 240 seconds. End-of-day summary of ignored
  flags. Alerts are saved only; nothing reaches a phone or screen. Run one server process.
- See `REVIEW.md` before any launch.

## Not done
- Patients and session notes use the backend. Documents, history questions and the
  differential still use browser localStorage and cannot see backend notes. No patient editing.
- No MFA, general audit log, push or SMS notifications. The database is not encrypted.
- Supervisors cannot read patient records.

## Next
1. Step C, slice C1 (findings store and checklist evaluators). See the step C design document.
2. Install the clinician-approved term list (English, Kiswahili, Sheng) and test it.
3. Web push, later SMS.

## Rules still to be built
- Marked notes are left out of diagnostic suggestions (when suggestions use stored notes).

## Undecided
- Correction when the author is unavailable, and erasure of details saved to the wrong patient.
- When the patient and note screens switch to the backend.
