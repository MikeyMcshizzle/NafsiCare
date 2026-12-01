# Status

## Done
- Combined repository; frontend builds.
- Password sign-in checked by the backend, with admin-created accounts.
- Landing page at `/`; patient list at `/patients`.

- Backend database for patients and notes, owned by one clinician; supervisor roles.
- A note's author can mark it as wrong, with a reason. The note stays; the mark is permanent.

- Risk term screen runs when a note is saved. It uses **placeholder test terms only**;
  no clinician-approved list is installed, so it detects no real risk language.

- A matched note, or one whose screen failed, raises a flag. Clinicians acknowledge it or ignore it with a reason; ignored
  flags go to the supervisor. Backend only.
- Unanswered flags get reminders, then escalate at 240 seconds. End-of-day summary of ignored
  flags. Alerts are saved only; nothing reaches a phone or screen. Run one server process.
- See `REVIEW.md` before any launch.

## Not done
- Screens still keep patient data in browser localStorage; they do not use the new backend yet.
- No MFA, general audit log, push or SMS notifications. The database is not encrypted.
- Supervisors cannot read patient records.

## Next
1. Install the clinician-approved term list (English, Kiswahili, Sheng) and test it.
2. Web push, later SMS.

## Rules still to be built
- Marked notes are left out of diagnostic suggestions (when suggestions use stored notes).

## Undecided
- Correction when the author is unavailable, and erasure of details saved to the wrong patient.
- When the patient and note screens switch to the backend.
