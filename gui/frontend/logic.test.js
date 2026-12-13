import test from "node:test";
import assert from "node:assert/strict";

import {
  MAX_HISTORY,
  barWidth,
  buildRunBody,
  clampNumber,
  formatClock,
  formatDuration,
  formatNumber,
  formatPercent,
  historyLabel,
  makeHistoryEntry,
  metricTone,
  parseHash,
  pickEngine,
  pushHistory,
  validateHistory,
} from "./logic.js";

const intSpec = { type: "int", default: 4, min: 2, max: 8 };

test("clampNumber clamps, rounds integers and falls back", () => {
  assert.equal(clampNumber("6.7", intSpec), 7);
  assert.equal(clampNumber(99, intSpec), 8);
  assert.equal(clampNumber(-3, intSpec), 2);
  assert.equal(clampNumber("not-a-number", intSpec), 4);
  assert.equal(clampNumber("0.25", { type: "float", default: 0.1, min: 0, max: 1 }), 0.25);
});

test("buildRunBody copies params into the API shape", () => {
  const params = { qubits: 4 };
  const body = buildRunBody("quantum", params);
  assert.deepEqual(body, { engine: "quantum", params: { qubits: 4 } });
  assert.notEqual(body.params, params);
});

test("parseHash accepts safe engine ids only", () => {
  assert.equal(parseHash("#photonic"), "photonic");
  assert.equal(parseHash("#/risk"), "risk");
  assert.equal(parseHash("#Bad Value!"), "");
  assert.equal(parseHash(""), "");
});

test("pickEngine matches by id and falls back to the first engine", () => {
  const engines = [{ id: "a" }, { id: "b" }];
  assert.equal(pickEngine(engines, "b").id, "b");
  assert.equal(pickEngine(engines, "missing").id, "a");
  assert.equal(pickEngine([], "a"), null);
});

test("format helpers render stable strings", () => {
  assert.equal(formatNumber(1.2345), "1.23");
  assert.equal(formatNumber("x"), "—");
  assert.equal(formatPercent(0.456, 1), "45.6%");
  assert.equal(formatDuration(450), "450 ms");
  assert.equal(formatDuration(2500), "2.50 s");
  assert.equal(formatDuration(-1), "—");
  assert.match(formatClock("2026-01-02T03:04:05Z"), /:/);
  assert.equal(formatClock("not a date"), "—");
});

test("tone and bar helpers are bounded", () => {
  assert.equal(metricTone("good"), "good");
  assert.equal(metricTone("excellent"), "neutral");
  assert.equal(barWidth(0.5, 1), 50);
  assert.equal(barWidth(2, 1), 100);
  assert.equal(barWidth(-1, 1), 0);
  assert.equal(barWidth(1, 0), 0);
  assert.equal(barWidth("x", 1), 0);
});

test("history entries and labels are safe snapshots", () => {
  const bundle = {
    ok: true,
    engine: "quantum",
    name: "Quantum MaxCut",
    generated_at: "2026-01-02T03:04:05Z",
    duration_ms: 12,
    params: { qubits: 4 },
    summary: Array.from({ length: 6 }, (_, i) => ({ label: `m${i}`, value: "1" })),
    result: { huge: "not stored" },
  };
  const entry = makeHistoryEntry(bundle);
  assert.equal(entry.engine, "quantum");
  assert.equal(entry.summary.length, 4);
  assert.equal("result" in entry, false);
  assert.equal(makeHistoryEntry({ ok: false }), null);
  assert.equal(historyLabel(entry), "Quantum MaxCut · 12 ms");
});

test("pushHistory keeps newest entries up to the limit", () => {
  let history = [];
  for (let i = 0; i < MAX_HISTORY + 3; i += 1) {
    history = pushHistory(history, {
      ok: true, engine: "risk", name: `Run ${i}`, duration_ms: i,
    });
  }
  assert.equal(history.length, MAX_HISTORY);
  assert.equal(history[0].name, `Run ${MAX_HISTORY + 2}`);
});

test("validateHistory drops malformed entries and bounds strings", () => {
  const cleaned = validateHistory([
    { engine: "x".repeat(100), name: "n".repeat(200), duration_ms: "5",
      summary: [1, 2, 3, 4, 5, 6], params: { a: 1 } },
    { engine: 3, name: "bad", duration_ms: 1 },
    null,
  ]);
  assert.equal(cleaned.length, 1);
  assert.equal(cleaned[0].engine.length, 32);
  assert.equal(cleaned[0].name.length, 120);
  assert.equal(cleaned[0].duration_ms, 5);
  assert.equal(cleaned[0].summary.length, 4);
  assert.deepEqual(validateHistory("nope"), []);
});
