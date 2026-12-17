"""Map the Wikidata harvest (entities.jsonl.gz, refs-*.jsonl.gz, selection/*.json) to HeritageGraph.

Class choice comes from the P279* closure of each item's P31 classes (selection/class_closure.json),
in this order: religious structure, water structure, archaeological or historic site (a place),
architectural structure, museum (an institution), festival, human-made object, geographic place.
Items selected only as intangible heritage become hg:Technique (crm:E29), the nearest HG class.
"""
from __future__ import annotations

import gzip
import json
import re
import urllib.parse

from rdflib import Literal, URIRef
from rdflib.namespace import OWL, RDFS, SKOS

import hgtr as H
from hgtr import U, Out

LANGS = ["tr", "en", "ku", "diq", "ar", "fa", "el", "hy", "ka", "bg", "az", "de", "fr", "ru", "la"]
WIKI = {"trwiki": "https://tr.wikipedia.org/wiki/", "enwiki": "https://en.wikipedia.org/wiki/"}
JULIAN = "http://www.wikidata.org/entity/Q1985786"

RELIG = {"Q24398318", "Q838159", "Q833913"}
WATER = {"Q483453", "Q838858", "Q474", "Q43483"}
SITE = {"Q839954", "Q15661340", "Q755017", "Q34023", "Q109607", "Q1081138"}
STRUCT = {"Q811979", "Q41176"}
MUSEUM = {"Q33506"}
ART = {"Q838948", "Q16686448", "Q4989906"}
GEO = {"Q473972", "Q618123", "Q2221906", "Q35145263", "Q56061"}


def wd(q: str) -> URIRef:
    return U(f"{H.TR}wd/{q}")


# Wikidata P5816 (state of conservation) -> HeritageGraph ConditionType. Values about use or risk rather than
# fabric (under restoration, flooded, unexcavated, backfilled, abandoned, in danger, closed) are kept only as
# the Wikidata type of the condition state.
CONDITION = {
    "Q56557591": "Good",       # preserved
    "Q56557159": "Ruined",     # ruinous
    "Q111050392": "Ruined",    # ruin, foundations only
    "Q60539160": "Damaged",    # partially destroyed
    "Q75505084": "Restored",   # restored
    "Q27132179": "Restored",   # renewed
}
# values that say whether the thing still exists, not what state it is in: hg:existenceStatus instead
EXISTENCE_FROM_CONSERVATION = {
    "Q56556915": "Destroyed",  # demolished or destroyed
    "Q106959824": "Lost",      # unlocated, probably destroyed
}


def vals(e: dict, p: str) -> list:
    out = []
    for c in e.get("claims", {}).get(p, []):
        if c.get("rank") == "deprecated":
            continue
        v = c.get("mainsnak", {}).get("datavalue", {}).get("value")
        if v is not None:
            out.append(v)
    return out


def items(e: dict, p: str) -> list[str]:
    return [v["id"] for v in vals(e, p) if isinstance(v, dict) and v.get("entity-type") == "item"]


def label_of(e: dict | None, langs=("tr", "en")) -> str | None:
    if not e:
        return None
    for lg in langs:
        if lg in e.get("labels", {}):
            return e["labels"][lg]["value"]
    return next(iter(e.get("labels", {}).values()), {}).get("value")


def read_jsonl(path) -> dict[str, dict]:
    out = {}
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            e = json.loads(line)
            out[e["id"]] = e
    return out


