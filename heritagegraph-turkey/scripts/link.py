#!/usr/bin/env python3
"""Cross-source identity links, written to the `links` graph and to data/rdf/links-review.tsv.

1. Kahve Tabela records -> Wikidata items, from the atlas's own audited Wikidata ids: skos:exactMatch, in the
   `links-kahvetabela` graph under the atlas's licence (ODbL).
2. Municipal records -> Wikidata items, when the names agree and the points are within 150 m:
   skos:closeMatch (a candidate for review; never owl:sameAs).
3. Administrative places (il, ilçe) of the shared places graph -> Wikidata administrative items, when the
   names agree and so do their parents: skos:exactMatch.

Links use SKOS, not owl:sameAs, so no source's statements are merged into another's: a query follows a
link on purpose. Every candidate with its distance and name score is listed in the TSV.
"""
from __future__ import annotations

import collections
import difflib
import gzip
import math
import re

from rdflib import Literal, URIRef
from rdflib.namespace import SKOS

import hgtr as H
import yaml
from hgtr import U, Out

LINE = re.compile(r"^<([^>]+)> <([^>]+)> (.+) <[^>]+> \.$")
RDFS_LABEL = "http://www.w3.org/2000/01/rdf-schema#label"
RDF_TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
SAMEAS = "http://www.w3.org/2002/07/owl#sameAs"
EXACT = str(SKOS.exactMatch)
WKT = str(H.P_WKT)
LOC = str(H.P_LOC)
RES = str(H.P_RESIDENCE)
FALLS = str(H.P_FALLS)
PT = re.compile(r'"POINT\(([-\d.]+) ([-\d.]+)\)"')
GENERIC = re.compile(r"\b(camii?|camisi|mescidi?|mescit|çeşmesi|çeşme|hamamı|hamam|kilisesi|kilise|türbesi|türbe|"
                     r"hanı|han|köprüsü|köprü|kalesi|kale|sarayı|saray|konağı|konak|köşkü|köşk|müzesi|müze|"
                     r"medresesi|medrese|sebili|sebil|tekkesi|tekke|sinagogu|havrası|kümbeti|anıtı|heykeli|"
                     r"mosque|church|fountain|bath|tomb|museum|castle|bridge|the|ve|and)\b")


CFG = yaml.safe_load((H.ROOT / "sources.yaml").read_text())


def load(name):
    """subject -> {predicate: [object n3]} for one graph."""
    d = collections.defaultdict(lambda: collections.defaultdict(list))
    p = H.OUT / f"{name}.nq.gz"
    if not p.exists():
        return d
    with gzip.open(p, "rt", encoding="utf-8") as fh:
        for line in fh:
            m = LINE.match(line.rstrip("\n"))
            if m:
                d[m.group(1)][m.group(2)].append(m.group(3))
    return d


def lit(o: str) -> str:
    m = re.match(r'^"(.*)"(@[\w-]+|\^\^<[^>]+>)?$', o)
    return m.group(1).encode().decode("unicode_escape").encode("latin-1").decode("utf-8") if m else o


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", H.slug(s).replace("-", " "))).strip()


def core(s: str) -> str:
    return norm(GENERIC.sub(" ", H.tr_lower(s)))


def point(d, s):
    """Coordinates of a record: its own WKT, or the WKT of its P55 / P74 place."""
    for o in d[s].get(WKT, []):
        m = PT.search(o)
        if m:
            return float(m.group(2)), float(m.group(1))
    for p in (LOC, RES):
        for o in d[s].get(p, []):
            iri = o[1:-1]
            for w in d.get(iri, {}).get(WKT, []):
                m = PT.search(w)
                if m:
                    return float(m.group(2)), float(m.group(1))
    return None


