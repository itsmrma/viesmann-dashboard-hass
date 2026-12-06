"""Runtime entry point for the Supervisor add-on and standalone container."""

from __future__ import annotations

import json
import os
import sys
import threading
from collections.abc import Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from .client_2701 import ControllerClient
from .server import make_handler
from .state import DashboardState


def read_options(path: str = "/data/options.json", env: Mapping[str, str] | None = None) -> dict:
    """Load configuration from options.json with environment variable overrides."""
    env = os.environ if env is None else env
    try:
        with open(path, encoding="utf-8") as options_file:
            options = json.load(options_file)
    except FileNotFoundError:
        options = {}

    raw_minutes = env.get("POLL_MINUTES")
    minutes = (
        int(raw_minutes)
        if raw_minutes is not None and raw_minutes.strip() != ""
        else int(options.get("poll_minutes", 2))
    )
    if not 1 <= minutes <= 60:
        raise ValueError("poll_minutes must be between 1 and 60")

    raw_port = env.get("PORT")
    port = (
        int(raw_port)
        if raw_port is not None and raw_port.strip() != ""
        else int(options.get("port", 8099))
    )
    if not 1 <= port <= 65535:
        raise ValueError("port must be between 1 and 65535")

    controller_url = env.get("CONTROLLER_URL") or options.get("controller_url", "")
    session_cookie = env.get("SESSION_COOKIE") or options.get("session_cookie", "")
    return {
        "controller_url": str(controller_url).strip().rstrip("/"),
        "session_cookie": str(session_cookie).strip(),
        "poll_seconds": minutes * 60,
        "port": port,
    }


def resolve_ha_config(env: Mapping[str, str] | None = None) -> tuple[str | None, str, str]:
    """Resolve Home Assistant token, REST states URL, and WebSocket URL."""
    env = os.environ if env is None else env
    ha_url = (env.get("HA_URL") or "").strip().rstrip("/")
    ha_token = (env.get("HA_TOKEN") or "").strip() or None
    supervisor_token = (env.get("SUPERVISOR_TOKEN") or "").strip() or None

    if ha_url:
        if ha_url.startswith("https://"):
            ws_base = "wss://" + ha_url[len("https://"):]
        elif ha_url.startswith("http://"):
            ws_base = "ws://" + ha_url[len("http://"):]
        else:
            ws_base = ha_url
        return ha_token, f"{ha_url}/api/states", f"{ws_base}/api/websocket"

    return (
        supervisor_token,
        "http://supervisor/core/api/states",
        "ws://supervisor/core/websocket",
    )


def ha_token_error(env: Mapping[str, str] | None = None) -> str | None:
    """Return a user-visible error when no Home Assistant token is configured."""
    env = os.environ if env is None else env
    ha_url = (env.get("HA_URL") or "").strip()
    ha_token = (env.get("HA_TOKEN") or "").strip()
    supervisor_token = (env.get("SUPERVISOR_TOKEN") or "").strip()
    if ha_token or supervisor_token:
        return None
    if ha_url:
        return (
            "HA_TOKEN is not set: provide a Home Assistant Long-Lived Access Token "
            "(Home Assistant > Profile > Security > Long-lived access tokens) "
            "alongside HA_URL in standalone Docker mode"
        )
    return (
        "No Home Assistant credentials found: set HA_URL and HA_TOKEN for standalone "
        "Docker, or run the app as a Home Assistant Supervisor add-on"
    )


def should_enforce_ingress_peer(env: Mapping[str, str] | None = None) -> bool:
    """Return True when HTTP requests must originate from the Supervisor Ingress proxy."""
    env = os.environ if env is None else env
    raw = (env.get("ALLOW_DIRECT_ACCESS") or "").strip().lower()
    if raw in {"1", "true", "yes", "on"}:
        return False
    if raw in {"0", "false", "no", "off"}:
        return True
    has_supervisor = bool((env.get("SUPERVISOR_TOKEN") or "").strip())
    has_ha_url = bool((env.get("HA_URL") or "").strip())
    return has_supervisor and not has_ha_url


