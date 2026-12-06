# Direct Act — Security Incident Response

## Signs of trouble
Unexpected approval requests or actions in History (“What happened” timeline); REFUSED/blocked entries you did not
expect; logins you don't recognise; Chrome windows opening without a task; LLM key usage you did not cause.

## Immediate containment (minutes)
1. **Stop tasks**: press Stop in the workspace (Chrome stays open) or stop the backend window.
2. **Revoke sessions**: Settings → Sign out (revokes every token for that account). If several accounts may be
   affected, rotate the signing key: stop the backend, delete `~/.directact-ai/jwt_secret.key` (or change
   `JWT_SECRET_KEY` in backend/.env); all tokens become invalid on restart.
3. **Isolate the browser**: Browser → Quit Chrome; revoke the profile (Browser → Revoke). Sign out of sensitive sites
   inside that Chrome window and change those site passwords from a trusted browser.
4. **Rotate API keys** (Gemini/OpenAI) in the provider console and update backend/.env or the OS keychain.

## Investigation
- History → task detail: requested / executed / verified / failed / user decisions with URLs and times.
- `backend/logs/` and the hash-chained audit log (path: `AUDIT_LOG_PATH`) — verify the chain is intact.
- Check `~/.directact-ai/authorizations.json` for unexpected users/profiles.
- Check dependency state: `pip-audit -r backend/requirements.txt`, `npm audit` in frontend/.

## Recovery
- Delete affected tasks/files (History → Delete, or Settings → Delete all history).
- Remove a compromised per-user Chrome dir: `~/.directact-ai/chrome-profiles-v2/u-<hash>/<profile>` (after quitting Chrome).
- Re-run the test suites before resuming normal use.

## Afterwards
Record what happened, the root cause and the fix in `.directact/security/SECURITY_FINDINGS.md` and the CHANGELOG.
