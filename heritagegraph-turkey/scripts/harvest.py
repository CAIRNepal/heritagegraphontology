#!/usr/bin/env python3
"""Harvest the raw data of the Turkish cultural heritage KG, unchanged, with a manifest.

    harvest.py [source-id ...]          harvest the named sources (default: all in sources.yaml)

Each run writes data/raw/<source-id>/<YYYY-MM-DD>/ with the files exactly as served and a
manifest.json listing, for every file, the URL, retrieval time (UTC), HTTP status, content type,
size and SHA-256. Nothing in data/raw is ever edited afterwards: mapping reads from it.
"""
from __future__ import annotations

import datetime as dt
import gzip
import hashlib
import json
import pathlib
import re
import sys
import time
import urllib.parse

import requests
import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
UA = "heritagegraph-tr-harvester/0.1 (research harvest; https://github.com/CAIRNepal/heritagegraphontology)"
S = requests.Session()
S.headers["User-Agent"] = UA


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


class Run:
    """One harvest of one source: a dated folder plus its manifest."""

    def __init__(self, src: dict):
        self.src = src
        self.dir = RAW / src["id"] / dt.date.today().isoformat()
        self.dir.mkdir(parents=True, exist_ok=True)
        self.files: list[dict] = []

    def save(self, name: str, data: bytes, url: str, resp: requests.Response | None = None,
             note: str | None = None) -> pathlib.Path:
        p = self.dir / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        self.files.append({
            "file": name, "url": url, "retrieved_at": now(),
            "http_status": resp.status_code if resp is not None else None,
            "content_type": resp.headers.get("Content-Type") if resp is not None else None,
            "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            **({"note": note} if note else {}),
        })
        return p

    def close(self, extra: dict | None = None):
        m = {"source": {k: v for k, v in self.src.items()}, "harvested_by": UA,
             "finished_at": now(), "files": self.files, **(extra or {})}
        (self.dir / "manifest.json").write_text(json.dumps(m, ensure_ascii=False, indent=2))
        print(f"[{self.src['id']}] {len(self.files)} files -> {self.dir.relative_to(ROOT)}")


def get(url: str, params: dict | None = None, tries: int = 6, timeout: int = 120, **kw) -> requests.Response:
    for i in range(tries):
        try:
            r = S.get(url, params=params, timeout=timeout, **kw)
            if r.status_code in (429, 502, 503, 504):
                wait = int(r.headers.get("Retry-After", "0") or 0) or 5 * (i + 1)
                print(f"   {r.status_code} on {url[:80]}; waiting {wait}s", file=sys.stderr)
                time.sleep(wait)
                continue
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            if i == tries - 1:
                raise
            print(f"   {e.__class__.__name__} on {url[:80]}; retrying", file=sys.stderr)
            time.sleep(5 * (i + 1))
    raise RuntimeError(f"gave up on {url}")


def safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name)[:120]


# ------------------------------------------------------------------ CKAN and plain JSON APIs
def harvest_ckan(src: dict):
    run = Run(src)
    for pkg in src.get("packages") or [src["package"]]:
        url = f"{src['portal']}/api/3/action/package_show?id={pkg}"
        r = get(url)
        run.save(f"{pkg}/package.json", r.content, url, r)
        for res in r.json()["result"]["resources"]:
            if (res.get("format") or "").upper() == "PDF":
                continue
            ru = res["url"]
            rr = get(ru, timeout=300)
            fname = safe(urllib.parse.unquote(ru.rsplit("/", 1)[-1]) or res["id"])
            run.save(f"{pkg}/{res['id'][:8]}_{fname}", rr.content, ru, rr,
                     note=f"resource {res['id']}: {res.get('name')}")
            time.sleep(1)
    run.close()


def harvest_json_api(src: dict):
    run = Run(src)
    for name, url in src["endpoints"].items():
        r = get(url, timeout=300)
        run.save(f"{name}.json", r.content, url, r)
        time.sleep(1)
    run.close()


# ------------------------------------------------------------------ Zenodo
def harvest_zenodo(src: dict):
    run = Run(src)
    url = f"https://zenodo.org/api/records/{src['record']}"
    r = get(url, timeout=180)
    run.save("record.json", r.content, url, r)
    for f in r.json().get("files", []):
        fu = f["links"]["self"]
        fr = get(fu, timeout=600)
        run.save(f"files/{safe(f['key'])}", fr.content, fu, fr, note=f"checksum on Zenodo: {f.get('checksum')}")
    run.close()


