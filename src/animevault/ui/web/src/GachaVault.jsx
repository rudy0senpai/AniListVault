import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import GachaDashboard from "./GachaDashboard.jsx";
import { GachaCard } from "./GachaCard.jsx";
import { GACHA_CATEGORIES, filterAndSortItems } from "./gachaVaultLogic.mjs";
import { playFlipSound, playOpenSound, playPullAllSound, playResetSound, playRevealSound } from "./soundEffects.js";
import "./gacha-vault.css";

const SAVED_VIEWS_KEY = "animevault.gachaVault.savedViews.v1";
const SIDEBAR_HIDDEN_KEY = "animevault.gachaVault.sidebarHidden.v1";
const TOPBAR_HIDDEN_KEY = "animevault.gachaVault.topbarHidden.v1";
const readBoolPref = (key) => {
  try { return localStorage.getItem(key) === "1"; } catch { return false; }
};
const INITIAL_CARD_WINDOW = 60;
const CARD_WINDOW_STEP = 60;
const EMPTY_FILTERS = Object.freeze({ status: "all", tier: "all", format: "all", genre: "all", completion: "all", favorite: false });
const readSavedViews = () => {
  try {
    const value = JSON.parse(localStorage.getItem(SAVED_VIEWS_KEY) || "[]");
    return Array.isArray(value) ? value.filter((entry) => entry && typeof entry.name === "string") : [];
  } catch {
    return [];
  }
};
const text = (value) => String(value ?? "").trim();
const idOf = (item) => String(item?.id ?? item?.record_id ?? "");
const coverOf = (item) => item?.cover || item?.poster || item?.posterUrl || item?.poster_url || "";
const itemGenres = (item) => {
  const raw = item?.genres ?? item?.genre ?? [];
  return (Array.isArray(raw) ? raw : String(raw).split(/[,|]/)).map(text).filter(Boolean);
};
const completeOf = (item) => {
  const status = text(item?.status).toLowerCase();
  const progress = Number(item?.progress) || 0;
  const total = Number(item?.total) || 0;
  return status.includes("complete") || (total > 0 && progress >= total);
};

