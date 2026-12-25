# Lifeclub shared plan (isolated)
The static page remains on GitHub Pages. The API stores only selected activity IDs, durations, start times and Sunday lunch time. Its SQLite database and revision history are separate from LIFE OS. No LIFE OS API, data, tokens, cookies or credentials are used by the browser. The public weekend plan is editable by visitors; no personal records may be placed in it.

The API is bound to localhost:18642 behind an isolated Caddy hostname. The GitHub Actions deployment requires a VPS administrator's dedicated SSH key and trusted host key for that host, kept in repository Secrets. Until HTTPS is available the page preserves local edits and shows its offline state. Install on an authorized VPS with `sudo bash install.sh`. 
Tests: `cd lifeclub-server && python -m unittest -v test_sync`; browser tests run against a temporary isolated database, not production.
Sunday time field `times.sun.end` represents lunch start (14:00 or 15:00). Saturday end is fixed at 17:00. A conflicting replacement of the Sunday activity is rejected with HTTP 409; independent edits merge.
