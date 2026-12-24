# HeritageGraph Ontology

[![License: CC BY 4.0](https://img.shields.io/badge/License-CC_BY_4.0-lightgrey.svg)](https://creativecommons.org/licenses/by/4.0/)
[![Version](https://img.shields.io/badge/version-2.0.0-blue.svg)](CHANGELOG.md)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.23435676.svg)](https://doi.org/10.5281/zenodo.23435676)
[![Documentation](https://img.shields.io/badge/docs-online-blue.svg)](https://cairnepal.github.io/heritagegraphontology/)

HeritageGraph is an OWL 2 DL ontology for **living heritage**: heritage whose significance
lies in recurring ritual practice, contested religious identities, time-bounded sacred
roles, and the institutions that sustain them. It extends CIDOC-CRM, reuses PROV-O and
CRMinf for the provenance of claims, and is developed with the Kathmandu Valley, Nepal,
as its case study.

HeritageGraph is part of the [HeritageGraph project](https://www.cair-nepal.org/research/projects/heritagegraph-illuminating-cultural-legacies-through-knowledge-graphs/)
at the Center for Artificial Intelligence Research Nepal (CAIR-Nepal).

## Identifiers and downloads

| | |
|---|---|
| Namespace | `https://w3id.org/heritagegraph/` (prefix `hg:`) |
| Ontology IRI | `https://w3id.org/heritagegraph/ontology` |
| Version IRI | `https://w3id.org/heritagegraph/ontology/2.0.0` |
| Ontology | [`ontology/HeritageGraph.ttl`](ontology/HeritageGraph.ttl) (Turtle; RDF/XML and JSON-LD in the [documentation](https://cairnepal.github.io/heritagegraphontology/)) |
| SHACL shapes | [`ontology/HeritageGraph.shacl.ttl`](ontology/HeritageGraph.shacl.ttl) |
| JSON Schema | [`ontology/HeritageGraph.schema.json`](ontology/HeritageGraph.schema.json) |
| LinkML source | [`ontology/HeritageGraph.yaml`](ontology/HeritageGraph.yaml) |
| Linked Art alignment | [`heritagegraph-lux-migration/`](heritagegraph-lux-migration/) |
| Archived releases | Zenodo, [doi:10.5281/zenodo.23435676](https://doi.org/10.5281/zenodo.23435676) (all versions) |

## At a glance (v2.0.0)

| | |
|---|---|
| Classes | 67 |
| Object / datatype properties | 86 / 28 |
| Controlled vocabularies | 9 closed enumerations, 59 current values |
| Expressivity | OWL 2 DL, $\mathcal{ALCHOIN(D)}$; consistent under HermiT, no unsatisfiable classes |
| Validation | 83 SHACL node shapes |
| Alignment | 278 SSSOM mappings, mainly to CIDOC-CRM, CRMinf, CRMsci and PROV-O |
| Competency questions | 32 SPARQL queries, each returning exactly its expected answers over the demonstrator data |

## Modelling patterns

HeritageGraph is organised around four design patterns and a shared provenance layer.

1. **Event-mediated tangible heritage.** Condition, custody, consecration and existence
   change through typed events (`crm:E12_Production`, `crm:E14_Condition_Assessment`,
   `hg:Consecration`, …) instead of being stored as fixed attributes of an object.
2. **Living Goddess lifecycle.** The Kumari's tenure is a node of its own
   (`hg:KumariTenure`), bounded by selection, enthronement and retirement events, so the
   girl and the deity she embodies remain distinct.
3. **Syncretic relationships.** A cross-tradition identification of deities is a typed,
   sourced `hg:SyncreticRelationship`, not an `owl:sameAs` link that would merge them.
4. **Institutional infrastructure.** Guthi trusts are typed custodial actors that keep
   structures, perform rituals and support sacred offices.

**Provenance layer.** Each contestable claim is a `crminf:I2_Belief` (a PROV-O entity)
with its subject, source, agent, confidence and revision history, so conflicting
claims coexist. Dates can be recorded in the Gregorian, Bikram Sambat and Nepal Sambat
calendars.

## Reused vocabularies

| Prefix | Namespace | Used for |
|---|---|---|
| `crm:` | `http://www.cidoc-crm.org/cidoc-crm/` | Events, objects, actors, places, time-spans (CIDOC-CRM 7.1.3) |
| `crminf:` | `http://www.cidoc-crm.org/extensions/crminf/` | Beliefs and propositions |
| `crmsci:` | `http://www.cidoc-crm.org/extensions/crmsci/` | Observation (field surveys) |
| `crmdig:` | `http://www.cidoc-crm.org/extensions/crmdig/` | Media files (CRMdig 5.0) |
| `prov:` | `http://www.w3.org/ns/prov#` | Derivation, attribution, revision |
| `skos:` | `http://www.w3.org/2004/02/skos/core#` | Enumerations and mappings |
| `time:` | `http://www.w3.org/2006/time#` | Temporal alignment |
| `geo:` | `http://www.opengis.net/ont/geosparql#` | Coordinates |
| `aat:` | `http://vocab.getty.edu/aat/` | Getty AAT mappings |
| `wd:` | `http://www.wikidata.org/entity/` | Identity links in example data |

Logical alignment uses `rdfs:subClassOf` and `rdfs:subPropertyOf` where inheritance is
intended, and SKOS mapping properties otherwise. HeritageGraph asserts no axioms that
change the meaning of the vocabularies it reuses; a release check enforces this.

## Mapping to Yale's LUX

[LUX](https://lux.collections.yale.edu/) is Yale's cultural heritage dataset, with records about
objects, works, people, groups, places, concepts and events. It uses Linked Art, a profile of
CIDOC-CRM. HeritageGraph is also based on CIDOC-CRM, so the two can be mapped and their data queried
together.

**How the mapping works**

- **Shared classes stay the same.** 15 CIDOC-CRM classes, such as person, place and production, are
  used directly on both sides.
- **Other LUX classes get a HeritageGraph class.** A separate LUX module defines 59 classes (3 of them
  deprecated) and object properties for what the main ontology does not cover, such as births,
  measurements, inscriptions and sets.
- **The main ontology stays independent.** The module builds on it, and a release check makes sure the
  module does not change what the main ontology means.

**How data is migrated**

1. LUX records are loaded into their own graph.
2. SPARQL queries create the HeritageGraph version in a separate graph, so the original stays unchanged.
3. Validation queries check that every LUX class has a match.

**Coverage.** The mapping covers all 28 classes in our LUX sample of 898,656 typed nodes
([results](evaluation/lux/LUX_EVALUATION.md)). It does not mean that all of LUX has been migrated.

| | |
|---|---|
| Guide and migration scripts | [`heritagegraph-lux-migration/`](heritagegraph-lux-migration/) |
| LUX module | [`heritagegraph-lux-alignment.ttl`](heritagegraph-lux-migration/alignment/heritagegraph-lux-alignment.ttl) |
| Mapping table | [`HeritageGraph_LUX_Mapping.xlsx`](heritagegraph-lux-migration/mapping/HeritageGraph_LUX_Mapping.xlsx) |

## Controlled vocabularies

| Enumeration | Values |
|---|---|
| `ConditionType` | Good, Damaged, Ruined, Restored |
| `ExistenceStatus` | Extant, PartiallyExtant, Destroyed, Lost, Hypothetical, Unknown |
| `DatePrecision` | Exact, Year, Decade, Century, Circa |
| `SyncreticType` | Equivalence, Appropriation, Fusion, Historical |
| `ArchitecturalStyle` | Pagoda, Shikhara, Dome, Chaitya, Stupa |
| `GuthiType` | SiGuthi, JatraGuthi, PujaGuthi, TempleGuthi, NashaGuthi, SanaGuthi, SanGuthi, RajGuthi |
| `RitualType` | 19 values, e.g. NityaPuja, Homa, Jatra, ChariotProcession, InstallationRitual |

Each value has its own IRI, e.g.
`https://w3id.org/heritagegraph/ConditionType#Damaged`.

## Example

A building, its production, and a condition assessment after the 2015 earthquake:

```turtle
@prefix hg:  <https://w3id.org/heritagegraph/> .
@prefix crm: <http://www.cidoc-crm.org/cidoc-crm/> .
@prefix ex:  <https://w3id.org/heritagegraph/example/> .

ex:Kasthamandap a hg:Sattal ;
    hg:hasArchitecturalStyle <https://w3id.org/heritagegraph/ArchitecturalStyle#Pagoda> ;
    crm:P34i_was_assessed_by ex:CA_2015 .

ex:Prod_Kasthamandap a crm:E12_Production ;
    crm:P108_has_produced ex:Kasthamandap .
# who built it and when are contested: recorded as source-attributed beliefs
# (crminf:I2_Belief), not as facts of the production

ex:CA_2015 a crm:E14_Condition_Assessment ;
    crm:P35_has_identified ex:CS_Damaged .

ex:CS_Damaged a crm:E3_Condition_State ;
    hg:hasConditionType <https://w3id.org/heritagegraph/ConditionType#Damaged> .
```

Reconstructing a Kumari tenure from its lifecycle events:

```sparql
PREFIX hg: <https://w3id.org/heritagegraph/>

SELECT ?tenure ?selection ?enthronement ?retirement WHERE {
  ?tenure a hg:KumariTenure .
  OPTIONAL { ?tenure hg:selectedThrough  ?selection . }
  OPTIONAL { ?tenure hg:enthronedThrough ?enthronement . }
  OPTIONAL { ?tenure hg:retiredThrough   ?retirement . }
}
```

All 32 competency queries are in [`examples/queries/cq-abox-32.rq`](examples/queries/cq-abox-32.rq),
and the demonstrator data in [`examples/kathmandu-mini-abox.ttl`](examples/kathmandu-mini-abox.ttl).

## Validating data

Validate instance data with the SHACL shapes and the OWL ontology as the ontology graph, without
inference (the shapes check the asserted data; the result does not depend on loading other
vocabularies):

```sh
pyshacl -s ontology/HeritageGraph.shacl.ttl -e ontology/HeritageGraph.ttl -i none --allow-warnings -f human your-data.ttl
```

This is the configuration the release gates use (`evaluation/check_examples.py`). Adding other
vocabularies with `-e` (e.g. PROV-O, so that a `prov:SoftwareAgent` counts as a `prov:Agent`) can
make more data conform; the normative result is the one above. The shapes are open: data may use
other vocabularies freely. On an instance of a HeritageGraph class, a property in the HeritageGraph
namespace that the ontology does not declare (a misspelling) is a violation, and a deprecated one a
warning (`--allow-warnings` keeps warnings from failing conformance). Misspelt class names and
untyped nodes are not checked by the shapes. JSON data is validated with
`ontology/HeritageGraph.schema.json`.

LUX data uses classes of the LUX module, so validate it with core and module merged into one file as
the ontology graph:

```sh
cat ontology/HeritageGraph.ttl heritagegraph-lux-migration/alignment/heritagegraph-lux-alignment.ttl > core-and-lux.ttl
pyshacl -s ontology/HeritageGraph.shacl.ttl -e core-and-lux.ttl -i none --allow-warnings -f human your-lux-data.ttl
```

## Repository structure

```text
ontology/                     LinkML source and generated OWL, SHACL and JSON Schema
examples/                     Demonstrator data and the 32 competency queries
evaluation/                   Evaluation scripts and results (see evaluation/README.md)
heritagegraph-lux-migration/  Linked Art alignment module and Yale LUX migration tooling
docs/                         Generated documentation (OntoReview)
deploy/w3id/                  w3id.org redirect rules for the IRIs, and a content-negotiation check
scripts/                      Build pipeline
```

## Building and evaluation

The LinkML file `ontology/HeritageGraph.yaml` is the single source; all other artefacts
are generated from it and should not be edited by hand.

```bash
pip install -r requirements.txt -r evaluation/requirements.txt
make artefacts   # regenerate OWL, SHACL and JSON Schema from the LinkML source
make check       # release checks: source/artefact sync, declared terms, OWL 2 DL and
                 # HermiT consistency with every example, no changes to reused vocabularies
make docs        # regenerate the documentation with OntoReview (pip install ontoreview==1.0.1; documentation only, the evaluation is `make reproduce`)
```

The evaluation reported in the accompanying paper (competency questions, SHACL tests,
pattern ablations, mapping audit, reasoning checks) is reproduced with:

```bash
cd evaluation && make all
```

## Citation

```bibtex
@software{heritagegraph_2026,
  author    = {Karki, Niraj and Oli, Nabin and Sapkota, Anu and Chhetri, Tek Raj and Yumusak, Semih},
  title     = {{HeritageGraph Ontology}},
  version   = {2.0.0},
  year      = {2026},
  publisher = {Zenodo},
  doi       = {10.5281/zenodo.23435676},
  url       = {https://doi.org/10.5281/zenodo.23435676}
}
```

## License

The ontology and its documentation are licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); see [LICENSE.md](LICENSE.md).
The LUX migration tooling in `heritagegraph-lux-migration/` is licensed under Apache 2.0.
Labels and definitions of reused terms are copied from their vocabularies and keep those licences;
see [NOTICE.md](NOTICE.md).
Contributions are welcome through issues and pull requests; please edit the LinkML source,
not the generated files.
