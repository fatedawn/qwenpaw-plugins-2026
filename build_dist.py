#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Package all 3 QwenPaw SDK 1.2 plugins into clean upload-ready ZIPs matching AgentScope Platform layout."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import zipfile


ROOT = Path(__file__).resolve().parent
PLUGINS_DIR = ROOT / "plugins"
DIST_DIR = ROOT / "dist"
SKIP_NAMES = {"__pycache__", ".pytest_cache", ".DS_Store", ".venv"}


def pack_plugin(plugin_dir: Path) -> dict[str, str | int]:
    meta = json.loads((plugin_dir / "plugin.json").read_text(encoding="utf-8"))
    pid = meta["id"]
    ver = meta["version"]
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    zip_path = DIST_DIR / f"qwenpaw-{pid}-v{ver}.zip"

    count = 0
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(plugin_dir.rglob("*")):
            if any(part in SKIP_NAMES or part.endswith(".pyc") for part in p.parts):
                continue
            if p.is_file():
                arcname = f"{pid}/{p.relative_to(plugin_dir).as_posix()}"
                zf.write(p, arcname=arcname)
                count += 1

    raw = zip_path.read_bytes()
    return {
        "plugin_id": pid,
        "version": ver,
        "zip_path": str(zip_path),
        "files": count,
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def main() -> None:
    manifest = []
    for pdir in sorted(PLUGINS_DIR.iterdir()):
        if pdir.is_dir() and (pdir / "plugin.json").exists():
            info = pack_plugin(pdir)
            manifest.append(info)
            print(f"PACKED {info['plugin_id']} v{info['version']}: {info['files']} files, {info['bytes']} bytes -> {info['zip_path']}")
    (DIST_DIR / "release_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