# ------------------------------------------------------------------ Europeana
def harvest_europeana(src: dict):
    """Search API, all records with COUNTRY=turkey, rich profile, cursor paging.

    Uses Europeana's public demonstration key (api2demo); the harvest is ~30 requests.
    """
    run = Run(src)
    api = "https://api.europeana.eu/record/v2/search.json"
    cursor, page, total = "*", 0, None
    while cursor:
        params = {"wskey": "api2demo", "query": "*", "qf": "COUNTRY:turkey", "rows": 100,
                  "profile": "rich", "cursor": cursor}
        r = get(api, params=params)
        d = r.json()
        total = d.get("totalResults")
        shown = {k: v for k, v in params.items() if k != "wskey"}
        run.save(f"search/page-{page:04d}.json", r.content, api + "?" + urllib.parse.urlencode(shown), r)
        cursor = d.get("nextCursor")
        page += 1
        time.sleep(1)
    run.close({"total_results": total})


# ------------------------------------------------------------------ Wikidata
WDQS = "https://query.wikidata.org/sparql"
QLEVER = "https://qlever.cs.uni-freiburg.de/api/wikidata"
WD_API = "https://www.wikidata.org/w/api.php"

# Classes whose Turkish instances are heritage by kind (any date).
HERITAGE_CLASSES = {
    "Q839954": "archaeological site", "Q33506": "museum", "Q24398318": "religious building",
    "Q23413": "castle", "Q57821": "fortification", "Q838159": "türbe", "Q381885": "tomb",
    "Q162875": "mausoleum", "Q483453": "fountain", "Q474": "aqueduct", "Q186347": "caravanserai",
    "Q132834": "madrasa", "Q28077": "hammam", "Q838858": "cistern", "Q219760": "bazaar",
    "Q829896": "bedesten", "Q71974": "külliye", "Q1404229": "rock-cut tomb", "Q16748868": "city walls",
    "Q2302791": "imaret", "Q833913": "Sufi lodge", "Q35112127": "historic building",
    "Q15661340": "ancient city", "Q755017": "tell", "Q34023": "tumulus", "Q109607": "ruins",
    "Q1081138": "historic site", "Q16560": "palace", "Q4989906": "monument",
}
# Generic classes: only instances with an inception before 1950.
DATED_CLASSES = {"Q12280": "bridge", "Q12518": "tower", "Q1802963": "mansion", "Q3947": "house"}

TR = "wd:Q43"


def selection_queries() -> dict[str, str]:
    q = {
        "kulturenvanteri_id": f"SELECT DISTINCT ?i WHERE {{ ?i wdt:P11729 ?x ; wdt:P17 {TR} }}",
        "heritage_designation": f"SELECT DISTINCT ?i WHERE {{ ?i wdt:P1435 ?d ; wdt:P17 {TR} }}",
        "in_turkish_collection": f"SELECT DISTINCT ?i WHERE {{ ?i wdt:P195 ?c . ?c wdt:P17 {TR} }}",
        "intangible_heritage": f"SELECT DISTINCT ?i WHERE {{ ?i wdt:P3259 ?s . {{ ?i wdt:P17 {TR} }} UNION {{ ?i wdt:P495 {TR} }} }}",
    }
    for c, label in HERITAGE_CLASSES.items():
        q[f"class_{c}_{safe(label)}"] = f"SELECT DISTINCT ?i WHERE {{ ?i wdt:P17 {TR} ; wdt:P31/wdt:P279* wd:{c} }}"
    for c, label in DATED_CLASSES.items():
        q[f"dated_{c}_{safe(label)}"] = (f"SELECT DISTINCT ?i WHERE {{ ?i wdt:P17 {TR} ; wdt:P31/wdt:P279* wd:{c} ; "
                                         f"wdt:P571 ?d FILTER(YEAR(?d) < 1950) }}")
    return q


PREFIXES = ("PREFIX wd: <http://www.wikidata.org/entity/> PREFIX wdt: <http://www.wikidata.org/prop/direct/> "
            "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> ")


