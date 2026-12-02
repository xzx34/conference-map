#!/usr/bin/env python3
"""Build one data file per discipline for the Conference Map site.

Sources
  * cs          - ccfddl/ccf-deadlines (cloned to --src), synced daily in CI
  * everything else - curated files in disciplines/<slug>.yml (see disciplines/SCHEMA.md)

Outputs
  * site/data/<slug>.json   conferences with geocoded locations and UTC deadlines
  * site/data/manifest.json per-discipline counts, read by build_pages.py

Geocoding is offline: city names are matched against the GeoNames city
database shipped in the `geonamescache` package, restricted by the country
(and US state / Canadian province) found in the place string. Anything the
matcher cannot resolve is taken from scripts/geo_overrides.yml, and is
otherwise listed in the build report so it can be added there.

When a discipline's content is unchanged, its `generated` timestamp is kept,
so a scheduled build that finds nothing new produces no git diff.

Usage:
    python scripts/build_data.py --src vendor/ccf-deadlines
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import os
import re
import sys
import unicodedata
from zoneinfo import ZoneInfo

import geonamescache
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))

# --------------------------------------------------------------------------
# Name normalisation
# --------------------------------------------------------------------------

def fold(s: str) -> str:
    """ASCII-fold and lowercase, keep letters/digits/spaces."""
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.replace("ı", "i").replace("ł", "l").replace("ø", "o").replace("đ", "d")
    s = s.lower()
    s = re.sub(r"[‘’'`´]", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    s = re.sub(r"\bsaint\b|\bste?\b", "st", s)
    return s


def key(s: str) -> str:
    """Matching key: folded with spaces removed ("Saint-Malo" == "St Malo")."""
    return fold(s).replace(" ", "")


# --------------------------------------------------------------------------
# Country / region vocab
# --------------------------------------------------------------------------

US_STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa",
    "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland",
    "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi",
    "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire",
    "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York", "NC": "North Carolina",
    "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania",
    "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee",
    "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington",
    "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming", "DC": "District of Columbia",
}
# GeoNames admin1 codes for Canadian provinces.
CA_PROVINCES = {
    "alberta": "01", "ab": "01", "britishcolumbia": "02", "bc": "02", "manitoba": "03",
    "mb": "03", "newbrunswick": "04", "nb": "04", "newfoundlandandlabrador": "05", "nl": "05",
    "novascotia": "07", "ns": "07", "ontario": "08", "on": "08", "princeedwardisland": "09",
    "pei": "09", "quebec": "10", "qc": "10", "saskatchewan": "11", "sk": "11",
}
REGION_TO_COUNTRY = {
    "england": "GB", "scotland": "GB", "wales": "GB", "northernireland": "GB",
    "nsw": "AU", "newsouthwales": "AU", "victoria": "AU", "queensland": "AU",
    "bavaria": "DE", "sicily": "IT", "crete": "GR", "algarve": "PT", "zhejiang": "CN",
    "henan": "CN",
}
COUNTRY_ALIASES = {
    "usa": "US", "us": "US", "unitedstates": "US", "unitedstate": "US",
    "unitedstatesofamerica": "US", "america": "US",
    "uk": "GB", "unitedkingdom": "GB", "greatbritain": "GB", "britain": "GB",
    "korea": "KR", "southkorea": "KR", "republicofkorea": "KR",
    "turkiye": "TR", "turkey": "TR", "netherlands": "NL", "thenetherlands": "NL",
    "holland": "NL", "czechia": "CZ", "czechrepublic": "CZ", "uae": "AE",
    "unitedarabemirates": "AE", "hongkong": "HK", "hongkongsar": "HK", "macau": "MO",
    "macao": "MO", "macausar": "MO", "macaosar": "MO", "taiwan": "TW", "vietnam": "VN",
    "russia": "RU", "stkitts": "KN",
}
# GeoNames English names that read badly mid-sentence ("Eindhoven, The Netherlands").
COUNTRY_NAME_FIX = {"NL": "Netherlands"}
# Hong Kong, Macao and Taiwan are written "..., China" in the data; their own
# GeoNames codes win over CN when both appear.
PREFERRED_CC = ("HK", "MO", "TW")

ONLINE_WORDS = {"online", "virtual"}
TBD_WORDS = {"tbd", "tba", "tbc", ""}


class Geocoder:
    def __init__(self, overrides: dict):
        gc = geonamescache.GeonamesCache(min_city_population=1000)
        self.countries = gc.get_countries()
        self.country_by_key = {}
        for cc, c in self.countries.items():
            self.country_by_key[key(c["name"])] = cc
        self.country_by_key.update(COUNTRY_ALIASES)
        self.cities: dict[str, list[dict]] = {}
        for c in gc.get_cities().values():
            names = {c["name"]} | {n for n in c.get("alternatenames", []) if n.isascii() or re.search(r"[A-Za-zÀ-ž]", n)}
            for n in names:
                k = key(n)
                if not k:
                    continue
                self.cities.setdefault(k, []).append(c)
                if k.startswith("the") and len(k) > 5:
                    self.cities.setdefault(k[3:], []).append(c)
        self.overrides = {key(k): v for k, v in (overrides or {}).items()}

    # -- helpers --------------------------------------------------------
    def _lookup(self, name: str, cc: str | None, admin1: str | None):
        cands = self.cities.get(key(name), [])
        if cc:
            cands = [c for c in cands if c["countrycode"] == cc]
        if admin1:  # strict: "Buena Vista, FL" must not match Buena Vista, CA
            cands = [c for c in cands if c.get("admin1code") == admin1]
        if not cands:
            return None
        return max(cands, key=lambda c: c["population"])

    def _context(self, segs: list[str]):
        """Find country code and admin1 (state/province) mentioned in segments."""
        ccs, admin1, used = [], None, set()
        for i, s in enumerate(segs):
            k = key(s)
            up = s.strip().upper().replace(".", "")
            state_names = {key(v): a for a, v in US_STATES.items()}
            # A state is never the first segment ("New York, USA"), and "Washington"
            # followed by "DC" is the city ("... Center, Washington, DC, USA").
            dc_next = k == "washington" and any(x.strip().upper().replace(".", "") == "DC" for x in segs[i + 1:])
            if i > 0 and not dc_next and (up in US_STATES or k in state_names):
                ccs.append("US"); used.add(i)
                admin1 = admin1 or (up if up in US_STATES else state_names[k])
                continue
            if k in self.country_by_key:
                ccs.append(self.country_by_key[k]); used.add(i); continue
            if k in REGION_TO_COUNTRY:
                ccs.append(REGION_TO_COUNTRY[k]); used.add(i); continue
            if i > 0 and k in CA_PROVINCES:
                ccs.append("CA"); used.add(i); admin1 = admin1 or ("CA:" + CA_PROVINCES[k])
        cc = next((c for c in ccs if c in PREFERRED_CC), ccs[0] if ccs else None)
        if admin1 and admin1.startswith("CA:"):
            admin1 = admin1[3:] if cc == "CA" else None
        elif admin1 and cc != "US":
            admin1 = None
        return cc, admin1, used

    def _result(self, city: dict, cc: str | None, label: str, name: str | None = None):
        """`name` is the data's own spelling of the city ("Ghent", not "Gent")."""
        cc = cc or city["countrycode"]
        country = self.countries.get(cc, {})
        name = (name or city["name"]).strip()
        if name.isupper() and len(name) > 3:  # "MONTREAL"
            name = name.title()
        return {
            "label": label,
            "city": name,
            "cc": cc,
            "country": COUNTRY_NAME_FIX.get(cc, country.get("name", cc)),
            "cont": country.get("continentcode", ""),
            "num": country.get("isonumeric"),
            "lat": round(city["latitude"], 4),
            "lon": round(city["longitude"], 4),
        }

    # -- public ---------------------------------------------------------
    def locate(self, text: str):
        """Return a location dict, or None if unresolved."""
        label = text.strip()
        k = key(label)
        if k in self.overrides:
            o = self.overrides[k]
            country = self.countries.get(o["cc"], {})
            return {"label": label, "city": o["city"], "cc": o["cc"],
                    "country": COUNTRY_NAME_FIX.get(o["cc"], country.get("name", o["cc"])),
                    "cont": country.get("continentcode", ""), "num": country.get("isonumeric"),
                    "lat": o["lat"], "lon": o["lon"]}
        segs = [s.strip() for s in re.split(r",|，", label) if s.strip()]
        segs = [re.sub(r"\bSAR\b", "", s).strip() for s in segs]
        cc, admin1, used = self._context(segs)
        cand_segs = [s for i, s in enumerate(segs) if i not in used]
        # Pass 1: a whole segment is a city name.
        for s in cand_segs:
            c = self._lookup(s, cc, admin1)
            if c:
                return self._result(c, cc, label, s)
        # Pass 2: a run of words inside a segment ("University of Padua").
        for s in cand_segs:
            words = re.split(r"[\s\-–/()]+", s)
            for n in range(len(words) - 1, 0, -1):
                best, best_name = None, None
                for i in range(len(words) - n + 1):
                    name = " ".join(words[i:i + n])
                    c = self._lookup(name, cc, admin1)
                    if c and (best is None or c["population"] > best["population"]):
                        best, best_name = c, name
                if best:
                    return self._result(best, cc, label, best_name)
        # Pass 3: only a small country/territory was identified ("Barbados",
        # "Cordis, Hong Kong SAR"): use its capital.
        country = self.countries.get(cc or "", {})
        if cc and (not cand_segs or float(country.get("areakm2") or 1e9) < 50000):
            cap = country.get("capital")
            c = cap and self._lookup(cap, cc, None)
            if c:
                return self._result(c, cc, label)
        return None


