# V8.6 release candidate — acceptance gates

Scope: feature freeze for the supported Signal and ERC-20 alert workflow, public archived evidence, guest previews, session drafts, and operator-only inspection. No browser signing, automatic activation, fund transfer or live guest RPC.

## Baseline
V7.10 commit 9109ba57251447405bc38cde110327b5c7931767: 53 Django + 20 Chromium + 23 Python CLI + 9 Foundry = 105 executed tests; four jobs successful, source OCI published. This baseline does not certify V8.0.

## Release gates
- [ ] V8.6 CI: all Django, Chromium and Solidity jobs green; inspect actual test counts.
- [ ] Studio source OCI: commit-specific success status and immutable digest.
- [ ] Redeploy exact V8.6 source in LojasNova Studio; use production settings, HTTPS, PostgreSQL, strong secret, explicit allowed hosts and CSRF origins, DEBUG disabled. Do not expose RPC credentials or signer keys.
- [ ] Run Hosted guest acceptance manually after redeploy. Confirm release marker, desktop and mobile screenshots, blocked and matched previews, invalidation, local handoff export, three archived receipts and SHA-256 download consistency. The same journey runs against Django LiveServer in CI and publishes the ci-visual-acceptance artifact. Human visual review remains mandatory.
- [ ] Human review screenshots and full recorded demonstration. Two-minute walkthrough is a target, not measured usability evidence.
- [ ] Review contract and dependency security; test success is not an independent security audit. Confirm production HTTPS/proxy configuration and access controls separately.
- [ ] Verify transaction receipts independently through the published explorers or configured read-only RPC. Archived correlation is not finality or deployed bytecode attestation.
- [ ] Confirm organizer reuse eligibility, track, submission requirements and deadline. Disclose imported RealmProof infrastructure per REACTIVEPROOF_PROVENANCE.md.
- [ ] Confirm public demo, video, repository and submission links before sending the final entry.

## Candidate hardening
Account rules, classic session drafts and the workbench page now explicitly disallow shared caching. Regression tests cover private cache headers, cross-account denial and CSRF rejection. Existing tests cover session isolation, public evidence corruption, portable archive consistency, operator restrictions and simulated workflow state. No new contract or schema migration.

## Rollback
Retain the previously approved V7.10 source artifact digest and commit. If a release gate fails, keep the last working deployment, fix forward in a separate commit and repeat the relevant gates. Do not label a pending CI or hosted check as approved.

## Evidence scope
See FIRST_EXECUTION.md, PUBLIC_EXECUTION.md and DEMO_GUIDE.md. The source is a prototype, and the archived Signal outcome does not imply a funded live ERC-20 run.
