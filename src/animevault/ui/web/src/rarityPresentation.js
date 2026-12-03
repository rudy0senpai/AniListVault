const PRESENTATIONS = Object.freeze({
  SSS: Object.freeze({
    rgb: "134, 239, 255", secondaryRgb: "255, 143, 224",
    tertiaryRgb: "255, 222, 132", quaternaryRgb: "158, 137, 255",
    finish: "celestial", emblem: "✦", badgeText: "#081725",
    borderAlpha: 1, glowAlpha: 0.34, innerAlpha: 0.38, foilIdle: 0.16, foilHover: 0.88, badgeFoil: 0.3,
  }),
  SS: Object.freeze({
    rgb: "239, 124, 224", secondaryRgb: "153, 114, 255",
    tertiaryRgb: "255, 154, 207", quaternaryRgb: "112, 191, 255",
    finish: "prism", emblem: "◈", badgeText: "#1d1029",
    borderAlpha: 0.98, glowAlpha: 0.3, innerAlpha: 0.36, foilIdle: 0.14, foilHover: 0.84, badgeFoil: 0.28,
  }),
  S: Object.freeze({
    rgb: "247, 195, 77", secondaryRgb: "255, 236, 163",
    tertiaryRgb: "178, 112, 30", quaternaryRgb: "255, 213, 112",
    finish: "gold", emblem: "★", badgeText: "#2b1b04",
    borderAlpha: 0.98, glowAlpha: 0.28, innerAlpha: 0.34, foilIdle: 0.15, foilHover: 0.82, badgeFoil: 0.26,
  }),
  A: Object.freeze({
    rgb: "179, 125, 255", secondaryRgb: "112, 74, 222",
    tertiaryRgb: "228, 186, 255", quaternaryRgb: "89, 205, 255",
    finish: "arcane", emblem: "✧", badgeText: "#ffffff",
    borderAlpha: 0.96, glowAlpha: 0.23, innerAlpha: 0.3, foilIdle: 0.13, foilHover: 0.78, badgeFoil: 0.23,
  }),
  B: Object.freeze({
    rgb: "75, 216, 232", secondaryRgb: "57, 135, 255",
    tertiaryRgb: "187, 255, 252", quaternaryRgb: "116, 244, 255",
    finish: "crystal", emblem: "◆", badgeText: "#061a22",
    borderAlpha: 0.94, glowAlpha: 0.2, innerAlpha: 0.28, foilIdle: 0.12, foilHover: 0.74, badgeFoil: 0.2,
  }),
  C: Object.freeze({
    rgb: "82, 163, 255", secondaryRgb: "57, 104, 224",
    tertiaryRgb: "173, 218, 255", quaternaryRgb: "101, 238, 255",
    finish: "blue", emblem: "◇", badgeText: "#07182a",
    borderAlpha: 0.92, glowAlpha: 0.17, innerAlpha: 0.25, foilIdle: 0.1, foilHover: 0.7, badgeFoil: 0.17,
  }),
  D: Object.freeze({
    rgb: "163, 191, 222", secondaryRgb: "98, 127, 164",
    tertiaryRgb: "234, 244, 255", quaternaryRgb: "176, 208, 232",
    finish: "silver", emblem: "▧", badgeText: "#101a25",
    borderAlpha: 0.88, glowAlpha: 0.13, innerAlpha: 0.22, foilIdle: 0.08, foilHover: 0.62, badgeFoil: 0.14,
  }),
  E: Object.freeze({
    rgb: "105, 120, 140", secondaryRgb: "45, 56, 73",
    tertiaryRgb: "168, 182, 200", quaternaryRgb: "78, 91, 112",
    finish: "steel", emblem: "◉", badgeText: "#eef2f7",
    borderAlpha: 0.78, glowAlpha: 0.08, innerAlpha: 0.16, foilIdle: 0.04, foilHover: 0.44, badgeFoil: 0.1,
  }),
  F: Object.freeze({
    rgb: "185, 57, 79", secondaryRgb: "83, 19, 37",
    tertiaryRgb: "255, 127, 136", quaternaryRgb: "124, 21, 54",
    finish: "evil", emblem: "⛧", badgeText: "#fff1f4",
    borderAlpha: 0.8, glowAlpha: 0.12, innerAlpha: 0.18, foilIdle: 0.05, foilHover: 0.5, badgeFoil: 0.1,
  }),
});

const NEUTRAL = Object.freeze({
  rgb: "174, 184, 199", secondaryRgb: "117, 131, 152",
  tertiaryRgb: "216, 224, 234", quaternaryRgb: "117, 131, 152",
  finish: "neutral", emblem: "✧", badgeText: "#e9edf3",
  borderAlpha: 0.25, glowAlpha: 0.02, innerAlpha: 0.08, foilIdle: 0.03, foilHover: 0.24, badgeFoil: 0.08,
});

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

export function rarityEmblem(value) {
  const tier = normalizeRarityTier(value);
  return tier ? PRESENTATIONS[tier].emblem : NEUTRAL.emblem;
}

export function rarityStyle(value) {
  const tier = normalizeRarityTier(value);
  const presentation = tier ? PRESENTATIONS[tier] : NEUTRAL;
  return {
    "--rarity-rgb": presentation.rgb,
    "--rarity-secondary-rgb": presentation.secondaryRgb,
    "--rarity-tertiary-rgb": presentation.tertiaryRgb,
    "--rarity-quaternary-rgb": presentation.quaternaryRgb,
    "--rarity-badge-text": presentation.badgeText,
    "--rarity-border-alpha": presentation.borderAlpha,
    "--rarity-glow-alpha": presentation.glowAlpha,
    "--rarity-inner-alpha": presentation.innerAlpha,
    "--rarity-foil-idle": presentation.foilIdle,
    "--rarity-foil-hover": presentation.foilHover,
    "--rarity-badge-foil": presentation.badgeFoil,
  };
}
