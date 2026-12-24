#!/usr/bin/env bash
#
# build.sh — regenerate the HeritageGraph documentation site with OntoReview
# (https://pypi.org/project/ontoreview/) for the CORE ontology in
# ontology/HeritageGraph.ttl, configured by ontoreview.toml.
#
# Run this after ANY change to the core ontology:
#     scripts/build.sh              # writes ./docs (the published site)
#     scripts/build.sh /tmp/preview # writes a throwaway preview, leaves docs/ alone
#
# What it does:
#   1. runs `ontoreview build`: term pages, class graph, quality report
#      (HermiT consistency, ROBOT, OOPS!, OntoCheck, IRI checks, cross-domain
#      interoperability), changelog against the previous release, and the
#      ontology in TTL / RDF/XML / JSON-LD / N-Triples;
#   2. publishes the site to OUT, keeping releases/ (the immutable per-version
#      copies served at the version IRIs), and adds the enumeration-value pages
#      and the JSON-LD @context.
#
# The LUX alignment (heritagegraph-lux-migration/alignment/heritagegraph-lux-alignment.ttl) is a SEPARATE
# module and is intentionally NOT documented here.
#
# Requirements: ontoreview (ONTOREVIEW=<path to the executable>, default `ontoreview`),
# python3 with rdflib (e.g. the repo venv), and for the ROBOT report and HermiT
# check either ROBOT_JAR=<robot.jar> with Java, a `robot` on PATH, or Docker.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${1:-$ROOT/docs}"
PY="${PYTHON:-$ROOT/venv/bin/python}"; command -v "$PY" >/dev/null 2>&1 || PY="python3"
ONTOREVIEW="${ONTOREVIEW:-ontoreview}"
command -v "$ONTOREVIEW" >/dev/null 2>&1 || { echo "ontoreview not found (pip install 'ontoreview==1.0.1', or set ONTOREVIEW)" >&2; exit 1; }

WORK="$(mktemp -d)"; trap 'rm -rf "$WORK" 2>/dev/null || true' EXIT
ARGS=(--config "$ROOT/ontoreview.toml" --output "$WORK/site")

# ROBOT for the ROBOT report and the HermiT check: a jar (CI), a robot on PATH, or OntoReview's Docker fallback
if [ -n "${ROBOT_JAR:-}" ] && [ -f "$ROBOT_JAR" ]; then
  JAVA_BIN="${JAVA_HOME:+$JAVA_HOME/bin/}java"
  printf '#!/usr/bin/env bash\nexec %q -jar %q "$@"\n' "$JAVA_BIN" "$(cd "$(dirname "$ROBOT_JAR")" && pwd)/$(basename "$ROBOT_JAR")" > "$WORK/robot"
  chmod +x "$WORK/robot"
  ARGS+=(--robot "$WORK/robot")
fi

# changelog against the previous release (owl:priorVersion → docs/releases/<version>/ontology.ttl)
PRIOR="$("$PY" - "$ROOT/ontology/HeritageGraph.ttl" <<'PY'
import sys
from rdflib import Graph, OWL, RDF
g = Graph(); g.parse(sys.argv[1], format="turtle")
ont = next(g.subjects(RDF.type, OWL.Ontology))
p = g.value(ont, OWL.priorVersion)
print(str(p).rstrip("/").rsplit("/", 1)[-1] if p else "")
PY
)"
if [ -n "$PRIOR" ] && [ -f "$ROOT/docs/releases/$PRIOR/ontology.ttl" ]; then
  # a prior release in another namespace (1.1.0 and earlier: cair-nepal.org) is
  # compared in the current one, so the changelog lists changed terms rather
  # than every term removed and added; CHANGELOG.md records the namespace move.
  # Its owl:versionIRI and owl:priorVersion keep the IRIs it was published with.
  "$PY" - "$ROOT/ontology/HeritageGraph.ttl" "$ROOT/docs/releases/$PRIOR/ontology.ttl" "$WORK/previous.ttl" <<'PY'
import sys
from rdflib import Graph, Literal, OWL, RDF, URIRef
from rdflib.namespace import VANN
def load(path):
    g = Graph(); g.parse(path, format="turtle")
    v = g.value(next(g.subjects(RDF.type, OWL.Ontology)), VANN.preferredNamespaceUri)
    return g, (str(v) if v is not None else None)
