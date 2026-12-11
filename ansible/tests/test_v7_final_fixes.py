import unittest
from pathlib import Path

from ansible.plugins.filter.core import regex_findall, to_json
from jinja2 import Environment, StrictUndefined
import yaml


ANSIBLE_DIR = Path(__file__).resolve().parents[1]
JINJA = Environment(keep_trailing_newline=True, undefined=StrictUndefined)
JINJA.filters.update(regex_findall=regex_findall, to_json=to_json)


def load_tasks(path):
    return yaml.safe_load((ANSIBLE_DIR / path).read_text(encoding="utf-8"))


def render(template, **variables):
    return JINJA.from_string(template).render(**variables)


class TestHarborPasswords(unittest.TestCase):
    def setUp(self):
        tasks = load_tasks("roles/harbor/tasks/main.yml")
        provision = next(task["block"] for task in tasks if "block" in task)
        self.config_task = next(
            task for task in provision
            if task.get("ansible.builtin.copy", {}).get("dest") == "/opt/harbor/harbor.yml"
        )

    def test_passwords_round_trip_through_yaml(self):
        admin_password = '"admin": # fake \\ lock \U0001f512'
        db_password = 'db: "fake" # \\n \\t \u00e9'
        config = yaml.safe_load(render(
            self.config_task["ansible.builtin.copy"]["content"],
            harbor_hostname="harbor.example.invalid",
            harbor_admin_password=admin_password,
            harbor_db_password=db_password,
        ))

        self.assertEqual(config["harbor_admin_password"], admin_password)
        self.assertEqual(config["database"]["password"], db_password)

    def test_password_task_keeps_secret_protections(self):
        self.assertTrue(self.config_task["no_log"])
        self.assertFalse(self.config_task["diff"])
        self.assertEqual(self.config_task["ansible.builtin.copy"]["mode"], "0600")


class TestK3sVersionDrift(unittest.TestCase):
    def setUp(self):
        self.probe, self.report = load_tasks("tasks/k3s-version.yml")

    def render_report(self, probe, **variables):
        variables["k3s_version_probe"] = probe
        for name, template in self.report["vars"].items():
            variables[name] = render(template, **variables)
        return render(self.report["ansible.builtin.debug"]["msg"], **variables).strip()

    def test_matching_versions_use_inventory_pin_or_default(self):
        for version, variables in (
            ("v1.35.10+k3s1", {}),
            ("v1.35.11+k3s2", {"k3s_version": "v1.35.11+k3s2"}),
        ):
            with self.subTest(version=version):
                message = self.render_report(
                    {"rc": 0, "stdout": f"k3s version {version} (fake)\ngo version go1.26.3"},
                    **variables,
                )
                self.assertEqual(message, f"VERSION_MATCH installed={version} expected={version}")

    def test_drift_includes_installed_and_expected_versions(self):
        self.assertEqual(
            self.render_report(
                {"rc": 0, "stdout": "k3s version v1.35.10+k3s2 (fake)"},
                k3s_version="v1.35.10+k3s1",
            ),
            "VERSION_DRIFT installed=v1.35.10+k3s2 expected=v1.35.10+k3s1",
        )

    def test_unreadable_or_unrecognized_version_is_reported(self):
        for probe in ({"rc": 127}, {"rc": 0, "stdout": "unrecognized"}, {}):
            with self.subTest(probe=probe):
                self.assertEqual(
                    self.render_report(probe),
                    "VERSION_CHECK_FAILED installed=unknown expected=v1.35.10+k3s1",
                )

    def test_both_roles_probe_existing_nodes_without_changes(self):
        self.assertEqual(
            self.probe["ansible.builtin.command"]["argv"],
            ["/usr/local/bin/k3s", "--version"],
        )
        self.assertFalse(self.probe["changed_when"])
        self.assertFalse(self.probe["check_mode"])
        for role, service in (("k3s-server", "k3s_service_file"), ("k3s-agent", "k3s_agent_service")):
            with self.subTest(role=role):
                tasks = load_tasks(f"roles/{role}/tasks/main.yml")
                version_check = next(task for task in tasks if "ansible.builtin.import_tasks" in task)
                self.assertTrue(version_check["ansible.builtin.import_tasks"].endswith("/tasks/k3s-version.yml"))
                self.assertEqual(version_check["when"], f"{service}.stat.exists")


if __name__ == "__main__":
    unittest.main()
