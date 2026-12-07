# Local Trend Source Closure, 2026-12-07

This document records the reproducible source checkpoint prepared from the
accepted `e4db1d1e5ad8d846ec529518be1f6a0378d7ec7b` tree plus four reviewed
working overlays and the Dec 5 wall-direction evidence.

## Frozen inputs

- Base accepted source: `e4db1d1e5ad8d846ec529518be1f6a0378d7ec7b`.
- Common base: `9e4e5d36b990c4666ec5e34354e5904c9e69b85b`.
- Four overlays were copied byte-for-byte from the reviewed source working
  tree after the Dec 5 direction correction:
  - `adapters/ifc_wall_direction.py`
    `14e09b62be414bcc749f01892af358d9ff8650791f3fa7ab7d72217f51bf9f8e`
  - `features/group_local_trend_adaptation.py`
    `afaacca8026ad52592ca9df562b735592ae40fc33df5aadbceb49067d8fce720`
  - `test/test_group_local_trend_adaptation.py`
    `799b4871aaa79012803cba06886ba7ff089d35f5864537be366c61aee55369b0`
  - `test/test_ifc_wall_surface_pca.py`
    `0dafb4574d44ba432736abd496fd0fdc32e981deac82c3b55283dd3c7fe979e1`
- `docs/project/evidence/wall-direction-use-20261205.md` is retained with
  SHA-256 `8f5b18d0d09ef6bfb7f13420f301311d511c2807ddf66bc212b654eb1c690b29`.

The source working child was not snapshotted. The closure contains only the
listed overlays and evidence, plus this closure record and its complete
96-path manifest.

## Independent verification

The seven required modules were executed from this candidate directory using
the main repository Pixi manifest and the existing vendored OCTA path. The
environment probe resolved Python 3.12.13, pytest 9.0.3, numpy 2.4.3,
shapely 2.1.2 and IfcOpenShell 0.8.5 from the candidate code path.

The first run reported 173 passed and one Windows `WinError 5` while replacing
an atomic cache receipt under the default AppData pytest temporary directory.
The same test then passed in a candidate-owned writable temporary directory.
The final source result is therefore 174 passed, 0 failed; no production
assertion failure was observed. The full command and receipts are retained in
the operation ledger outside this source tree.

The complete path manifest is
`docs/project/evidence/local-trend-source-closure-20261207-manifest.json`.
Every row was read back after the overlay and matches its planned delivery
SHA-256. The manifest distinguishes accepted-tree paths from the four
reviewed overlays and records the main baseline state.

The source closure checkpoint is
`fbfb175ce4e2c66a0c096e1b876b5bdfc3674e56`; the manifest records this identity
so the accepted source can be imported without relying on the dirty source
working child.
