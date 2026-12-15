# Deploying Open Design ComfyUI MCP

This guide is the operational reference for the `open_design_comfyui_mcp` role.
It prepares a derived Qwen Code image, a local stdio MCP record, a wrapper, a
portable Open Design scenario plugin, and a Compose override. It **does not**
start ComfyUI, install models or custom nodes, attach the override, alter the
owner's Compose or network configuration, restart Open Design, or make a
provider native to Open Design. Those remain the deployment owner's decisions.

The role's isolation contract is deliberately narrow: Qwen runs `comfy-mcp` as a
local stdio process in a derived image and receives one explicit, private
`COMFYUI_URL`. Treat that endpoint and the trusted wrapper as executable
capability; review them as carefully as any other service attachment.

## 1. Choose the image and collect the inventory values

The selected `open_design_comfyui_mcp_qwen_base_image` must already be a Qwen
Code-capable image with `qwen`, `python3`, `/bin/sh`, and Debian `apt`. The role
installs `python3-venv`, `comfy-mcp`, and `comfy-cli>=1.14.0` as root while
building, then returns to the explicitly supplied non-root
`open_design_comfyui_mcp_target_user`. It discovers that user's UID and GID in
the base image; do not assume the user is named `qwen`.

Start with the deliberately non-routable
[`inventories/example/hosts.yml`](../inventories/example/hosts.yml). Keep the
host name and values replaceable; the following is an annotated shape, not a
deployment target:

```yaml
all:
  children:
    open_design_qwen:
      hosts:
        qwen-runtime:                         # replace with the owner-managed host
          ansible_host: example.invalid        # intentionally non-routable
          ansible_user: deploy                 # replace with the owner-managed SSH user
          open_design_comfyui_mcp_qwen_base_image: ""  # selected Qwen Code base image
          open_design_comfyui_mcp_target_user: ""      # that image's actual non-root user
          open_design_comfyui_mcp_open_design_data_dir: ""  # existing host project-data directory
          open_design_comfyui_mcp_comfyui_endpoint: ""       # private http://host[:port] endpoint
```

Set the four blank role values in inventory or group variables before applying.
The endpoint must be a plain `http://host[:port]` URL: no HTTPS URL, URL path,
credentials, or public target. The role defaults the other attachment values;
review them and override only when they match the owner's deployment:

| Variable | Default / purpose |
| --- | --- |
| `open_design_comfyui_mcp_image` | `open-design-qwen-comfy-mcp:latest`; tag for the derived image. |
| `open_design_comfyui_mcp_state_dir` | `/opt/open-design-comfyui-mcp`; root-owned managed artifacts. |
| `open_design_comfyui_mcp_compose_service` | `open-design-qwen`; service name to receive the generated attachment. |
| `open_design_comfyui_mcp_container_data_dir` | `/app/data`; the data path inside that service. |
| `open_design_comfyui_mcp_container_plugin_dir` | `/app/plugins/open-design-comfy-mcp`; mounted plugin path. |
| `open_design_comfyui_mcp_qwen_settings_path` | `/etc/qwen-code/settings.json`; path inside the Qwen container. |
| `open_design_comfyui_mcp_timeout_ms` | `120000`; MCP timeout in milliseconds. |

The remaining `*_host_path`, `*_wrapper_path`, `*_venv_path`, and
`open_design_comfyui_mcp_compose_override_path` defaults are generated state
paths. Keep host and container settings/wrapper paths aligned with any owner
overrides; the generated override is the authoritative rendered contract.

## 2. Preflight before generating or attaching

Do these checks before the role produces assets. Stop and correct the condition
instead of attaching an override when any check fails. For example, inspect the
base image without changing it:

```bash
docker run --rm --entrypoint /bin/sh OWNER_QWEN_BASE_IMAGE \
  -ec 'command -v qwen && python3 --version && command -v apt-get'
```

