# Worker release acceptance — exact steps

This file checks a prepared release. It does not activate a node. Read the
[acceptance contract](../for-humans/07-worker-release-acceptance.md).

## Step 1 — obtain the immutable release inputs

The release engineer supplies the absolute path to the six checkout directories
and the external selected.json, with six final SHA values. POP is committed last;
selected.json lives outside all repositories. Do not guess missing paths or SHA
values. Missing inputs: STOP and report them.

```bash
read -r -p 'Absolute six-repository sources path: ' RELEASE_SOURCES
read -r -p 'Absolute selected.json path: ' RELEASE_SELECTION
python3 "$RELEASE_SOURCES/pop-agents/scripts/worker-release-contract.py" \
  --sources "$RELEASE_SOURCES" --release "$RELEASE_SELECTION"
```

Expected output: JSON with `outcome` equal to `COHORT_VERIFIED` and `readiness` equal to
`UNVERIFIED`, exit 0. Exit 1 means incompatible/drifted inputs. Exit 2 means the
check could not be completed (including missing PyYAML). Either result: STOP;
do not edit refs, copy a marker or install a missing dependency without the
release engineer's reviewed environment.

## Step 2 — prepare and repeat a separate inactive packet

The engineer supplies new destination paths with protected existing parents.

```bash
read -r -p 'Absolute NEW packet destination: ' RELEASE_PACKET
read -r -p 'Absolute NEW inactive checkout destination: ' RELEASE_IMPORTED
python3 "$RELEASE_SOURCES/pop-agents/scripts/worker-release-bundle.py" export \
  --release "$RELEASE_SELECTION" --sources "$RELEASE_SOURCES" \
  --destination "$RELEASE_PACKET" --check
```

Expected: PENDING_EXPORT and UNVERIFIED. Otherwise STOP.

```bash
python3 "$RELEASE_SOURCES/pop-agents/scripts/worker-release-bundle.py" export \
  --release "$RELEASE_SELECTION" --sources "$RELEASE_SOURCES" \
  --destination "$RELEASE_PACKET" --yes
python3 "$RELEASE_SOURCES/pop-agents/scripts/worker-release-bundle.py" export \
  --release "$RELEASE_SELECTION" --sources "$RELEASE_SOURCES" \
  --destination "$RELEASE_PACKET" --yes
python3 "$RELEASE_SOURCES/pop-agents/scripts/worker-release-bundle.py" import \
  --packet "$RELEASE_PACKET" --destination "$RELEASE_IMPORTED" --check
```

Expected, in order: EXPORTED, EXISTS_VERIFIED, PENDING_IMPORT; readiness remains
UNVERIFIED and every exit is 0. Otherwise STOP; preserve the packet and logs.

```bash
python3 "$RELEASE_SOURCES/pop-agents/scripts/worker-release-bundle.py" import \
  --packet "$RELEASE_PACKET" --destination "$RELEASE_IMPORTED" --yes
python3 "$RELEASE_SOURCES/pop-agents/scripts/worker-release-bundle.py" import \
  --packet "$RELEASE_PACKET" --destination "$RELEASE_IMPORTED" --yes
python3 "$RELEASE_IMPORTED/pop-agents/scripts/worker-release-contract.py" \
  --sources "$RELEASE_IMPORTED" --release "$RELEASE_SELECTION"
```

Expected: IMPORTED_INACTIVE, EXISTS_VERIFIED, COHORT_VERIFIED; all exit 0 and
readiness UNVERIFIED. Otherwise STOP. Never delete changed checkouts to force a
repeat. A failed operation must preserve the previous accepted directory; the
engineer investigates drift or a publication error in a fixture and retries.

## Step 3 — collect the remaining evidence

Obtain authoritative private G-09 and G-16 for the final POP SHA. Missing key,
checkout denial or 403: report CI PENDING; STOP promotion. Local proof is separate.

Runtime acceptance requires a reviewed private prechange inventory, each live
producer check before mutation, manifests-driven backup capture/pull/publication,
independent scratch restore, actual metric/heartbeat readback, negative ingress
checks and a real agent reply. Repeat approved install/check procedures and
confirm stable config hashes, timers and registrations. No source check here
proves runtime readiness. Use the stage-specific reviewed procedure; do not
activate services from this file.

For dz-harness-hub-78 record TD-IAM-78 OPEN even if actual publication passes.
Debt acceptance does not mean writer no-delete or reader read-only was proven.
No other node may inherit that exception.

On failure: STOP the new stage, preserve evidence and request the reviewed
rollback using the saved source/config/unit inventory. Do not delete snapshots,
versions or receipts; do not weaken controls or run in-place restore. Main stays
unchanged until successful release acceptance and owner approval.
