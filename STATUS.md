# Status

## Done
- Combined repository; frontend builds.
- Password sign-in checked by the backend, with admin-created accounts.
- Landing page at `/`; patient list at `/patients`.

- Backend database for patients and notes, owned by one clinician; supervisor roles.
- A note's author can mark it as wrong, with a reason. The note stays; the mark is permanent.

## Not done
- Screens still keep patient data in browser localStorage; they do not use the new backend yet.
- No MFA, audit log, safety screen, flags or notifications. The database is not encrypted.
- Supervisors cannot read patient records.

## Next
1. Risk screen on note save.
2. Flags, responses and append-only log.
3. Reminders and end-of-day summary, then web push.

## Rules still to be built
- Marking a note as wrong must never close its risk flag (with flags).
- Marked notes are left out of diagnostic suggestions (when suggestions use stored notes).

## Undecided
- Correction when the author is unavailable, and erasure of details saved to the wrong patient.
- When the patient and note screens switch to the backend.
