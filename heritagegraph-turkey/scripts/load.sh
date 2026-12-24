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
#
# Then, if every count matched and CONTAINER (default hg-oxigraph) is a Docker container on this host, the
# store is compacted: loading and emptying leave a write-ahead log behind (2.6 GB after the 2026-12-17
# reload) that Oxigraph replays into memory on every start (769 MB of a 1 GB limit, before any query). The
# container is stopped, `oxigraph backup` writes a clean checkpoint next to the live data, the checkpoint's
# count is checked against the store's, the two directories are swapped, the container is started and the
# old directory is deleted. The endpoint is down for about a minute (75 s for the 9M-quad store). On any failure before the swap the
# container is started on the original data. COMPACT=0 skips it.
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
[ "$bad" = 0 ] || { log "not compacting: counts differ"; exit 1; }

compact(){
  local c=$1 img src vol total got stamp t0 code
  img=$(docker inspect -f '{{.Config.Image}}' "$c")
  src=$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Source}}{{end}}{{end}}' "$c")
  [ -n "$src" ] && [ "$(basename "$src")" = _data ] || { log "compact: $c has no volume at /data"; return 1; }
  vol=$(dirname "$src")
  [ ! -e "$vol/clean" ] || { log "compact: $vol/clean exists, a previous compaction did not finish"; return 1; }
  local q='SELECT (COUNT(*) AS ?n) WHERE { GRAPH ?g { ?s ?p ?o } }'
  total=$(sparql "$q")
  stamp=$(date +%Y%m%d-%H%M%S); t0=$(date +%s)
  log "compact: stopping $c ($total quads, store $(du -sh "$src" | cut -f1))"
  # Oxigraph ignores SIGTERM, so stop kills it after the timeout; nothing is lost, the writes are in the log.
  docker stop -t 10 "$c" >/dev/null
  ox(){ docker run --rm --memory 2g --memory-swap 3g -v "$vol:/vol" "$img" "$@"; }
  # backup copies the SST files but not the log: open the store read-write once (an empty load), which
  # replays the log into SST files, or the newest writes are missing from the copy (seen 2026-12-19).
  if ox load --location /vol/_data --file /dev/null --format nq >/dev/null \
     && ox backup --location /vol/_data --destination /vol/clean >/dev/null \
     && got=$(ox query --location /vol/clean --query "$q" --results-format csv 2>/dev/null | tail -1 | tr -d '\r') \
     && [ "$got" = "$total" ]; then
    if ! mv "$vol/_data" "$vol/_data.old-$stamp"; then
      log "compact: could not move the live data aside; starting on it"; docker start "$c" >/dev/null; return 1
    fi
    if ! mv "$vol/clean" "$vol/_data"; then
      mv "$vol/_data.old-$stamp" "$vol/_data"; log "compact: swap failed; starting on the original data"
      docker start "$c" >/dev/null; return 1
    fi
  else
    log "compact: checkpoint failed or counts differ (${got:-none} vs $total); starting on the original data"
    rm -rf "$vol/clean"; docker start "$c" >/dev/null; return 1
  fi
  docker start "$c" >/dev/null
  for _ in $(seq 1 300); do
    code=$(curl -s -o /dev/null -w '%{http_code}' --data-urlencode 'query=ASK{}' "$E/query" || true)
    [ "$code" = 200 ] && break; sleep 1
  done
  got=$(sparql "$q")
  [ "$got" = "$total" ] || { log "compact: store holds $got after the swap, $total before; kept $vol/_data.old-$stamp"; return 1; }
  rm -rf "$vol/_data.old-$stamp"
  log "compact: done in $(( $(date +%s) - t0 ))s, store $(du -sh "$vol/_data" | cut -f1), $got quads"
}

CONTAINER=${CONTAINER:-hg-oxigraph}
if [ "${COMPACT:-1}" != 1 ]; then
  log "not compacting (COMPACT=$COMPACT)"
elif command -v docker >/dev/null && docker inspect "$CONTAINER" >/dev/null 2>&1; then
  compact "$CONTAINER"
else
  log "not compacting: no container $CONTAINER on this host"
fi
