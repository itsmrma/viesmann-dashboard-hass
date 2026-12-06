import json
import tempfile
import unittest
from pathlib import Path

from addon.viesmann_dashboard.viesmann_dashboard.app import (
    ha_token_error,
    read_options,
    resolve_ha_config,
    should_enforce_ingress_peer,
    standalone_ha_url_warning,
)


ADDON = Path(__file__).parents[1] / "addon" / "viesmann_dashboard"


class RuntimeEnvironmentTests(unittest.TestCase):
    def test_python_entrypoint_is_started_with_supervisor_environment(self):
        dockerfile = (ADDON / "Dockerfile").read_text()
        run_script = (ADDON / "run.sh").read_text()

        self.assertIn('COPY run.sh /run.sh', dockerfile)
        self.assertIn('CMD ["/run.sh"]', dockerfile)
        self.assertEqual(run_script.splitlines()[0], "#!/usr/bin/with-contenv bashio")
        self.assertIn("exec python3 -m viesmann_dashboard", run_script)

    def test_resolve_ha_config_prefers_supervisor_unless_ha_url_is_set(self):
        self.assertEqual(
            resolve_ha_config({"SUPERVISOR_TOKEN": "sup-tok"}),
            ("sup-tok", "http://supervisor/core/api/states", "ws://supervisor/core/websocket"),
        )
        self.assertEqual(
            resolve_ha_config({
                "SUPERVISOR_TOKEN": "sup-tok",
                "HA_URL": "http://127.0.0.1:8123/",
                "HA_TOKEN": "llat-tok",
            }),
            ("llat-tok", "http://127.0.0.1:8123/api/states", "ws://127.0.0.1:8123/api/websocket"),
        )
        self.assertEqual(
            resolve_ha_config({
                "HA_URL": "https://ha.example.com",
                "HA_TOKEN": "llat-tok",
            }),
            ("llat-tok", "https://ha.example.com/api/states", "wss://ha.example.com/api/websocket"),
        )

    def test_ha_token_error_is_none_when_a_token_is_available(self):
        self.assertIsNone(ha_token_error({"HA_URL": "http://h:8123", "HA_TOKEN": "llat-tok"}))
        self.assertIsNone(ha_token_error({"SUPERVISOR_TOKEN": "sup-tok"}))

    def test_ha_token_error_names_the_missing_standalone_variable(self):
        missing_token = ha_token_error({"HA_URL": "http://h:8123"})
        self.assertIn("HA_TOKEN", missing_token)
        self.assertNotIn("Supervisor add-on", missing_token)

        no_credentials = ha_token_error({})
        self.assertIn("HA_URL", no_credentials)
        self.assertIn("HA_TOKEN", no_credentials)

        # Whitespace-only values count as missing, matching resolve_ha_config.
        self.assertIn("HA_TOKEN", ha_token_error({
            "HA_URL": "http://h:8123",
            "HA_TOKEN": "   ",
        }))

    def test_should_enforce_ingress_peer_auto_detects_and_respects_override(self):
        self.assertTrue(should_enforce_ingress_peer({"SUPERVISOR_TOKEN": "sup-tok"}))
        self.assertFalse(should_enforce_ingress_peer({}))
        self.assertFalse(should_enforce_ingress_peer({
            "SUPERVISOR_TOKEN": "sup-tok",
            "HA_URL": "http://127.0.0.1:8123",
        }))
        self.assertFalse(should_enforce_ingress_peer({
            "SUPERVISOR_TOKEN": "sup-tok",
            "ALLOW_DIRECT_ACCESS": "true",
        }))
        self.assertTrue(should_enforce_ingress_peer({"ALLOW_DIRECT_ACCESS": "false"}))

    def test_standalone_ha_url_warning_flags_localhost_hosts_only(self):
        self.assertIsNone(standalone_ha_url_warning({}))
        self.assertIsNone(standalone_ha_url_warning({
            "HA_URL": "http://host.docker.internal:8123",
        }))
        self.assertIsNone(standalone_ha_url_warning({
            "HA_URL": "http://192.0.2.10:8123",
        }))

        for host in ("localhost", "127.0.0.1", "[::1]"):
            with self.subTest(host=host):
                warning = standalone_ha_url_warning({"HA_URL": f"http://{host}:8123"})
                self.assertIsNotNone(warning)
                self.assertIn("localhost", warning)
                self.assertIn("host.docker.internal", warning)

    def test_read_options_supports_missing_file_and_env_overrides(self):
        defaults = read_options("/nonexistent/options.json", env={})
        self.assertEqual(defaults, {
            "controller_url": "",
            "session_cookie": "",
            "poll_seconds": 120,
            "port": 8099,
        })

        with tempfile.TemporaryDirectory() as tmp:
            options_file = Path(tmp) / "options.json"
            options_file.write_text(json.dumps({
                "controller_url": "http://192.0.2.10/",
                "session_cookie": "old-cookie",
                "poll_minutes": 5,
            }), encoding="utf-8")

            from_file = read_options(str(options_file), env={})
            self.assertEqual(from_file, {
                "controller_url": "http://192.0.2.10",
                "session_cookie": "old-cookie",
                "poll_seconds": 300,
                "port": 8099,
            })

            overridden = read_options(str(options_file), env={
                "CONTROLLER_URL": "http://192.0.2.20/",
                "SESSION_COOKIE": "new-cookie",
                "POLL_MINUTES": "10",
                "PORT": "9099",
            })
            self.assertEqual(overridden, {
                "controller_url": "http://192.0.2.20",
                "session_cookie": "new-cookie",
                "poll_seconds": 600,
                "port": 9099,
            })

        with self.assertRaises(ValueError):
            read_options("/nonexistent/options.json", env={"POLL_MINUTES": "0"})
        with self.assertRaises(ValueError):
            read_options("/nonexistent/options.json", env={"PORT": "70000"})


if __name__ == "__main__":
    unittest.main()