_, new = load(sys.argv[1])
g, old = load(sys.argv[2])
if new and old and old != new:
    def move(x):
        if isinstance(x, URIRef) and str(x).startswith(old):
            return URIRef(new + str(x)[len(old):])
        if isinstance(x, Literal) and str(x) == old:   # vann:preferredNamespaceUri
            return Literal(new, lang=x.language, datatype=x.datatype)
        return x
    keep = {OWL.versionIRI, OWL.priorVersion}
    h = Graph()
    for prefix, uri in g.namespaces():
        h.bind(prefix, move(URIRef(uri)), replace=True)
    for s, p, o in g:
        h.add((move(s), p, o if p in keep else move(o)))
    g = h
g.serialize(sys.argv[3], format="turtle")
PY
  ARGS+=(--previous "$WORK/previous.ttl")
fi

# python.org builds of Python on macOS ship without CA certificates; OntoReview's
# network checks (OOPS!, OLS) then fail, so point them at certifi when available
ORPY="$(dirname "$(command -v "$ONTOREVIEW")")/python"
if [ -z "${SSL_CERT_FILE:-}" ] && [ -x "$ORPY" ]; then
  CA="$("$ORPY" -c 'import certifi; print(certifi.where())' 2>/dev/null || true)"
  [ -n "$CA" ] && export SSL_CERT_FILE="$CA" REQUESTS_CA_BUNDLE="$CA"
fi

echo "▶ 1/2  ontoreview build (previous release: ${PRIOR:-none})"
"$ONTOREVIEW" build "$ROOT/ontology/HeritageGraph.ttl" "${ARGS[@]}"

# OntoReview also writes self-hosting scaffolding (Docker, nginx, its own Pages
# workflow); the site is deployed to GitHub Pages by this repository's CI and its
# IRIs are redirected by w3id.org (deploy/w3id/), so those files are left out of
# the published folder
SITE="$WORK/site"
rm -rf "$SITE/.github" "$SITE/deploy" "$SITE/Dockerfile" "$SITE/docker-compose.yml" \
       "$SITE/.dockerignore" "$SITE/DEPLOY.md" "$SITE/nginx.conf.example" "$SITE/w3id.htaccess" \
       "$SITE/.ontoreview-build"

echo "▶ 2/2  publishing site → $OUT"
mkdir -p "$OUT"
if command -v rsync >/dev/null 2>&1; then
  # releases/ holds the immutable per-version copies served at version IRIs
  rsync -a --delete --exclude releases/ "$SITE"/ "$OUT"/
else
  find "$OUT" -mindepth 1 -maxdepth 1 ! -name releases -exec rm -rf {} + && cp -R "$SITE"/. "$OUT"/
fi
"$PY" "$ROOT/scripts/publish_release.py" "$OUT"
"$PY" "$ROOT/scripts/gen_enum_pages.py" "$OUT"
# w3id sends a term IRI to index.html#<Term>; forward it to the term's entry
"$PY" "$ROOT/scripts/gen_term_redirects.py" "$OUT"
# the optional CRM-PROV bridge module, served at <namespace>crm-prov-bridge
cp -f "$ROOT/ontology/HeritageGraph-crm-prov-bridge.ttl" "$OUT/crm-prov-bridge.ttl"

# Linked-Art-style JSON-LD term context for compact HeritageGraph JSON-LD.
echo "   generating JSON-LD @context → $OUT/context.jsonld"
"$PY" "$ROOT/scripts/gen_jsonld_context.py" "$OUT/context.jsonld"

# Ship content-negotiation rules alongside the published RDF serializations.
[ -f "$ROOT/.htaccess" ] && cp -f "$ROOT/.htaccess" "$OUT/.htaccess"
touch "$OUT/.nojekyll"

# OntoReview records local cache paths (e.g. ~/Library/Caches/ontoreview/iri.sqlite3) in its
# reports; publish them with the home directory replaced by "~" so no local user name ships
"$PY" - "$OUT" <<'PYEOF'
import os, sys
from pathlib import Path
home = os.path.expanduser("~")
n = 0
for p in Path(sys.argv[1]).rglob("*"):
    if p.is_file() and "releases" not in p.parts and p.suffix in {".json", ".html", ".js", ".md", ".txt", ".ttl", ".jsonld"}:
        t = p.read_text(encoding="utf-8", errors="surrogateescape")
        if home in t:
            p.write_text(t.replace(home, "~"), encoding="utf-8", errors="surrogateescape")
            n += 1
print(f"   removed the local home path from {n} report file(s)")
PYEOF

echo "✓ done. Open:  $OUT/index.html"
