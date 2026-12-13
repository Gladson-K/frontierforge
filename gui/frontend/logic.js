export const HISTORY_KEY = "frontierforge.history.v1";
export const THEME_KEY = "frontierforge.theme.v1";
export const MAX_HISTORY = 8;

const TONES = new Set(["good", "warn", "bad", "neutral"]);

export function clampNumber(raw, spec) {
  const fallback = Number(spec?.default ?? 0);
  const value = typeof raw === "number" ? raw : Number.parseFloat(raw);
  if (!Number.isFinite(value)) return fallback;
  const min = Number.isFinite(spec?.min) ? spec.min : value;
  const max = Number.isFinite(spec?.max) ? spec.max : value;
  const clamped = Math.min(max, Math.max(min, value));
  return spec?.type === "int" ? Math.round(clamped) : clamped;
}

export function buildRunBody(engineId, params) {
  return { engine: String(engineId), params: { ...(params || {}) } };
}

export function parseHash(hash) {
  const value = String(hash || "").replace(/^#\/?/, "").trim();
  return /^[a-z0-9_-]{1,32}$/i.test(value) ? value : "";
}

export function pickEngine(engines, id) {
  const list = Array.isArray(engines) ? engines : [];
  return list.find((engine) => engine.id === id) || list[0] || null;
}

export function formatNumber(value, digits = 2) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return number.toFixed(digits);
}

export function formatPercent(value, digits = 1) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return `${(number * 100).toFixed(digits)}%`;
}

export function formatDuration(ms) {
  const number = Number(ms);
  if (!Number.isFinite(number) || number < 0) return "—";
  if (number < 1000) return `${number.toFixed(0)} ms`;
  return `${(number / 1000).toFixed(2)} s`;
}

export function formatClock(iso) {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleTimeString([], {
    hour: "2-digit", minute: "2-digit", second: "2-digit",
  });
}

export function metricTone(tone) {
  return TONES.has(tone) ? tone : "neutral";
}

export function barWidth(value, max) {
  const number = Number(value);
  const ceiling = Number(max);
  if (!Number.isFinite(number) || !Number.isFinite(ceiling) || ceiling <= 0) return 0;
  const width = (Math.max(0, number) / ceiling) * 100;
  return Math.round(Math.min(100, width) * 10) / 10;
}

export function historyLabel(entry) {
  if (!entry || !entry.name) return "Result";
  return `${entry.name} · ${formatDuration(entry.duration_ms)}`;
}

export function makeHistoryEntry(bundle) {
  if (!bundle || !bundle.ok) return null;
  return {
    engine: String(bundle.engine || ""),
    name: String(bundle.name || bundle.engine || "Result"),
    generated_at: String(bundle.generated_at || new Date().toISOString()),
    duration_ms: Number(bundle.duration_ms || 0),
    params: { ...(bundle.params || {}) },
    summary: Array.isArray(bundle.summary) ? bundle.summary.slice(0, 4) : [],
  };
}

export function pushHistory(history, bundle, limit = MAX_HISTORY) {
  const entry = makeHistoryEntry(bundle);
  if (!entry) return Array.isArray(history) ? history.slice() : [];
  return [entry, ...(Array.isArray(history) ? history : [])].slice(0, limit);
}

export function validateHistory(value) {
  if (!Array.isArray(value)) return [];
  return value
    .filter((entry) => entry && typeof entry.engine === "string"
      && typeof entry.name === "string" && Number.isFinite(Number(entry.duration_ms)))
    .slice(0, MAX_HISTORY)
    .map((entry) => ({
      engine: entry.engine.slice(0, 32),
      name: entry.name.slice(0, 120),
      generated_at: String(entry.generated_at || ""),
      duration_ms: Number(entry.duration_ms),
      params: entry.params && typeof entry.params === "object" ? entry.params : {},
      summary: Array.isArray(entry.summary) ? entry.summary.slice(0, 4) : [],
    }));
}
