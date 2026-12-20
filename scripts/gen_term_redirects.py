#!/usr/bin/env python3
"""Make <namespace><Term> land on the term's entry in the documentation.

w3id.org redirects the HTML request for a class or property IRI,
https://w3id.org/heritagegraph/<Term>, to the documentation home page with the
local name as fragment (…/heritagegraph-ontology/#<Term>): a redirect rule
cannot tell a class from a property. The entries themselves are on the
per-kind pages (classes.html, object-properties.html, ...), under an anchor
that is the local name, or the local name with a suffix where an external term
already took it (hg:Activity is classes.html#Activity-2 when prov:Activity is
#Activity).

This script reads every term entry (<article class="term" id="..."> with the
term's IRI in its data-copy attribute) of the term pages in the built site,
keeps those in the HeritageGraph namespace, and writes into index.html a small
script that, on load, replaces #<Term> with <page>#<anchor>. It runs only when
index.html has no element with that id, so the page's own sections
(#overview, #citation, ...) are left alone. Rerunning it replaces the block.

Run: python3 scripts/gen_term_redirects.py [site-dir]   (default: ./docs)
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from rdflib import Graph, OWL, RDF
from rdflib.namespace import VANN

ROOT = Path(__file__).resolve().parents[1]
TTL = ROOT / "ontology" / "HeritageGraph.ttl"
PAGES = ["classes.html", "object-properties.html", "datatype-properties.html",
         "annotation-properties.html", "concept-schemes.html", "concepts.html"]
ARTICLE = re.compile(r'<article class="term" id="([^"]+)"[^>]*>.*?data-copy="([^"]+)"', re.S)
BEGIN, END = "<!-- hg-term-anchors:begin -->", "<!-- hg-term-anchors:end -->"
BLOCK = re.compile(re.escape(BEGIN) + r".*?" + re.escape(END) + r"\n?", re.S)
SCRIPT = """%s
<script>
(function () {
  var to = %s;
  var h = decodeURIComponent(location.hash.slice(1));
  if (h && !document.getElementById(h) && Object.prototype.hasOwnProperty.call(to, h)) {
    location.replace(to[h]);
  }
})();
</script>
%s
"""


def namespace() -> str:
    g = Graph()
    g.parse(TTL, format="turtle")
    ont = next(g.subjects(RDF.type, OWL.Ontology))
    return str(g.value(ont, VANN.preferredNamespaceUri))


def anchors(site: Path, ns: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for page in PAGES:
        path = site / page
        if not path.exists():
            continue
        for anchor, iri in ARTICLE.findall(path.read_text(encoding="utf-8")):
            local = iri[len(ns):] if iri.startswith(ns) else ""
            # terms only: not the ontology IRI, a concept scheme (scheme/<Enum>)
            # or an enumeration value (<Enum>#<Value>), which w3id sends to enum/
            if not local or "/" in local or "#" in local or local == "ontology":
                continue
            found.setdefault(local, f"{page}#{anchor}")
    return dict(sorted(found.items()))


def main(argv: list[str]) -> int:
    site = Path(argv[0]) if argv else ROOT / "docs"
    index = site / "index.html"
    table = anchors(site, namespace())
    if not table:
        print(f"no HeritageGraph term entries found under {site}", file=sys.stderr)
        return 1
    html = BLOCK.sub("", index.read_text(encoding="utf-8"))
    if "</body>" not in html:
        print(f"{index} has no </body>", file=sys.stderr)
        return 1
    block = SCRIPT % (BEGIN, json.dumps(table, separators=(",", ":")), END)
    head, _, tail = html.rpartition("</body>")
    index.write_text(head + block + "</body>" + tail, encoding="utf-8")
    print(f"   term anchors: {len(table)} HeritageGraph terms forwarded from index.html#<Term>")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
