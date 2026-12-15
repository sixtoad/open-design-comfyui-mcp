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
guide_path = root / "docs/deployment.md"
if not guide_path.is_file():
    raise SystemExit("deployment guide is missing")
guide = guide_path.read_text()
example_inventory = (root / "inventories/example/hosts.yml").read_text()
for expected in (
    'open_design_comfyui_mcp_open_design_data_dir: ""',
    'open_design_comfyui_mcp_comfyui_endpoint: ""',
):
    if expected not in example_inventory:
        raise SystemExit(f"example inventory is missing required safe placeholder: {expected}")
for expected in (
    "open_design_comfyui_mcp_target_user",
    "generated but not applied",
    "command -v apt-get",
    "project `media/` write access",
    "unauthenticated HTTP `200`",
    "atomically merges only `mcpServers.comfy-mcp`",
    "Workflow discovery and validation remain local",
    "remote-only deployment is not a",
    "changed build input rebuilds the derived image",
    "detach the override first",
    "https://github.com/QwenLM/qwen-code",
    "https://github.com/Comfy-Org/comfy-mcp",
):
    if expected not in guide:
        raise SystemExit(f"deployment guide is missing safety anchor: {expected}")
PY

echo "verified manifest, scenario, wrapper, Qwen record, and deployment-guide safety anchors"
