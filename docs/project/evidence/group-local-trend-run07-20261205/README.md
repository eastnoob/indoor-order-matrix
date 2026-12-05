# Run07 remote backup and follow-up evidence

Date: 2026-12-05.

This directory contains byte-identical copies of selected acceptance and
verification receipts for the immutable `live-run-07` delivery. The original
receipts remain under the ignored local `.superpowers/sdd` task directory.
`backup-manifest.json` records each original path, size and SHA-256; original
absolute paths inside copied receipts are provenance, not a dependency on an
obsolete run directory.

The complete retained result is tracked separately at
`outputs/design/group_local_trend_ifc/real-model-20261204/live-run-07`, including
its run-local lossless object pool, saved results, summary plans and details.
These copies do not change the accepted numerical, rendering or validation
claims. Native model computation was not rerun for the backup.

The user-authorized remote push completed before cleanup. The GitHub ref
`codex/local-trend-adaptation-accepted` was confirmed at
`aec079fd8062bc0dfa24b996105d40a676cacf3d`, including the complete run07,
accepted code, five task documents and these focused receipts. Independent
review confirmed the exact 2,152-path scope and all run-local entry root objects.

Cleanup then removed the ten superseded directories listed in
`cleanup-receipt.json`: 4,369 files / 6,215,875,080 logical bytes. It did not
perform version-store garbage collection. Every retained run07 file was checked
against `run07-before-cleanup-files.json`; all 2,127 lengths and SHA-256 hashes
matched afterward, retaining 121,237,287 bytes. The original IFC and authoritative
confirmed-domain manifest also retain their pinned SHA-256 identities.

See [the plan diagnosis](plan-diagnosis.md) for the user's three questions.
The upper window wall and right diagonal wall lack budgets because of support
and height qualification limitations; neither is missing a direction. The
diagnosis is a bounded read of existing model evidence, not an accepted algorithm
fix, new native run or replacement rendering.
