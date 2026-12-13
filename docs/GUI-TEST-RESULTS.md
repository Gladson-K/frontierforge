# GUI test results

Recorded: 2026-12-13. Environment: Python 3.12.3, Node v24.22.2, Docker 29.1.3.
No external model or hosted API was used for these tests.

## Local verification

```bash
./gui/run_tests.sh
```

Result: **23/23 checks passed** (14 Python tests, 9 Node tests).

Backend and frontend-contract tests (`python -m unittest discover -s gui/tests -v`):

| Testcase | Result |
| --- | --- |
| `test_custom_parameters_are_applied` | ok |
| `test_every_engine_runs_with_defaults` | ok |
| `test_head_returns_no_body` | ok |
| `test_health_and_security_headers` | ok |
| `test_invalid_requests_are_rejected` | ok |
| `test_meta_and_engine_catalog` | ok |
| `test_method_and_path_errors` | ok |
| `test_path_traversal_is_blocked` | ok |
| `test_static_frontend_is_served` | ok |
| `test_css_supports_theme_responsiveness_and_motion_preferences` | ok |
| `test_html_is_accessible_and_self_contained` | ok |
| `test_logic_module_exports_testable_helpers` | ok |
| `test_required_dom_hooks_exist` | ok |
| `test_scripts_are_module_and_escape_unsafe_patterns` | ok |

Frontend logic tests (`node --test gui/frontend/logic.test.js`):

| Testcase | Result |
| --- | --- |
| `clampNumber clamps, rounds integers and falls back` | pass |
| `buildRunBody copies params into the API shape` | pass |
| `parseHash accepts safe engine ids only` | pass |
| `pickEngine matches by id and falls back to the first engine` | pass |
| `format helpers render stable strings` | pass |
| `tone and bar helpers are bounded` | pass |
| `history entries and labels are safe snapshots` | pass |
| `pushHistory keeps newest entries up to the limit` | pass |
| `validateHistory drops malformed entries and bounds strings` | pass |

The Python suite exercised all seven engines with defaults, including the
reversible truth table, plus custom quantum and risk parameters, validation
failures, a 70 KiB rejected body, wrong content type, malformed JSON, method
errors, path traversal, static delivery and security headers.

## Docker verification

```bash
docker build -f gui/Dockerfile -t frontierforge-gui .
docker build -f gui/Dockerfile.test -t frontierforge-gui-backend-test .
docker build -f gui/Dockerfile.frontend-test -t frontierforge-gui-frontend-test .
docker run --rm frontierforge-gui-backend-test
docker run --rm frontierforge-gui-frontend-test
```

Result: all three images built; **14/14 Python tests** and **9/9 Node tests**
passed in containers.

Runtime smoke test:

```bash
docker run -d --rm --name frontierforge-gui-smoke \
  -p 127.0.0.1:18112:18112 --read-only --tmpfs /tmp frontierforge-gui
curl -fsS http://127.0.0.1:18112/api/health
curl -fsS http://127.0.0.1:18112/api/engines
curl -fsS -X POST -H 'Content-Type: application/json' \
  -d '{"engine":"quantum","params":{"qubits":3}}' \
  http://127.0.0.1:18112/api/run
```

Observed: health returned `status: ok`, version `2.0.0`, `engine_count: 7`;
the catalog returned all seven engines; the quantum run returned `ok: true` with
`qubits: 3`.

## Residual risk

- This is not a browser end-to-end test. The frontend is covered by Node unit
  tests, HTML/DOM-contract checks and live API smoke tests, not by Playwright or
  a real browser session.
- No visual review at mobile/desktop breakpoints was recorded.
- Results remain CPU simulations on synthetic fixtures; no advantage, hardware,
  energy, medical, safety or compliance claim is made.
