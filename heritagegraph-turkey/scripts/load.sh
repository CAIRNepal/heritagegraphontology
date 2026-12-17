#!/usr/bin/env bash
# Load the mapped graphs (data/rdf/<name>.nq.gz) into an Oxigraph store, replacing them.
#
#   ENDPOINT=http://127.0.0.1:7878 scripts/load.sh                  # every graph in data/rdf
#   ENDPOINT=http://127.0.0.1:7878 scripts/load.sh wikidata links   # only these graphs
#
# Each named graph is emptied first, then its file is posted in chunks of 100,000 quads. Emptying deletes
# at most BATCH quads per transaction: a single delete of 201k quads ran a 2 GB container out of memory
# (2026-12-15). With OLD_GRAPHS=<previous graphs base> (after a namespace change), every graph under that
# prefix is emptied too. Graphs outside the named ones (the ontology, LUX, ...) are never touched. At the
# end the store's count of each loaded graph is checked against its file.
set -Eeuo pipefail
HERE=$(cd "$(dirname "$0")/.." && pwd)
DIR=${DIR:-$HERE/data/rdf}
E=${ENDPOINT:-http://127.0.0.1:7878}
BATCH=${BATCH:-25000}
GRAPHS=${GRAPHS:-$(sed -n 's/^  graphs: *\([^ ]*\).*/\1/p' "$HERE/sources.yaml")}
log(){ echo "[$(date -u +%FT%TZ)] $*"; }
[ -n "$GRAPHS" ] || { echo "no graphs namespace" >&2; exit 1; }
sparql(){ curl -sS --fail -m 600 -H 'Accept: text/csv' --data-urlencode "query=$1" "$E/query" | tail -n +2 | tr -d '\r'; }
count(){ sparql "SELECT (COUNT(*) AS ?n) WHERE { GRAPH <$1> { ?s ?p ?o } }"; }

empty_graph(){  # delete a graph's quads in batches
  local g=$1 n m
  n=$(count "$g")
  while [ "$n" -gt 0 ]; do
    curl -sS --fail-with-body -m 3600 --data-urlencode \
      "update=DELETE { GRAPH <$g> { ?s ?p ?o } } WHERE { { SELECT ?s ?p ?o WHERE { GRAPH <$g> { ?s ?p ?o } } LIMIT $BATCH } }" \
      "$E/update"
    m=$(count "$g")
    [ "$m" -lt "$n" ] || { log "no progress emptying $g"; exit 1; }
    n=$m
  done
  log "  emptied $g"
}

if [ $# -gt 0 ]; then names=("$@"); else names=(); for f in "$DIR"/*.nq.gz; do names+=("$(basename "$f" .nq.gz)"); done; fi

if [ -n "${OLD_GRAPHS:-}" ]; then
  for g in $(sparql "SELECT DISTINCT ?g WHERE { GRAPH ?g { ?s ?p ?o } FILTER(STRSTARTS(STR(?g), \"$OLD_GRAPHS\")) }"); do
    empty_graph "$g"
  done
fi

T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
bad=0
for n in "${names[@]}"; do
  f="$DIR/$n.nq.gz"; g="$GRAPHS$n"
  [ -f "$f" ] || { log "no file $f"; exit 1; }
  log "$n: emptying"
  empty_graph "$g"
  gzip -dc "$f" | split -l 100000 -a 4 - "$T/$n."
  for c in "$T/$n".*; do
    curl -sS --fail-with-body -m 3600 -X POST -H 'Content-Type: application/n-quads' --data-binary @"$c" "$E/store"
    rm -f "$c"
  done
  want=$(gzip -dc "$f" | wc -l | tr -d ' '); got=$(count "$g")
  if [ "$want" = "$got" ]; then log "$n: loaded $got quads"; else log "$n: MISMATCH file $want, store $got"; bad=1; fi
done
exit $bad