Replace `OWNER_QWEN_BASE_IMAGE` with the private inventory value. This must
return successfully; it confirms the `/bin/sh`, Qwen Code, Python, and Debian
`apt` contract that the role relies on.

1. Confirm Docker and Ansible are available on the build host, and that the
   configured `open_design_comfyui_mcp_open_design_data_dir` already exists.
2. Confirm the selected base image has Qwen Code and Python and that the explicit
   `open_design_comfyui_mcp_target_user` exists as a non-root runtime user.
3. From the network namespace the owner plans to give the Qwen service, prove
   the private `open_design_comfyui_mcp_comfyui_endpoint` is reachable over plain
   HTTP and unauthenticated. A DNS name resolving on the host alone is not
   sufficient. If this is not demonstrated, stop before attachment and repair
   the owner's private networking decision.
4. Prove that the same non-root Qwen runtime user can create and retain a small
   test file in the active project's `media/` directory through the planned
   data mount. This is **project `media/` write access**, not merely host access
   to the data directory. Remove the test file using the owner's normal process.
   If it cannot write there, stop before attachment and fix ownership, ACLs, or
   the mount in the owner deployment.

Never use a real endpoint or credentials in this repository, issue, or shared
documentation. Do not expose ComfyUI beyond the owner-selected private path.

After owner attachment, repeat both checks in the *actual* Qwen service as the
configured numeric runtime UID/GID; do not test from a root `docker exec` shell.
Use the owner's equivalent of the following placeholders, keeping the temporary
file inside one known active project's `media/` directory:

```bash
docker compose exec --user OWNER_UID:OWNER_GID OWNER_QWEN_SERVICE \
  python3 -c 'import os, urllib.request; u=os.environ["COMFYUI_URL"].rstrip("/")+"/system_stats"; print(urllib.request.urlopen(u, timeout=10).status)'
docker compose exec --user OWNER_UID:OWNER_GID OWNER_QWEN_SERVICE \
  /bin/sh -ec 'f="$1/.comfy-mcp-write-test"; : > "$f"; test -f "$f"; rm "$f"' \
  sh /app/data/OWNER_PROJECT/media
```

Replace every `OWNER_*` value with the owner-managed service, runtime identity,
and active project path. Expect an unauthenticated HTTP `200` and a successful
create/verify/remove cycle. Do not retain the temporary file. If the deployed
image lacks `python3` or the service uses another Compose interface, use the
owner’s equivalent standard-library HTTP request and container-exec command.

## 3. Generate, review, and let the owner attach

After preflight, use a copied inventory to syntax-check and run the role:

```bash
ansible-playbook --syntax-check -i inventories/example/hosts.yml playbooks/install.yml
ansible-playbook -i inventories/OWNER_MANAGED_HOSTS.yml playbooks/install.yml
```

The second path is a placeholder: replace it with the private inventory that
contains the values above. The role builds the derived image when its base-image
or build inputs change, atomically merges only `mcpServers.comfy-mcp` into the
managed Qwen settings copy, and renders the override at
`open_design_comfyui_mcp_compose_override_path`.

Review the generated `docker-compose.comfy-mcp.override.yml` before doing
anything else. Check its service name, derived image, `COMFYUI_URL`,
`QWEN_CODE_SYSTEM_SETTINGS_PATH`, settings and wrapper mounts, plugin mount, and
data mount. The override is **generated but not applied**: this role never runs
Compose, changes a network, or restarts a service.

Only the deployment owner may attach that reviewed override using the owner's
existing Compose and change-control procedure. The owner must ensure the
attached service receives only the private network reachability established in
preflight and the verified project-media write access. Do not treat a successful
Ansible run as proof that the service is attached or that ComfyUI is reachable.

## 4. First run and observable checks

Once the owner has attached the reviewed override and started the service under
their own procedure, open a shell in the resulting Qwen container. The managed
wrapper commands below do not require a desktop `PATH`:

```bash
open-design-comfy-mcp --version
open-design-comfy-mcp --comfy-cli --version
```

