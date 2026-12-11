# Review before launch

Owner: Michael. Review deferred on 2026-12-01 to save tokens. **No launch and no real patient
data until every item is checked, fixed or accepted in writing.** This list does not replace
the release gates in `AGENTS.md`. Add to it with every change.

## Code not independently reviewed
The author of this code also wrote its tests.

- [ ] Patients, notes, roles, supervisor assignment (`clinical/store.py`, `routes/patients.py`)
- [ ] Marking a wrong note
- [ ] Risk screen and term-list approval (`safety/screen.py`)
- [ ] Flags, responses, escalation, log (`clinical/flags.py`, `routes/flags.py`)
- [ ] Upgrading an existing database, including flags created for older matches

## Safety gaps
- [ ] Only placeholder terms installed; psychologist's list and examples still to be tested and approved
- [ ] Flags from an unapproved list behave like any other (only labelled)
- [ ] A broken term list flags every new note; no one responsible for the system is told
- [ ] A supervisor receiving a failed-screen flag sees no note text to judge it by
- [ ] Failed-screen notes are not screened again after the list is repaired
- [ ] Reminder timer code (`clinical/alerts.py`, `routes/alerts.py`) not independently reviewed
- [ ] Is 240 seconds before escalation realistic during a session? Ask the psychologist
- [ ] Nothing runs while the server is off; after a restart overdue flags escalate without reminders
- [ ] A stopped or failing timer is only written to the server log
- [ ] One server process only; no test of running the timer under real load
- [ ] Alerts cannot be marked as read, and nothing delivers them yet
- [ ] End of day is one time every day; no days off, leave or shifts past midnight
- [ ] `escalation_failed` is only visible to the clinician; no one else is told
- [ ] A disabled clinician's flags escalate by silence, and are stuck if no supervisor is usable
- [ ] No covering clinician when the assigned one is unavailable

## Step A (supervisor silence, disabled supervisors, reopen loop)
- [ ] New code (`clinical/alerts.py` supervisor reminders and `migrate()`, `auth/store.py`, `routes/flags.py`) not independently reviewed
- [ ] Supervisor reminders every 5 minutes and "overdue" at 30 minutes are my guesses; the psychologist should set them
- [ ] An overdue flag still goes nowhere further; there is no one above the supervisor
- [ ] A supervisor who stays silent is only shown as overdue, on screen, to those who have the app open
- [ ] After a long outage a supervisor gets one reminder, not the missed ones
- [ ] `migrate()` rebuilds the alerts table in an existing database: back it up first, and check it on a copy
- [ ] A disabled clinician with open flags is not prevented; their flags escalate by silence

## Step B (audit log)
- [ ] `audit.py` and every place that calls it not independently reviewed
- [ ] Who may read the audit log, and how, is undecided (command line only for now)
- [ ] Hash chain detects edits but anyone who can write the database file can rebuild it; `log-head` must be copied off the server regularly
- [ ] Not logged by design: the banner and alert refreshes, a clinician's flag list, timer escalations (they are in the flag log), session expiry
- [ ] A failed sign-in is logged only for a real account; an attacker can add rows to a victim's record (5 per email and address per 15 minutes)
- [ ] The log grows without limit; retention and archiving need a lawyer's answer
- [ ] If the log cannot be written the app refuses the action, including opening a chart. Confirm that is wanted
- [ ] Admin command-line actions are recorded as "admin" with no name; who ran them is not known

## Injection defence
- [ ] `tests/test_injection.py`, `tests/security.test.mjs` and `docs/SECURITY.md` not independently reviewed; the SQL checker accepts only fixed text but is a simple scan, so a reviewer should still read the queries
- [ ] Look-alike letters from other alphabets slip past the risk screen (expected-failure test marks it)
- [ ] No security response headers yet; needs a decision (see `docs/SECURITY.md`)
- [ ] The Langflow key is visible to the browser (shown as "todo" in the frontend tests)
- [ ] Unused `frontend/src/App.jsx` and `components/ui/chart.jsx` should be deleted or reviewed
- [ ] Dependencies not scanned for known weaknesses (`pip-audit`, `npm audit`)
- [ ] Prompt injection and file upload defences are rules only until step C is built