def sparql(query: str) -> tuple[bytes, str]:
    """Run on WDQS; on a timeout fall back to QLever (same Wikidata, its own snapshot)."""
    for ep in (WDQS, QLEVER):
        try:
            r = get(ep, params={"query": PREFIXES + query}, headers={"Accept": "application/sparql-results+json"},
                    timeout=90, tries=3)
            json.loads(r.content)
            return r.content, ep
        except Exception as e:  # noqa: BLE001 - try the next endpoint
            print(f"   {ep} failed: {e.__class__.__name__}", file=sys.stderr)
    raise RuntimeError("both SPARQL endpoints failed")


def wbgetentities(ids: list[str], props: str) -> requests.Response:
    params = {"action": "wbgetentities", "ids": "|".join(ids), "props": props, "format": "json", "maxlag": 5}
    for i in range(8):
        r = get(WD_API, params=params, timeout=120)
        if '"maxlag"' in r.text[:300]:
            time.sleep(5 * (i + 1))
            continue
        return r
    raise RuntimeError("maxlag")


def fetch_entities(run: Run, qids: list[str], name: str, props: str) -> dict[str, dict]:
    out: dict[str, dict] = {}
    path = run.dir / name
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        for k in range(0, len(qids), 50):
            batch = qids[k:k + 50]
            ents = wbgetentities(batch, props).json().get("entities", {})
            for q, e in ents.items():
                if "missing" in e:
                    continue
                out[q] = e
                fh.write(json.dumps(e, ensure_ascii=False) + "\n")
            if (k // 50) % 50 == 0:
                print(f"   {name}: {min(k + 50, len(qids))}/{len(qids)}", file=sys.stderr)
            time.sleep(0.5)
    data = path.read_bytes()
    run.files.append({"file": name, "url": f"{WD_API}?action=wbgetentities&props={props}", "retrieved_at": now(),
                      "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "entities": len(out)})
    return out


# Properties whose item values need labels (and, for places, their own location chain).
REF_PROPS = ["P31", "P131", "P17", "P1435", "P84", "P88", "P170", "P112", "P140", "P149", "P186", "P195",
             "P276", "P361", "P127", "P137", "P1343", "P5816", "P2596", "P708", "P138", "P3259", "P495", "P2348",
             "P1885", "P177", "P206", "P706", "P6801"]


def item_values(e: dict, props: list[str]) -> set[str]:
    vals = set()
    for p in props:
        for c in e.get("claims", {}).get(p, []):
            v = c.get("mainsnak", {}).get("datavalue", {}).get("value")
            if isinstance(v, dict) and v.get("entity-type") == "item":
                vals.add(v["id"])
    return vals


def harvest_wikidata(src: dict):
    run = Run(src)
    selected: dict[str, set[str]] = {}
    for name, q in selection_queries().items():
        content, ep = sparql(q)
        run.save(f"selection/{name}.json", content, ep + "?query=" + urllib.parse.quote(PREFIXES + q),
                 note=f"endpoint {ep}")
        ids = {b["i"]["value"].rsplit("/", 1)[-1] for b in json.loads(content)["results"]["bindings"]}
        for i in ids:
            selected.setdefault(i, set()).add(name)
        print(f"   {name}: {len(ids)}", file=sys.stderr)
        time.sleep(2)
    qids = sorted(selected, key=lambda x: int(x[1:]))
    (run.dir / "selection" / "selected.json").write_text(
        json.dumps({q: sorted(v) for q, v in sorted(selected.items(), key=lambda kv: int(kv[0][1:]))}, indent=0))
    print(f"[wikidata] {len(qids)} items selected", file=sys.stderr)

    ents = fetch_entities(run, qids, "entities.jsonl.gz", "labels|descriptions|aliases|claims|sitelinks")

    # Referenced items: labels, plus P31/P131/P17/P625 so that places can be placed in Türkiye's
    # administrative hierarchy. Follow P131 upwards until nothing new appears.
    seen = set(ents)
    todo = set().union(*(item_values(e, REF_PROPS) for e in ents.values())) - seen
    refs: dict[str, dict] = {}
    level = 0
    while todo and level < 8:
        got = fetch_entities(run, sorted(todo, key=lambda x: int(x[1:])), f"refs-{level}.jsonl.gz",
                             "labels|descriptions|claims")
        refs.update(got)
        seen |= set(got)
        todo = set().union(*(item_values(e, ["P131", "P17"]) for e in got.values())) - seen if got else set()
        level += 1
    run.close({"selected_items": len(qids), "fetched_items": len(ents), "referenced_items": len(refs)})


# Root classes used to place each Wikidata item in a HeritageGraph class (see transform_wikidata.py).
ROOTS = {
    "Q24398318": "religious building", "Q838159": "türbe", "Q833913": "Sufi lodge",
    "Q483453": "fountain", "Q838858": "cistern", "Q474": "aqueduct", "Q43483": "well",
    "Q33506": "museum", "Q839954": "archaeological site", "Q15661340": "ancient city", "Q755017": "tell",
    "Q34023": "tumulus", "Q109607": "ruins", "Q1081138": "historic site", "Q473972": "protected area",
    "Q811979": "architectural structure", "Q41176": "building", "Q838948": "work of art",
    "Q16686448": "artificial object", "Q132241": "festival", "Q618123": "geographical feature",
    "Q2221906": "geographic location", "Q35145263": "natural geographic object", "Q4989906": "monument",
    "Q5": "human", "Q43229": "organization", "Q56061": "administrative territorial entity",
}


def harvest_wikidata_classes():
    """For every class used in P31 by the selected items: which ROOTS it falls under (P279*).

    Written next to the latest Wikidata harvest as selection/class_closure.json and added to its manifest.
    """
    run_dir = sorted(p for p in (RAW / "wikidata").iterdir() if p.is_dir())[-1]
    classes = set()
    with gzip.open(run_dir / "entities.jsonl.gz", "rt", encoding="utf-8") as fh:
        for line in fh:
            classes |= item_values(json.loads(line), ["P31"])
    classes = sorted(classes, key=lambda x: int(x[1:]))
    roots = " ".join(f"wd:{r}" for r in ROOTS)
    result: dict[str, list[str]] = {c: [] for c in classes}
    for k in range(0, len(classes), 150):
        vals = " ".join(f"wd:{c}" for c in classes[k:k + 150])
        q = f"SELECT ?c ?root WHERE {{ VALUES ?c {{ {vals} }} VALUES ?root {{ {roots} }} ?c wdt:P279* ?root }}"
        content, ep = sparql(q)
        for b in json.loads(content)["results"]["bindings"]:
            result[b["c"]["value"].rsplit("/", 1)[-1]].append(b["root"]["value"].rsplit("/", 1)[-1])
        print(f"   classes {min(k + 150, len(classes))}/{len(classes)} via {ep}", file=sys.stderr)
        time.sleep(2)
    data = json.dumps({"roots": ROOTS, "closure": result}, ensure_ascii=False, indent=0).encode()
    (run_dir / "selection" / "class_closure.json").write_bytes(data)
    man = json.loads((run_dir / "manifest.json").read_text())
    man["files"] = [f for f in man["files"] if f["file"] != "selection/class_closure.json"]
    man["files"].append({"file": "selection/class_closure.json", "url": WDQS, "retrieved_at": now(),
                         "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                         "note": "P279* closure of the P31 classes against ROOTS in harvest.py"})
    (run_dir / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=2))
    print(f"[wikidata-classes] {len(classes)} classes -> {run_dir.relative_to(ROOT)}/selection/class_closure.json")


KINDS = {"ckan": harvest_ckan, "json_api": harvest_json_api, "zenodo": harvest_zenodo,
         "europeana": harvest_europeana, "wikidata": harvest_wikidata}


def main(argv: list[str]):
    cfg = yaml.safe_load((ROOT / "sources.yaml").read_text())
    if argv == ["wikidata-classes"]:
        harvest_wikidata_classes()
        return
    wanted = set(argv)
    for src in cfg["sources"]:
        if wanted and src["id"] not in wanted:
            continue
        print(f"== {src['id']} ({src['kind']})", flush=True)
        try:
            KINDS[src["kind"]](src)
        except Exception as e:  # noqa: BLE001 - report and carry on with the other sources
            print(f"!! {src['id']} failed: {e!r}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
