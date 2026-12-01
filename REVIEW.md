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
- [ ] A `failed` screen raises no flag and alerts nobody
- [ ] Screens do not show screening results or flags
- [ ] An unanswered flag never escalates (reminders not built)
- [ ] `escalation_failed` is only visible to the clinician; no one else is told
- [ ] A disabled clinician's open flags are visible to no one
- [ ] No covering clinician when the assigned one is unavailable
- [ ] After a supervisor reopens a flag the clinician may ignore it again, with no limit
- [ ] Disabled supervisors stay assigned to their clinicians

## Access and data protection
- [ ] Supervisor sees up to 150 characters each side of a match, plus a reason and short note: is this too much?
- [ ] Patient reference is a running number
- [ ] Supervisor cannot open the full chart; planned opening must be logged
- [ ] Supervisor viewing an escalation is not logged; no general audit log
- [ ] Database not encrypted; triggers can be removed by anyone with the database file
- [ ] No MFA
- [ ] Correction when an author is unavailable; erasure and retention (needs a data protection lawyer)
- [ ] Browser localStorage still holds patient data; engine prompt includes name and date of birth
- [ ] Kenya Data Protection Act assessment not done