def dist_m(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371000 * 2 * math.asin(math.sqrt(h))


def labels(d, s):
    return [lit(o) for o in d[s].get(RDFS_LABEL, [])]


def main():
    out = Out("links")
    # Kahve Tabela's Wikidata ids are its own (ODbL) data, so the links taken from them form their own graph,
    # under the source's licence; `links` keeps the links this pipeline found (CC BY).
    kt_out = Out("links-kahvetabela")
    review = ["kind\tsubject\tsubject_label\tobject\tobject_label\tdistance_m\tname_score\tlink"]
    wd = load("wikidata")
    item = re.compile(re.escape(H.TR) + r"wd/Q\d+$")  # the items themselves, not their assessment or production nodes
    wd_items = {s for s, po in wd.items() if item.match(s) and str(H.P_SOURCE) in po}
    print(f"wikidata records: {len(wd_items)}")

    # 1. Kahve Tabela -> Wikidata (audited ids in the source)
    kt = load("kahvetabela")
    n1 = 0
    for s, po in kt.items():
        for o in po.get(EXACT, []):
            q = o[1:-1].rsplit("/", 1)[-1]
            t = f"{H.TR}wd/{q}"
            if t in wd_items:
                kt_out.add(U(s), SKOS.exactMatch, U(t))
                n1 += 1
    print(f"kahvetabela -> wikidata exactMatch: {n1}")

    # 2. municipal records -> Wikidata, by name and distance
    grid = collections.defaultdict(list)
    for s in wd_items:
        pt = point(wd, s)
        if pt:
            grid[(round(pt[0], 2), round(pt[1], 2))].append((s, pt, [core(x) for x in labels(wd, s)], labels(wd, s)))
    n2 = 0
    for g in ("ibb-envanter", "izmir-cbs", "konya", "gaziantep", "trabzon", "ibb-muzeler"):
        d = load(g)
        for s, po in d.items():
            if str(H.P_SOURCE) not in po or not po.get(RDFS_LABEL):
                continue
            pt = point(d, s)
            if not pt:
                continue
            name = labels(d, s)[0]
            c = core(name)
            if len(c) < 3:
                continue
            full = norm(name)
            best = None
            for dy in (-0.01, 0, 0.01):
                for dx in (-0.01, 0, 0.01):
                    for t, tpt, tcores, tlabs in grid.get((round(pt[0] + dy, 2), round(pt[1] + dx, 2)), []):
                        dm = dist_m(pt, tpt)
                        if dm > 150:
                            continue
                        sf = max((difflib.SequenceMatcher(None, full, norm(tl)).ratio() for tl in tlabs), default=0)
                        sc = max((difflib.SequenceMatcher(None, c, tc).ratio() for tc in tcores if tc), default=0)
                        # whole names agree, or the names without generic words agree and the points nearly coincide
                        if not (sf >= 0.9 or (sc >= 0.9 and dm <= 30)):
                            continue
                        score = max(sf, sc)
                        if best is None or (score, -dm) > (best[1], -best[2]):
                            best = (t, score, dm, tlabs[0] if tlabs else "")
            if best:
                out.add(U(s), SKOS.closeMatch, U(best[0]))
                review.append(f"record\t{s}\t{name}\t{best[0]}\t{best[3]}\t{best[2]:.0f}\t{best[1]:.2f}\tskos:closeMatch")
                n2 += 1
        print(f"{g} -> wikidata closeMatch: running total {n2}")

    # 3. administrative places -> Wikidata administrative items
    pl, wp = load("places"), load("wikidata-places")
    by_name = collections.defaultdict(list)
    for s, po in wp.items():
        for lb in labels(wp, s):
            by_name[norm(re.sub(r"\b(ili|ilçesi|province|district|merkez)\b", " ", H.tr_lower(lb)))].append(s)
    match: dict[str, str] = {}
    n3 = 0
    for level in (1, 2):  # il first, then ilçe (needs its il matched)
        for s, po in pl.items():
            rel = s[len(H.TR + "place/"):]
            if not rel or rel.count("/") != level - 1:
                continue
            name = norm(labels(pl, s)[0]) if labels(pl, s) else ""
            cands = by_name.get(name, [])
            if level == 2:
                parent = po.get(FALLS, [""])[0][1:-1]
                pq = match.get(parent)

                def ups(c, k=2):  # parent and grandparent (districts sit under the province or the büyükşehir)
                    out_, cur = set(), {c}
                    for _ in range(k):
                        cur = {o[1:-1] for x in cur for o in wp.get(x, {}).get(FALLS, [])}
                        out_ |= cur
                    return out_
                cands = [c for c in cands if pq and pq in ups(c)]
            else:
                cands = [c for c in cands if any(o[1:-1] == H.TR + "place" for o in wp[c].get(FALLS, []))]
            cands = sorted(set(cands))
            if len(cands) > 1:  # e.g. a district and its municipality share a name: keep the district
                pref = [c for c in cands if any(k in lit(o).lower() for o in wp[c].get(str(H.P_PLACETYPE), [])
                                                for k in (("district", "ilçe") if level == 2 else ("province", " ili")))]
                cands = pref if pref else cands
            if len(cands) == 1:
                match[s] = cands[0]
                out.add(U(s), SKOS.exactMatch, U(cands[0]))
                review.append(f"admin\t{s}\t{labels(pl, s)[0]}\t{cands[0]}\t{labels(wp, cands[0])[0]}\t\t1.00\tskos:exactMatch")
                n3 += 1
    print(f"places -> wikidata exactMatch: {n3} (il and ilçe)")
    H.describe_graph(out, "HeritageGraph Türkiye: links between sources (SKOS)")
    out.write()
    H.describe_graph(kt_out, "HeritageGraph Türkiye: Kahve Tabela -> Wikidata links (from the atlas's own ids)",
                     [next(x for x in CFG["sources"] if x["id"] == "kahvetabela")])
    kt_out.write()
    (H.OUT / "links-review.tsv").write_text("\n".join(review) + "\n")
    print(f"links: {len(out.lines)} quads; links-kahvetabela: {len(kt_out.lines)} quads; review list: data/rdf/links-review.tsv")


if __name__ == "__main__":
    main()
