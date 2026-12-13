import {
  HISTORY_KEY,
  THEME_KEY,
  barWidth,
  buildRunBody,
  clampNumber,
  formatClock,
  formatDuration,
  formatNumber,
  formatPercent,
  historyLabel,
  metricTone,
  parseHash,
  pickEngine,
  pushHistory,
  validateHistory,
} from "./logic.js";

const $ = (selector, root = document) => root.querySelector(selector);

const state = {
  engines: [],
  meta: null,
  health: null,
  engine: null,
  history: [],
  busy: false,
  lastBundle: null,
};

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === null || value === undefined) continue;
    if (key === "class") node.className = value;
    else if (key === "text") node.textContent = value;
    else if (key === "dataset") Object.assign(node.dataset, value);
    else node.setAttribute(key, String(value));
  }
  for (const child of children) {
    if (child === null || child === undefined) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

async function api(path, options = {}) {
  const headers = { Accept: "application/json", ...(options.headers || {}) };
  if (options.body) headers["Content-Type"] = "application/json";
  const response = await fetch(path, { ...options, headers });
  let payload = null;
  try { payload = await response.json(); } catch { /* handled below */ }
  if (!response.ok || payload?.ok === false) {
    throw new Error(payload?.error || `${response.status} ${response.statusText}`);
  }
  return payload;
}

function storageGet(key, fallback) {
  try {
    const value = localStorage.getItem(key);
    return value === null ? fallback : value;
  } catch { return fallback; }
}

function storageSet(key, value) {
  try { localStorage.setItem(key, value); } catch { /* storage may be blocked */ }
}

function initTheme() {
  const saved = storageGet(THEME_KEY, "");
  document.documentElement.dataset.theme = saved === "light" ? "light" : "dark";
  $("#theme-toggle").addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    storageSet(THEME_KEY, next);
  });
}

function loadHistory() {
  try {
    state.history = validateHistory(JSON.parse(storageGet(HISTORY_KEY, "[]")));
  } catch { state.history = []; }
  renderHistory();
}

function persistHistory() {
  storageSet(HISTORY_KEY, JSON.stringify(state.history));
}

function showError(message) {
  $("#error-text").textContent = message;
  $("#error-banner").hidden = false;
}

function clearError() {
  $("#error-banner").hidden = true;
  $("#error-text").textContent = "";
}

function setStatus(text, kind = "") {
  const node = $("#run-status");
  node.textContent = text;
  node.className = `status ${kind}`.trim();
}

function setBusy(busy) {
  state.busy = busy;
  const button = $("#run-button");
  button.disabled = busy;
  button.textContent = busy ? "Running…" : "Run simulation";
  $(".result-panel").setAttribute("aria-busy", busy ? "true" : "false");
}

function updateHash(engineId) {
  const next = `#${engineId}`;
  if (window.location.hash !== next) {
    window.history.replaceState(null, "", next);
  }
}

function renderEngineList() {
  const list = $("#engine-list");
  list.replaceChildren();
  for (const engine of state.engines) {
    const active = engine.id === state.engine?.id;
    const button = el("button", {
      type: "button",
      class: `engine-button${active ? " active" : ""}`,
      dataset: { engine: engine.id },
      "aria-current": active ? "true" : "false",
    },
      el("span", { class: "engine-dot", "aria-hidden": "true" }),
      el("span", { class: "engine-copy" },
        el("span", { class: "engine-name", text: engine.name }),
        el("span", { class: "engine-meta", text: `${engine.category} · ${engine.params.length} params` })),
    );
    button.addEventListener("click", () => selectEngine(engine.id));
    list.append(button);
  }
}

function renderParams(values = null) {
  const engine = state.engine;
  const host = $("#params-fields");
  host.replaceChildren();
  $("#param-count").textContent = engine.params.length
    ? `${engine.params.length} controls`
    : "no parameters";

  if (!engine.params.length) {
    host.append(el("p", { class: "empty-params", text: "This engine runs with fixed seeded inputs." }));
    return;
  }

  for (const spec of engine.params) {
    const input = el("input", {
      type: "number",
      name: spec.key,
      id: `param-${spec.key}`,
      min: spec.min,
      max: spec.max,
      step: spec.step,
      inputmode: spec.type === "int" ? "numeric" : "decimal",
    });
    input.value = values?.[spec.key] ?? spec.default;
    input.addEventListener("change", () => {
      input.value = clampNumber(input.value, spec);
    });
    const label = el("label", { class: "param", for: `param-${spec.key}` },
      el("span", { class: "param-top" },
        el("span", { class: "param-label", text: spec.label }),
        el("code", { class: "param-key", text: spec.key })),
      input,
      el("span", { class: "param-help", text: spec.help || "" }),
    );
    host.append(label);
  }
}

function readParams() {
  const values = {};
  for (const spec of state.engine.params) {
    const input = $(`#param-${spec.key}`);
    const value = clampNumber(input.value, spec);
    input.value = value;
    values[spec.key] = value;
  }
  return values;
}

function selectEngine(engineId, { autoRun = true, params = null } = {}) {
  const engine = pickEngine(state.engines, engineId);
  if (!engine) return;
  const changed = state.engine?.id !== engine.id;
  state.engine = engine;
  document.documentElement.dataset.engine = engine.id;
  updateHash(engine.id);
  renderEngineList();
  $("#engine-category").textContent = `${engine.category} engine`;
  $("#engine-title").textContent = engine.name;
  $("#engine-description").textContent = engine.description;
  renderParams(params);
  if (changed) {
    state.lastBundle = null;
    $("#result-content").hidden = true;
    $("#result-empty").hidden = false;
    setStatus("Idle");
  }
  clearError();
  if (autoRun) runEngine();
}

