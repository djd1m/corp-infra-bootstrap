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
`templates/sops-prod-escrow-no-ci-v1.yaml` to the existing
`node-config.py prepare --source-policy ... --plan ... --check/--yes` flow.
The complete normalized policy is pinned by hash. Unknown modes, old/new plan
mixing, placeholder prod, extra roles, altered rules and drift on repeat fail
closed. No key is created or read by the preparer.

Deploy matching security and run its actual `age-escrow.sh --check` and
`secrets-init.sh --check` afterward. Prepare's success is not a decryption,
escrow-copy, backup or S3 restore proof. Existing two-provider offsite packet
producers still require their older three-role plan and must not be used by
inventing a CI recipient.
