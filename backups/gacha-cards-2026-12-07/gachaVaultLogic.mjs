const normalize = (value) => String(value ?? "").trim().toLocaleLowerCase();
export const GACHA_CATEGORIES = Object.freeze([
  Object.freeze({ id: "anime", label: "Anime" }),
  Object.freeze({ id: "manga", label: "Manga" }),
  Object.freeze({ id: "manhwa", label: "Manhwa" }),
  Object.freeze({ id: "manhua", label: "Manhua" }),
]);
const TIER_ORDER = Object.freeze(["SSS", "SS", "S", "A", "B", "C", "D", "E", "F"]);

const number = (value) => {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : 0;
};
const genresOf = (item) => {
  const value = item?.genres ?? item?.genre ?? [];
  return (Array.isArray(value) ? value : String(value).split(/[,|]/))
    .map((genre) => String(genre ?? "").trim()).filter(Boolean);
};
const favoriteOf = (item) => Boolean(item?.favorite ?? item?.isFavorite ?? item?.is_favorite);
const completeOf = (item) => {
  const status = normalize(item?.status);
  const total = number(item?.total);
  const progress = number(item?.progress);
  return status.includes("complete") || (total > 0 && progress >= total);
};

function matchesFilters(item, filters) {
  const status = normalize(filters.status);
  const tier = normalize(filters.tier);
  const format = normalize(filters.format);
  const genre = normalize(filters.genre);
  if (status && status !== "all" && normalize(item?.status) !== status) return false;
  if (tier && tier !== "all" && normalize(item?.tier) !== tier) return false;
  if (format && format !== "all" && normalize(item?.type ?? item?.format) !== format) return false;
  if (genre && genre !== "all" && !genresOf(item).some((value) => normalize(value) === genre)) return false;
  if (filters.favorite && !favoriteOf(item)) return false;
  if (normalize(filters.completion) === "complete" && !completeOf(item)) return false;
  if (normalize(filters.completion) === "unfinished" && completeOf(item)) return false;
  return true;
}

function compare(a, b, sortBy) {
  const titleOrder = String(a?.title ?? "").localeCompare(String(b?.title ?? ""), undefined, { sensitivity: "base" });
  if (sortBy === "title-desc") return -titleOrder;
  if (sortBy === "tier") {
    const rank = (item) => {
      const index = TIER_ORDER.indexOf(String(item?.tier ?? "").trim().toUpperCase());
      return index < 0 ? TIER_ORDER.length : index;
    };
    return rank(a) - rank(b) || titleOrder;
  }
  if (sortBy === "progress-desc") return number(b?.progress) - number(a?.progress) || titleOrder;
  if (sortBy === "year") return number(a?.year ?? a?.releaseYear) - number(b?.year ?? b?.releaseYear) || titleOrder;
  return titleOrder;
}

export function filterAndSortItems(items, filters = {}, sortBy = "title") {
  const source = Array.isArray(items) ? items : [];
  return source.filter((item) => matchesFilters(item, filters)).slice().sort((a, b) => compare(a, b, sortBy));
}
