# Direct Act — Security Incident Response (updated 2026-12-06)

## Signs of trouble
Unexpected approval requests or actions in History ("What happened" timeline); REFUSED/blocked entries you did not
expect ("Blocked by Direct Act" pages); sign-ins you don't recognise; Chrome windows opening without a task; AI key
usage you did not cause; new entries under Browser → Private network access that you did not add.

## Immediate containment (minutes)
1. **Stop tasks**: press Stop in the workspace, or stop the backend (in the default pipe mode this also closes the
   Chrome window Direct Act started).
2. **End sessions**: Settings → **Sign out everywhere** (revokes every session of the account and closes its live
   connections). For all accounts at once: stop the backend and delete the rows of the `auth_sessions` table, or
   rotate the signing key (delete `~/.directact-ai/jwt_secret.key` or change `JWT_SECRET_KEY`; it now signs CSRF
   tokens, so existing pages must sign in again).
3. **Isolate the browser**: Browser → Quit Chrome; revoke the profile; clear Browser → Private network access. Sign out
   of sensitive sites inside that Chrome window and change those site passwords from a trusted browser.
4. **Rotate API keys** (Gemini/OpenAI) in the provider console and update backend/.env.
5. **Close registration** if accounts are being created: `ALLOW_REGISTRATION=false` in backend/.env, restart.

## Investigation
- History → task detail: requested / executed / verified / failed / approvals (with the action fingerprint).
- Backend log: "Egress refused host:port — reason" lines show what the browser tried to reach.
- Hash-chained audit log (`AUDIT_LOG_PATH`) — verify the chain.
- `~/.directact-ai/authorizations.json`: unexpected users, profiles or `network_allow` entries.
- `pip-audit -r backend/requirements.txt`, `npm audit` in frontend/.

## Recovery
- Delete affected tasks/files (History → Delete, or Settings → Delete all history).
- Remove a compromised per-user Chrome dir under `~/.directact-ai/chrome-profiles-v2/` after quitting Chrome.
- Re-run the test suites before resuming normal use.

## Afterwards
Record what happened, the root cause and the fix in `.directact/security/SECURITY_FINDINGS.md` and the CHANGELOG.
