# Lifeclub shared weekend plan

The public site remains on Random-projects GitHub Pages. This isolated service holds only two days' activity IDs, durations, start/end settings, revision and historical snapshots. It does not import, connect to, or authenticate with LIFE OS.

- Endpoint: `GET/PUT /api/lifeclub-2026-12`, JSON, no credentials. It is intentionally editable by anyone who can reach the weekend plan; it is not suitable for confidential information.
- SQLite transactions and monotonically increasing revisions: different item changes merge; conflicting edits are rejected with HTTP 409. No last-writer-wins replacement. The browser retains pending edits locally and offers explicit resolution.
- The API accepts only known activity IDs, numeric durations and bounded times. No free text, no database access endpoint.
- Client local filters/theme/day are not shared; plan data is shared. Existing local-only plans can be explicitly imported after initial connection.
- Local tests: `cd lifeclub-server && python -m unittest -v test_sync`. Browser tests: install Python playwright and Chromium, then `python lifeclub-server/test_browser.py` from repository root.

Deployment: authorized VPS administrator runs `sudo bash lifeclub-server/install.sh` after copying this directory to the host. This creates a separate systemd service/user, a private SQLite directory, and a distinct Caddy virtual host `lifeclub.137-22-146-109.sslip.io`. Do not reuse the LIFE OS database, API keys, or credentials. Verify the public HTTPS GET before declaring the frontend synced. Existing Caddy configuration is validated before reload. Deployment needs an authorized server channel; GitHub Pages alone cannot run this backend.

Icons: subset of published Counter / Fluent UI System Icons regular font; no redrawn artwork. MIT license included.
