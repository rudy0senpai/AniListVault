/**
 * Authoritative Gacha Vault card tier tokens and media-type identities,
 * matching AnimeVault Gacha Cards.html.
 */

export const TIER_ORDER = Object.freeze(["SSS", "SS", "S", "A", "B", "C", "D", "E", "F"]);

export const TIER_SPECS = Object.freeze({
  SSS: Object.freeze({ c1: "#fff0a8", c2: "#ff9d1c", g: "255,190,60", holo: 0.95, stars: 5, winged: true }),
  SS:  Object.freeze({ c1: "#ffb3e6", c2: "#c13cff", g: "225,90,255", holo: 0.85, stars: 4, winged: true }),
  S:   Object.freeze({ c1: "#c9b8ff", c2: "#6d4bff", g: "130,100,255", holo: 0.75, stars: 4, winged: false }),
  A:   Object.freeze({ c1: "#9aefff", c2: "#2a8bff", g: "70,170,255", holo: 0.6, stars: 3, winged: false }),
  B:   Object.freeze({ c1: "#a6f7c8", c2: "#1f9d6a", g: "60,200,140", holo: 0.45, stars: 2, winged: false }),
  C:   Object.freeze({ c1: "#eef2fb", c2: "#8793ab", g: "170,185,210", holo: 0.35, stars: 2, winged: false }),
  D:   Object.freeze({ c1: "#f0b788", c2: "#8a5230", g: "200,130,80", holo: 0.25, stars: 1, winged: false }),
  E:   Object.freeze({ c1: "#b8bdc9", c2: "#5a6070", g: "130,135,150", holo: 0.15, stars: 1, winged: false }),
  F:   Object.freeze({ c1: "#7d818c", c2: "#34363f", g: "90,92,100", holo: 0.08, stars: 0, winged: false }),
});

export const NEUTRAL_TIER_SPEC = Object.freeze({
  c1: "#cbd5e1",
  c2: "#475569",
  g: "148,163,184",
  holo: 0.12,
  stars: 0,
  winged: false,
});

export const MEDIA_TYPE_IDENTITIES = Object.freeze({
  anime:  Object.freeze({ h: 265, label: "ANIME" }),
  manga:  Object.freeze({ h: 338, label: "MANGA" }),
  manhwa: Object.freeze({ h: 196, label: "MANHWA" }),
  manhua: Object.freeze({ h: 28,  label: "MANHUA" }),
});

export function normalizeTierKey(value) {
  const key = String(value ?? "").trim().toUpperCase();
  return Object.prototype.hasOwnProperty.call(TIER_SPECS, key) ? key : "";
}

export function getTierSpec(value) {
  const key = normalizeTierKey(value);
  return key ? TIER_SPECS[key] : NEUTRAL_TIER_SPEC;
}

export function getTierCssVars(value) {
  const spec = getTierSpec(value);
  return {
    "--c1": spec.c1,
    "--c2": spec.c2,
    "--g": spec.g,
    "--holo": String(spec.holo),
  };
}

export function getMediaTypeIdentity(mediaType, fallbackCategory = "anime") {
  const raw = String(mediaType || fallbackCategory || "anime").trim().toLowerCase();
  return MEDIA_TYPE_IDENTITIES[raw] || MEDIA_TYPE_IDENTITIES.anime;
}

export function formatCollectionNumber(item, index = 0) {
  const rawId = String(item?.record_id ?? item?.id ?? "").trim();
  const match = rawId.match(/(\d+)/);
  const num = match ? Number(match[1]) : index + 1;
  return `AV-${String(Math.max(1, num)).padStart(4, "0")}`;
}

export function getArtGlyph(title) {
  const clean = String(title ?? "").trim();
  return clean ? clean[0].toUpperCase() : "A";
}

export function isNewEntry(item) {
  if (item?.isNew || item?.is_new || item?.nw) return true;
  const created = item?.createdAt || item?.created_at || item?.addedAt || item?.added_at;
  if (!created) return false;
  const parsed = Date.parse(created);
  if (!Number.isFinite(parsed)) return false;
  return Date.now() - parsed <= 7 * 24 * 60 * 60 * 1000;
}
