#!/usr/bin/env python3
"""Check content negotiation for the HeritageGraph IRIs on a deployed server.

Given the base URL under which the namespace is served (normally the namespace
itself, https://w3id.org/heritagegraph/; for a local test of the w3id rules e.g.
http://localhost:8080/heritagegraph/), requests the ontology IRI, the version
IRI, and a sample of term IRIs (a class, an object property, a datatype
property, and an enumeration individual, taken from ontology/HeritageGraph.ttl)
with each Accept type:

  text/html             -> 200 text/html; term IRIs 303 to the docs home page with
                           #<Term>, whose forwarding table (written by
                           scripts/gen_term_redirects.py) sends it on to the
                           term's entry; an enumeration individual (…/Enum#Value)
                           303s to enum/<Enum>.html with no fragment, so the
                           browser keeps #Value, and that page has id="Value"
  text/turtle           -> 200 text/turtle, parses, contains the expected node
  application/rdf+xml   -> 200 application/rdf+xml, parses, contains it
  application/ld+json   -> 200 application/ld+json, parses, contains it

The version IRI must resolve into releases/<version>/ and its RDF must carry
that owl:versionIRI. IRIs are requested at their path relative to the namespace,
appended to the base URL, so the check runs against a staging server too.

Run:  python3 deploy/w3id/check_conneg.py https://w3id.org/heritagegraph/
"""
from __future__ import annotations

import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from rdflib import Graph, OWL, RDF, URIRef
from rdflib.namespace import VANN

ROOT = Path(__file__).resolve().parents[2]
TTL = ROOT / "ontology" / "HeritageGraph.ttl"
ACCEPTS = {
    "text/html": ("text/html", None),
    "text/turtle": ("text/turtle", "turtle"),
    "application/rdf+xml": ("application/rdf+xml", "xml"),
    "application/ld+json": ("application/ld+json", "json-ld"),
}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def fetch(url: str, accept: str, hops: int = 5):
    """Follow redirects by hand; return (chain of (status, url), final body,
    final content type)."""
    chain = []
    for _ in range(hops):
        req = urllib.request.Request(url, headers={"Accept": accept,
                                                   "User-Agent": "hg-conneg-check"})
        try:
            with OPENER.open(req, timeout=30) as r:
                chain.append((r.status, url))
                return chain, r.read(), r.headers.get_content_type()
        except urllib.error.HTTPError as e:
            if e.code in (301, 302, 303, 307, 308):
                loc = e.headers["Location"]
                chain.append((e.code, url))
                url = urllib.parse.urljoin(url, loc)
                continue
            chain.append((e.code, url))
            return chain, b"", e.headers.get_content_type()
    return chain, b"", ""


def sample(g: Graph, ns: str) -> list[tuple[str, URIRef]]:
    # an enumeration (a class whose values are <Enum>#<Value>) goes to its own
    # page, and a deprecated term has no entry in the docs: sample neither
    enums = {str(s).split("#", 1)[0] for s in g.subjects(RDF.type, OWL.NamedIndividual)
             if str(s).startswith(ns) and "#" in str(s)}

    def first(kind) -> URIRef:
        return sorted(s for s in g.subjects(RDF.type, kind)
                      if isinstance(s, URIRef) and str(s).startswith(ns)
                      and "#" not in str(s)[len(ns):] and str(s) not in enums
                      and (s, OWL.deprecated, None) not in g)[0]
    individual = sorted(s for s in g.subjects(RDF.type, OWL.NamedIndividual)
                        if str(s).startswith(ns))[0]
    return [("class", first(OWL.Class)), ("object property", first(OWL.ObjectProperty)),
            ("datatype property", first(OWL.DatatypeProperty)),
            ("enumeration individual", individual)]


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    base = argv[0].rstrip("/") + "/"
    g = Graph()
    g.parse(TTL, format="turtle")
    ont = next(g.subjects(RDF.type, OWL.Ontology))
    ns = str(g.value(ont, VANN.preferredNamespaceUri))
    version_iri = g.value(ont, OWL.versionIRI)
    version = str(version_iri).rstrip("/").rsplit("/", 1)[-1]

    targets = [("ontology IRI", ont), ("version IRI", version_iri)] + sample(g, ns)
    failures = 0
    for label, iri in targets:
        local = str(iri)[len(ns):]
        path, _, fragment = local.partition("#")
        url = base + path
        print(f"\n{label}: <{iri}>  (GET {url})")
        for accept, (want_type, fmt) in ACCEPTS.items():
            chain, body, ctype = fetch(url, accept)
            status = chain[-1][0] if chain else None
            problems = []
            if status != 200:
                problems.append(f"final status {status}")
            if ctype != want_type:
                problems.append(f"content type {ctype!r}, want {want_type!r}")
            if label == "version IRI" and f"/releases/{version}/" not in chain[-1][1]:
                problems.append("not served from this release's files")
            if accept == "text/html" and label == "enumeration individual":
                final = chain[-1][1] if chain else ""
                if not final.endswith(f"/enum/{path}.html"):
                    problems.append(f"not redirected to enum/{path}.html")
                if any("#" in u for _, u in chain[1:]):
                    problems.append("redirect carries a fragment (would replace #" + fragment + ")")
                if f'id="{fragment}"'.encode() not in body:
                    problems.append(f'enumeration page has no anchor id="{fragment}"')
            elif accept == "text/html" and label not in ("ontology IRI", "version IRI"):
                if not any(url_.endswith(f"#{path}") for _, url_ in chain):
                    problems.append(f"no redirect to the docs anchor #{path}")
                elif (f'id="{path}"'.encode() not in body
                      and f'"{path}":"'.encode() not in body):
                    problems.append(f"the page has neither id=\"{path}\" nor a forwarding entry for it")
            if fmt and status == 200:
                try:
                    rg = Graph()
                    rg.parse(data=body, format=fmt)
                    if label == "version IRI":
                        if (None, OWL.versionIRI, version_iri) not in rg:
                            problems.append("owl:versionIRI missing")
                    elif (iri, RDF.type, None) not in rg:
                        problems.append("term/ontology not declared in the response")
                except Exception as exc:
                    problems.append(f"does not parse: {exc.__class__.__name__}")
            hops = " -> ".join(f"{s}" for s, _ in chain)
            verdict = "OK  " if not problems else "FAIL"
            failures += bool(problems)
            print(f"  [{verdict}] {accept:<22} {hops:<10} {chain[-1][1] if chain else ''}"
                  + (f"   ({'; '.join(problems)})" if problems else ""))
        if fragment:
            print(f"  note: '#{fragment}' is not sent to the server; the browser keeps it "
                  f"and lands on enum/{path}.html#{fragment}")
    print(f"\n{'PASS' if not failures else f'FAIL: {failures} check(s) failed'}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
