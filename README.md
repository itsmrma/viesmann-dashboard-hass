<img src="addon/viesmann_dashboard/icon.png" alt="Viessmann Dashboard thermometer icon" width="96" height="96">

# Viessmann Dashboard

A read-only Home Assistant app (add-on) combining ViCare entities exposed by Home Assistant with direct polling of a Viessmann 2701 controller.

## Current features

The Supervisor app is in [`addon/viesmann_dashboard`](addon/viesmann_dashboard). It provides a responsive browser dashboard through Home Assistant Ingress and appears in the sidebar as **Viessmann Dashboard**, with a thermometer icon.

- **Live overview and room views:** rooms are generated from 2701 zones and Home Assistant areas, with temperature, target temperature, humidity when available, season, and activity. Dedicated room pages include a **Back to overview** link, and the direct circuit appears last.
- **Automatic ViCare discovery:** enabled reading entities from Home Assistant's official ViCare integration are discovered through the Supervisor Home Assistant API.
- **System view:** selected heat pump readings are grouped into today's electricity consumption, water temperatures, and operation. Renamed entities and sensors assigned to areas are supported; available readings depend on the device, API plan, and enabled entities.
- **Themes and languages:** automatic, light, and dark modes; Italian and English; Forest, Ocean, Violet, and custom palettes. Preferences are saved in the browser.
- **Custom colors:** an in-page dialog provides hue, saturation, lightness, and HEX input for background, surface, and accent colors, with separate light/dark settings, Apply/Cancel actions, and contrast feedback.
- **Responsive interaction:** room panels stack on narrow screens, and brief action feedback respects reduced-motion preferences.
- **Independent source status:** each source is marked fresh, stale, or unavailable. Stale begins after two configured polling intervals; the last successful readings remain visible after a failure.
- **Manual 2701 refresh:** the header button reads controller data immediately, reports progress/errors, and prevents overlapping polls.
- **Charts:** active-zone counts, room temperatures/humidity, and selected ViCare readings use a rolling in-memory history of up to 24 hours (1,440 samples per source). History starts with collected readings and resets when the app restarts; native units remain separate, and recent-reading tables accompany the charts.

Temperature and humidity sliders are **local previews only**: they do not send commands or change device settings. Humidity preview is available only in summer for a linked zone; the season always comes from the controller.

## Preview

![Dashboard overview with room readings and independent source status](docs/images/overview-desktop-en.png)

Preview captured from the dashboard in English with **synthetic data**. More screenshots: [room view](docs/images/room-desktop-en.png), [system view](docs/images/system-desktop-en.png), [mobile overview](docs/images/overview-mobile-en.png), and [custom color dialog](docs/images/color-dialog-desktop-en.png).

## Installation and configuration

You can run **Viessmann Dashboard** either as a **Home Assistant Supervisor Add-on** (with Ingress) or as a **standalone Docker container** alongside **Home Assistant Container** (without Supervisor). Both modes share the `ghcr.io/itsmrma/viesmann-dashboard-hass:latest` image (`aarch64` and `amd64`).

### Option 1: Home Assistant Supervisor (Add-on + Ingress)

1. Add `https://github.com/itsmrma/viesmann-dashboard-hass` as a custom repository in the Home Assistant app store.
2. Install **Viessmann Dashboard**.
3. Configure the 2701 controller URL, its current `PHPSESSID` value, and the polling interval (1–60 minutes; default: 2).
4. Start the app and open the dashboard through Ingress. ViCare readings are discovered from enabled entities in Home Assistant's official ViCare integration.

### Option 2: Standalone Docker (Home Assistant Container)

When running without Supervisor, configure Home Assistant access via `HA_URL` and a Home Assistant **Long-Lived Access Token** (`HA_TOKEN`). Direct HTTP access on port `8099` is enabled automatically in standalone mode (or explicitly with `ALLOW_DIRECT_ACCESS=true`), so you can open `http://<HOST>:8099` in a browser or embed it in a Home Assistant **Webpage (iframe)** card.

A ready-to-use `docker-compose.yml` and `.env.example` are provided at the repository root. Copy `.env.example` to `.env`, fill in the values, and run `docker compose up -d`. The compose file fails fast with a clear message when `HA_TOKEN`, `CONTROLLER_URL`, or `SESSION_COOKIE` is missing.

