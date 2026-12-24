# HeritageGraph Türkiye

A knowledge graph of cultural heritage in Türkiye, mapped to the HeritageGraph ontology (2.0.0) from
open sources. Every source is harvested unchanged, kept with a manifest, and mapped into its own named
graph, so a source can be re-harvested, re-mapped or removed without touching the others.

## Pipeline

```bash
python3 -m venv venv && venv/bin/pip install rdflib pyshacl openpyxl requests pyyaml pyoxigraph
venv/bin/python scripts/harvest.py                    # all sources -> data/raw/<source>/<date>/
venv/bin/python scripts/harvest.py wikidata-classes   # P279* closure for the Wikidata class choice
venv/bin/python scripts/transform.py                  # -> data/rdf/<graph>.nq.gz, data/rdf/stats.json
venv/bin/python scripts/link.py                       # -> data/rdf/links.nq.gz, links-review.tsv
venv/bin/python scripts/validate.py                   # SHACL against ontology/HeritageGraph.shacl.ttl (or $HG_ONTOLOGY)
ENDPOINT=http://127.0.0.1:7878 scripts/load.sh        # replace the graphs in an Oxigraph store, then compact it
venv/bin/python scripts/release.py --version v1.0.0 --dest <HeritageGraphDataset>/turkey   # package a release
```

The graph's own IRIs come from `namespaces` in [sources.yaml](sources.yaml) (`data` for records, places
and sources; `graphs` for named graphs) and from nothing else; the ontology's namespace is separate and
fixed. To move the graph to another base: change those two values, re-run `transform.py` and `link.py`,
and run `load.sh` with `OLD_GRAPHS=<previous graphs base>` so the old graphs are dropped.

| Step | Reads | Writes |
|---|---|---|
| `harvest.py` | the sources in [sources.yaml](sources.yaml) | `data/raw/<source>/<YYYY-MM-DD>/` with the files as served and `manifest.json` (URL, retrieval time, HTTP status, size, SHA-256 of every file) |
| `transform.py`, `transform_wikidata.py` | the latest harvest of each source, nothing else | one gzipped N-Quads file per named graph |
| `link.py` | the mapped graphs | the `links` graph and a review list of every candidate link |
| `validate.py` | the mapped graphs | SHACL reports in `data/rdf/shacl/` |
| `load.sh` | the mapped graphs | the named graphs in an Oxigraph store, each count checked against its file; then, on the host that runs the store's container, a compacted store (see below) |
| `release.py` | the mapped graphs, manifests and `sources.yaml` | a release: every graph as gzipped N-Quads and as gzipped Turtle, with `metadata.json` and checksums; `latest/release.json` points to it (no copy of the data) |

`data/raw` is never edited after a harvest. Corrections belong in the mapping, so the raw data stays the
record of what each publisher said on the day it was harvested. Only the manifests are tracked in git;
the payloads and the RDF are reproducible from them and are kept outside git.

## Sources

| id | Publisher | Licence | What is mapped |
|---|---|---|---|
| `ibb-envanter` | İstanbul Büyükşehir Belediyesi | İBB Açık Veri Lisansı (CC BY 4.0 compatible) | the registered cultural property inventory of İstanbul |
| `ibb-koruma-projeler` | İBB | same | conservation projects 2024-2025 (five lists) |
| `ibb-muzeler` | İBB | same | İBB museums |
| `izmir-cbs` | İzmir Büyükşehir Belediyesi | İzmir Açık Veri Lisansı | historic buildings, water structures, bazaars and hans, ancient city structures, monuments, museums |
| `konya` | Konya Büyükşehir Belediyesi | CC BY 4.0 | historic buildings, mosques, mescits, tombs, baths, churches, hans, museums, archaeological sites, caves |
| `gaziantep` | Gaziantep Büyükşehir Belediyesi | Açık Veri Lisansı (attribution) | protected areas (sit alanları), and the heritage categories of the historic and tourist places list |
| `trabzon` | Trabzon Büyükşehir Belediyesi | Açık Veri Lisansı (attribution) | museums, baths |
| `wikidata` | Wikidata | CC0 | items in Türkiye with a Kültür Envanteri id, a heritage designation, a heritage class, or held in a Turkish collection; intangible heritage |
| `europeana` | Europeana | CC0 (metadata) | records with country Türkiye; each record's rights statement applies to its digital object only |
| `kahvetabela` | Kahve Tabela atlas (Zenodo 10.5281/zenodo.21532565) | **ODbL 1.0** | heritage places, and TÜRKPATENT geographical indications (`kahvetabela-gi`) |

