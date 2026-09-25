#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
python3 -m json.tool "$ROOT/plugin/open-design.json" >/dev/null
python3 - "$ROOT" <<'PY'
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
manifest = json.loads((root / "plugin/open-design.json").read_text())
if manifest["name"] != "open-design-comfy-mcp" or "SKILL.md" not in manifest["skills"]:
    raise SystemExit("plugin manifest does not expose the Comfy scenario")
skill = (root / "plugin/SKILL.md").read_text()
for expected in ("server_info", "validation", "media/<descriptive-filename>"):
    if expected not in skill:
        raise SystemExit(f"scenario is missing {expected}")
wrapper = (root / "roles/open_design_comfyui_mcp/templates/open-design-comfy-mcp-wrapper.sh.j2").read_text()
settings = (root / "roles/open_design_comfyui_mcp/templates/qwen-settings.json.j2").read_text()
if "comfy-mcp" not in wrapper or "--comfy-cli" not in wrapper or "comfy-mcp" not in settings:
    raise SystemExit("wrapper and Qwen MCP record disagree")
PY

echo "verified manifest, scenario, wrapper, and Qwen record references"
