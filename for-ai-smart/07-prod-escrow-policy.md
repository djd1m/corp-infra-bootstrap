# Explicit single-prod escrow node configuration

First schema-v2 preparation also inventories the real canonical
`/opt/corp-infra` checkout set. Existing ciphertext, symlinked trees, unreadable
inventory, assigned legacy CI/BG roles or public-policy drift refuse publication;
preparing an empty external tree must never hide an existing deployment. Use a
reviewed migration for such hosts. The CLI has no legacy-root override. Repeat
preparation of an already valid matching external layout remains idempotent.

The legacy plan/template contract remains unchanged. For an explicitly chosen
worker without CI or a separate recovery identity, use schema_version2 and
`secrets_policy_mode: prod-escrow-no-ci-v1`; recipients must be exactly
`{"prod":"<real public age recipient>"}`. Other identity fields retain their
usual meaning. Stored identity.json remains schema_version1.

Pass the reviewed security template
`/opt/corp-infra/security/templates/sops-prod-escrow-no-ci-v1.yaml` to the existing
`node-config.py prepare --source-policy ... --plan ... --check/--yes` flow.
The complete normalized policy is pinned by hash. Unknown modes, old/new plan
mixing, placeholder prod, extra roles, altered rules and drift on repeat fail
closed. Default preparation never opens an identity and never creates one.

## Explicit adoption of the already selected public policy

`prepare --adopt-existing-prod-policy` is a separate opt-in for a schema-v2
plan on a host that already selected the exact prod-only policy. Without this
flag the pristine-layout guard remains unchanged. This narrowly supports a
public-only layout migration, not an existing encrypted deployment.

Keep the working policy visible at its canonical legacy path. Run matching
security's real escrow/key checks before the transition; do not hide the old
checkout to pass the guard. The preparer requires byte-for-byte equality with
the pinned policy rendered for the plan's prod recipient, refuses ciphertext,
links, special/untrusted files and secret-directory data. The only exceptions
are empty `.gitkeep` and exact hash-pinned public
`/opt/corp-infra/security/secrets/README.md`.
An altered document, different policy, assigned CI/BG, unreadable scan, missing identity
or mismatched key refuses publication. Existing source and escrow are unchanged.

Only the existing `/usr/bin/age-keygen -y` binary opens the installed canonical
identity. Python checks its metadata and compares the public recipient; it never
reads or copies private bytes. No identity path override is exposed by the CLI.
Preparation still does not attest that an external owner escrow copy works.

The trusted canonical bootstrap helper must already exist before external layout
publication, since consumers resolve paths through it. After the public layout
is published, activate the remaining clean exact source checkouts and run real
security policy/escrow checks again. The selected `.sops.yaml` must have the same
SHA-256 before and after the migration. Retain the prior layout for rollback;
do not fabricate state or markers. Repeat preparation validates the matching
external identity/policy without writing. Reboot remains a separate decision.

Deploy matching security and run its actual `age-escrow.sh --check` and
`secrets-init.sh --check` afterward. Prepare's success is not a decryption,
escrow-copy, backup or S3 restore proof. Existing two-provider offsite packet
producers still require their older three-role plan and must not be used by
inventing a CI recipient.