export default function GachaVault({
  items = [], bridge, ready = false, onOpen, page = "library", onPageChange = () => {},
  t = (value) => value, language = "en", dateFormat = "DD/MM/YYYY", showProgress = true,
  cardEffects = {}, motionAllowed = true, tierRevealId = null, view = "Grid",
}) {
  const requestedView = String(view || "Grid").toLowerCase();
  const viewMode = requestedView === "list" ? "List" : requestedView === "compact" ? "Compact" : "Grid";
  const dataView = requestedView === "list" ? "list" : requestedView === "compact" ? "compact" : "grid";
  const [category, setCategory] = useState("anime");
  const [section, setSection] = useState("library");
  const [query, setQuery] = useState("");
  const [naturalSearch, setNaturalSearch] = useState(false);
  const [filters, setFilters] = useState({ ...EMPTY_FILTERS });
  const [sortBy, setSortBy] = useState("title");
  const [viewName, setViewName] = useState("");
  const [savedViews, setSavedViews] = useState(readSavedViews);
  const [sidebarHidden, setSidebarHidden] = useState(() => readBoolPref(SIDEBAR_HIDDEN_KEY));
  const [topbarHidden, setTopbarHidden] = useState(() => readBoolPref(TOPBAR_HIDDEN_KEY));
  const [selectionMode, setSelectionMode] = useState(false);
  const [selected, setSelected] = useState(() => new Set());
  const [revealedIds, setRevealedIds] = useState(() => new Set());
  const [revealingIds, setRevealingIds] = useState(() => new Set());
  const [visibleCount, setVisibleCount] = useState(INITIAL_CARD_WINDOW);
  const pullTimersRef = useRef([]);
  const sentinelRef = useRef(null);

  const clearPullTimers = useCallback(() => {
    pullTimersRef.current.forEach((timerId) => clearTimeout(timerId));
    pullTimersRef.current = [];
  }, []);

  useEffect(() => clearPullTimers, [clearPullTimers]);

  useEffect(() => {
    if (!bridge) return undefined;
    const syncCategory = (value) => {
      const next = text(value).toLowerCase();
      if (GACHA_CATEGORIES.some((entry) => entry.id === next)) setCategory(next);
    };
    const syncMode = (value) => setSelectionMode(Boolean(value));
    const syncSelection = () => bridge.getSelectedIds?.((raw) => {
      try { setSelected(new Set(Array.isArray(raw) ? raw.map(String) : JSON.parse(raw || "[]").map(String))); }
      catch { setSelected(new Set()); }
    });
    bridge.getCategory?.(syncCategory);
    bridge.getSelectionMode?.(syncMode);
    syncSelection();
    bridge.categoryChanged?.connect?.(syncCategory);
    bridge.selectionModeChanged?.connect?.(syncMode);
    bridge.selectionChanged?.connect?.(syncSelection);
    return () => {
      bridge.categoryChanged?.disconnect?.(syncCategory);
      bridge.selectionModeChanged?.disconnect?.(syncMode);
      bridge.selectionChanged?.disconnect?.(syncSelection);
    };
  }, [bridge]);

  useEffect(() => {
    try { localStorage.setItem(SAVED_VIEWS_KEY, JSON.stringify(savedViews)); }
    catch { /* local view presets are optional when browser storage is disabled */ }
  }, [savedViews]);

  useEffect(() => {
    try { localStorage.setItem(SIDEBAR_HIDDEN_KEY, sidebarHidden ? "1" : "0"); }
    catch { /* optional UI preference */ }
  }, [sidebarHidden]);

  useEffect(() => {
    try { localStorage.setItem(TOPBAR_HIDDEN_KEY, topbarHidden ? "1" : "0"); }
    catch { /* optional UI preference */ }
  }, [topbarHidden]);

  const sectionItems = useMemo(
    () => items.filter((item) => (text(item.mediaType).toLowerCase() || category) === category),
    [items, category],
  );
  const visibleItems = useMemo(() => filterAndSortItems(sectionItems, filters, sortBy), [sectionItems, filters, sortBy]);
  const renderedItems = useMemo(() => visibleItems.slice(0, visibleCount), [visibleItems, visibleCount]);
  const hasMoreCards = visibleItems.length > renderedItems.length;

  useEffect(() => {
    setVisibleCount(INITIAL_CARD_WINDOW);
  }, [category, section, filters, sortBy]);

  useEffect(() => {
    if (!hasMoreCards || typeof IntersectionObserver === "undefined") return undefined;
    const node = sentinelRef.current;
    if (!node) return undefined;
    const observer = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting)) {
        setVisibleCount((count) => Math.min(visibleItems.length, count + CARD_WINDOW_STEP));
      }
    }, { rootMargin: "400px 0px" });
    observer.observe(node);
    return () => observer.disconnect();
  }, [hasMoreCards, visibleItems.length]);
  const stats = useMemo(() => ({
    total: sectionItems.length,
    completed: sectionItems.filter(completeOf).length,
    favorites: sectionItems.filter((item) => Boolean(item.favorite ?? item.isFavorite ?? item.is_favorite)).length,
  }), [sectionItems]);
  const genres = useMemo(() => [...new Set(items.flatMap(itemGenres))].sort((a, b) => a.localeCompare(b)), [items]);
  const title = page === "dashboard"
    ? t("Collection analytics")
    : section === "discover" ? t("Search & discovery")
      : section === "collections" ? t("Saved collections")
        : t(GACHA_CATEGORIES.find((entry) => entry.id === category)?.label || "Anime");

  const setCategoryView = (next) => {
    setSection("library");
    onPageChange("library");
    if (GACHA_CATEGORIES.some((entry) => entry.id === next)) bridge?.menuAction?.(`category:${next}`);
  };
  const search = (event) => {
    event?.preventDefault?.();
    bridge?.searchLibrary?.(query.trim(), naturalSearch);
  };
  const clearSearch = () => {
    setQuery("");
    bridge?.searchLibrary?.("", naturalSearch);
  };
  const changeFilter = (key, value) => setFilters((current) => ({ ...current, [key]: value }));
  const toggleSelectionMode = () => bridge?.setSelectionMode?.(!selectionMode);
  const toggleSelected = (item) => {
    const id = idOf(item);
    if (!id) return;
    const value = !selected.has(id);
    setSelected((before) => {
      const after = new Set(before);
      value ? after.add(id) : after.delete(id);
      return after;
    });
    bridge?.setSelected?.(id, value);
  };
  const selectVisible = () => bridge?.setSelectedMany?.(JSON.stringify(visibleItems.map(idOf).filter(Boolean)), true);
  const saveView = (event) => {
    event.preventDefault();
    const name = viewName.trim();
    if (!name) return;
    const entry = {
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      name, category, query, naturalSearch, filters: { ...filters }, sortBy,
    };
    setSavedViews((current) => [...current.filter((view) => view.name.toLowerCase() !== name.toLowerCase()), entry]);
    setViewName("");
  };
  const applyView = (view) => {
    setSection("library");
    onPageChange("library");
    setFilters({ ...EMPTY_FILTERS, ...(view.filters || {}) });
    setSortBy(view.sortBy || "title");
    setQuery(view.query || "");
    setNaturalSearch(Boolean(view.naturalSearch));
    if (view.category && view.category !== category) setCategoryView(view.category);
    bridge?.searchLibrary?.(view.query || "", Boolean(view.naturalSearch));
  };
  const soundEnabled = Boolean(cardEffects?.sound);

  const toggleFlip = useCallback((id, tier = "") => {
      if (!id) return;
      const isRevealed = revealedIds.has(id);
      if (soundEnabled) {
        if (isRevealed) playFlipSound();
        else playRevealSound(tier);
      }
      if (isRevealed) {
        setRevealedIds((before) => {
          const next = new Set(before);
          next.delete(id);
          return next;
        });
        setRevealingIds((before) => {
          if (!before.has(id)) return before;
          const next = new Set(before);
          next.delete(id);
          return next;
        });
      } else {
        setRevealedIds((before) => {
          const next = new Set(before);
          next.add(id);
          return next;
        });
        setRevealingIds((before) => new Set(before).add(id));
      }
    }, [revealedIds, soundEnabled]);

  const resetCards = useCallback(() => {
      clearPullTimers();
      if (soundEnabled) playResetSound();
      setRevealedIds(new Set());
      setRevealingIds(new Set());
    }, [clearPullTimers, soundEnabled]);

    const pullAll = useCallback(() => {
      clearPullTimers();
      const ids = visibleItems.map(idOf).filter(Boolean);
      if (!ids.length) return;
      if (soundEnabled) playPullAllSound();
      setRevealedIds(new Set());
      setRevealingIds(new Set());
      const staggerLimit = Math.min(ids.length, 16);
      const stepMs = ids.length <= 6 ? 650 : 140;
      const startTimer = setTimeout(() => {
        for (let i = 0; i < staggerLimit; i += 1) {
          const id = ids[i];
          const tId = setTimeout(() => {
            setRevealedIds((before) => {
              const next = new Set(before);
              next.add(id);
              return next;
            });
            setRevealingIds((before) => new Set(before).add(id));
          }, 420 + i * stepMs);
          pullTimersRef.current.push(tId);
        }
        if (ids.length > staggerLimit) {
          const restIds = ids.slice(staggerLimit);
          const restTimer = setTimeout(() => {
            setRevealedIds((before) => {
              const next = new Set(before);
              restIds.forEach((restId) => next.add(restId));
              return next;
            });
            setRevealingIds((before) => {
              const next = new Set(before);
              restIds.forEach((restId) => next.add(restId));
              return next;
            });
          }, 420 + staggerLimit * stepMs + 160);
          pullTimersRef.current.push(restTimer);
        }
      }, 80);
      pullTimersRef.current.push(startTimer);
    }, [clearPullTimers, visibleItems, soundEnabled]);

  const navigate = (target) => {
    if (target === "dashboard") {
      setSection("library");
      onPageChange("dashboard");
    } else if (target === "discover") {
      setSection("discover");
      onPageChange("library");
    } else if (target === "collections") {
      setSection("collections");
      onPageChange("library");
    } else if (target === "recommendations") bridge?.menuAction?.("recommendations");
    else if (target === "settings") bridge?.menuAction?.("settings");
    else if (target === "import") bridge?.menuAction?.("import_xlsx");
    else if (target === "export") bridge?.menuAction?.("export_xlsx");
    else if (target.startsWith("import_") || target.startsWith("export_")) bridge?.menuAction?.(target);
  };

  const shellClass = `gv-shell${sidebarHidden ? " is-sidebar-hidden" : ""}${topbarHidden ? " is-topbar-hidden" : ""}`;

  if (page === "dashboard") return <div className={shellClass} data-motion={motionAllowed ? "on" : "off"} data-view={dataView}>
    {!sidebarHidden && <VaultSidebar category={category} section="dashboard" onCategory={setCategoryView} onNavigate={navigate} t={t} />}
    <main className="gv-main">
      <VaultHeader
        title={title}
        count={items.length}
        sidebarHidden={sidebarHidden}
        onToggleSidebar={() => setSidebarHidden((v) => !v)}
        onAdd={() => bridge?.menuAction?.("add_media")}
        onSettings={() => navigate("settings")}
        t={t}
      />
      <div className="gv-analytics"><GachaDashboard api={bridge} items={items} t={t}
        onOpenRecord={(id) => {
          const item = items.find((entry) => idOf(entry) === String(id));
          if (item) onOpen?.(item);
        }}
        onBack={() => navigate("library")}
        onRecommendations={() => bridge?.openRecommendations?.()} /></div>
    </main>
  </div>;

  return <div className={shellClass} data-motion={motionAllowed ? "on" : "off"} data-view={dataView}>
      {!sidebarHidden && <VaultSidebar category={category} section={section} onCategory={setCategoryView} onNavigate={navigate} t={t} />}
    <main className="gv-main">
      <VaultHeader
        title={title}
        count={stats.total}
        sidebarHidden={sidebarHidden}
        onToggleSidebar={() => setSidebarHidden((v) => !v)}
        topbarHidden={topbarHidden}
        onToggleTopbar={() => setTopbarHidden((v) => !v)}
        onAdd={() => bridge?.menuAction?.("add_media")}
        onSettings={() => navigate("settings")}
        t={t}
      />
      <section className="gv-content">
        {!topbarHidden && <>
          <div className="gv-banner">
            <div><span className="gv-eyebrow">{t(section === "discover" ? "LOCAL DISCOVERY" : "COLLECTION INVENTORY")}</span>
              <h1>{section === "discover" ? t("Find your next favorite") : t("Your collection, in focus")}</h1>
              <p>{section === "discover" ? t("Search locally available library metadata. No external service receives your query.") : t("Artwork, progress and your own tiers — organized as a collection.")}</p>
            </div>
            <div className="gv-sigil" aria-hidden="true"><span>AV</span><i /></div>
          </div>

          <div className="gv-stats" aria-label={t("Current collection summary")}>
            <VaultStat label={t("Entries in section")} value={stats.total} />
            <VaultStat label={t("Completed") } value={stats.completed} />
            <VaultStat label={t("Favorites")} value={stats.favorites} />
          </div>
        </>}

        {section === "collections" ? <SavedViews views={savedViews} onApply={applyView}
          onRemove={(id) => setSavedViews((before) => before.filter((view) => view.id !== id))} t={t} /> : <>
          {!topbarHidden && <>
            <section className="gv-tools" aria-label={t("Search and inventory controls")}>
            <form className="gv-search" onSubmit={search}>
              <div className="gv-search-field"><span aria-hidden="true">⌕</span>
                <input aria-label={t("Search your library")} value={query} onChange={(event) => setQuery(event.target.value)}
                  placeholder={naturalSearch ? t("Describe a story or premise…") : t("Search titles in your library…")} />
                {query && <button type="button" onClick={clearSearch} aria-label={t("Clear search")}>×</button>}
              </div>
              <label className="gv-natural"><input type="checkbox" checked={naturalSearch} onChange={(event) => setNaturalSearch(event.target.checked)} />{t("Describe a story")}</label>
              <button className="gv-search-submit" type="submit">{t("Search vault")}</button>
            </form>
            <div className="gv-filter-row">
              <Filter label={t("Status")} value={filters.status} onChange={(value) => changeFilter("status", value)}
                options={[...new Set(items.map((item) => text(item.status)).filter(Boolean))]} allLabel={t("All statuses")} t={t} />
              <Filter label={t("My tier")} value={filters.tier} onChange={(value) => changeFilter("tier", value)}
                options={[...new Set(items.map((item) => text(item.tier)).filter(Boolean))]} allLabel={t("All tiers")} t={t} />
              <Filter label={t("Format")} value={filters.format} onChange={(value) => changeFilter("format", value)}
                options={[...new Set(items.map((item) => text(item.type)).filter(Boolean))]} allLabel={t("All formats")} t={t} />
              <Filter label={t("Genre")} value={filters.genre} onChange={(value) => changeFilter("genre", value)} options={genres} allLabel={t("All genres")} t={t} />
              <label className="gv-filter"><span>{t("Progress")}</span><select value={filters.completion} onChange={(event) => changeFilter("completion", event.target.value)}>
                <option value="all">{t("Any progress")}</option><option value="complete">{t("Completed")}</option><option value="unfinished">{t("In progress")}</option>
              </select></label>
              <label className="gv-favorite"><input type="checkbox" checked={filters.favorite} onChange={(event) => changeFilter("favorite", event.target.checked)} />{t("Favorites only")}</label>
              <label className="gv-filter"><span>{t("Sort by")}</span><select value={sortBy} onChange={(event) => setSortBy(event.target.value)}>
                <option value="title">{t("Title A–Z")}</option><option value="title-desc">{t("Title Z–A")}</option>
                <option value="tier">{t("My tier")}</option><option value="progress-desc">{t("Progress")}</option><option value="year">{t("Year")}</option>
              </select></label>
            </div>
          </section>

          <section className="gv-organize" aria-label={t("Saved collection views")}>
            <form onSubmit={saveView} className="gv-save-view">
              <span aria-hidden="true">◇</span><label htmlFor="gv-view-name">{t("Organize this view")}</label>
              <input id="gv-view-name" value={viewName} onChange={(event) => setViewName(event.target.value)} maxLength={48} placeholder={t("Name a saved collection…")} />
              <button type="submit" disabled={!viewName.trim()}>{t("Save view")}</button>
            </form>
            {savedViews.length > 0 && <div className="gv-view-chips">
              {savedViews.map((view) => <div className="gv-view-chip" key={view.id}>
                <button type="button" onClick={() => applyView(view)}>{view.name}</button>
                <button type="button" className="gv-view-remove" aria-label={`${t("Remove")} ${view.name}`} onClick={() => setSavedViews((before) => before.filter((entry) => entry.id !== view.id))}>×</button>
              </div>)}
            </div>}
          </section>
          </>}

          <div className="gv-list-head">
            <div><span className="gv-eyebrow">{t(section === "discover" ? "LOCAL DISCOVERY" : "YOUR INVENTORY")}</span>
              <h2>{t(GACHA_CATEGORIES.find((entry) => entry.id === category)?.label || "Anime")} <b>{visibleItems.length}</b></h2></div>
            <div className="gv-selection-actions">
              {visibleItems.length > 0 && viewMode === "Grid" && <div className="gv-pull-controls">
                <button type="button" className="gv-pull-btn" onClick={pullAll}>{t("Pull All")}</button>
                <button type="button" className="gv-reset-btn" onClick={resetCards}>{t("Reset")}</button>
              </div>}
              <button type="button" aria-pressed={selectionMode} onClick={toggleSelectionMode}>{selectionMode ? t("Exit select") : t("Select items")}</button>
              {selectionMode && <>
                <button type="button" onClick={selectVisible}>{t("Select visible")}</button>
                <button type="button" onClick={() => bridge?.clearSelected?.()} disabled={!selected.size}>{t("Clear")}</button>
                <button type="button" onClick={() => bridge?.menuAction?.("bulk_edit")} disabled={!selected.size}>{t("Edit selected")}</button>
                <button type="button" onClick={() => bridge?.menuAction?.("delete_selected")} disabled={!selected.size}>{t("Delete selected")}</button>
              </>}
            </div>
          </div>

          {!ready ? <div className="gv-empty" role="status"><span className="gv-loader" />{t("Loading your collection…")}</div>
            : visibleItems.length === 0 ? <div className="gv-empty"><span className="gv-empty-mark">◇</span><h3>{t("No entries match this view")}</h3><p>{t("Adjust a filter or add media to your library.")}</p><button type="button" onClick={() => bridge?.menuAction?.("add_media")}>{t("Add media")}</button></div>
              : <>
                              <div className="gv-card-grid gvc-grid" data-view={dataView}>{renderedItems.map((item, idx) => {
                              const key = idOf(item) || `${item.title}-${idx}`;
                              const openCard = () => { if (soundEnabled) playOpenSound(); onOpen?.(item); };
                              return <GachaCard
                                key={key}
                                item={item}
                                index={idx}
                                category={category}
                                cover={coverOf(item)}
                                completed={completeOf(item)}
                                flipped={viewMode === "Grid" ? !revealedIds.has(key) : false}
                                revealing={viewMode === "Grid" ? (revealingIds.has(key) || String(tierRevealId) === key) : false}
                                selected={selected.has(key)}
                                selectionMode={selectionMode}
                                showProgress={showProgress}
                                cardEffects={cardEffects}
                                motionAllowed={motionAllowed}
                                view={viewMode}
                                t={t}
                                onToggleFlip={viewMode === "Grid" ? () => toggleFlip(key, item.tier) : openCard}
                                onOpen={openCard}
                                onSelect={() => toggleSelected(item)}
                                onMenu={() => bridge?.showMenu?.(key)}
                                onEdit={() => bridge?.editRecord?.(key)}
                              />;
                            })}</div>
                {hasMoreCards && <div className="gv-load-more" ref={sentinelRef}>
                  <button type="button" className="gv-reset-btn" onClick={() => setVisibleCount((count) => Math.min(visibleItems.length, count + CARD_WINDOW_STEP))}>
                    {t("Show more")} ({renderedItems.length} / {visibleItems.length})
                  </button>
                </div>}
              </>}
        </>}
        <footer className="gv-footer"><span>ANIMEVAULT · {t("GACHA VAULT EXPERIENCE")}</span><span>{t("Uses your library data only")}</span></footer>
      </section>
    </main>
  </div>;
}

