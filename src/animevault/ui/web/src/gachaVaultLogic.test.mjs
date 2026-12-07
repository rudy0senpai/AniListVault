import assert from "node:assert/strict";
import test from "node:test";

async function loadLogic() {
  try {
    return await import("./gachaVaultLogic.mjs");
  } catch (error) {
    assert.fail(`Gacha inventory filtering is not implemented: ${error.message}`);
  }
}

test("inventory combines user-data filters and sorts the remaining titles", async () => {
  const { filterAndSortItems } = await loadLogic();
  const records = [
    { id: "c", title: "Cinder", status: "Watching", tier: "A", type: "TV", favorite: true, genres: ["Action"], progress: 2, total: 12 },
    { id: "a", title: "Azure", status: "Watching", tier: "A", type: "TV", favorite: true, genres: ["Action"], progress: 4, total: 12 },
    { id: "b", title: "Boreal", status: "Completed", tier: "S", type: "Movie", favorite: false, genres: ["Drama"], progress: 1, total: 1 },
  ];

  const result = filterAndSortItems(records, {
    status: "watching", tier: "A", format: "tv", genre: "action", favorite: true,
  }, "title");

  assert.deepEqual(result.map((item) => item.id), ["a", "c"]);
  assert.deepEqual(records.map((item) => item.id), ["c", "a", "b"]);
});


test("Gacha Vault navigation contains all four existing library categories", async () => {
  const { GACHA_CATEGORIES } = await loadLogic();
  assert.deepEqual(GACHA_CATEGORIES?.map((item) => item.id), ["anime", "manga", "manhwa", "manhua"]);
});


test("tier sort follows the application's existing user-tier order", async () => {
  const { filterAndSortItems } = await loadLogic();
  const records = [
    { id: "b", title: "Boreal", tier: "B" },
    { id: "ss", title: "Azure", tier: "SS" },
    { id: "a", title: "Cinder", tier: "A" },
  ];

  assert.deepEqual(filterAndSortItems(records, {}, "tier").map((item) => item.tier), ["SS", "A", "B"]);
});


test("Gacha card spec matches exact reference tier tokens, stars, and media hues", async () => {
  const spec = await import("./gachaCardSpec.mjs");
  const expectedTiers = [
    ["SSS", "#fff0a8", "#ff9d1c", 5, true],
    ["SS",  "#ffb3e6", "#c13cff", 4, true],
    ["S",   "#c9b8ff", "#6d4bff", 4, false],
    ["A",   "#9aefff", "#2a8bff", 3, false],
    ["B",   "#a6f7c8", "#1f9d6a", 2, false],
    ["C",   "#eef2fb", "#8793ab", 2, false],
    ["D",   "#f0b788", "#8a5230", 1, false],
    ["E",   "#b8bdc9", "#5a6070", 1, false],
    ["F",   "#7d818c", "#34363f", 0, false],
  ];
  for (const [tier, c1, c2, stars, winged] of expectedTiers) {
    const s = spec.getTierSpec(tier);
    assert.equal(s.c1, c1);
    assert.equal(s.c2, c2);
    assert.equal(s.stars, stars);
    assert.equal(s.winged, winged);
  }
  assert.deepEqual(spec.getMediaTypeIdentity("anime"), { h: 265, label: "ANIME" });
  assert.deepEqual(spec.getMediaTypeIdentity("manga"), { h: 338, label: "MANGA" });
  assert.deepEqual(spec.getMediaTypeIdentity("manhwa"), { h: 196, label: "MANHWA" });
  assert.deepEqual(spec.getMediaTypeIdentity("manhua"), { h: 28, label: "MANHUA" });
  assert.equal(spec.formatCollectionNumber({ record_id: "anime:292" }), "AV-0292");
});