def run(places: H.Places, stats: dict) -> list[Out]:
    src = next(s for s in __import__("yaml").safe_load((H.ROOT / "sources.yaml").read_text())["sources"]
               if s["id"] == "wikidata")
    rd = H.latest_run("wikidata")
    ents = read_jsonl(rd / "entities.jsonl.gz")
    refs: dict[str, dict] = {}
    for p in sorted(rd.glob("refs-*.jsonl.gz")):
        refs.update(read_jsonl(p))
    allents = {**refs, **ents}
    closure = json.loads((rd / "selection" / "class_closure.json").read_text())["closure"]
    selected = json.loads((rd / "selection" / "selected.json").read_text())

    out = Out("wikidata")
    adm = Out("wikidata-places")
    ds = H.datasource(out, src, rd, "entities.jsonl.gz")
    ds_refs = H.datasource(adm, src, rd, sorted(p.name for p in rd.glob("refs-*.jsonl.gz"))[0])

    def roots(e) -> set[str]:
        r = set()
        for c in items(e, "P31"):
            r |= set(closure.get(c, [])) | {c}
        return r

    def classify(q, e):
        r = roots(e)
        tags = set(selected.get(q, []))
        if r & RELIG:
            return H.C_RELIG
        if r & WATER and not r & SITE:
            return H.C_WATER
        if r & SITE:
            return H.C_PLACE
        if r & STRUCT:
            return H.C_STRUCT
        if r & MUSEUM:
            return H.C_GROUP
        if "Q132241" in r:
            return H.hg("Festival")
        if tags == {"intangible_heritage"} or (tags and all(t == "intangible_heritage" for t in tags)):
            return H.crm("E29_Design_or_Procedure")  # hg:Technique
        if r & ART:
            return H.C_HMO
        if r & GEO or vals(e, "P625"):
            return H.C_PLACE
        return H.C_STRUCT if "kulturenvanteri_id" in tags else H.C_HMO

    # ---- administrative and other referenced places: tr/wd/Q, linked upwards by P131
    admin_needed: set[str] = set()

    def admin_place(q: str) -> URIRef:
        if q == "Q43":
            return U(f"{H.TR}place")
        admin_needed.add(q)
        return wd(q)

    def actor(q: str) -> URIRef:
        e = allents.get(q)
        a = wd(q)
        out.a(a, H.C_PERSON if "Q5" in items(e or {}, "P31") else H.C_ACTOR)
        out.ident(a)
        out.label(a, label_of(e) or q, lang=None if not e else ("tr" if "tr" in e.get("labels", {}) else "en"))
        out.add(a, OWL.sameAs, U(H.WD + q))
        return a

    def concept(q: str, cls=H.C_TYPE) -> URIRef:
        e = allents.get(q)
        t = wd(q)
        out.a(t, cls)
        out.ident(t)
        for lg in ("tr", "en"):
            if e and lg in e.get("labels", {}):
                out.label(t, e["labels"][lg]["value"], lang=lg)
        if not e or not e.get("labels"):
            out.label(t, q, lang=None)
        out.add(t, OWL.sameAs, U(H.WD + q))
        return t

    def timespan(iri, v):
        parsed = H.wd_time(v)
        cal = "julian" if v.get("calendarmodel") == JULIAN else "gregorian"
        return H.timespan(out, iri, v.get("time"), parsed, cal)

    counts: dict[str, int] = {}
    for q, e in ents.items():
        s = wd(q)
        cls = classify(q, e)
        counts[str(cls)] = counts.get(str(cls), 0) + 1
        out.a(s, cls)
        out.ident(s)
        out.add(s, H.P_SOURCE, ds)
        out.add(s, OWL.sameAs, U(H.WD + q))
        labs = e.get("labels", {})
        for lg in LANGS:
            if lg in labs:
                out.label(s, labs[lg]["value"], lang=lg)
        if not any(lg in labs for lg in LANGS):
            out.label(s, label_of(e) or q, lang=None)
        for lg in ("tr", "en"):
            if lg in e.get("descriptions", {}):
                out.note(s, e["descriptions"][lg]["value"], lang=lg)
            for al in e.get("aliases", {}).get(lg, [])[:10]:
                out.add(s, SKOS.altLabel, Literal(al["value"], lang=lg))
        for site, base in WIKI.items():
            if site in e.get("sitelinks", {}):
                out.add(s, RDFS.seeAlso, U(base + urllib.parse.quote(e["sitelinks"][site]["title"].replace(" ", "_"))))
        is_struct = cls in (H.C_STRUCT, H.C_RELIG, H.C_WATER)
        # types
        for c in items(e, "P31"):
            out.add(s, H.P_STYPE if is_struct else H.P_TYPE, concept(c, H.C_STYPE if is_struct else H.C_TYPE))
        for d in items(e, "P1435"):
            out.add(s, H.P_TYPE, concept(d))
        for st in items(e, "P149"):
            out.add(s, H.P_TYPE, concept(st))
        if is_struct:
            for rel in items(e, "P140"):
                out.add(s, H.P_RELTRAD, concept(rel, H.C_RELTRAD))
        for m in items(e, "P186"):
            out.add(s, H.P_MATERIAL, concept(m, H.C_MATERIAL))
        # identifiers and external matches
        for v in vals(e, "P11729"):
            H.identifier(out, s, v, "kulturenvanteri-id", "Kültür Envanteri monument ID (Wikidata P11729)")
        for v in vals(e, "P1584"):
            out.add(s, SKOS.exactMatch, U(f"https://pleiades.stoa.org/places/{v}"))
        for v in vals(e, "P1566"):
            out.add(s, SKOS.closeMatch, U(f"https://sws.geonames.org/{v}/"))
        for v in vals(e, "P18")[:1]:
            out.add(s, H.P_IMAGE, U("https://commons.wikimedia.org/wiki/Special:FilePath/" + urllib.parse.quote(v.replace(" ", "_"))))
        # location
        admin = next((admin_place(a) for a in items(e, "P131")), None)
        coord = next((v for v in vals(e, "P625") if isinstance(v, dict) and "latitude" in v), None)
        lat, lon = (coord["latitude"], coord["longitude"]) if coord else (None, None)
        if cls == H.C_PLACE:
            w = H.wkt(lat, lon)
            if w is not None:
                out.add(s, H.P_WKT, w)
            out.add(s, H.P_FALLS, admin)
        elif cls == H.C_GROUP:
            out.add(s, H.P_RESIDENCE, H.make_point(out, U(f"{s}/place"), lat, lon, admin, label_of(e)))
        elif cls in (H.C_STRUCT, H.C_RELIG, H.C_WATER, H.C_HMO):
            H.point_place(out, s, lat, lon, admin)
        if cls == H.C_HMO:
            for k in items(e, "P195") + [x for x in items(e, "P276") if x in ents or x in refs]:
                out.add(s, H.P_KEEPER, concept(k, H.C_GROUP))
        for part in items(e, "P361"):
            if part in ents:
                out.add(s, H.P_PART, wd(part))
        # production
        incept = next((v for v in vals(e, "P571") if isinstance(v, dict) and "time" in v), None)
        makers = [actor(a) for a in items(e, "P84") + items(e, "P170")]
        patrons = [actor(a) for a in items(e, "P88") + items(e, "P112")]
        if incept or makers or patrons:
            if cls in (H.C_STRUCT, H.C_RELIG, H.C_WATER, H.C_HMO):
                p = U(f"{s}/production")
                out.a(p, H.C_PROD)
                out.ident(p)
                out.add(s, H.P_PRODBY, p)
                if is_struct:
                    out.add(p, H.P_PRODUCED, s)
                for a in makers:
                    out.add(p, H.P_BY, a)
                for a in patrons:
                    out.add(p, H.P_COMM, a)
                if incept:
                    out.add(p, H.P_TS, timespan(U(f"{p}/timespan"), incept))
            elif incept:
                out.note(s, f"Inception (Wikidata P571): {incept['time']}", lang=None)
        # state of conservation (P5816), in HeritageGraph's own pattern (cq-abox-32):
        # thing -P34i-> E14 assessment -P35-> E3 state -hg:hasConditionType-> one of HG's four condition types
        for i, cs in enumerate(items(e, "P5816")):
            if cs in EXISTENCE_FROM_CONSERVATION:
                out.add(s, H.P_EXIST, H.EXIST[EXISTENCE_FROM_CONSERVATION[cs]])
                continue
            a, st = U(f"{s}/condition-assessment/{i}"), U(f"{s}/condition/{i}")
            out.a(a, H.C_COND_ASSESS)
            out.ident(a)
            out.label(a, f"Wikidata state of conservation of {label_of(e) or q}", lang="en")
            out.add(a, H.P_SOURCE, ds)
            out.add(s, H.P_ASSESSED, a)
            out.add(a, H.P_IDENTIFIED, st)
            out.a(st, H.C_COND_STATE)
            out.ident(st)
            out.add(st, H.P_TYPE, concept(cs))  # Wikidata's own value is always kept
            if cs in CONDITION:
                out.add(st, H.P_CONDTYPE, H.COND[CONDITION[cs]])
        # destruction
        gone = next((v for v in vals(e, "P576") if isinstance(v, dict) and "time" in v), None)
        if gone and is_struct:
            d = U(f"{s}/destruction")
            out.a(d, H.C_DESTR)
            out.ident(d)
            out.add(d, H.P_DESTROYED, s)
            out.add(d, H.P_TS, timespan(U(f"{d}/timespan"), gone))
            out.add(s, H.P_DESTR, d)
            out.add(s, H.P_EXIST, H.EXIST["Destroyed"])

    # ---- the administrative places reached through P131, with their own P131 chain
    todo, done = set(admin_needed), set()
    while todo:
        q = todo.pop()
        if q in done:
            continue
        done.add(q)
        e = allents.get(q)
        s = wd(q)
        adm.a(s, H.C_PLACE)
        adm.ident(s)
        adm.add(s, OWL.sameAs, U(H.WD + q))
        adm.add(s, H.P_SOURCE, ds_refs)
        if e:
            for lg in ("tr", "en"):
                if lg in e.get("labels", {}):
                    adm.label(s, e["labels"][lg]["value"], lang=lg)
            kinds = [label_of(allents.get(k), ("en", "tr")) for k in items(e, "P31")]
            if kinds and kinds[0]:
                adm.add(s, H.P_PLACETYPE, Literal(kinds[0]))
            ups = [u for u in items(e, "P131") if u != q]
            if ups and ups[0] != "Q43":
                adm.add(s, H.P_FALLS, wd(ups[0]))
                todo.add(ups[0])
            elif "Q43" in items(e, "P17") or ups:
                adm.add(s, H.P_FALLS, U(f"{H.TR}place"))  # Türkiye: the shared country node
            c = next((v for v in vals(e, "P625") if isinstance(v, dict) and "latitude" in v), None)
            if c:
                w = H.wkt(c["latitude"], c["longitude"])
                if w is not None:
                    adm.add(s, H.P_WKT, w)
        else:
            adm.label(s, q, lang=None)
    stats["wikidata"] = {"records": len(ents), "by_class": counts}
    stats["wikidata-places"] = {"records": len(done)}
    return [out, adm]
