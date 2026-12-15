# Open Design ComfyUI MCP

An isolated deployment bundle that makes the official `comfy-mcp` server available
to Qwen Code running in an Open Design-compatible container. It does not modify
Open Design, install ComfyUI, download models, or restart any deployment.

For the deployment contract, preflight, owner-controlled attachment, smoke
checks, remote-mode limitation, lifecycle, and upstream provenance, read the
[deployment guide](docs/deployment.md) before applying the role.

## Architecture

The Ansible role builds a Qwen-derived image from an explicit base image. It adds
`comfy-mcp` and `comfy-cli>=1.14.0` in `/opt/comfy-mcp-venv`, including
`python3-venv`, then returns to the base image's declared unprivileged runtime
user. The wrapper and Qwen record provide an absolute `COMFY_BIN`, so MCP does not
depend on a desktop or inherited shell `PATH`.

The role atomically merges only the `comfy-mcp` record into the configured Qwen
settings file. It preserves all unrelated `mcpServers` entries and refuses a
malformed existing file without writing it. A configured, non-excluded Qwen MCP
entry is active; no nonstandard `enabled` setting is used. The generated Compose override mounts
the settings, wrapper, plugin, and Open Design data directory, but is deliberately
not applied. The deployment owner attaches it and supplies network reachability to
the explicit `COMFYUI_URL` endpoint.

The included scenario directs agents to inspect server capabilities, validate a
workflow before submission, wait for a completed job, and copy successful output
into the active project's `media/` directory. Original ComfyUI outputs remain in
place.

## Quick start and supported runtime

Only a Qwen Code-capable Open Design custom image or writable Qwen container is
supported. The base image and actual non-root runtime user are required inventory
variables; no default assumes that the upstream image has a `qwen` user. The image
must provide `qwen`, `python3`, `/bin/sh`, and Debian `apt`; the role installs
`python3-venv`. The target host needs Docker, Ansible, a writable state directory,
and an existing Open Design data directory. `COMFYUI_URL` must be a private, plain
`http://host[:port]` value: HTTPS URLs and URL paths are not accepted by the
official `comfy-mcp` remote connection. Before attaching anything, demonstrate
container reachability to that endpoint and project `media/` write access for the
configured non-root Qwen user; the detailed guide defines these gates.

`trust: true` in the Qwen MCP record lets Qwen invoke this local stdio server. Treat
the wrapper and endpoint as executable capability: review overrides and restrict
container networking to the intended ComfyUI service.

## Generate and attach

1. Copy `inventories/example/hosts.yml` to a private inventory and replace its
   deliberately non-routable placeholder. Supply values for
   `open_design_comfyui_mcp_qwen_base_image`, `open_design_comfyui_mcp_target_user`,
   `open_design_comfyui_mcp_open_design_data_dir`, and
   `open_design_comfyui_mcp_comfyui_endpoint` in inventory or group variables.
2. Check the playbook, then apply it:

   ```bash
   ansible-playbook --syntax-check -i inventories/example/hosts.yml playbooks/install.yml
   ansible-playbook -i inventories/OWNER_MANAGED_HOSTS.yml playbooks/install.yml
   ```

3. Review the generated `docker-compose.comfy-mcp.override.yml`. It is generated
   but not applied. The deployment owner alone attaches it through their existing
   Compose/change-control process; this repository never attaches it, changes
   network policy, or restarts a service. After owner attachment, check
   `open-design-comfy-mcp --version` and
   `open-design-comfy-mcp --comfy-cli --version` from the Qwen container.

Follow [the deployment guide](docs/deployment.md) for the required preflight,
remote ComfyUI validation limitation, and observable first-run results.

## Rollback

Detach the Compose override first, then remove the derived image and managed state
directory only if no longer needed. If retaining the Qwen settings file, remove
only its `mcpServers.comfy-mcp` record with a JSON-aware editor. Do not delete
unrelated MCP records or Open Design project data. The full rollback and upgrade
sequence is in [the deployment guide](docs/deployment.md).

## Verification

```bash
python3 -m unittest discover -s tests -v
python3 -m json.tool plugin/open-design.json
./scripts/verify.sh
```
