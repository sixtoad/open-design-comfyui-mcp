from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "roles/open_design_comfyui_mcp/templates/merge_mcp_config.py.j2"


def load_helper():
    with tempfile.TemporaryDirectory() as directory:
        helper = Path(directory) / "merge_mcp_config.py"
        helper.write_text(TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8")
        spec = importlib.util.spec_from_file_location("merge_mcp_config", helper)
        module = importlib.util.module_from_spec(spec)
        assert spec and spec.loader
        spec.loader.exec_module(module)
        return module


HELPER = load_helper()
MANAGED = {
    "mcpServers": {
        "comfy-mcp": {
            "command": "/usr/local/bin/open-design-comfy-mcp",
            "trust": True,
        }
    }
}


class MergeMcpConfigTests(unittest.TestCase):
    def run_helper(self, settings: Path, record: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["python3", str(TEMPLATE), str(settings), str(record), str(os.getuid()), str(os.getgid())],
            text=True,
            capture_output=True,
            check=False,
        )

    def write_record(self, directory: Path) -> Path:
        record = directory / "record.json"
        record.write_text(json.dumps(MANAGED), encoding="utf-8")
        return record

    def test_create_adds_one_configured_managed_server(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            settings, record = directory / "settings.json", self.write_record(directory)
            result = self.run_helper(settings, record)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), {"changed": True})
            value = json.loads(settings.read_text())
            self.assertEqual(value["mcpServers"], MANAGED["mcpServers"])
            self.assertEqual(settings.stat().st_mode & 0o777, 0o600)

    def test_update_replaces_only_managed_server_and_preserves_others(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            settings, record = directory / "settings.json", self.write_record(directory)
            unrelated = {"command": "other", "args": ["--keep"], "env": {"X": "1"}}
            settings.write_text(
                json.dumps({"theme": "dark", "mcpServers": {"other": unrelated, "comfy-mcp": {"old": True}}}),
                encoding="utf-8",
            )
            result = self.run_helper(settings, record)
            self.assertEqual(result.returncode, 0, result.stderr)
            value = json.loads(settings.read_text())
            self.assertEqual(value["theme"], "dark")
            self.assertEqual(value["mcpServers"]["other"], unrelated)
            self.assertEqual(value["mcpServers"]["comfy-mcp"], MANAGED["mcpServers"]["comfy-mcp"])

    def test_rerun_is_a_noop_and_does_not_duplicate_the_managed_server(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            settings, record = directory / "settings.json", self.write_record(directory)
            first = self.run_helper(settings, record)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(json.loads(first.stdout), {"changed": True})
            before = settings.stat()
            second = self.run_helper(settings, record)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertEqual(json.loads(second.stdout), {"changed": False})
            after = settings.stat()
            self.assertEqual(after.st_ino, before.st_ino)
            value = json.loads(settings.read_text())
            self.assertEqual(list(value["mcpServers"]), ["comfy-mcp"])

    def test_malformed_existing_file_is_refused_without_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            settings, record = directory / "settings.json", self.write_record(directory)
            malformed = "{ not valid json\n"
            settings.write_text(malformed, encoding="utf-8")
            result = self.run_helper(settings, record)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(str(settings), result.stderr)
            self.assertEqual(settings.read_text(encoding="utf-8"), malformed)

    def test_non_object_mcp_servers_is_refused_without_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            settings, record = directory / "settings.json", self.write_record(directory)
            original = json.dumps({"mcpServers": []})
            settings.write_text(original, encoding="utf-8")
            result = self.run_helper(settings, record)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(settings.read_text(encoding="utf-8"), original)


class ScenarioContractTests(unittest.TestCase):
    def render_qwen_settings(self, wrapper_path: Path, endpoint: str, venv_path: Path) -> dict:
        template = (ROOT / "roles/open_design_comfyui_mcp/templates/qwen-settings.json.j2").read_text(encoding="utf-8")
        rendered = template.replace(
            "{{ open_design_comfyui_mcp_wrapper_path | to_json }}", json.dumps(str(wrapper_path))
        ).replace(
            "{{ open_design_comfyui_mcp_comfyui_endpoint | to_json }}", json.dumps(endpoint)
        ).replace(
            "{{ (open_design_comfyui_mcp_venv_path ~ '/bin/comfy') | to_json }}",
            json.dumps(f"{venv_path}/bin/comfy"),
        ).replace("{{ open_design_comfyui_mcp_timeout_ms }}", "120000")
        return json.loads(rendered)

    def render_wrapper(self, endpoint: str, venv_path: Path) -> str:
        template = (ROOT / "roles/open_design_comfyui_mcp/templates/open-design-comfy-mcp-wrapper.sh.j2").read_text(
            encoding="utf-8"
        )
        return template.replace(
            "{{ open_design_comfyui_mcp_comfyui_endpoint }}", endpoint
        ).replace("{{ open_design_comfyui_mcp_venv_path }}", str(venv_path))

    def render_compose_override(self, settings_path: Path) -> str:
        template = (ROOT / "roles/open_design_comfyui_mcp/templates/docker-compose.comfy-mcp.override.yml.j2").read_text(
            encoding="utf-8"
        )
        values = {
            "{{ open_design_comfyui_mcp_compose_service }}": "qwen-custom",
            "{{ open_design_comfyui_mcp_image }}": "example/qwen:custom",
            "{{ open_design_comfyui_mcp_comfyui_endpoint | quote }}": json.dumps("http://comfyui-alt:8189"),
            "{{ open_design_comfyui_mcp_qwen_settings_path | quote }}": json.dumps(str(settings_path)),
            "{{ open_design_comfyui_mcp_qwen_settings_host_path }}": "/host/qwen-settings.json",
            "{{ open_design_comfyui_mcp_wrapper_host_path }}": "/host/comfy-wrapper",
            "{{ open_design_comfyui_mcp_wrapper_path }}": "/usr/local/bin/comfy-wrapper",
            "{{ open_design_comfyui_mcp_state_dir }}": "/host/state",
            "{{ open_design_comfyui_mcp_container_plugin_dir }}": "/plugins/comfy",
            "{{ open_design_comfyui_mcp_open_design_data_dir }}": "/host/data",
            "{{ open_design_comfyui_mcp_container_data_dir }}": "/data",
        }
        for source, replacement in values.items():
            template = template.replace(source, replacement)
        return template

    def test_initial_install_contract_uses_the_managed_wrapper_and_server(self) -> None:
        wrapper = (ROOT / "roles/open_design_comfyui_mcp/templates/open-design-comfy-mcp-wrapper.sh.j2").read_text(
            encoding="utf-8"
        )
        settings = (ROOT / "roles/open_design_comfyui_mcp/templates/qwen-settings.json.j2").read_text(encoding="utf-8")
        self.assertIn("/bin/comfy-mcp", wrapper)
        self.assertIn("COMFY_BIN", wrapper)
        self.assertIn('"comfy-mcp"', settings)
        self.assertIn('"COMFY_BIN"', settings)
        self.assertNotIn('"enabled"', settings)

    def test_rendered_qwen_record_launches_the_wrapper_with_absolute_comfy_bin(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            venv = root / "non-default-venv.42"
            bin_dir = venv / "bin"
            bin_dir.mkdir(parents=True)
            endpoint = "http://comfyui-alt:8189"
            wrapper = root / "custom-wrapper"
            for name, marker in (("comfy-mcp", "mcp"), ("comfy", "cli")):
                executable = bin_dir / name
                executable.write_text(
                    f"#!/bin/sh\nprintf '%s\\n%s\\n%s\\n' '{marker}' \"$COMFYUI_URL\" \"$COMFY_BIN\"\n",
                    encoding="utf-8",
                )
                executable.chmod(0o755)
            wrapper.write_text(self.render_wrapper(endpoint, venv), encoding="utf-8")
            wrapper.chmod(0o755)
            record = self.render_qwen_settings(wrapper, endpoint, venv)["mcpServers"]["comfy-mcp"]
            self.assertEqual(record["command"], str(wrapper))
            self.assertEqual(record["env"]["COMFY_BIN"], str(bin_dir / "comfy"))
            environment = {**os.environ, **record["env"]}
            server = subprocess.run([record["command"]], env=environment, text=True, capture_output=True, check=True)
            cli = subprocess.run([record["command"], "--comfy-cli"], env=environment, text=True, capture_output=True, check=True)
            expected = [endpoint, str(bin_dir / "comfy")]
            self.assertEqual(server.stdout.splitlines(), ["mcp", *expected])
            self.assertEqual(cli.stdout.splitlines(), ["cli", *expected])

    def test_rendered_compose_override_uses_the_documented_system_settings_variable(self) -> None:
        rendered = self.render_compose_override(Path("/etc/qwen-code/custom-settings.json"))
        self.assertIn('QWEN_CODE_SYSTEM_SETTINGS_PATH: "/etc/qwen-code/custom-settings.json"', rendered)
        self.assertNotIn("QWEN_CODE_SETTINGS_PATH", rendered)

    def test_invalid_workflow_and_failed_job_contract_reports_diagnostics(self) -> None:
        skill = (ROOT / "plugin/SKILL.md").read_text(encoding="utf-8")
        for required in (
            "server_info",
            "validation",
            "job-submission",
            "status/wait",
            "never claim",
        ):
            self.assertIn(required, skill)

    def test_output_handoff_contract_preserves_comfy_output(self) -> None:
        skill = (ROOT / "plugin/SKILL.md").read_text(encoding="utf-8")
        for required in (
            "media/<descriptive-filename>",
            "Do not move or delete the original",
            "copied file exists and is non-empty",
            "do not report a success artifact",
        ):
            self.assertIn(required, skill)


if __name__ == "__main__":
    unittest.main()