## Diary
- [ ] `diary.py`, `routes/appointments.py`, `tests/test_diary.py` and the diary screens not independently reviewed
- [ ] Group sessions may overlap anything of the clinician's; the explanation is the only control. Ask the psychologist whether that is enough
- [ ] No alert for an attended appointment with no note written (wanted; needs the psychologist's view on timing)
- [ ] No reminders to patients (needs contact details and legal advice first)
- [ ] The diary shows patient names, so reads are in the audit log; check that volume is acceptable for a week view
- [ ] Appointments are one row per patient; a real group session with several patients is several appointments

## Findings and checklists (C1)
- [ ] Only invented placeholder checklists exist. Nothing clinical until the psychologist writes and signs the real ones in original wording (no DSM, ICD-11 manual or PDM-2 text)
- [ ] The conflict rule (latest settled finding wins; present and absent on the same date is "conflicting") needs the psychologist's sign-off
- [ ] Duration is measured from the earliest to the latest supporting present finding; confirm this is the right reading per diagnosis
- [ ] `findings.py`, `routes/findings.py`, `engine/` and their tests not independently reviewed
- [ ] No screens yet, so findings can only be entered through the API
- [ ] Findings are entered by the clinician only (`source` "ai" is reserved); AI ingestion waits for the lawyer's answers
- [ ] The differential never ranks or scores; keep it that way in the screens

## Question ledger (C2)
- [ ] Only invented placeholder questions exist. The psychologist writes the real bank (about 30 to start) and signs it
- [ ] `ledger.py`, `routes/questions.py`, `engine/questions.py` and tests not independently reviewed
- [ ] Triggers built: always, criterion unknown, criterion conflicting, duration unknown. "Rule-out unaddressed" and "MSE field empty" wait for C3
- [ ] A question the clinician marks not relevant or dropped is never raised again for that patient; confirm with the psychologist
- [ ] Safety questions cannot be parked or dropped; they close only by the clinician. Confirm they should also stay open after a later "safe" finding
- [ ] The next-session cap defaults to 6 and cannot exceed 7; confirm the number
- [ ] Questions are raised when findings are saved or when the screen asks for a refresh. There is no overnight job yet, and no screens
- [ ] `source` "ai" is reserved. An AI suggestion that a note answers a question is not built (C6)

## Checklists screens (C3a)
- [ ] `differential.jsx`, `components/differential/*`, `lib/engine.js` and the notes-screen change not independently reviewed
- [ ] Wording on the page ("Checklist threshold reached", "Not yet determined") needs the psychologist's view; it must never read as a diagnosis
- [ ] The older "Run differential" panel still exists beside the new Checklists page and cannot see backend notes; decide when to retire it
- [ ] Only the first 100 findings per request are paged in the browser (up to 5000); a very long record is untested
- [ ] No decision panel yet (C4). No question list on the patient page yet (C3b)
- [ ] Findings can be recorded one at a time only; no keyboard shortcut or bulk entry
- [ ] Not checked on a phone-width screen or with a screen reader

## Decisions made
- Diary changes are append-only (a history), group sessions need an explanation, weekly repeat books separate appointments (2026-12-03).
- In-app alerts only, no web push (2026-12-02). Alerts reach a clinician only while the app is open in a browser.
- The psychologist alone certifies the engine for now; record the sign-off against an engine version.

## Screens (part 1)
- [ ] New screen code (`lib/clinicalApi.js`, `NotesSection.jsx`, patient list and chart) not independently reviewed
- [ ] Notes are not indexed for the differential or questions; old browser-stored documents may attach to backend patients by id
- [ ] No patient editing, and no pagination past 100 patients or 100 notes
- [ ] A session that ends while writing a note shows an error; the draft is not kept
- [ ] Notes the clinician cannot mark (not the author) still show the button; the server refuses

- [ ] Flag screens (`FlagsContext.jsx`, `UrgentBanner.jsx`, `FlagCard.jsx`) and the no-activity polling rule not independently reviewed
- [ ] A new flag can wait up to 10 seconds to appear on another open tab or page
- [ ] The banner is silent: no sound, no phone notification (web push not built)
- [ ] Banner and flags exist only while the app is open in a browser; nobody is reached when it is closed
- [ ] Reminders are saved as alerts but the screen shows only the waiting time

## Access and data protection
- [ ] Supervisor sees up to 150 characters each side of a match, plus a reason and short note: is this too much?
- [ ] Patient reference is a running number
- [ ] Supervisor cannot open the full chart; planned opening must be logged
- [ ] Escalation screens (`EscalationCard.jsx`, role checks in `Sidebar.jsx`, `routes/_authed/escalations.jsx`) not independently reviewed; role also checked only by the screen, the server enforces it
- [ ] The supervisor sees the clinician's typed reason and passage, which may name the patient
- [ ] Database not encrypted; triggers can be removed by anyone with the database file
- [ ] No MFA
- [ ] Correction when an author is unavailable; erasure and retention (needs a data protection lawyer)
- [ ] Browser localStorage still holds patient data; engine prompt includes name and date of birth
- [ ] Kenya Data Protection Act assessment not done