_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "0.0.0.0"}


def _url_host(url: str) -> str:
    try:
        return urlparse(url).hostname or ""
    except ValueError:
        return ""


def ha_connection_error(target: str, error: BaseException) -> RuntimeError:
    """Turn a network-level Home Assistant failure into an actionable message.

    Standalone Docker users see this in the dashboard source status; the raw
    ``[Errno 111] Connection refused`` text does not name the attempted address
    or the deployment trap that usually causes it.
    """
    detail = " ".join(str(error).split()) or type(error).__name__
    message = f"Could not reach Home Assistant at {target}: {detail}."
    if _url_host(target) in _LOCAL_HOSTS:
        message += (
            " HA_URL points at localhost, which inside the dashboard container is the dashboard itself, "
            "not Home Assistant. Point HA_URL at the Docker host instead, for example "
            "http://host.docker.internal:8123 (requires the host.docker.internal:host-gateway mapping "
            "from docker-compose.yml) or the host LAN IP address."
        )
    else:
        message += (
            " Check that this address is reachable from inside the dashboard container: use the Docker "
            "host address (host.docker.internal with the host-gateway mapping, or the host LAN IP), "
            "confirm the Home Assistant port, and make sure no firewall rejects the connection."
        )
    return RuntimeError(message)


def standalone_ha_url_warning(env: Mapping[str, str] | None = None) -> str | None:
    """Warn about an HA_URL that can never work from inside the container.

    Only ``localhost``-style hosts are flagged; they are reported at startup so
    ``docker logs`` explains the failure before the first poll completes.
    """
    env = os.environ if env is None else env
    ha_url = (env.get("HA_URL") or "").strip()
    if not ha_url or _url_host(ha_url) not in _LOCAL_HOSTS:
        return None
    return (
        "HA_URL points at localhost, which inside the dashboard container is the dashboard itself, "
        "not Home Assistant; use http://host.docker.internal:8123 (with the host-gateway mapping) "
        "or the host LAN IP instead"
    )


def fetch_vicare_entities(
    token: str | None,
    api_url: str = "http://supervisor/core/api/states",
    websocket_url: str = "ws://supervisor/core/websocket",
    websocket_connector=None,
) -> list[dict]:
    if not token:
        raise RuntimeError("Home Assistant API token is unavailable")
    if websocket_connector is None:
        from websocket import create_connection

        websocket_connector = create_connection

    try:
        connection = websocket_connector(websocket_url, timeout=10)
    except Exception as error:
        raise ha_connection_error(websocket_url, error) from None
    try:
        greeting = json.loads(connection.recv())
        if greeting.get("type") != "auth_required":
            raise RuntimeError("Home Assistant WebSocket did not request authentication")
        connection.send(json.dumps({"type": "auth", "access_token": token}))
        auth_result = json.loads(connection.recv())
        if auth_result.get("type") != "auth_ok":
            raise RuntimeError("Home Assistant WebSocket authentication failed")
        connection.send(json.dumps({"id": 1, "type": "config/entity_registry/list"}))
        registry_result = json.loads(connection.recv())
        if registry_result.get("type") != "result" or not registry_result.get("success"):
            raise RuntimeError("Home Assistant could not list the entity registry")
        entity_ids = {
            entry["entity_id"]
            for entry in registry_result.get("result", [])
            if entry.get("platform") == "vicare"
            and entry.get("disabled_by") is None
            and entry.get("entity_id", "").split(".", 1)[0]
            in {"sensor", "binary_sensor", "climate", "water_heater"}
        }
        area_by_id = {}
        connection.send(json.dumps({"id": 2, "type": "config/area_registry/list"}))
        areas_result = json.loads(connection.recv())
        if areas_result.get("type") == "result" and areas_result.get("success"):
            area_by_id = {
                area["area_id"]: area.get("name")
                for area in areas_result.get("result", [])
                if area.get("area_id") and area.get("name")
            }
        entity_area = {
            entry["entity_id"]: area_by_id.get(entry.get("area_id"))
            for entry in registry_result.get("result", [])
            if entry.get("entity_id") in entity_ids
        }
        entity_metadata = {
            entry["entity_id"]: {
                "translation_key": entry.get("translation_key"),
            }
            for entry in registry_result.get("result", [])
            if entry.get("entity_id") in entity_ids
        }
    finally:
        connection.close()

    if not entity_ids:
        return []
    request = Request(
        api_url,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        method="GET",
    )
    try:
        with urlopen(request, timeout=10) as response:
            states = json.loads(response.read())
    except HTTPError as error:
        if error.code in {401, 403}:
            raise RuntimeError("Home Assistant API authentication failed") from None
        raise RuntimeError(f"Home Assistant API returned HTTP {error.code}") from None
    except (OSError, URLError) as error:
        raise ha_connection_error(api_url, error) from None
    return [
        {
            "entity_id": entity["entity_id"],
            "state": entity.get("state", "unknown"),
            "last_updated": entity.get("last_updated"),
            "attributes": {
                key: entity.get("attributes", {}).get(key)
                for key in (
                    "friendly_name", "unit_of_measurement", "device_class",
                    "current_temperature", "temperature", "current_humidity", "hvac_action",
                )
                if entity.get("attributes", {}).get(key) is not None
            },
            "area": entity_area.get(entity["entity_id"]),
            **entity_metadata[entity["entity_id"]],
        }
        for entity in states
        if entity.get("entity_id") in entity_ids
    ]