const IMPORT_FORMATS = Object.freeze([
  { id: "import_xlsx", label: "Excel (.xlsx)" },
  { id: "import_csv", label: "CSV (.csv)" },
  { id: "import_sql", label: "SQL (.sql)" },
]);
const EXPORT_FORMATS = Object.freeze([
  { id: "export_xlsx", label: "Excel (.xlsx)" },
  { id: "export_csv", label: "CSV (.csv)" },
  { id: "export_ods", label: "OpenDocument (.ods)" },
  { id: "export_sql", label: "SQL (.sql)" },
]);

function VaultSidebar({ category, section, onCategory, onNavigate, t }) {
  const [openMenu, setOpenMenu] = useState(null);
  const utilityRef = useRef(null);

  useEffect(() => {
    if (!openMenu) return undefined;
    const onPointerDown = (event) => {
      if (utilityRef.current && !utilityRef.current.contains(event.target)) {
        setOpenMenu(null);
      }
    };
    const onKeyDown = (event) => {
      if (event.key === "Escape") setOpenMenu(null);
    };
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [openMenu]);

  const pickAction = (actionId) => {
    setOpenMenu(null);
    onNavigate(actionId);
  };

  return <aside className="gv-sidebar">
    <div className="gv-brand"><span className="gv-brand-mark">AV</span><div><strong>ANIMEVAULT</strong><small>{t("COLLECTION SYSTEM")}</small></div></div>
    <span className="gv-nav-label">{t("OVERVIEW")}</span>
    <button type="button" className={`gv-nav${section === "dashboard" ? " active" : ""}`} onClick={() => onNavigate("dashboard")}><i>⌂</i>{t("Dashboard")}</button>
    <button type="button" className={`gv-nav${section === "discover" ? " active" : ""}`} onClick={() => onNavigate("discover")}><i>⌕</i>{t("Search & discovery")}</button>
    <button type="button" className={`gv-nav${section === "collections" ? " active" : ""}`} onClick={() => onNavigate("collections")}><i>◇</i>{t("Collections")}</button>
    <span className="gv-nav-label">{t("LIBRARY SECTIONS")}</span>
    {GACHA_CATEGORIES.map((entry, index) => <button type="button" key={entry.id}
      className={`gv-nav${category === entry.id && section === "library" ? " active" : ""}`} onClick={() => onCategory(entry.id)}>
      <i className={`gv-nav-index gv-nav-index--${index}`}>{String(index + 1).padStart(2, "0")}</i>{t(entry.label)}{category === entry.id && section === "library" && <b />}
    </button>)}
    <div className="gv-sidebar-spacer" />
    <button type="button" className="gv-nav" onClick={() => onNavigate("recommendations")}><i>✧</i>{t("Recommendations")}</button>
    <div className="gv-utility" ref={utilityRef}>
      {openMenu && (
        <div className="gv-utility-menu" role="menu" aria-label={openMenu === "export" ? t("Export format") : t("Import format")}>
          {(openMenu === "export" ? EXPORT_FORMATS : IMPORT_FORMATS).map((fmt) => (
            <button key={fmt.id} type="button" role="menuitem" onClick={() => pickAction(fmt.id)}>
              {t(fmt.label)}
            </button>
          ))}
        </div>
      )}
      <button type="button" aria-haspopup="menu" aria-expanded={openMenu === "import"} onClick={() => setOpenMenu((cur) => (cur === "import" ? null : "import"))}>{t("Import")}</button>
      <button type="button" aria-haspopup="menu" aria-expanded={openMenu === "export"} onClick={() => setOpenMenu((cur) => (cur === "export" ? null : "export"))}>{t("Export")}</button>
    </div>
    <button type="button" className="gv-settings" onClick={() => onNavigate("settings")}><i>⚙</i>{t("Settings")}</button>
    <div className="gv-sidebar-status"><span />{t("LOCAL ARCHIVE ACTIVE")}</div>
  </aside>;
}

function VaultHeader({ title, count, sidebarHidden, onToggleSidebar, topbarHidden, onToggleTopbar, onAdd, onSettings, t }) {
  return <header className="gv-header">
    <div className="gv-header-left">
      <button
        type="button"
        className="gv-chrome-toggle"
        aria-pressed={sidebarHidden}
        aria-label={sidebarHidden ? t("Show sidebar") : t("Hide sidebar")}
        title={sidebarHidden ? t("Show sidebar") : t("Hide sidebar")}
        onClick={onToggleSidebar}
      >
        {sidebarHidden ? "☰" : "◧"}
      </button>
      <div className="gv-crumb"><span>VAULT</span><i>/</i><strong>{title}</strong></div>
    </div>
    <div className="gv-header-actions">
      {onToggleTopbar && (
        <button
          type="button"
          className="gv-chrome-toggle"
          aria-pressed={topbarHidden}
          aria-label={topbarHidden ? t("Show topbar") : t("Hide topbar")}
          title={topbarHidden ? t("Show topbar") : t("Hide topbar")}
          onClick={onToggleTopbar}
        >
          {topbarHidden ? "▾" : "▴"}
        </button>
      )}
      <span className="gv-entry-count"><b>{count}</b> {t("entries")}</span>
      <button className="gv-add" type="button" onClick={onAdd}><span>＋</span>{t("Add media")}</button>
      <button className="gv-settings-button" type="button" aria-label={t("Settings")} onClick={onSettings}>⚙</button>
    </div>
  </header>;
}

function VaultStat({ label, value }) {
  return <div className="gv-stat"><span>{label}</span><strong>{value}</strong><i /></div>;
}

function Filter({ label, value, onChange, options, allLabel, t }) {
  return <label className="gv-filter"><span>{label}</span><select value={value} onChange={(event) => onChange(event.target.value)}>
    <option value="all">{allLabel}</option>
    {options.map((option) => <option key={option} value={option.toLowerCase()}>{t(option)}</option>)}
  </select></label>;
}

function SavedViews({ views, onApply, onRemove, t }) {
  return <section className="gv-saved-page"><span className="gv-eyebrow">{t("YOUR ORGANIZED VIEWS")}</span><h2>{t("Saved collections")}</h2>
    {views.length === 0 ? <div className="gv-empty"><span className="gv-empty-mark">◇</span><h3>{t("No saved views yet")}</h3><p>{t("Save an inventory view to return to it here.")}</p></div>
      : <div className="gv-saved-grid">{views.map((view) => <article className="gv-saved-card" key={view.id}>
        <span className="gv-eyebrow">{t(GACHA_CATEGORIES.find((entry) => entry.id === view.category)?.label || "Collection")}</span>
        <h3>{view.name}</h3><p>{view.query || t("Saved filters and sort order")}</p>
        <div><button type="button" onClick={() => onApply(view)}>{t("Open collection")}</button><button type="button" onClick={() => onRemove(view.id)} aria-label={`${t("Remove")} ${view.name}`}>×</button></div>
      </article>)}</div>}
  </section>;
}
