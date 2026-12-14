# Exact-cohort release and runtime acceptance

Use the [human acceptance contract](../for-humans/07-worker-release-acceptance.md)
as the release evidence checklist. Source compatibility and node readiness are
separate verdicts; preserve both in the receipt.

Commit in dependency order: bootstrap → security/VPN/backup → ent-infra → POP.
Update security/ent canonical refs before committing them, then POP's five G-09
and two G-16 refs. CI checks out POP at the workflow event commit. Write the
six-SHA release JSON outside all six repositories after POP is committed; a
repository must never contain a pin to its own future commit.

Run POP's read-only worker-release-contract helper on the six source checkouts
and external release JSON. It verifies all nine workflow pins, committed library
bytes/version, exact HEADs and tracked drift. PyYAML is required; unavailable
verification is exit 2, never acceptance. Run bundle export/import checks and
idempotent repeats, retaining the UNVERIFIED node-readiness verdict. Preserve
suite results and authoritative private G-09/G-16 for the final POP SHA; checkout
403 or missing keys leave CI unverified.

Before runtime mutation, capture private config/unit/timer/source state and run
the producing live check. Prove manifests-driven backup capture/pull/publication,
independent scratch restore, central metrics/heartbeat readback, ingress denial
and a real agent response. Repeat supported installs and verify stable generated
configuration and no duplicate registrations. Exercise drift, publication failure,
retry and retained previous release in isolated fixtures; do not inject production
drift. A source suite or a ready marker alone is insufficient.

Record any owner-authorized exception by identifier, scope and unverified claim.
TD-IAM-78 permits only its pilot's documented debt mode; retain an open IAM debt
verdict even when actual S3 publication and restore pass.

On failure preserve evidence and stop the affected new writer/stage. Restore
previous source/config/unit bindings from inventory and verify the previous live
schedule. Never delete backup objects/versions or lower controls to make rollback
pass. Keep old and new packets in separate directories; do not overwrite local
checkout changes or change main before release acceptance and owner approval.
