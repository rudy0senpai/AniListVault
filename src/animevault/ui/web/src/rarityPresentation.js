const PRESENTATIONS = Object.freeze({
  SSS: Object.freeze({ rgb: "132, 218, 255", secondary: "218, 120, 255", tertiary: "255, 238, 160", badgeText: "#13283b", finish: "prismatic", foilIdle: ".30", foilHover: ".94", emblem: "\u2739" }),
  SS:  Object.freeze({ rgb: "218, 120, 255", secondary: "255, 170, 225", tertiary: "120, 220, 255", badgeText: "#30123e", finish: "prismatic", foilIdle: ".28", foilHover: ".91", emblem: "\u2735" }),
  S:   Object.freeze({ rgb: "255, 205, 88", secondary: "255, 238, 166", tertiary: "204, 135, 42", badgeText: "#493008", finish: "foil", foilIdle: ".26", foilHover: ".88", emblem: "\u2734" }),
  A:   Object.freeze({ rgb: "174, 116, 255", secondary: "222, 183, 255", tertiary: "111, 76, 210", badgeText: "#261442", finish: "foil", foilIdle: ".23", foilHover: ".82", emblem: "\u2756" }),
  B:   Object.freeze({ rgb: "78, 218, 238", secondary: "178, 248, 255", tertiary: "45, 137, 190", badgeText: "#073746", finish: "foil", foilIdle: ".20", foilHover: ".76", emblem: "\u2727" }),
  C:   Object.freeze({ rgb: "86, 158, 255", secondary: "185, 220, 255", tertiary: "74, 115, 206", badgeText: "#102d55", finish: "satin", foilIdle: ".16", foilHover: ".66", emblem: "\u2726" }),
  D:   Object.freeze({ rgb: "178, 198, 215", secondary: "235, 243, 250", tertiary: "103, 130, 155", badgeText: "#273644", finish: "satin", foilIdle: ".12", foilHover: ".48", emblem: "\u25C7" }),
  E:   Object.freeze({ rgb: "113, 128, 151", secondary: "170, 184, 198", tertiary: "48, 57, 76", badgeText: "#e8edf6", finish: "matte", foilIdle: ".07", foilHover: ".30", emblem: "\u25BD" }),
  F:   Object.freeze({ rgb: "202, 78, 100", secondary: "235, 141, 155", tertiary: "91, 28, 45", badgeText: "#fff0f2", finish: "matte", foilIdle: ".08", foilHover: ".34", emblem: "\u2715" }),
});
const NEUTRAL = Object.freeze({ rgb: "190, 198, 214", secondary: "225, 231, 239", tertiary: "112, 124, 145", badgeText: "#f4f6fb", finish: "neutral", foilIdle: ".05", foilHover: ".20", emblem: "\u25C7" });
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
  const p = tier ? PRESENTATIONS[tier] : NEUTRAL;
  return {
    "--rarity-rgb": p.rgb,
    "--rarity-secondary-rgb": p.secondary,
    "--rarity-tertiary-rgb": p.tertiary,
    "--rarity-badge-text": p.badgeText,
    "--rarity-foil-idle": p.foilIdle,
    "--rarity-foil-hover": p.foilHover,
  };
}
export function rarityEmblem(value) {
  const tier = normalizeRarityTier(value);
  return (tier ? PRESENTATIONS[tier] : NEUTRAL).emblem;
}