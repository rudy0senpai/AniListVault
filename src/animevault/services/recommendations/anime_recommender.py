#!/usr/bin/env python3
"""
AnimeVault recommender, pure Python (standard library only, no pip installs).

  1. normalize_entry / build_profile : learn your taste from your library
  2. AniListClient                   : throttled + disk-cached AniList GraphQL client
  3. gather_candidates               : fetch candidates that fit that taste
  4. rank_candidates                 : score, diversify and explain

Usage:
  python anime_recommender.py animevaultlist.csv                 # fetch (if needed) + write recommendations.html
  python anime_recommender.py animevaultlist.csv --mode discover --limit 30
  python anime_recommender.py animevaultlist.csv --like 12345 --dislike 678 --hide 999
  python anime_recommender.py animevaultlist.csv --refresh       # force a new fetch
  python anime_recommender.py animevaultlist.csv --embed-posters # download posters into the HTML (use if images are blocked)
  python anime_recommender.py animevaultlist.csv --selftest      # offline hold-out accuracy test

Smart refresh: after you edit your list, it only contacts AniList again when your taste changed in a way that
affects WHICH titles would be searched (top genres, avoided genres, favourites). Otherwise it just re-ranks the
saved pool, instantly and offline.
"""
import argparse, base64, csv, html, json, math, os, random, re, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone
from types import SimpleNamespace as NS

HOUR, DAY = 3600, 86400
TTL = dict(genres=7 * DAY, search=6 * HOUR, recs=7 * DAY, anime=7 * DAY, resolve=30 * DAY)
STATE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".avrec")
clamp = lambda v, a, b: min(b, max(a, v))


def norm_title(s):
    return re.sub(r"[\W_]+", " ", str(s or "").lower()).strip()


# ============================ 1. library analysis ============================

def _pick(o, keys):
    for k in keys:
        v = o.get(k)
        if v not in (None, ""):
            return v


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _list(v):
    if isinstance(v, list):
        return [x if isinstance(x, str) else (x or {}).get("name") for x in v if x]
    if isinstance(v, str):
        return [s.strip() for s in re.split(r"[,;|]", v) if s.strip()]
    return []


def normalize_entry(r):
    """Maps one raw library row (dict) to the standard shape."""
    title = _pick(r, ["title", "Title", "name", "Name", "anime", "title_english", "titleEnglish"])
    rating = _num(_pick(r, ["userRating", "user_rating", "my_score", "myScore", "userScore", "user_score", "rating", "Rating", "score", "Score"]))
    rating = (rating / 10 if rating > 10 else rating) if rating and rating > 0 else None
    st = str(_pick(r, ["status", "Status", "watch_status", "watchStatus", "state"]) or "").lower()
    status = ("completed" if "complet" in st else "watching" if "watching" in st else "planned" if "plan" in st
              else "dropped" if "drop" in st else "hold" if "hold" in st else "")
    tags = list(dict.fromkeys(_list(r.get("genres") or r.get("Genres")) + _list(r.get("themes") or r.get("Themes"))
                              + _list(r.get("demographics") or r.get("Demographics"))))
    y = _num(_pick(r, ["year", "Year", "releaseYear"]))
    if not y:
        m = re.search(r"\d{4}", str(_pick(r, ["aired", "airedFrom", "release_date"]) or ""))
        y = int(m.group()) if m else None
    mid, eps = _num(_pick(r, ["mal_id", "malId", "MAL_ID", "malID", "mal"])), _num(_pick(r, ["episodes", "Episodes", "eps"]))
    return dict(
        title=str(title) if title else "", malId=int(mid) if mid else None, status=status, rating=rating, tags=tags,
        studios=_list(r.get("studios") or r.get("Studios") or r.get("studio")),
        type=_pick(r, ["type", "Type", "format"]) or "", episodes=int(eps) if eps else None, year=int(y) if y else None,
        date=_pick(r, ["finishedAt", "finished_at", "updatedAt", "updated_at", "dateAdded", "date_added", "date"]),
        signal=r.get("signal"))