# --------------------------------------------------------------------------
# Place strings → list of locations + modality flags
# --------------------------------------------------------------------------

def split_place(place: str):
    """'Sydney, Australia; Atlanta, USA' → (['Sydney, Australia', 'Atlanta, USA'], hybrid, online)."""
    p = (place or "").strip()
    hybrid = bool(re.search(r"hybrid|online|virtual", p, re.I))
    p = re.sub(r"\((?:hybrid|online|virtual)[^)]*\)", "", p, flags=re.I)
    p = re.sub(r"\s*(?:/|&|\band\b)\s*(?:online|virtual|hybrid)\b", "", p, flags=re.I)
    parts = [x.strip(" ,") for x in re.split(r";", p)]
    parts = [x for x in parts if x]
    if not parts or fold(parts[0]) in TBD_WORDS:
        return [], False, False
    if len(parts) == 1 and fold(parts[0]) in ONLINE_WORDS:
        return [], False, True
    return parts, hybrid, False


# --------------------------------------------------------------------------
# Dates
# --------------------------------------------------------------------------

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
MONTH_RE = r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"


def parse_event_dates(text: str, year: int):
    """Free-text 'June 29-July 1, 2026' → ('2026-06-29', '2026-07-01'); None when unknown."""
    t = (text or "").lower()
    years = [int(y) for y in re.findall(r"\b(20\d\d)\b", t)]
    y = years[0] if years else year
    t = re.sub(r"\b20\d\d\b", " ", t)
    t = re.sub(r"\([^)]*\)", " ", t)  # "(Sydney)", "(In-person)"
    points, month = [], None
    for tok in re.finditer(MONTH_RE + r"|\b\d{1,2}\b", t):
        s = tok.group(0)
        if s[0].isdigit():
            if month:
                points.append((month, int(s)))
        else:
            month = MONTHS[s[:3]]
    if not points:
        return None, None
    try:
        first_m = points[0][0]
        # a month far "before" the first one means the event wraps into next year
        dates = [dt.date(y + (1 if m < first_m - 6 else 0), m, d) for m, d in points]
        start, end = dates[0], max(dates)
        if (end - start).days > 40:  # e.g. virtual days months apart
            end = start
        return start.isoformat(), end.isoformat()
    except ValueError:
        return None, None


