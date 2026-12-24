#!/usr/bin/env python3
"""SHACL-validate the mapped graphs against HeritageGraph's own shapes.

    validate.py [--sample N] [graph ...]       default: every data/rdf/*.nq.gz, sample 3000 subjects each

The graphs are large, so each is validated on a sample of N subject records plus every node those
records point to (their production, time-span, place, identifier, type and source nodes), together
with the shared places graphs (`places`, `wikidata-places`). Reports go to data/rdf/shacl/<graph>.txt and a summary to stdout.
"""
from __future__ import annotations

import argparse
import collections
import gzip
import os
import pathlib
import random
import re
import sys

from pyshacl import validate
from rdflib import Graph, URIRef

import hgtr as H

ONTO = pathlib.Path(os.environ.get("HG_ONTOLOGY", H.ROOT.parent / "ontology"))  # shapes of the HG version used
LINE = re.compile(r"^(<[^>]+>) (<[^>]+>) (.+) <[^>]+> \.$")


def load_nq(path) -> dict[str, list[str]]:
    """Every line must be one whole quad: a line that is not fails the run (it would fail the store's loader)."""
    by_s = collections.defaultdict(list)
    bad = []
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for i, line in enumerate(fh, 1):
            m = LINE.match(line.rstrip("\n"))
            if m:
                by_s[m.group(1)[1:-1]].append(f"{m.group(1)} {m.group(2)} {m.group(3)} .")
            else:
                bad.append(i)
    if bad:
        sys.exit(f"{path.name}: {len(bad)} lines are not whole N-Quads (first at line {bad[0]})")
    return by_s


def closure(by_s, roots, depth=7):
    keep, frontier = set(), set(roots)
    for _ in range(depth):
        nxt = set()
        for s in frontier:
            if s in keep:
                continue
            keep.add(s)
            for t in by_s.get(s, []):
                for o in re.findall(r"<([^>]+)>", t)[2:]:
                    if o in by_s and o not in keep:
                        nxt.add(o)
        frontier = nxt
    return keep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=int, default=3000)
    ap.add_argument("graphs", nargs="*")
    a = ap.parse_args()
    shapes = Graph().parse(ONTO / "HeritageGraph.shacl.ttl")
    onto = Graph().parse(ONTO / "HeritageGraph.ttl")
    # shared context: the admin places, and Wikidata's admin places that Wikidata records point to
    places = load_nq(H.OUT / "places.nq.gz")
    places.update(load_nq(H.OUT / "wikidata-places.nq.gz"))
    rep_dir = H.OUT / "shacl"
    rep_dir.mkdir(exist_ok=True)
    names = a.graphs or sorted(p.name[:-6] for p in H.OUT.glob("*.nq.gz") if p.name != "places.nq.gz")
    random.seed(42)
    total_bad = 0
    for name in names:
        by_s = load_nq(H.OUT / f"{name}.nq.gz")
        recs = [s for s in by_s if s.startswith(H.TR) and s.count("/") == H.TR.count("/") + 1 + (name == "ibb-koruma-projeler")
                or re.match(re.escape(H.TR) + r"[^/]+/(\d+|Q\d+|[^/]+/[^/]+)$", s)]
        recs = recs or list(by_s)
        roots = random.sample(recs, min(a.sample, len(recs)))
        keep = closure({**places, **by_s}, roots)
        g = Graph()
        g.parse(data="\n".join(t for s in keep for t in {**places, **by_s}.get(s, [])), format="nt")
        conforms, _, text = validate(g, shacl_graph=shapes, ont_graph=onto, inference="rdfs",
                                     abort_on_first=False, allow_warnings=True, meta_shacl=False)
        (rep_dir / f"{name}.txt").write_text(text)
        viol = collections.Counter(re.findall(r"Message: (.+)", text))
        sev = collections.Counter(re.findall(r"Severity: sh:(\w+)", text))
        bad = sev.get("Violation", 0)
        total_bad += bad
        print(f"{name:22} sample={len(roots):5} triples={len(g):7} conforms={conforms} "
              f"violations={bad} warnings={sev.get('Warning', 0)} info={sev.get('Info', 0)}")
        for msg, n in viol.most_common(6):
            print(f"      {n:5}  {msg[:150]}")
    sys.exit(1 if total_bad else 0)


if __name__ == "__main__":
    main()
