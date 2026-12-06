# Changelog

## 0.1.12

- Replaced raw network errors such as `[Errno 111] Connection refused` in standalone Docker mode with actionable messages: the failing Home Assistant address is named, and a targeted hint is added when `HA_URL` points at `localhost` (inside the container that is the dashboard itself, not Home Assistant).
- Added a startup warning in `docker logs` when `HA_URL` uses a localhost-style host that can never reach Home Assistant from inside the container.
- Documented the "Connection refused" troubleshooting path (host.docker.internal mapping, host LAN IP, port and firewall checks) in the README and `.env.example`.

## 0.1.11

- Replaced the generic "Home Assistant API token is unavailable" message in standalone Docker mode with actionable errors that name the missing variable (`HA_TOKEN` or `HA_URL`), so container configuration problems are easier to diagnose.
- Added a ready-to-use `docker-compose.yml` and `.env.example` for Home Assistant Container deployments, including a `host.docker.internal` mapping and fail-fast guards for missing required variables.
- Documented standalone Docker troubleshooting (exact environment variable names, Portainer stack variables) and corrected the outdated note that Home Assistant Container was unsupported.

## 0.1.10

- Added standalone Docker support for Home Assistant Container using `HA_URL` and `HA_TOKEN` (Long-Lived Access Token), while preserving full Home Assistant Supervisor and Ingress compatibility.
- Automatically enabled direct HTTP access on port `8099` in standalone mode (or via `ALLOW_DIRECT_ACCESS=true`) so the dashboard can be opened directly or embedded in a Home Assistant Webpage/iframe card.
- Added environment variable overrides (`CONTROLLER_URL`, `SESSION_COOKIE`, `POLL_MINUTES`, `PORT`) with optional `/data/options.json`.

## 0.1.9

- Improved active-zone detection by reading alternative controller indicator elements, so zone status no longer shows as unavailable when the controller reports it differently.
- Placed the room temperature and humidity charts side by side when there is enough space.
- Moved the 2701 refresh button into the 2701 last-update card.
- Moved the Back to overview button next to the room name and removed the Overview, System, and Settings tabs from room pages.

## 0.1.8

- Fixed active-zone detection by reading the seasonal indicator from the controller overview, with a detail-response fallback. Missing indicators now show an unavailable status instead of an inactive zone.
- Added a manual 2701 refresh button with progress, error feedback, and protection against overlapping polls. Refreshes only read controller data.
- Added charts for active zones, room temperatures and humidity, and available ViCare readings, with native units and accessible recent-reading tables.
- History retains up to 24 hours and 1,440 samples per source in memory, starts with actual collected readings, and resets when the app restarts.

## 0.1.7

- Renamed the app and its Home Assistant sidebar entry to "Viessmann Dashboard".
- The sidebar entry uses the thermometer icon configured since version 0.1.6.
- Translated all release notes into English and documented English as the required language for future changelog entries.

## 0.1.6

- Added a thermometer icon for the installed app and the Home Assistant sidebar.
- Added a "Back to overview" button to room views.
- Replaced the system color picker with an in-page dialog offering hue, saturation, lightness, and HEX input, with Apply and Cancel actions.
- Centered the slider thumbs on their color tracks.
- Aligned the System heading with the other pages by adding the "Details" label.
- Added brief feedback to buttons, preferences, and value previews while respecting reduced-motion settings.
- Made this changelog available in Home Assistant and added automated checks requiring updated versions and release notes for future releases.

## 0.1.5

- Reordered rooms, keeping Circuito diretto last.
- Matched the dimensions, value typography, and sliders of the temperature and humidity previews.
- Added selected heat pump energy consumption and temperature readings to the System view.
- Improved small-screen layouts and seasonal availability of the humidity preview.

## 0.1.4

- Bumped the app version to make the latest dashboard improvements available in Home Assistant.

## 0.1.3

- Redesigned the dashboard with dedicated room views, themes, languages, and customizable palettes.

## 0.1.2

- Fixed Python startup with the Supervisor environment.

## 0.1.1

- Added automatic discovery of ViCare entities exposed by Home Assistant.

## 0.1.0

- Initial app release with ViCare and Viessmann 2701 controller readings through Ingress.
