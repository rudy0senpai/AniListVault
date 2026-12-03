const PRESENTATIONS = Object.freeze({
  SSS: Object.freeze({ rgb: "255, 225, 130", finish: "prismatic" }),
  SS: Object.freeze({ rgb: "255, 190, 130", finish: "foil" }),
  S: Object.freeze({ rgb: "255, 205, 120", finish: "foil" }),
  A: Object.freeze({ rgb: "130, 215, 110", finish: "satin" }),
  B: Object.freeze({ rgb: "110, 185, 235", finish: "satin" }),
  C: Object.freeze({ rgb: "170, 150, 235", finish: "satin" }),
  D: Object.freeze({ rgb: "112, 192, 205", finish: "satin" }),
  E: Object.freeze({ rgb: "170, 184, 198", finish: "matte" }),
  F: Object.freeze({ rgb: "208, 144, 166", finish: "matte" }),
});

const NEUTRAL = Object.freeze({ rgb: "190, 198, 214", finish: "neutral" });

export function normalizeRarityTier(value) {
  const tier = String(value ?? "").trim().toUpperCase();
  return Object.prototype.hasOwnProperty.call(PRESENTATIONS, tier) ? tier : "";
}

export function rarityClass(value) {
  const tier = normalizeRarityTier(value);
  return tier ? `av-rarity--${tier}` : "av-rarity--neutral";
}

export function rarityEffectClass(value) {
  const tier = normalizeRarityTier(value);
  const finish = tier ? PRESENTATIONS[tier].finish : NEUTRAL.finish;
  return `av-rarity-finish--${finish}`;
}

export function rarityStyle(value) {
  const tier = normalizeRarityTier(value);
  const presentation = tier ? PRESENTATIONS[tier] : NEUTRAL;
  return { "--rarity-rgb": presentation.rgb };
}
