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
- [ ] After a supervisor reopens a flag the clinician may ignore it again, with no limit
- [ ] Disabled supervisors stay assigned to their clinicians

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
- [ ] A clinician can ignore, be reopened and ignore again with no limit

## Access and data protection
- [ ] Supervisor sees up to 150 characters each side of a match, plus a reason and short note: is this too much?
- [ ] Patient reference is a running number
- [ ] Supervisor cannot open the full chart; planned opening must be logged
- [ ] Supervisor viewing an escalation is not logged; no general audit log
- [ ] Escalation screens (`EscalationCard.jsx`, role checks in `Sidebar.jsx`, `routes/_authed/escalations.jsx`) not independently reviewed; role also checked only by the screen, the server enforces it
- [ ] A supervisor who is silent leaves the flag waiting; no one is told, no reminder to supervisors
- [ ] The supervisor sees the clinician's typed reason and passage, which may name the patient
- [ ] Database not encrypted; triggers can be removed by anyone with the database file
- [ ] No MFA
- [ ] Correction when an author is unavailable; erasure and retention (needs a data protection lawyer)
- [ ] Browser localStorage still holds patient data; engine prompt includes name and date of birth
- [ ] Kenya Data Protection Act assessment not done
