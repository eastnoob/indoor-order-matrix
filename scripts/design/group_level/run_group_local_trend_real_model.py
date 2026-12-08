"""Run the pinned actual model under a fresh portable Blender transaction."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

from .local_trend_intent_preflight import (
    read_intended_domain, require_authority, validate_pixi_manifest)


ROOT = Path(__file__).resolve().parents[3]
BINARY = Path("D:/Blender/BlenderPortableLTS5.2/App/Blender64/blender.exe")
PINNED_SOURCE = Path(
    "D:/PROJECTS/understandOtherPackage/order_analyzer/outputs/full-rhino-ifc-2026-09-23/"
    "live-rhino-10500-furniture-groups.ifc"
).resolve()
PINNED_BYTES = 408618044
PINNED_SHA256 = "1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077"
DEFAULT_SOURCE_RELATIVE = Path(
    "outputs/full-rhino-ifc-2026-09-23/live-rhino-10500-furniture-groups.ifc"
)
DEFAULT_MANIFEST_NAME = "pixi.toml"


def resolve_runtime_paths(code_root: Path, *, source_ifc: Path | None = None,
                          pixi_manifest: Path | None = None) -> tuple[Path, Path]:
    """Resolve the code-root-relative defaults and explicit runtime resources.

    A nested workspace must pass the main repository's pinned IFC and manifest
    explicitly; this resolver never guesses an ancestor directory.
    """
    code_root = Path(code_root).resolve()
    if not code_root.is_dir():
        raise ValueError(f"code root does not exist: {code_root}")
    source = (Path(source_ifc).resolve() if source_ifc is not None
              else (code_root / DEFAULT_SOURCE_RELATIVE).resolve())
    manifest = (Path(pixi_manifest).resolve() if pixi_manifest is not None
                else (code_root / DEFAULT_MANIFEST_NAME).resolve())
    return source, manifest


def _validate_source_pin(source_ifc: Path) -> dict[str, object]:
    """Verify the immutable IFC location and bytes before any output is created."""
    source_ifc = Path(source_ifc).resolve()
    if source_ifc != PINNED_SOURCE:
        raise ValueError("local trend current run requires the pinned IFC path")
    if not source_ifc.is_file():
        raise ValueError(f"pinned IFC does not exist: {source_ifc}")
    with source_ifc.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if source_ifc.stat().st_size != PINNED_BYTES or digest != PINNED_SHA256:
        raise ValueError("pinned IFC byte count or SHA-256 differs")
    return {"path": str(source_ifc), "bytes": PINNED_BYTES, "sha256": PINNED_SHA256}


def _validate_manifest(manifest: Path) -> Path:
    """Require a Pixi manifest beside its lockfile before native launch."""
    return validate_pixi_manifest(manifest)


def _build_capture_command(*, script: Path, output: Path, intended_domain: Path,
                           authority: str, source_ifc: Path, pixi_manifest: Path) -> list[str]:
    """Build the explicit capture command without discovering parent directories."""
    return [str(BINARY), "-b", "--python", str(script), "--", str(output),
            "--intended-domain", str(intended_domain), "--authority", authority,
            "--source-ifc", str(source_ifc), "--pixi-manifest", str(pixi_manifest)]


def run(output, *, intended_domain, authority, source_ifc=None, pixi_manifest=None):
    """Launch one headless live host after all resources pass preflight validation."""
    output, intended_domain = Path(output).resolve(), Path(intended_domain).resolve()
    authority = require_authority(authority)
    source_ifc, pixi_manifest = resolve_runtime_paths(
        ROOT, source_ifc=source_ifc, pixi_manifest=pixi_manifest)
    if output.exists():
        raise FileExistsError(output)
    source_pin = _validate_source_pin(source_ifc)
    pixi_manifest = _validate_manifest(pixi_manifest)
    if not intended_domain.is_file():
        raise ValueError("an explicit intended-domain file is required")
    # This source-bound geometric validation must precede both output creation
    # and the native process; the worker repeats it on the same input bytes.
    read_intended_domain(intended_domain, expected_source=source_pin)
    if not BINARY.is_file():
        raise ValueError(f"authorized portable Blender is unavailable: {BINARY}")
    output.mkdir(parents=True)
    env = {**os.environ,
           "BLENDER_USER_EXTENSIONS": "D:/Blender/BlenderPortableLTS5.2/Data/user_extensions",
           "BLENDER_SYSTEM_EXTENSIONS": "D:/Blender/BlenderPortableLTS5.2/App/Blender64/5.2/extensions"}
    script = Path(__file__).with_name("capture_group_local_trend_real_model.py")
    command = _build_capture_command(script=script, output=output,
                                     intended_domain=intended_domain, authority=authority,
                                     source_ifc=source_ifc, pixi_manifest=pixi_manifest)
    with (output / "blender_stdout.log").open("w", encoding="utf-8") as stdout, (
            output / "blender_stderr.log").open("w", encoding="utf-8") as stderr:
        result = subprocess.run(command, cwd=ROOT, env=env, stdout=stdout, stderr=stderr, timeout=7800)
    acceptance = output / "host_acceptance.json"
    if result.returncode or not acceptance.is_file():
        raise RuntimeError("actual-model live host did not accept publication; inspect retained logs")
    return json.loads(acceptance.read_text(encoding="utf-8"))


def main():
    """Accept one new output directory and the already authorized intended region."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--intended-domain", type=Path, required=True)
    parser.add_argument("--authority", required=True)
    parser.add_argument("--source-ifc", type=Path)
    parser.add_argument("--pixi-manifest", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.output, intended_domain=args.intended_domain, authority=args.authority,
                         source_ifc=args.source_ifc, pixi_manifest=args.pixi_manifest)))


if __name__ == "__main__":
    main()