def _entry_signal(e, mean, sd):
    if e.get("signal") is not None:
        return e["signal"]
    r = clamp((e["rating"] - mean) / sd, -2, 2) if e.get("rating") is not None else None
    s = e.get("status")
    if s == "completed": return r + 0.6 if r is not None else 0.6
    if s == "watching": return r + 0.7 if r is not None else 0.8
    if s == "planned": return 0.25
    if s == "hold": return min(r, 0) - 0.1 if r is not None else -0.1
    if s == "dropped": return min(r, -0.5) - 0.5 if r is not None else -1
    return r if r is not None else 0.3


def _recency(date):
    try:
        t = datetime.fromisoformat(str(date)[:10]).replace(tzinfo=timezone.utc)
    except Exception:
        return 1.0
    return 0.65 + 0.35 * math.exp(-max(0, (datetime.now(timezone.utc) - t).days) / 900)


def _len_bucket(eps, typ):
    return "single" if re.search("movie", typ or "", re.I) or eps == 1 else "short" if eps <= 13 else "medium" if eps <= 28 else "long"


def features_of(a):
    """[(feature_key, group_weight)] for a library entry or a candidate."""
    f = [("tag:" + t.lower(), 1) for t in a.get("tags") or []]
    f += [("studio:" + s.lower(), 0.5) for s in a.get("studios") or []]
    if a.get("type"): f.append(("type:" + str(a["type"]).lower(), 0.3))
    if a.get("year"): f.append((f"era:{a['year'] // 10 * 10}", 0.25))
    if a.get("episodes"): f.append(("len:" + _len_bucket(a["episodes"], a.get("type")), 0.25))
    return f


def build_profile(raw_library, feedback=None, map_entry=normalize_entry, seed_count=5):
    """feedback = {"liked": {id: item}, "disliked": {id: item}, "hidden": {id: ts}}"""
    feedback = feedback or {}
    lib = [e for e in (map_entry(r) for r in raw_library or []) if e["title"]]
    ratings = [e["rating"] for e in lib if e["rating"] is not None]
    if len(ratings) >= 5:
        mean = sum(ratings) / len(ratings)
        sd = max(1, math.sqrt(sum((x - mean) ** 2 for x in ratings) / len(ratings)))
    else:
        mean, sd = 7, 1.5
    items = [(e, _entry_signal(e, mean, sd), _recency(e["date"])) for e in lib]
    items += [(f, 1.6, 1) for f in (feedback.get("liked") or {}).values()]
    items += [(f, -1.6, 1) for f in (feedback.get("disliked") or {}).values()]

    sums, counts, labels = {}, {}, {}
    for e, s, w in items:
        for key, _ in features_of(e):
            sums[key] = sums.get(key, 0) + s * w
            counts[key] = counts.get(key, 0) + w
        for t in e.get("tags") or []: labels["tag:" + t.lower()] = t
        for t in e.get("studios") or []: labels["studio:" + t.lower()] = t
    K = 4  # shrinkage: features seen once or twice can't dominate
    affinity = {k: v / (counts[k] + K) for k, v in sums.items()}
    min_count = 2 if len(lib) >= 20 else 1

    def ranked(prefix):
        return sorted(({"key": k, "name": labels.get(k, k[len(prefix):]), "affinity": a, "count": round(counts[k])}
                       for k, a in affinity.items() if k.startswith(prefix) and counts[k] >= min_count),
                      key=lambda x: -x["affinity"])
    tags, studios = ranked("tag:"), ranked("studio:")

    seeds, seen = [], set()
    cands = sorted((x for x in items if x[0]["title"] and x[0].get("status") in ("completed", "watching") and x[1] >= 1), key=lambda x: -x[1])
    for e, s, _ in cands:
        k = e.get("malId") or norm_title(e["title"])
        if k in seen: continue
        seen.add(k)
        seeds.append({**e, "s": s})
        if len(seeds) >= seed_count: break

    status_counts = {}
    for e in lib: status_counts[e["status"] or "other"] = status_counts.get(e["status"] or "other", 0) + 1
    return NS(
        size=len(lib), rated=len(ratings), mean=round(mean, 1), status_counts=status_counts,
        coverage=(sum(1 for e in lib if e["tags"]) / len(lib)) if lib else 0, affinity=affinity, labels=labels, seeds=seeds,
        top_tags=[t for t in tags if t["affinity"] > 0.15][:12], avoid_tags=[t for t in reversed(tags) if t["affinity"] < -0.2][:5],
        top_studios=[s for s in studios if s["affinity"] > 0.3][:5],
        ids={e["malId"] for e in lib if e["malId"]}, titles={norm_title(e["title"]) for e in lib})


