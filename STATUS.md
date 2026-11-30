# Status

## Done
- Combined repository; frontend builds.
- Password sign-in checked by the backend, with admin-created accounts.
- Landing page at `/`; patient list at `/patients`.

## Not done
- Patient data is still in browser localStorage and is not separated by account.
- No MFA, per-patient authorization, audit log or safety screen.

## Next
1. Fix the missing data methods (`count`, `bulkCreate`, `deleteMany`).
2. Design the clinical database and permissions.
3. Safety screen on note save.