class ControllerPoller:
    """Share one read-only controller poll between scheduled and manual refreshes."""

    def __init__(self, options: dict, state: DashboardState):
        self.options = options
        self.state = state
        self.controller = ControllerClient(options["controller_url"], options["session_cookie"])
        self._lock = threading.Lock()

    def refresh(self) -> bool:
        if not self._lock.acquire(blocking=False):
            return False
        try:
            if not self.options["controller_url"] or not self.options["session_cookie"]:
                raise RuntimeError("Missing controller options")
            self.state.update_2701(self.controller.fetch_snapshot())
            return True
        except Exception:
            message = "2701 poll failed; check URL, PHPSESSID, and controller availability"
            self.state.fail("2701", message)
            raise RuntimeError(message) from None
        finally:
            self._lock.release()


def poll_forever(options: dict, state: DashboardState, stop: threading.Event,
                 controller: ControllerPoller | None = None,
                 env: Mapping[str, str] | None = None) -> None:
    controller = controller or ControllerPoller(options, state)
    token, api_url, websocket_url = resolve_ha_config(env)
    while not stop.is_set():
        try:
            controller.refresh()
        except RuntimeError:
            pass
        try:
            token_error = ha_token_error(env)
            if token_error:
                raise RuntimeError(token_error)
            entities = fetch_vicare_entities(token, api_url=api_url, websocket_url=websocket_url)
            if not entities:
                raise RuntimeError("No enabled ViCare reading entities were found in Home Assistant")
            state.update_vicare(entities)
        except Exception as error:
            state.fail("vicare", str(error))
        stop.wait(options["poll_seconds"])


def main() -> None:
    from http.server import ThreadingHTTPServer

    options = read_options()
    state = DashboardState(options["poll_seconds"])
    stop = threading.Event()
    controller = ControllerPoller(options, state)
    enforce_ingress_peer = should_enforce_ingress_peer()
    ha_url_warning = standalone_ha_url_warning()
    if ha_url_warning:
        # Surface misconfigured standalone Docker setups in `docker logs` too.
        print(f"WARNING: {ha_url_warning}", file=sys.stderr)
    threading.Thread(target=poll_forever, args=(options, state, stop, controller), daemon=True).start()
    server = ThreadingHTTPServer(("0.0.0.0", options["port"]), make_handler(
        state, enforce_ingress_peer=enforce_ingress_peer, refresh_2701=controller.refresh))
    try:
        server.serve_forever()
    finally:
        stop.set()
        server.server_close()


if __name__ == "__main__":
    main()
