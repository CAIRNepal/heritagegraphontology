#!/usr/bin/env python3
"""Package the mapped graphs as a dataset release, in the layout of CAIRNepal/HeritageGraphDataset.

    release.py --version v1.0.0 --dest <HeritageGraphDataset checkout>/turkey [--notes "..."] [--no-latest]

Writes <dest>/releases/<version>/ and points <dest>/latest/ at it:
  graphs/<name>.nq.gz   one gzipped N-Quads file per named graph, as produced by transform.py and link.py
  graphs/<name>.ttl.gz  the same graph as gzipped Turtle (the graph's name is in metadata.json, not the file)
  provenance/<source>/<date>/manifest.json   what was harvested: URL, time, HTTP status, SHA-256 of every file
  sources.yaml          the source list, licences and namespaces the release was built with
  metadata.json         schema.org / DCAT description: one distribution per graph, each with its licence
  checksums.sha256      SHA-256 of every file above (sha256sum -c checksums.sha256)

The raw harvests themselves are not copied (113 MB at v1.0.0); the manifests pin them.

latest/ holds no data, only release.json (the version and the paths of its files, relative to latest/) and a
README: the graphs are gzipped and git cannot store a new version of them as a small change, so a copy in
latest/ would add every release's size to the repository a second time.
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import hashlib
import json
import shutil
import sys

import yaml
from pyoxigraph import RdfFormat, Triple, parse, serialize

import hgtr as H

CFG = yaml.safe_load((H.ROOT / "sources.yaml").read_text())
SRC = {s["id"]: s for s in CFG["sources"]}
SOURCE_OF = {"kahvetabela-gi": "kahvetabela", "links-kahvetabela": "kahvetabela", "wikidata-places": "wikidata"}
SHARED = {"places": "shared administrative places (il, ilçe, mahalle) and calendars",
          "links": "links between sources: skos:exactMatch and skos:closeMatch",
          "links-kahvetabela": "Kahve Tabela -> Wikidata skos:exactMatch, from the atlas's own Wikidata ids"}


PREFIXES = {  # the longest prefix that fits is used, so the narrower ones keep local names short
    "hg": H.HG, "crm": H.CRM, "tr": H.TR, "wdtr": H.TR + "wd/", "src": H.TR + "source/", "g": H.GRAPH,
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#", "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "xsd": "http://www.w3.org/2001/XMLSchema#", "owl": "http://www.w3.org/2002/07/owl#",
    "skos": "http://www.w3.org/2004/02/skos/core#", "dcterms": "http://purl.org/dc/terms/",
    "schema": "http://schema.org/", "wd": "http://www.wikidata.org/entity/",
}


def to_turtle(nq, ttl, graph: str) -> int:
    """Write the one named graph in nq as Turtle; return its triple count. Fails on a quad of another graph."""
    n = 0

    def triples(fh):
        nonlocal n
        for q in parse(fh, format=RdfFormat.N_QUADS):
            if str(q.graph_name.value) != graph:
                sys.exit(f"{nq}: quad outside <{graph}>")
            n += 1
            yield Triple(q.subject, q.predicate, q.object)

    with gzip.open(nq, "rb") as i, gzip.open(ttl, "wb") as o:
        serialize(triples(i), o, RdfFormat.TURTLE, prefixes=PREFIXES)
    return n


def sha256(p) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True)
    ap.add_argument("--dest", required=True)
    ap.add_argument("--notes", default="")
    ap.add_argument("--no-latest", action="store_true")
    a = ap.parse_args()
    dest = H.pathlib.Path(a.dest)
    rel = dest / "releases" / a.version
    if rel.exists():
        sys.exit(f"{rel} exists: releases are immutable, use a new version")
    stats = json.loads((H.OUT / "stats.json").read_text())
    (rel / "graphs").mkdir(parents=True)

    dists, total_q = [], 0
    for f in sorted(H.OUT.glob("*.nq.gz")):
        name = f.name[:-6]
        shutil.copy2(f, rel / "graphs" / f.name)
        ttl_n = to_turtle(f, rel / "graphs" / f"{name}.ttl.gz", H.GRAPH + name)
        src = SRC.get(SOURCE_OF.get(name, name))
        lic = (src or {}).get("graph_license") or CFG["release"]["license"]
        quads = stats.get(name, {}).get("triples")
        if quads is None:  # links is written by link.py, which keeps no stats
            quads = ttl_n
        if quads != ttl_n:
            sys.exit(f"{name}: stats.json says {quads} quads, the file holds {ttl_n}")
        total_q += quads
        dists.append({
            "@type": "DataDownload",
            "name": name,
            "contentUrl": f"graphs/{f.name}",
            "encodingFormat": "application/n-quads",
            "compression": "gzip",
            "alternateFormats": [{"contentUrl": f"graphs/{name}.ttl.gz", "encodingFormat": "text/turtle",
                                  "compression": "gzip"}],
            "namedGraph": H.GRAPH + name,
            "license": lic["url"],
            "licenseName": lic["name"],
            "quads": quads,
            "records": stats.get(name, {}).get("records"),
            "description": SHARED.get(name) or (src["title"] if src else name),
            "isBasedOn": ([src["landing"]] if src and src.get("landing") else []),
            "sourceLicense": (src or {}).get("license", {}).get("name"),
        })

    for man in sorted(H.RAW.glob("*/*/manifest.json")):
        t = rel / "provenance" / man.parent.parent.name / man.parent.name / "manifest.json"
        t.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(man, t)
    shutil.copy2(H.ROOT / "sources.yaml", rel / "sources.yaml")

    now = dt.datetime.now(dt.timezone.utc)
    records = sum(v.get("records") or 0 for v in stats.values())
    meta = {
        "@context": "https://schema.org",
        "@type": "Dataset",
        "name": "HeritageGraph Türkiye: Cultural Heritage Knowledge Graph of Türkiye",
        "identifier": f"https://cair-nepal.org/heritagegraph/dataset/turkey/{a.version}",
        "version": a.version,
        "description": ("Cultural heritage of Türkiye from open municipal inventories (İstanbul, İzmir, Konya, "
                        "Gaziantep, Trabzon), Wikidata, Europeana and the Kahve Tabela atlas, mapped to the "
                        "CAIR-Nepal HeritageGraph ontology 1.1.0 (CIDOC-CRM). One named graph per source; every "
                        "record points to the harvested file it came from (hg:mentionedInSource), with that "
                        "file's URL, SHA-256, retrieval time, publisher and licence."),
        "publisher": {"@type": "Organization",
                      "name": "CAIR-Nepal (Center for Artificial Intelligence Research Nepal)",
                      "url": "https://cairnepal.org"},
        "license": CFG["release"]["license"]["url"],
        "licenseNote": ("Each distribution states its own licence. The graphs are CC BY 4.0, except those "
                        "derived from Kahve Tabela (kahvetabela, kahvetabela-gi, links-kahvetabela), which are ODbL 1.0 "
                        "(share-alike) as their source is. Each named graph also states its licence about "
                        "itself (dcterms:license on the graph IRI)."),
        "datePublished": now.date().isoformat(),
        "dateModified": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "inLanguage": ["tr", "en"],
        "keywords": ["Cultural Heritage", "Türkiye", "Knowledge Graph", "Linked Open Data", "CIDOC-CRM",
                     "HeritageGraph", "Wikidata", "Europeana"],
        "spatialCoverage": {"@type": "Place", "name": "Türkiye", "sameAs": "http://www.wikidata.org/entity/Q43"},
        "conformsTo": "https://cair-nepal.org/heritagegraph/ (HeritageGraph ontology 1.1.0)",
        "releaseNotes": a.notes,
        "statistics": {"quads": total_q, "records": records,
                       "graphs": {d["name"]: {"quads": d["quads"], "records": d["records"]} for d in dists}},
        "namespaces": {"data": H.TR, "graphs": H.GRAPH, "hg": H.HG, "crm": H.CRM},
        "distribution": dists,
    }
    (rel / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n")

    files = sorted(p for p in rel.rglob("*") if p.is_file() and p.name != "checksums.sha256")
    (rel / "checksums.sha256").write_text("".join(f"{sha256(p)}  {p.relative_to(rel)}\n" for p in files))
    print(f"{rel}: {len(dists)} graphs, {total_q:,} quads, {records:,} records")

    if not a.no_latest:
        latest = dest / "latest"
        if latest.exists():
            shutil.rmtree(latest)
        latest.mkdir()
        up = f"../releases/{a.version}/"
        pointer = {
            "version": a.version,
            "datePublished": meta["datePublished"],
            "release": up,
            "metadata": up + "metadata.json",
            "checksums": up + "checksums.sha256",
            "graphs": {d["name"]: {"n-quads": up + d["contentUrl"],
                                   "turtle": up + d["alternateFormats"][0]["contentUrl"],
                                   "namedGraph": d["namedGraph"], "license": d["license"]} for d in dists},
        }
        (latest / "release.json").write_text(json.dumps(pointer, ensure_ascii=False, indent=1) + "\n")
        (latest / "README.md").write_text(
            f"# Latest release: {a.version}\n\nThe most recent release is [{a.version}]({up}), published "
            f"{meta['datePublished']}. [release.json](release.json) gives the path of each of its files, relative "
            "to this folder. No data is kept here: a copy would add the release's size to the repository twice.\n")
        print(f"{latest} points to {a.version}")


if __name__ == "__main__":
    main()
