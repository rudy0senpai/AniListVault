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