def tz_of(name: str):
    n = (name or "UTC").strip()
    if n.upper() == "AOE":
        return dt.timezone(dt.timedelta(hours=-12))
    abbrev = {"PT": "America/Los_Angeles", "ET": "America/New_York", "CT": "America/Chicago",
              "MT": "America/Denver", "CET": "Europe/Paris", "CEST": "Europe/Paris",
              "GMT": "Europe/London", "BST": "Europe/London", "JST": "Asia/Tokyo",
              "KST": "Asia/Seoul", "CST": "Asia/Shanghai"}
    if n.upper() in abbrev:
        return ZoneInfo(abbrev[n.upper()])
    if "/" in n:
        try:
            return ZoneInfo(n)
        except Exception:
            pass
    m = re.fullmatch(r"UTC\s*([+-]\d{1,2})?(?::?(\d\d))?", n, re.I)
    if m:
        h = int(m.group(1) or 0)
        mins = int(m.group(2) or 0) * (1 if h >= 0 else -1)
        return dt.timezone(dt.timedelta(hours=h, minutes=mins))
    return dt.timezone.utc


KIND_ZH = {"abstract_deadline": "摘要", "deadline": "全文", "rebuttal_deadline": "Rebuttal",
           "decision_deadline": "通知"}


def parse_timeline(timeline, tzname: str):
    tz = tz_of(tzname)
    out = []
    for rnd, t in enumerate(timeline or [], 1):
        for kind in ("abstract_deadline", "deadline", "rebuttal_deadline", "decision_deadline"):
            raw = t.get(kind)
            if raw is None:
                continue
            raw = str(raw).strip()
            at = None
            if raw and raw.upper() != "TBD":
                try:
                    local = dt.datetime.strptime(raw[:19], "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    try:
                        local = dt.datetime.strptime(raw[:10], "%Y-%m-%d").replace(hour=23, minute=59, second=59)
                    except ValueError:
                        local = None
                if local:
                    at = local.replace(tzinfo=tz).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            out.append({"k": kind.replace("_deadline", "") if kind != "deadline" else "paper",
                        "round": rnd, "at": at, "raw": raw, "note": t.get("comment") or ""})
    return out


# --------------------------------------------------------------------------
# Disciplines and ranking systems
# --------------------------------------------------------------------------

ORDER = ["cs", "medicine", "life", "physics", "chemistry", "math", "earth", "engineering", "econ", "social"]

PINK, AMBER, SKY, WHITE, GREY = "#ff5c8a", "#ffb547", "#7cc8ff", "#eef4fa", "#7b8fa8"
# Labels are a plain string when both languages use the same text, else {"zh", "en"}.
UNRANKED = {"zh": "未收录", "en": "Unranked"}
RANKS_CS = [
    {"key": "ccf", "name": "CCF", "default": ["A"],
     "levels": [["A", "CCF-A", PINK], ["B", "CCF-B", SKY], ["C", "CCF-C", WHITE],
                ["N", {"zh": "非 CCF", "en": "Not in CCF"}, GREY]]},
    {"key": "core", "name": "CORE", "default": ["A*"],
     "levels": [["A*", "A*", PINK], ["A", "A", AMBER], ["B", "B", SKY], ["C", "C", WHITE], ["N", UNRANKED, GREY]]},
    {"key": "thcpl", "name": {"zh": "清华 TH-CPL", "en": "Tsinghua TH-CPL"}, "default": ["A"],
     "levels": [["A", {"zh": "A 类", "en": "A"}, PINK], ["B", {"zh": "B 类", "en": "B"}, SKY], ["N", UNRANKED, GREY]]},
]
RANKS_TIER = [
    {"key": "tier", "name": {"zh": "级别", "en": "Tier"}, "default": ["1", "2"],
     "levels": [["1", {"zh": "旗舰", "en": "Flagship"}, PINK], ["2", {"zh": "重要", "en": "Major"}, SKY]]},
]
CS_META = {"slug": "cs", "name": "计算机科学", "name_en": "Computer Science"}
# Short labels for the ccf-deadlines sub-fields (its own names are long).
CS_SUBS = {
    "AI": {"zh": "人工智能", "en": "AI"},
    "CG": {"zh": "图形与多媒体", "en": "Graphics & Multimedia"},
    "CT": {"zh": "计算理论", "en": "Theory"},
    "DB": {"zh": "数据库与挖掘", "en": "Databases & Data Mining"},
    "DS": {"zh": "体系结构与并行", "en": "Architecture & Parallel"},
    "HI": {"zh": "人机交互", "en": "HCI"},
    "MX": {"zh": "交叉与综合", "en": "Interdisciplinary"},
    "NW": {"zh": "计算机网络", "en": "Networking"},
    "SC": {"zh": "网络与信息安全", "en": "Security"},
    "SE": {"zh": "软件工程", "en": "Software Engineering"},
}


def sub_labels(subs: dict, where: str) -> dict:
    """Curated `subs`: code -> {zh, en}. A bare string is taken as Chinese only."""
    out = {}
    for code, v in (subs or {}).items():
        if isinstance(v, dict) and v.get("zh") and v.get("en"):
            out[str(code)] = {"zh": str(v["zh"]), "en": str(v["en"])}
        else:
            zh = v.get("zh") if isinstance(v, dict) else v
            print(f"warning: {where}: sub-field {code} has no English label", file=sys.stderr)
            out[str(code)] = {"zh": str(zh), "en": str(code)}
    return out


def edition_record(series: dict, c: dict, rank: dict, geo: Geocoder, cache: dict, unresolved: dict):
    year = int(c.get("year") or 0)
    parts, hybrid, online = split_place(c.get("place"))
    locs = []
    for p in parts:
        if p not in cache:
            cache[p] = geo.locate(p)
        if cache[p]:
            locs.append(cache[p])
        else:
            unresolved.setdefault(p, []).append(str(c.get("id")))
    start, end = parse_event_dates(str(c.get("date") or ""), year)
    rec = {
        "id": str(c.get("id")),
        "title": series.get("title"),
        "full": series.get("description") or "",
        "sub": series.get("sub"),
        "rank": rank,
        "year": year,
        "link": c.get("link") or series.get("link") or "",
        "date": str(c.get("date") or ""),
        "start": start,
        "end": end,
        "place": str(c.get("place") or ""),
        "hybrid": hybrid,
        "online": online,
        "locs": locs,
        "tz": str(c.get("timezone") or ""),
        "dl": parse_timeline(c.get("timeline"), c.get("timezone")),
    }
    for k_in, k_out in (("title_zh", "title_zh"), ("society", "society")):
        if series.get(k_in):
            rec[k_out] = series[k_in]
    if c.get("source"):
        rec["src"] = c["source"]
    return rec


def load_cs(src: str, min_year: int, geo, cache, unresolved):
    types = yaml.safe_load(open(os.path.join(src, "conference", "types.yml"), encoding="utf-8"))
    subs = {t["sub"]: CS_SUBS.get(t["sub"], {"zh": t["name"], "en": t.get("name_en") or t["name"]}) for t in types}
    meta = dict(CS_META, subs=subs, ranks=RANKS_CS,
                source={"name": "ccfddl/ccf-deadlines", "url": "https://github.com/ccfddl/ccf-deadlines"})
    confs = []
    for f in sorted(glob.glob(os.path.join(src, "conference", "*", "*.yml"))):
        if os.path.basename(f) == "types.yml":
            continue
        for series in yaml.safe_load(open(f, encoding="utf-8")) or []:
            r = series.get("rank") or {}
            rank = {
                "ccf": r.get("ccf") if r.get("ccf") in ("A", "B", "C") else "N",
                "core": r.get("core") if r.get("core") in ("A*", "A", "B", "C") else "N",
                "thcpl": r.get("thcpl") if r.get("thcpl") in ("A", "B") else "N",
            }
            for c in series.get("confs") or []:
                if int(c.get("year") or 0) >= min_year:
                    confs.append(edition_record(series, c, rank, geo, cache, unresolved))
    return meta, confs


def load_curated(path: str, min_year: int, geo, cache, unresolved):
    doc = yaml.safe_load(open(path, encoding="utf-8")) or {}
    d = doc.get("discipline") or {}
    meta = {
        "slug": d["slug"], "name": d["name"], "name_en": d.get("name_en", ""),
        "subs": sub_labels(d.get("subs"), path), "ranks": RANKS_TIER,
        "source": {"name": f"disciplines/{os.path.basename(path)}", "url": ""},
    }
    confs = []
    for series in doc.get("series") or []:
        rank = {"tier": str(series.get("tier") or 2)}
        for c in series.get("confs") or []:
            if int(c.get("year") or 0) >= min_year:
                confs.append(edition_record(series, c, rank, geo, cache, unresolved))
    return meta, confs


def write_if_changed(path: str, payload: dict):
    """Write JSON; keep the old `generated` stamp when nothing else changed."""
    if os.path.exists(path):
        try:
            old = json.load(open(path, encoding="utf-8"))
            if {k: v for k, v in old.items() if k != "generated"} == {k: v for k, v in payload.items() if k != "generated"}:
                payload["generated"] = old.get("generated", payload["generated"])
        except (ValueError, OSError):
            pass
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"))


def summary(meta: dict, confs: list, generated: str):
    """Only what changes with the data itself, so an unchanged day leaves no diff."""
    return {
        "slug": meta["slug"], "name": meta["name"], "name_en": meta["name_en"],
        "count": len(confs), "series": len({c["title"] for c in confs}), "generated": generated,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="vendor/ccf-deadlines", help="checkout of ccfddl/ccf-deadlines")
    ap.add_argument("--curated", default="disciplines", help="directory of curated <slug>.yml files")
    ap.add_argument("--out", default="site/data")
    ap.add_argument("--min-year", type=int, default=dt.date.today().year,
                    help="oldest conference year to include (default: this year)")
    ap.add_argument("--overrides", default=os.path.join(HERE, "geo_overrides.yml"))
    ap.add_argument("--strict", action="store_true", help="exit 1 if any place is unresolved")
    args = ap.parse_args()

    overrides = {}
    if os.path.exists(args.overrides):
        overrides = yaml.safe_load(open(args.overrides, encoding="utf-8")) or {}
    geo = Geocoder(overrides)
    cache, unresolved = {}, {}
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    loaded = []
    if os.path.isdir(os.path.join(args.src, "conference")):
        loaded.append(load_cs(args.src, args.min_year, geo, cache, unresolved))
    else:
        print(f"warning: {args.src} not found, skipping the cs discipline", file=sys.stderr)
    for path in sorted(glob.glob(os.path.join(args.curated, "*.yml"))):
        loaded.append(load_curated(path, args.min_year, geo, cache, unresolved))
    loaded.sort(key=lambda mc: ORDER.index(mc[0]["slug"]) if mc[0]["slug"] in ORDER else 99)

    manifest = []
    for meta, confs in loaded:
        confs.sort(key=lambda x: (x["start"] or f"{x['year']}-12-31", x["title"]))
        payload = dict(meta, generated=now, confs=confs)
        path = os.path.join(args.out, f"{meta['slug']}.json")
        write_if_changed(path, payload)
        manifest.append(summary(meta, confs, payload["generated"]))
        n_loc = sum(1 for x in confs if x["locs"])
        print(f"{meta['slug']:>12}: {len(confs):4d} editions, {n_loc} located, "
              f"{sum(1 for x in confs if x['start'])} dated -> {path}")
    write_if_changed(os.path.join(args.out, "manifest.json"),
                     {"generated": now, "disciplines": manifest})

    if unresolved:
        print(f"\n{len(unresolved)} unresolved place(s) — add them to {os.path.relpath(args.overrides)}:")
        for p, ids in sorted(unresolved.items()):
            print(f"  {p!r}: {', '.join(ids)}")
            if os.environ.get("GITHUB_ACTIONS"):  # surface as an annotation on the run
                print(f"::warning title=Unresolved place::{p} ({', '.join(ids)}) - add it to scripts/geo_overrides.yml")
    if args.strict and unresolved:
        sys.exit(1)


if __name__ == "__main__":
    main()