def fetch_signature(p):
    """Everything that decides WHICH candidates get fetched. Unchanged signature => the saved pool is still relevant."""
    top = [t["name"] for t in p.top_tags[:8]]
    return json.dumps([top[:4], sorted(top[4:]), sorted(t["name"] for t in p.avoid_tags[:3]),
                       sorted(str(s.get("malId") or norm_title(s["title"])) for s in p.seeds[:5])])


# ============================== 2. AniList client ==============================

class Cache:
    def __init__(self, path):
        self.path, self.d = path, {}
        try:
            with open(path, encoding="utf-8") as f: self.d = json.load(f)
        except Exception:
            pass

    def get(self, k, ttl):
        e = self.d.get(k)
        return e["d"] if e and time.time() - e["t"] < ttl else None

    def set(self, k, d): self.d[k] = {"t": time.time(), "d": d}

    def flush(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f: json.dump(self.d, f)


FMT = {"TV": "TV", "TV_SHORT": "TV", "MOVIE": "Movie", "OVA": "OVA", "ONA": "ONA", "SPECIAL": "Special", "MUSIC": "Music"}
ST = {"RELEASING": "Currently Airing", "NOT_YET_RELEASED": "Not yet aired", "FINISHED": "Finished Airing", "CANCELLED": "Cancelled", "HIATUS": "Hiatus"}
_F = "fragment F on Media{id idMal title{romaji english}coverImage{extraLarge large}averageScore popularity format episodes status seasonYear startDate{year}genres tags{name rank isMediaSpoiler}studios(isMain:true){nodes{name}}isAdult description siteUrl}"
Q_LIST = ("query($p:Int,$pp:Int,$q:String,$g:[String],$t:[String],$gn:[String],$tn:[String],$min:Int,$pop:Int,$st:MediaStatus,$sort:[MediaSort])"
          "{Page(page:$p,perPage:$pp){media(type:ANIME,isAdult:false,search:$q,genre_in:$g,tag_in:$t,genre_not_in:$gn,tag_not_in:$tn,"
          "averageScore_greater:$min,popularity_greater:$pop,status:$st,sort:$sort){...F}}}" + _F)
Q_ONE = "query($id:Int){Media(id:$id,type:ANIME){...F}}" + _F
Q_RECS = "query($id:Int){Media(id:$id,type:ANIME){recommendations(perPage:12,sort:RATING_DESC){nodes{rating mediaRecommendation{id title{romaji english}}}}}}"
Q_GEN = "{GenreCollection MediaTagCollection{name isAdult}}"


def slim(a):
    """AniList media -> candidate dict (score 0-10; popularity stands in for votes/members)."""
    if not a: return None
    tags = [t["name"] for t in sorted(a.get("tags") or [], key=lambda t: -t["rank"]) if t["rank"] >= 60 and not t["isMediaSpoiler"]][:8]
    ti = a.get("title") or {}
    cover = a.get("coverImage") or {}
    extra_large = cover.get("extraLarge") or ""
    large = cover.get("large") or ""
    img = extra_large or large
    img_fallback = large if extra_large and large and large != extra_large else ""
    return dict(
        id=a["id"], malId=a.get("idMal"), title=ti.get("english") or ti.get("romaji") or "", titleJp=ti.get("romaji") or "",
        img=img, imgFallback=img_fallback, score=a["averageScore"] / 10 if a.get("averageScore") else None,
        votes=a.get("popularity") or 0, members=a.get("popularity") or 0, type=FMT.get(a.get("format"), ""), episodes=a.get("episodes"),
        status=ST.get(a.get("status"), ""), airing=a.get("status") == "RELEASING",
        year=a.get("seasonYear") or (a.get("startDate") or {}).get("year"), rating="Rx" if a.get("isAdult") else "",
        tags=list(dict.fromkeys((a.get("genres") or []) + tags)), studios=[s["name"] for s in (a.get("studios") or {}).get("nodes", [])],
        synopsis=re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", a.get("description") or "")).strip()[:320],
        url=a.get("siteUrl") or f"https://anilist.co/anime/{a['id']}")


class AniListClient:
    URL = "https://graphql.anilist.co"

    def __init__(self, cache=None, min_gap=0.7):
        self.cache, self.min_gap, self.last, self.requests = cache or Cache(os.path.join(STATE_DIR, "cache.json")), min_gap, 0.0, 0

    def post(self, query, variables):  # overridable (tests); returns parsed JSON
        req = urllib.request.Request(self.URL, data=json.dumps({"query": query, "variables": variables}).encode(),
                                     headers={"Content-Type": "application/json", "Accept": "application/json", "User-Agent": "AnimeVaultRecommender/1.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)

    def gql(self, query, variables):
        for a in range(4):
            time.sleep(max(0, self.min_gap - (time.time() - self.last)))
            self.last, self.requests = time.time(), self.requests + 1
            try:
                j = self.post(query, {k: v for k, v in variables.items() if v is not None})
                if j.get("errors") and not j.get("data"): raise RuntimeError(j["errors"][0].get("message", "AniList error"))
                return j.get("data")
            except urllib.error.HTTPError as e:
                if e.code == 404: return None
                if e.code == 429: time.sleep(max(int(e.headers.get("Retry-After") or 0), 2 * (a + 1))); continue
                if e.code >= 500: time.sleep(a + 1); continue
                raise RuntimeError(f"AniList responded {e.code}")
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                if a == 3: raise RuntimeError(f"Could not reach AniList: {getattr(e, 'reason', e)}")
                time.sleep(0.8 * (a + 1))
        raise RuntimeError("AniList is busy or unreachable. Try again in a minute.")

    def memo(self, key, ttl, producer):
        hit = self.cache.get(key, ttl)
        if hit is not None: return hit
        v = producer()
        if v is not None: self.cache.set(key, v)
        return v

    def genre_map(self):
        def go():
            d, m = self.gql(Q_GEN, {}) or {}, {}
            for t in d.get("MediaTagCollection", []):
                if not t["isAdult"]: m[t["name"].lower()] = "t:" + t["name"]
            for g in d.get("GenreCollection", []): m[g.lower()] = "g:" + g
            return m
        return self.memo("genres", TTL["genres"], go)

    def search(self, **o):
        o = {"limit": 25, **o}

        def go():
            sp = lambda s, pre: [x[2:] for x in str(s or "").split(",") if x.startswith(pre)]
            v = dict(p=o.get("page", 1), pp=o["limit"], q=o.get("q"), g=sp(o.get("genres"), "g:"), t=sp(o.get("genres"), "t:"),
                     gn=sp(o.get("genres_exclude"), "g:"), tn=sp(o.get("genres_exclude"), "t:"),
                     min=round(o["min_score"] * 10) if o.get("min_score") else None, pop=o.get("pop"), st=o.get("status"),
                     sort=["SCORE_DESC" if o.get("order_by") == "score" else "POPULARITY_DESC"])
            v = {k: x for k, x in v.items() if x != []}
            return [slim(m) for m in ((self.gql(Q_LIST, v) or {}).get("Page") or {}).get("media", [])]
        return self.memo("s:" + json.dumps(o, sort_keys=True), TTL["search"], go)

    def top(self, page=1): return self.search(page=page, order_by="score", pop=20000)
    def season_now(self): return self.search(status="RELEASING", pop=3000)

    def recommendations_of(self, mid):
        def go():
            nodes = (((self.gql(Q_RECS, {"id": mid}) or {}).get("Media") or {}).get("recommendations") or {}).get("nodes", [])
            return [{"id": n["mediaRecommendation"]["id"], "votes": n["rating"],
                     "title": (n["mediaRecommendation"].get("title") or {}).get("english") or (n["mediaRecommendation"].get("title") or {}).get("romaji")}
                    for n in nodes if n.get("mediaRecommendation") and (n.get("rating") or 0) > 0]
        return self.memo(f"r:{mid}", TTL["recs"], go)

    def anime(self, mid):
        return self.memo(f"a:{mid}", TTL["anime"], lambda: slim(((self.gql(Q_ONE, {"id": mid}) or {}).get("Media"))))

    def resolve(self, title):
        def go():
            lst, n = self.search(q=title, limit=5), norm_title(title)
            hit = next((a for a in lst if n in (norm_title(a["title"]), norm_title(a["titleJp"]))), lst[0] if lst else None)
            return hit["id"] if hit else None
        return self.memo("q:" + norm_title(title), TTL["resolve"], go)


# ============================ 3. candidate retrieval ============================

def gather_candidates(profile, client, shuffle=0, max_hydrate=16, max_queries=6, on_progress=None):
    """Genre/tag searches from your strongest tastes + 'fans of X also liked' + what is airing now."""
    say = on_progress or (lambda m: None)
    gm = client.genre_map()
    top = [(t, gm.get(t["name"].lower())) for t in profile.top_tags]
    top = [x for x in top if x[1]][:6]
    avoid = [i for i in (gm.get(t["name"].lower()) for t in profile.avoid_tags) if i][:3]
    combos = [c for c in ([0, 1], [0, 2], [1, 2], [0, 3], [0], [1]) if all(i < len(top) for i in c)][:max_queries]
    seeds, page = profile.seeds[:5], 1 + (shuffle % 3)
    pool = {}
    add = lambda lst, **extra: [pool.setdefault(a["id"], {**a, **extra}) for a in lst or [] if a and a.get("id")]

    if combos:
        for c in combos:
            say("Searching " + " + ".join(top[i][0]["name"] for i in c) + "…")
            add(client.search(genres=",".join(top[i][1] for i in c), genres_exclude=",".join(avoid), order_by="score", min_score=7, page=page))
    else:
        say("Checking top-rated anime…")
        add(client.top(page))

    collab = {}
    for s in seeds:
        mid = s.get("malId") or client.resolve(s["title"])
        say(f"Finding fans of {s['title']}…")
        if not mid: continue
        w = max(0.5, s["s"])
        for r in client.recommendations_of(mid):
            c = collab.setdefault(r["id"], {"collab": 0.0, "via": []})
            c["collab"] += w * math.log1p(r["votes"])
            if s["title"] not in c["via"]: c["via"].append(s["title"])

    need = sorted(((i, c) for i, c in collab.items() if i not in pool and i not in profile.ids), key=lambda x: -x[1]["collab"])[:max_hydrate]
    for i, _ in need:
        say("Reading details…")
        add([client.anime(i)])
    say("Checking what is airing now…")
    add(client.season_now(), airingNow=True)
    for i, c in collab.items():
        if i in pool: pool[i].update(c)
    return list(pool.values()), {"requests": client.requests, "queries": [[top[i][0]["name"] for i in c] for c in combos], "seeds": [s["title"] for s in seeds]}


# ================================== 4. ranking ==================================

MODES = {"balanced": dict(content=.45, collab=.25, quality=.2, pop=0, dir=0, lam=.75),
         "safe": dict(content=.35, collab=.2, quality=.25, pop=.2, dir=1, lam=.85),
         "discover": dict(content=.45, collab=.2, quality=.15, pop=.2, dir=-1, lam=.6)}


def _jaccard(a, b):
    A, B = {x.lower() for x in a}, {x.lower() for x in b}
    u = len(A | B)
    return len(A & B) / u if u else 0


def rank_candidates(pool, profile, mode="balanced", limit=24, feedback=None, allow_adult=False):
    W, fb = MODES.get(mode, MODES["balanced"]), feedback or {}
    hidden = {int(k) for d in ("hidden", "disliked", "liked") for k in (fb.get(d) or {})}
    max_collab = max([1] + [c.get("collab", 0) for c in pool])

    def ok(c):
        if c["id"] in hidden or c["id"] in profile.ids: return False
        if norm_title(c["title"]) in profile.titles or norm_title(c.get("titleJp")) in profile.titles: return False
        if re.fullmatch(r"(cm|pv|music)", c["type"], re.I): return False
        if not allow_adult and (re.search("Rx", c["rating"], re.I) or any(re.search("hentai|erotica", t, re.I) for t in c["tags"])): return False
        if re.search("not yet aired", c["status"], re.I): return False
        return c["airing"] or c.get("airingNow") or (c["votes"] >= 1000 and c["members"] >= 5000)
    parts = []
    for c in filter(ok, pool):
        dot = norm = 0.0
        contrib = []
        for key, gw in features_of(c):
            a = profile.affinity.get(key, 0)
            dot += gw * a; norm += gw * gw
            if key.startswith(("tag:", "studio:")): contrib.append((key, gw * a))
        parts.append((c, dot / math.sqrt(norm) if norm else 0, contrib))
    if not parts: return []
    lo_c, hi_c = min(p[1] for p in parts), max(p[1] for p in parts)
    scored = []
    for c, content, contrib in parts:
        bayes = (c["votes"] / (c["votes"] + 2000)) * c["score"] + (2000 / (c["votes"] + 2000)) * 6.8 if c["score"] else 6.5
        pop = clamp((math.log10(max(c["members"], 1)) - 4) / 3, 0, 1)
        pop_term = pop if W["dir"] > 0 else 1 - pop if W["dir"] < 0 else 0
        score = (W["content"] * (content - lo_c) / ((hi_c - lo_c) or 1) + W["collab"] * c.get("collab", 0) / max_collab
                 + W["quality"] * clamp((bayes - 6) / 3, 0, 1) + W["pop"] * pop_term)
        scored.append({**c, "score_": score, "contrib": contrib})
    scored.sort(key=lambda x: -x["score_"])

    pool_top, picked = scored[:max(limit * 3, 30)], []  # MMR: keep the list varied
    while len(picked) < limit and pool_top:
        def val(c):
            sim = max((0.8 * _jaccard(c["tags"], p["tags"]) + (0.2 if c["studios"][:1] and c["studios"][:1] == p["studios"][:1] else 0) for p in picked), default=0)
            return W["lam"] * c["score_"] - (1 - W["lam"]) * sim
        best = max(range(len(pool_top)), key=lambda i: val(pool_top[i]))
        picked.append(pool_top.pop(best))
    lo, hi = min(p["score_"] for p in picked), max(p["score_"] for p in picked)
    return [{**c, "match": round(62 + 36 * ((c["score_"] - lo) / ((hi - lo) or 1))), "reasons": explain(c, profile)} for c in picked]


def explain(c, profile):
    out = []
    liked = [profile.labels.get(k, k[4:]) for k, v in sorted((x for x in c["contrib"] if x[0].startswith("tag:") and x[1] > 0.05), key=lambda x: -x[1])[:3]]
    if c.get("via"): out.append(f"Fans of {' and '.join(c['via'][:2])} also liked this")
    if liked: out.append("Matches your taste for " + ", ".join(liked))
    st = next((x for x in c["contrib"] if x[0].startswith("studio:") and x[1] > 0.1), None)
    if st: out.append(f"From {profile.labels.get(st[0], st[0][7:])}, a studio you tend to enjoy")
    if c["score"] and c["score"] >= 8.2 and c["votes"] > 50000: out.append(f"Rated {c['score']:.1f}/10 by fans")
    elif c["score"] and c["score"] >= 7.8 and c["members"] < 200000: out.append("A lesser-known gem with strong ratings")
    if c.get("airingNow") or c["airing"]: out.append("Airing right now")
    return out[:3]


def recommend(library, client=None, feedback=None, mode="balanced", limit=24, map_entry=normalize_entry, on_progress=None):
    profile = build_profile(library, feedback, map_entry)
    pool, meta = gather_candidates(profile, client or AniListClient(), on_progress=on_progress)
    return profile, pool, meta, rank_candidates(pool, profile, mode, limit, feedback)


# =============================== CSV + HTML output ===============================

TIER = {"SSS": 10, "SS": 9.5, "S": 9, "A": 8, "B": 7, "C": 6, "D": 4.5, "E": 3, "F": 2}


def load_csv(path):
    """AnimeVault export -> anime rows with the AniList ID as malId and Tier as the rating."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    return [{**r, "mal_id": r.get("AniList ID"), "userRating": TIER.get((r.get("Tier") or "").strip().upper()) or r.get("Legacy Score"),
             "finishedAt": r.get("Completed Date")} for r in rows if (r.get("Media Type") or "anime").lower() == "anime"]


def embed_image(url, cache={}):
    """Download an image in Python and return it as a data: URI ('' on failure), so the page needs no outside requests."""
    if url not in cache:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                cache[url] = f"data:{r.headers.get_content_type()};base64," + base64.b64encode(r.read()).decode()
        except Exception:
            cache[url] = ""
    return cache[url]


def render_html(items, profile, mode, embed=False):
    e = html.escape
    https = lambda u: e(u, quote=True) if str(u).startswith(("https://", "file:///", "data:image/")) else ""
    chips = "".join(f'<span class="c">{e(t["name"])}</span>' for t in profile.top_tags) + "".join(f'<span class="c n">Not into {e(t["name"])}</span>' for t in profile.avoid_tags)
    cards = []
    for c in items:
        meta = " · ".join(str(x) for x in [c["type"], f"{c['episodes']} ep" if c["episodes"] else None, c["year"], f"★ {c['score']:.1f}" if c["score"] else None] if x)
        src = embed_image(c["img"]) if embed and str(c["img"]).startswith("https://") else c["img"]
        fb = https(c.get("img_fallback", ""))
        onerr = f' onerror="this.onerror=null;this.src=\'{fb}\'"' if fb else ""
        img = f'<img src="{https(src)}" alt="" loading="lazy" referrerpolicy="no-referrer"{onerr}>' if https(src) else ""
        cards.append(f'<a class="p" href="{https(c["url"]) or "#"}" target="_blank" rel="noopener"><div class="im">{img}<b>{c["match"]}%</b></div>'
                     f'<h3>{e(c["title"])}</h3><span class="m">{e(meta)}</span><ul>{"".join(f"<li>{e(r)}</li>" for r in c["reasons"])}</ul>'
                     f'<span class="m">id {c["id"]}</span></a>')
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Recommended for you</title><style>
:root{{--bg:#14130f;--fg:#ece7da;--mut:#9a9486;--line:#34322a;--ac:#9aa0ff}}
@media(prefers-color-scheme:light){{:root{{--bg:#f4f1ea;--fg:#1d1b17;--mut:#6d675c;--line:#ddd6c6;--ac:#3b3bd6}}}}
body{{background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif;max-width:1100px;margin:0 auto;padding:24px 16px}}
h1{{margin:0 0 4px}}.m{{color:var(--mut);font-size:12.5px}}.c{{display:inline-block;margin:2px 4px 2px 0;padding:1px 10px;border:1px solid var(--line);border-radius:99px;font-size:13px}}.c.n{{color:#e58}}
.g{{display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:18px;margin-top:20px}}.p{{color:inherit;text-decoration:none;display:flex;flex-direction:column;gap:3px}}
.im{{position:relative;aspect-ratio:2/3;border-radius:10px;overflow:hidden;background:var(--line)}}.im img{{width:100%;height:100%;object-fit:cover;display:block}}
.im b{{position:absolute;top:8px;right:8px;background:var(--ac);color:#fff;padding:2px 9px;border-radius:99px;font-size:13px}}h3{{margin:6px 0 0;font-size:15px;line-height:1.25}}ul{{margin:4px 0;padding-left:16px;font-size:12.5px}}
</style></head><body><h1>Recommended for you</h1><p class="m">Mode: {e(mode)} · learned from {profile.size} titles ({profile.rated} rated, avg {profile.mean}) · data from AniList</p>
<div>{chips}</div><div class="g">{"".join(cards)}</div></body></html>"""


# ======================================== CLI ========================================

def selftest(rows, runs=40):
    """Offline hold-out: hide 40% of your A+/dropped anime, learn from the rest, see whether the hidden favourites rank high."""
    es = [{"row": r, "e": normalize_entry(r), "i": i} for i, r in enumerate(rows)]
    tot_hit = tot_base = 0.0
    for seed in range(1, runs + 1):
        rnd = random.Random(seed * 7919 + 1)
        planned = [x for x in es if x["e"]["status"] == "planned" and x["e"]["tags"] and rnd.random() < .17]
        hold = [x for x in es if x["e"]["tags"] and ((x["e"]["status"] == "completed" and (x["e"]["rating"] or 0) >= 8) or x["e"]["status"] == "dropped") and rnd.random() < .4]
        skip = {x["i"] for x in hold + planned}
        prof = build_profile([x["row"] for x in es if x["i"] not in skip])
        mk = lambda x, k: dict(id=10 ** 5 + x["i"], title=x["e"]["title"], titleJp=x["e"]["title"], tags=x["e"]["tags"], studios=x["e"]["studios"], type=x["e"]["type"],
                               year=x["e"]["year"], episodes=x["e"]["episodes"], score=7.5, votes=20000, members=100000, rating="", status="Finished Airing", airing=False, kind=k)
        pool = [mk(x, "dropped" if x["e"]["status"] == "dropped" else "liked") for x in hold] + [mk(x, "planned") for x in planned]
        top = rank_candidates(pool, prof, limit=15)
        liked = sum(c["kind"] == "liked" for c in pool)
        hits = sum(c["kind"] == "liked" for c in top)
        base = liked / len(pool)
        tot_hit += hits / 15; tot_base += base
        if runs <= 5: print(f"split {seed}: pool {len(pool)}, hidden favourites in top 15: {hits}/15 ({hits / 15:.0%}) vs {base:.0%} by chance -> lift {hits / 15 / base:.2f}x")
    lift = tot_hit / tot_base
    print(f"average lift over {runs} random splits: {lift:.2f}x  (1.00x = no better than chance; results on small libraries are noisy)")
    print("verdict:", "better than chance" if lift > 1.25 else "weak or no signal on this library")


def main(argv=None):
    ap = argparse.ArgumentParser(description="AnimeVault recommender (AniList, pure Python)")
    ap.add_argument("csv"); ap.add_argument("--mode", choices=list(MODES), default="balanced"); ap.add_argument("--limit", type=int, default=24)
    ap.add_argument("--out", default="recommendations.html"); ap.add_argument("--refresh", action="store_true", help="force a new fetch")
    ap.add_argument("--like", type=int, nargs="*", default=[]); ap.add_argument("--dislike", type=int, nargs="*", default=[]); ap.add_argument("--hide", type=int, nargs="*", default=[])
    ap.add_argument("--embed-posters", action="store_true", help="download posters and embed them in the HTML (fixes blocked images)")
    ap.add_argument("--selftest", action="store_true", help="offline hold-out accuracy test"); ap.add_argument("--reset-feedback", action="store_true")
    a = ap.parse_args(argv)
    rows = load_csv(a.csv)
    if a.selftest: return selftest(rows)

    os.makedirs(STATE_DIR, exist_ok=True)
    sp = os.path.join(STATE_DIR, "state.json")
    try:
        with open(sp, encoding="utf-8") as f: st = json.load(f)
    except Exception:
        st = {}
    fb = {"liked": {}, "disliked": {}, "hidden": {}} if a.reset_feedback else st.get("feedback") or {"liked": {}, "disliked": {}, "hidden": {}}
    by_id = {c["id"]: c for c in st.get("pool", [])}
    for key, ids in (("liked", a.like), ("disliked", a.dislike), ("hidden", a.hide)):
        for i in ids:
            if key != "hidden" and i not in by_id: print(f"! id {i} is not in the saved pool, skipped", file=sys.stderr); continue
            if key != "hidden":
                c = by_id[i]; fb[key][str(i)] = {k: c.get(k) for k in ("id", "title", "tags", "studios", "type", "year", "episodes")}
            else:
                fb[key][str(i)] = time.time()
            if key == "liked": fb["disliked"].pop(str(i), None)
            if key == "disliked": fb["liked"].pop(str(i), None)

    profile = build_profile(rows, fb)
    sig = fetch_signature(profile)
    if a.refresh or not st.get("pool") or st.get("sig") != sig:
        why = "forced" if a.refresh else "first run" if not st.get("pool") else "your taste changed"
        print(f"Fetching from AniList ({why})…")
        client = AniListClient()
        pool, meta = gather_candidates(profile, client, on_progress=lambda m: print("  " + m))
        client.cache.flush()
        st.update(pool=pool, sig=sig, meta=meta)
    else:
        print("Taste unchanged: re-ranking the saved pool (no network).")
    st["feedback"] = fb
    with open(sp, "w", encoding="utf-8") as f: json.dump(st, f)

    items = rank_candidates(st["pool"], profile, a.mode, a.limit, fb)
    with open(a.out, "w", encoding="utf-8") as f: f.write(render_html(items, profile, a.mode, embed=a.embed_posters))
    print(f"\nTop picks ({a.mode}), written to {a.out}:")
    for i, c in enumerate(items, 1):
        print(f"{i:>2}. {c['match']}%  {c['title']}  [id {c['id']}]  - {c['reasons'][0] if c['reasons'] else ''}")


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as err:
        sys.exit(f"Error: {err}")
