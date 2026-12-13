# Local GUI

The FrontierForge console is a local, dependency-free browser UI for the seven
CPU simulation engines. It is an experiment dashboard, not a product, hardware
interface, or safety case.

## Run

```bash
.venv/bin/python -m gui.backend.server
# open http://127.0.0.1:18112
```

The server binds `127.0.0.1` by default. Use `--host` or `--port` only when a
different local binding is intended. Docker startup binds inside the container:

```bash
docker build -f gui/Dockerfile -t frontierforge:gui .
docker run --rm -p 127.0.0.1:18112:18112 --read-only --tmpfs /tmp frontierforge:gui
```

The runtime image drops to UID 10001, has a read-only filesystem, drops all
capabilities when started with the command above, and exposes a health check.

## Files

| Path | Purpose |
| --- | --- |
| `gui/backend/engines.py` | Engine registry, parameter bounds, validation, summaries and bars |
| `gui/backend/server.py` | Stdlib HTTP API, static files, request limits and security headers |
| `gui/frontend/index.html` | Accessible dashboard shell |
| `gui/frontend/app.js` | Browser state, forms, API calls, result rendering and history |
| `gui/frontend/logic.js` | Pure helpers tested directly by Node |
| `gui/frontend/styles.css` | Responsive dark/light layout, focus states and reduced-motion support |
| `gui/tests/` | Python backend and frontend-contract tests |
| `gui/frontend/logic.test.js` | Node built-in test suite for pure frontend logic |
| `gui/run_tests.sh` | Local or Docker test runner |
| `gui/repo.json` | Display metadata; no external links or network calls |

No third-party Python packages or frontend build step is used.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Status, version, engine count and uptime |
| `GET` | `/api/meta` | Repository display metadata |
| `GET` | `/api/engines` | Public engine catalog and parameter specs |
| `POST` | `/api/run` | Run one engine with validated parameters |
| `GET` | `/` and static files | Frontend assets |

Run request:

```json
{"engine": "quantum", "params": {"qubits": 4, "angle_steps": 9}}
```

Every engine accepts an empty `params` object and applies defaults. Unknown
engines, unknown parameters, non-integer integer fields, out-of-range values and
`failures > trials` are rejected with HTTP 400. Responses are JSON with `ok`,
`engine`, `params`, `summary`, `bars`, `insight`, `duration_ms`, `generated_at`
and the raw `result`.

| Engine id | Parameters (default; bounds) |
| --- | --- |
| `quantum` | `qubits` 4; 2-8. `angle_steps` 9; 3-40 |
| `neuro` | Fixed synthetic event stream; no tunable parameters |
| `risk` | `failures` 3; 0-500. `trials` 40; 1-5000. `threshold` 0.1; 0.01-0.99 |
| `photonic` | `ports` 4; 3-8. `per_class` 30; 4-80. `seed` 7; 0-999999. `sweeps` 6; 1-12 |
| `cellular` | `size` 12; 4-32. `steps` 30; 1-120. `noise` 0.15; 0-1. `seed` 11; 0-999999 |
| `reversible` | `temperature` 300.15 K; 200-400 |
| `reservoir` | `length` 300; 80-600. `units` 40; 8-80. `seed` 3; 0-999999 |

## Security and limits

- Binds loopback by default; no authentication is provided, so do not expose it.
- Runs only the fixed engine registry, not arbitrary code or user modules.
- Rejects unknown parameters and validates every value again in the backend.
- Limits JSON bodies to 64 KiB and rejects non-`application/json` POSTs.
- Serves only files inside `gui/frontend`; path traversal returns 403/404.
- Sends CSP (`default-src 'self'`), `nosniff`, `DENY` framing, no-referrer and
  no-store headers. There are no external assets, inline scripts or inline styles.
- Does not write the repository or call external services.
- Uses synthetic fixtures and seeded generators only. No personal, health,
  secret or restricted data is required.

## Tests

```bash
./gui/run_tests.sh           # 14 Python + 9 Node tests
./gui/run_tests.sh --docker  # backend and frontend suites in containers
```

The Python suite starts the real threaded server on an ephemeral port and checks
health, metadata, the engine catalog, all seven default engine runs, custom
parameters, rejection paths, body limits, methods, traversal protection, static
delivery and frontend contracts. The Node suite covers parameter clamping,
request shape, hash parsing, formatting, bar bounds and safe history handling.