Both commands should return version output. A failure indicates that the derived
image, wrapper mount, or virtual environment is not the reviewed one; stop and
correct that before asking Qwen to use MCP. Then use an active Open Design
project to run the bundled `open-design-comfy-mcp` scenario. For a remote
endpoint, read the limitation below first; do not treat discovery or validation
as available until its required local arrangement has been demonstrated.

1. Where local discovery is available, ask it to call `server_info`; observe a
   successful connection and the models and nodes it reports.
2. Select only reported models/nodes, validate the workflow locally, submit it,
   and wait for a terminal job result.
3. On success, observe copied, non-empty output at the active project's
   `media/<descriptive-filename>`. Original ComfyUI output remains in place.
4. On a validation, job, connection, or copy failure, retain the diagnostic and
   report failure; never claim an asset was created.

### Remote ComfyUI limitation

With a reachable remote `COMFYUI_URL`, the official Comfy MCP remote mode permits
job submission, job-status checks, and output retrieval over the owner-selected
plain private HTTP connection. **Workflow discovery and validation remain local in
official Comfy MCP remote mode**; do not advertise or rely on remote workflow
discovery/validation. The local ComfyUI used by `comfy validate` must match the
remote service’s ComfyUI version, custom nodes, and installed models; otherwise a
local pass is not evidence that the remote job will run.

The generated wrapper configures only `COMFYUI_URL`; it does not provision or
configure that matching local validator. Because the bundled scenario requires a
successful validation before submission, a remote-only deployment is not a
supported asset-generation path today. It is safe to install and diagnose, but
stop before submission until the owner supplies a matching local validation setup
through their own deployment design, or the scenario/runtime is changed to handle
remote validation explicitly.

## 5. Upgrade, change, and rollback

For a base-image, dependency, role, endpoint, service-name, mount, or state-path
change:

1. Detach the currently attached override through the owner's normal deployment
   process if the change needs a safe interruption; preserve the current project
   data and settings copy.
2. Update the owner-managed inventory or role checkout, then re-run the syntax
   check and role. A changed build input rebuilds the derived image.
3. Review every regenerated artifact, especially the image, endpoint, Qwen
   settings path, wrapper, data mount, and generated-but-not-applied override.
4. Have the owner attach the reviewed replacement, then repeat the wrapper,
   private endpoint, project-media write, and MCP smoke checks above.

To remove the integration, detach the override first. If retiring the bundle,
the owner may remove the derived image and managed state directory after
preserving anything required by their policy. If retaining the Qwen settings
file, use a JSON-aware editor to remove only `mcpServers.comfy-mcp`. A malformed
settings file is an installation failure: repair it with a JSON-aware process;
never overwrite it blindly. Never remove unrelated MCP entries or Open Design
project data.

### Dependency version policy

The Dockerfile currently declares `comfy-mcp` without an exact version and
`comfy-cli>=1.14.0`. The role uses its rendered Dockerfile as a build input: a
re-run of unchanged role source intentionally retains the existing derived image
and is **not** an upstream-package upgrade procedure. Record the resolved package
versions after each approved build. To adopt a new version reproducibly, make an
explicit, reviewed change to the role’s dependency declaration (prefer an exact
pin), re-run the role so the changed build input rebuilds the derived image, then
repeat the full first-run checks. Do not assume an unmodified rerun downloads a
new upstream package.

## Provenance and licenses

This bundle installs and invokes upstream components; it does not replace their
documentation or licenses. Review the primary sources and their repository
licenses before selecting versions or distributing a derived image:

- [Qwen Code source and license](https://github.com/QwenLM/qwen-code)
- [Comfy MCP source and license](https://github.com/Comfy-Org/comfy-mcp)
- [Comfy CLI source and license](https://github.com/Comfy-Org/comfy-cli)
- [ComfyUI source and license](https://github.com/Comfy-Org/ComfyUI)
