# 0001 - Isolate the synthetic rebuild

Proposed for engineering and privacy review. The reviewed c536e23 snapshot contains account exports, embedded credentials and screenshots. Exposure scope is unknown. This branch excludes the entire legacy tree from new builds. It does not sanitize history or constitute evidence preservation.

Use a React/MUI client, FastAPI modular monolith, PostgreSQL and separate worker. Start with empty storage and synthetic records. Never translate legacy credentials, permissions or sessions into grants. The next change introduces the shell and migration baseline. This change has no schema, runtime, telemetry or production rollout.

## Retirement and recovery

1. Security inventories running hosts, proxies, jobs and clients. Isolate legacy traffic and preserve restricted evidence with hashes, capture time, custodian and access log before any disposal.
2. Block all methods on /genToken and /program2/* including home, care_home, register, registerUser, login, findCoach and bookCoach. Disable static assets and direct origin access. Verify denial at edge and origin without old credentials. Do not forward old cookies or tokens.
3. Replace registration, login and token issuance with verified identity in PR 03. Replace dashboards and coaching through tenant-authorized APIs in PRs 04-06. Require negative policy tests before enabling routes.
4. Retire old processes and database grants after dependency review. On failure keep traffic disabled and revert only to an approved synthetic build. Never restore the legacy service as fallback.

## Open release gates

- Security owner records isolation tests, credential and key rotation receipts, password resets and session invalidation in restricted incident storage.
- Privacy lead classifies exports, screenshots, logs, backups, forks and artifacts, documents discovery time and notification decision.
- Repository owner verifies preservation, coordinates separately approved history cleanup and reviews clean build inputs. Require the baseline CI check before merge. Pattern checks cannot establish absence of personal data.
- Engineering, privacy and clinical owners sign off before real data. Keep evidence outside Git and record only approved ticket references here.

All gates are pending. No external actions are implied by this branch.