function makeMetric(metric) {
  const tone = metricTone(metric.tone);
  return el("div", { class: `metric ${tone}` },
    el("span", { class: "metric-label", text: metric.label }),
    el("strong", { class: "metric-value", text: metric.value }),
  );
}

function formatBarValue(bar) {
  if (Number(bar.max) === 1 && Number(bar.value) <= 1) return formatPercent(bar.value);
  return formatNumber(bar.value, 3);
}

function makeBar(bar, index) {
  const width = barWidth(bar.value, bar.max);
  const progress = el("progress", {
    class: "bar-progress",
    max: 100,
    value: width,
    "aria-label": `${bar.label}: ${formatBarValue(bar)}`,
  });
  const row = el("div", { class: `bar-row tone-${index % 4}` },
    el("span", { class: "bar-label", text: bar.label }),
    progress,
    el("span", { class: "bar-value", text: formatBarValue(bar) }),
  );
  return row;
}

function renderResult(bundle) {
  $("#result-empty").hidden = true;
  $("#result-content").hidden = false;
  $("#metrics").replaceChildren(...(bundle.summary || []).map(makeMetric));
  $("#bars").replaceChildren(...(bundle.bars || []).map(makeBar));
  $("#bar-note").textContent = bundle.bar_note || "";
  $("#insight").textContent = bundle.insight || "";
  const params = Object.entries(bundle.params || {})
    .map(([key, value]) => `${key}=${value}`).join(", ") || "fixed inputs";
  $("#result-meta").textContent = `${formatClock(bundle.generated_at)} · ${formatDuration(bundle.duration_ms)} · ${params}`;
  $("#raw-json").textContent = JSON.stringify(bundle.result ?? bundle, null, 2);
  state.lastBundle = bundle;
}

async function runEngine() {
  if (!state.engine || state.busy) return;
  setBusy(true);
  clearError();
  setStatus("Running…", "running");
  try {
    const bundle = await api("/api/run", {
      method: "POST",
      body: JSON.stringify(buildRunBody(state.engine.id, readParams())),
    });
    renderResult(bundle);
    state.history = pushHistory(state.history, bundle);
    persistHistory();
    renderHistory();
    setStatus(`Done · ${formatDuration(bundle.duration_ms)}`, "ok");
  } catch (error) {
    setStatus("Failed", "bad");
    showError(error.message || "Could not run the simulation.");
  } finally {
    setBusy(false);
  }
}

function renderHistory() {
  const list = $("#history-list");
  list.replaceChildren();
  if (!state.history.length) {
    list.append(el("li", { class: "empty-history", text: "No runs yet. Results are stored locally in this browser." }));
    return;
  }
  for (const entry of state.history) {
    const button = el("button", { type: "button", class: "history-item" },
      el("span", { class: "history-main" },
        el("strong", { text: entry.name }),
        el("span", { class: "muted small", text: historyLabel(entry) })),
      el("span", { class: "history-time", text: formatClock(entry.generated_at) }),
    );
    button.addEventListener("click", () => {
      selectEngine(entry.engine, { autoRun: false, params: entry.params });
      runEngine();
    });
    list.append(button);
  }
}

async function copyJson() {
  const button = $("#copy-json");
  const text = $("#raw-json").textContent;
  try {
    await navigator.clipboard.writeText(text);
    button.textContent = "Copied";
  } catch {
    button.textContent = "Copy failed";
  }
  window.setTimeout(() => { button.textContent = "Copy"; }, 1500);
}

function downloadJson() {
  const engine = state.engine?.id || "result";
  const blob = new Blob([$("#raw-json").textContent], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = el("a", { href: url, download: `frontierforge-${engine}.json` });
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function renderShell() {
  const name = state.meta?.name || "FrontierForge";
  document.title = `${name} Console`;
  $("#repo-tagline").textContent = state.meta?.tagline || "Seven CPU simulation engines";
  $("#footer-note").textContent = state.meta?.footer
    || "Local GUI · CPU simulation · synthetic/demo data only";
  $("#footer-version").textContent = `${name} v${state.health?.version || state.meta?.version || "2.0.0"}`;
  $("#engine-count").textContent = `${state.engines.length} available`;
  const badge = $("#api-status");
  badge.textContent = state.health?.status === "ok" ? "API online" : "API offline";
  badge.className = `pill ${state.health?.status === "ok" ? "ok" : "bad"}`;
}

async function boot() {
  initTheme();
  loadHistory();
  $("#run-button").addEventListener("click", runEngine);
  $("#reset-button").addEventListener("click", () => {
    renderParams();
    clearError();
    setStatus("Reset");
  });
  $("#params-form").addEventListener("submit", (event) => {
    event.preventDefault();
    runEngine();
  });
  $("#copy-json").addEventListener("click", copyJson);
  $("#download-json").addEventListener("click", downloadJson);
  $("#clear-history").addEventListener("click", () => {
    state.history = [];
    persistHistory();
    renderHistory();
  });
  window.addEventListener("hashchange", () => {
    const id = parseHash(window.location.hash);
    if (id && id !== state.engine?.id) selectEngine(id);
  });

  try {
    const [health, meta, engines] = await Promise.all([
      api("/api/health"), api("/api/meta"), api("/api/engines"),
    ]);
    state.health = health;
    state.meta = meta;
    state.engines = engines.engines || [];
    if (!state.engines.length) throw new Error("The backend returned no engines.");
    renderShell();
    const wanted = parseHash(window.location.hash);
    selectEngine(wanted || state.engines[0].id);
  } catch (error) {
    const badge = $("#api-status");
    badge.textContent = "API offline";
    badge.className = "pill bad";
    setStatus("Offline", "bad");
    showError(error.message || "Could not reach the backend.");
  }
}

boot();