The graphs are released under **CC BY 4.0**, which every source licence above allows with attribution,
except the three graphs derived from Kahve Tabela (`kahvetabela`, `kahvetabela-gi`, and
`links-kahvetabela`, whose links are taken from the atlas's own Wikidata ids): ODbL is share-alike, so a database derived from them stays ODbL.
Each named graph states its own licence, title and sources about itself (`dcterms:license`,
`dcterms:source` on the graph IRI, set by `release` and `graph_license` in sources.yaml), and each record's
`hg:DataSource` keeps the licence of the file it came from. Keeping Kahve Tabela in its own graphs lets a
publication leave it out.

Harvested but not mapped, with the reason: Konya *tatlı su çeşmeleri* (modern drinking-water fountains
coded "M.31" etc.), İBB *eski eserlerde koruma uygulama ve denetim* (yearly counts, no records), and the
hotels, guest houses and camp sites of the Gaziantep tourism list. The Ministry of Culture's national
inventories (TUES, MUES) are not published as open data; Kültür Envanteri's own site states no licence,
so its records enter only through their Wikidata counterparts.

## Model

| Source record | HeritageGraph class |
|---|---|
| mosque, mescit, church, synagogue, türbe, tekke, ayazma | `hg:ReligiousStructure` |
| fountain, sebil, cistern, aqueduct, well, şadırvan | `hg:WaterStructure` |
| other buildings and built structures (houses, hans, baths, walls, bridges, schools) | `hg:ArchitecturalStructure` |
| archaeological site, ancient city, höyük, sit alanı, cave | `crm:E53_Place` with `hg:placeType` |
| museum (as an institution) | `crm:E74_Group`, residence `crm:P74` |
| statue, bust, photograph, postcard, object in a collection | `crm:E22_Human-Made_Object` |
| conservation project | `crm:E7_Activity` |
| geographical indication | `crm:E99_Product_Type` |
| intangible heritage element | `crm:E29_Design_or_Procedure` (`hg:Technique`), festivals `hg:Festival` |

- **Dating.** Construction dates become a `crm:E12_Production` with a `crm:E52_Time-Span`. The source
  text is kept in `hg:recordedDate` with its `hg:calendarSystem` (Gregorian, Julian, Hijri, Rumi;
  defined in the `places` graph). Gregorian bounds go in `crm:P82a`/`P82b` only when the text parses
  ("19. YY SONU - 20. YY BAŞI" is 1868-1933; "1905 ÖNCESİ" has only an end). A century's "başı" and
  "sonu" are its first and last 33 years, "ilk/ikinci yarısı" its halves.
- **Places.** Administrative places are shared by all sources at
  `tr/place/<il>[/<ilçe>[/<mahalle>]]`, linked upwards by `crm:P89_falls_within`. A record with
  coordinates gets its own point place (`crm:P168`, WKT, longitude first) inside its admin place.
  Wikidata's own administrative items are kept as `tr/wd/Q…` places with their `P131` chain.
- **Provenance.** Each harvested file is an `hg:DataSource` with its URL, SHA-256, retrieval time,
  publisher and licence; every record points to it with `hg:mentionedInSource`. Source-local numbers
  (İBB inventory number, Kültür Envanteri id, TÜRKPATENT number) are `crm:E42_Identifier` nodes.
- **No blank nodes.** Every node has an IRI under `https://w3id.org/heritagegraph/tr/`.
- **Links between sources** use `skos:exactMatch` (same thing, asserted by a source or by matching
  administrative names and parents) and `skos:closeMatch` (a name-and-distance candidate, for review);
  never `owl:sameAs`. `owl:sameAs` is used only from a record to the publisher's own IRI for that same
  record (a Wikidata entity, a Europeana item, Türkiye to `wd:Q43`), never between two sources' records.
- **Condition.** Wikidata's state of conservation (P5816) follows HeritageGraph's own pattern:
  `crm:P34i_was_assessed_by` a `crm:E14_Condition_Assessment`, which `crm:P35_has_identified` a
  `crm:E3_Condition_State` with `hg:hasConditionType` Good, Damaged, Ruined or Restored. Values about use
  or risk (under restoration, abandoned, in danger, ...) keep only their Wikidata type; "demolished" and
  "unlocated, probably destroyed" set `hg:existenceStatus` instead. The municipal sources carry no condition.
- **Source classes.** Each harvested file is an `hg:DataSource`; the İBB inventory, recorded on site, is
  an `hg:FieldSurveyDataset` (`source_class` in sources.yaml).

## Named graphs

All under `https://w3id.org/heritagegraph/imported/tr/`: one per source (`ibb-envanter`, `wikidata`,
...), `wikidata-places`, `places` (shared administrative places and calendars), `links` (the links this
pipeline found) and `links-kahvetabela` (the links Kahve Tabela states, under its licence).

## Current build (harvest of 2026-12-15)

| Graph | Records | Quads |
|---|---:|---:|
| `ibb-envanter` | 35,897 | 1,460,292 |
| `wikidata` | 42,161 | 1,086,915 |
| `kahvetabela` | 32,483 | 467,659 |
| `europeana` | 2,931 | 59,506 |
| `links-kahvetabela` | – | 26,543 |
| `links` | – | 3,682 |
| `kahvetabela-gi` | 1,679 | 20,410 |
| `wikidata-places` | 1,964 | 17,453 |
| `places` | – | 10,897 |
| `izmir-cbs` | 489 | 6,005 |
| `ibb-koruma-projeler` | 345 | 4,866 |
| `gaziantep` | 418 | 4,372 |
| `konya` | 268 | 2,162 |
| `ibb-muzeler` | 48 | 406 |
| `trabzon` | 19 | 238 |
| **Total** | **118,702** | **3,171,406** |

Links: 26,537 Kahve Tabela → Wikidata `skos:exactMatch` (from the atlas's own ids, in `links-kahvetabela`
under ODbL), 2,742 municipal record →
Wikidata `skos:closeMatch` candidates (listed for review in `links-review.tsv`), and 936 il/ilçe →
Wikidata `skos:exactMatch`.

Validation (`validate.py --sample 1500`, and `--sample 2000` for the graphs changed by the condition mapping: that many records per graph with every node they reach, against the
HeritageGraph shapes with RDFS inference): every graph conforms, 0 violations.

Condition (Wikidata P5816): 29,835 Good, 245 Ruined, 37 Restored, 15 Damaged; 1,583 records Destroyed and 43 Lost
in `hg:existenceStatus`.

Size: 113 MB of raw harvest, 25 MB of gzipped N-Quads, 12 MB of gzipped Turtle.

Formats: a release holds each named graph twice, as N-Quads (`<name>.nq.gz`, the graph's name in every
line, ready to load into a quad store) and as Turtle (`<name>.ttl.gz`, readable, with prefixes; Turtle
has no graph names, so a graph's name is given in `metadata.json`). `release.py` checks that the two hold
the same triples' count; both were read back and compared triple by triple at v1.0.0.

Compaction: loading and emptying graphs leaves Oxigraph a write-ahead log (2.6 GB after one reload) that
it replays into memory on every start. After a load whose counts all match, `load.sh` stops the container
named by `CONTAINER` (default `hg-oxigraph`), writes a clean checkpoint with `oxigraph backup`, checks its
count against the store's, swaps it in and starts the container again: about a minute of downtime.
`COMPACT=0` skips it; it is also skipped where that container does not run.
