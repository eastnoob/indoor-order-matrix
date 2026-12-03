"""Run the pinned actual model under a fresh portable Blender transaction."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess


ROOT = Path(__file__).resolve().parents[3]
BINARY = Path("D:/Blender/BlenderPortableLTS5.2/App/Blender64/blender.exe")


def run(output, *, intended_domain, authority):
    """Launch one headless live host and require its post-worker acceptance receipt."""
    output, intended_domain = Path(output).resolve(), Path(intended_domain).resolve()
    if not authority.strip() or not intended_domain.is_file():
        raise ValueError("explicit prior human spatial authority and intended-domain file required")
    if output.exists():
        raise FileExistsError(output)
    pixi = shutil.which("pixi")
    if pixi is None:
        raise ValueError("the installed Pixi executable is required")
    output.mkdir(parents=True)
    env = {**os.environ,
           "BLENDER_USER_EXTENSIONS": "D:/Blender/BlenderPortableLTS5.2/Data/user_extensions",
           "BLENDER_SYSTEM_EXTENSIONS": "D:/Blender/BlenderPortableLTS5.2/App/Blender64/5.2/extensions"}
    script = Path(__file__).with_name("capture_group_local_trend_real_model.py")
    command = [str(BINARY), "-b", "--python", str(script), "--", str(output),
               "--intended-domain", str(intended_domain), "--authority", authority, "--pixi", pixi]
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
    args = parser.parse_args()
    print(json.dumps(run(args.output, intended_domain=args.intended_domain, authority=args.authority)))


if __name__ == "__main__":
    main()