**Troubleshooting "Home Assistant API token is unavailable" in standalone mode:** the dashboard reads exactly `HA_URL` and `HA_TOKEN` from its own container environment (plus `SUPERVISOR_TOKEN`, which only exists in add-on mode). Other variables — for example `HAMH_*` ones from unrelated stacks — are ignored. Verify the values reached the container with `docker exec viessmann-dashboard env` (both `HA_URL` and a non-empty `HA_TOKEN` must be listed). With Portainer, fill in the values in the stack's **Environment variables** section (empty fields mean unset); deployments via **Repository** require a `stack.env` file committed to the Git repository, and web-editor/upload deployments never read a `.env` file from the host. The dashboard image must be at least **0.1.10**, the first release with standalone Docker support.

**Troubleshooting `[Errno 111] Connection refused` in standalone mode:** the dashboard container resolved `HA_URL` but nothing accepted the connection, which almost always means the address is wrong from *inside* the container:

- `HA_URL` must **not** use `localhost` or `127.0.0.1`: inside the container those point at the dashboard itself, not Home Assistant. Use `http://host.docker.internal:8123` (with the `host.docker.internal:host-gateway` mapping from `docker-compose.yml`) or the host's LAN IP, e.g. `http://192.168.1.10:8123`.
- If you deploy without the repository compose file (for example a Portainer stack edited by hand), the `extra_hosts` mapping may be missing; add `host.docker.internal:host-gateway` under `extra_hosts` or switch to the host LAN IP.
- Confirm Home Assistant actually listens on that port (`8123` by default) and that a firewall on the Docker host does not reject traffic from the Docker bridge network.

Since version **0.1.12** the dashboard names the exact address it tried and adds these hints to the source status, and logs a startup warning when `HA_URL` uses a localhost-style host.

Example `docker-compose.yml` (equivalent to the one in this repository):

```yaml
services:
  viessmann-dashboard:
    image: ghcr.io/itsmrma/viesmann-dashboard-hass:latest
    container_name: viessmann-dashboard
    restart: unless-stopped
    ports:
      - "8099:8099"
    environment:
      # Home Assistant Container API (Long-Lived Access Token)
      HA_URL: "http://host.docker.internal:8123"
      HA_TOKEN: "your_long_lived_access_token"
      # Viessmann 2701 controller
      CONTROLLER_URL: "http://192.168.1.50"
      SESSION_COOKIE: "your_phpsessid"
      POLL_MINUTES: "2"
      # Optional overrides
      # PORT: "8099"
      # ALLOW_DIRECT_ACCESS: "true"
    extra_hosts:
      - "host.docker.internal:host-gateway"
```

Environment variables (`CONTROLLER_URL`, `SESSION_COOKIE`, `POLL_MINUTES`, `PORT`) also override `/data/options.json` if mounted.

The poller reads `index_refresh.php` and `zone_refresh.php?ids=<zone-id>` using the configured session cookie. It does not log in or renew the session automatically; replace the cookie when it expires and restart the container/app after changing its options.

See the [configuration and development guide](addon/viesmann_dashboard/DOCS.md) for details.

## Latest progress

The current app version is **0.1.12**. This release turns standalone Docker connection errors such as `[Errno 111] Connection refused` into actionable diagnostics that name the failing address and warn about the `localhost` trap. The 0.1.11 release added clearer standalone Docker token diagnostics and a ready-to-use compose file. Earlier releases added standalone Docker support for Home Assistant Container, room and system views, customizable palettes, mobile layout improvements, the internal color dialog, room back navigation, manual 2701 refresh, charts, and thermometer branding. The app and sidebar now share the **Viessmann Dashboard** name, and release notes are available in English in Home Assistant.

Read the [changelog](addon/viesmann_dashboard/CHANGELOG.md) for the full release history. Automated checks cover backend behavior, browser regressions, and release metadata. Verification details and screenshots are recorded for [issue #22](docs/issue-22/README.md) and [issue #24](docs/issue-24/README.md); checks on the installed app and physical PC/Mac/iOS devices remain in the consolidated [final release validation](addon/viesmann_dashboard/DOCS.md#final-release-validation).

## Development planning

Planning decisions are recorded in the [Wayfinder map](https://github.com/itsmrma/viesmann-dashboard-hass/issues/1). Agent and issue-tracker conventions are in [`AGENTS.md`](AGENTS.md) and [`docs/agents/`](docs/agents/); installed Matt Pocock skills are recorded in [`skills-lock.json`](skills-lock.json).

## License

This project is licensed under the [MIT License](LICENSE).

## Safety boundary

Write-capable controls remain outside this implementation and require a separate explicit scope decision.
