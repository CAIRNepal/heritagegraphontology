# Changelog: 1.1.0 → 2.0.0

## Added (8)

- **contentUrl** (`schema1:contentUrl`, datatype property)
- **dateCreated** (`schema1:dateCreated`, annotation property)
- **Digital Object** (`crmdig:D1_Digital_Object`, class)
- **Format** (`dc:format`, datatype property)
- **has digital representation** (`hg:hasDigitalRepresentation`, object property)
- **is referred to by** (`crm:P67i_is_referred_to_by`, object property)
- **Rights** (`dcterms:rights`, object property)
- **Type** (`dcterms:type`, object property)

## Removed (0)


## Modified (2)

- **Ontology metadata** (`https://w3id.org/heritagegraph/ontology`, ontology)
  - ➕ dcterms:bibliographicCitation: "Karki, N., Oli, N., Sapkota, A., Chhetri, T. R., & Yumusak, S. (2026). HeritageGraph Ontology (Version 2.0.0). CAIR-Nepal. https://doi.org/10.5281/zenodo.23435676"
  - ➕ dcterms:modified: "2026-12-24"^^xsd:date
  - ➕ owl:priorVersion: https://cair-nepal.org/heritagegraph/ontology/1.1.0
  - ➕ owl:versionIRI: https://w3id.org/heritagegraph/ontology/2.0.0
  - ➕ owl:versionInfo: "2.0.0"
  - ➕ pav:version: "2.0.0"
  - ➖ dcterms:bibliographicCitation: "Karki, N., Oli, N., Sapkota, A., Chhetri, T. R., & Yumusak, S. (2026). HeritageGraph Ontology (Version 1.1.0). CAIR-Nepal. https://doi.org/10.5281/zenodo.23435676"
  - ➖ dcterms:modified: "2026-11-28"^^xsd:date
  - ➖ owl:priorVersion: https://cair-nepal.org/heritagegraph/ontology/1.0.1
  - ➖ owl:versionIRI: https://cair-nepal.org/heritagegraph/ontology/1.1.0
  - ➖ owl:versionInfo: "1.1.0"
  - ➖ pav:version: "1.1.0"
- **source creator** (`hg:sourceCreator`, object property)
  - ➕ schema1:domainIncludes: crmdig:D1_Digital_Object
  - ➕ skos:definition: "Person or organization primarily responsible for creating the source or the media file; for a scan, who made the scan."@en
  - ➖ skos:definition: "Person or organization primarily responsible for creating the source."@en
