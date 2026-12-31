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


## Modified (9)

- **Ontology metadata** (`https://w3id.org/heritagegraph/ontology`, ontology)
  - ➕ dcterms:bibliographicCitation: "Karki, N., Oli, N., Sapkota, A., Chhetri, T. R., & Yumusak, S. (2026). HeritageGraph Ontology (Version 2.0.0). CAIR-Nepal. https://doi.org/10.5281/zenodo.23435676"
  - ➕ dcterms:modified: "2026-12-31"^^xsd:date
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
- **has access protocol** (`hg:accessProtocol`, object property)
  - ➕ rdfs:domain: crm:E10_Transfer_of_Custody or crm:E12_Production or crm:E14_Condition_Assessment or crm:E22_Human-Made_Object or crm:E29_Design_or_Procedure or crm:E3_Condition_State or crm:E52_Time-Span or crm:E53_Place or crm:E57_Material or crm:E6_Destruction or crmdig:D1_Digital_Object or crminf:I2_Belief or hg:ArchitecturalElement or hg:CalendarSystem or hg:DataSource or hg:Deity or hg:DocumentationActivity or hg:Endowment or hg:EndowmentEvent or hg:HistoricalEvent or hg:Office or hg:PhysicalHeritageThing or hg:Proposition or hg:ReligiousTradition or hg:RitualEvent or hg:SelectionCriterion or hg:StructureType or hg:SyncreticRelationship or hg:Tenure
  - ➖ rdfs:domain: crm:E10_Transfer_of_Custody or crm:E12_Production or crm:E14_Condition_Assessment or crm:E22_Human-Made_Object or crm:E29_Design_or_Procedure or crm:E3_Condition_State or crm:E52_Time-Span or crm:E53_Place or crm:E57_Material or crm:E6_Destruction or crminf:I2_Belief or hg:ArchitecturalElement or hg:CalendarSystem or hg:DataSource or hg:Deity or hg:DocumentationActivity or hg:Endowment or hg:EndowmentEvent or hg:HistoricalEvent or hg:Office or hg:PhysicalHeritageThing or hg:Proposition or hg:ReligiousTradition or hg:RitualEvent or hg:SelectionCriterion or hg:StructureType or hg:SyncreticRelationship or hg:Tenure
- **Hereditary Role Tenure** (`hg:HereditaryRoleTenure`, class)
  - ➕ rdfs:subClassOf: hg:roleHolder only ((crm:E21_Person or crm:E74_Group) and crm:E39_Actor)
  - ➕ skos:definition: "Time-bounded holding of a hereditary ritual duty by a person or group, under the mandate of a Guthi, with the rule by which the duty passes on. The same period pattern as KumariTenure, applied to hereditary offices (priests, chariot builders, musicians)."@en
  - ➖ rdfs:subClassOf: hg:roleHolder only ((crm:E21_Person or hg:CasteGroup) and crm:E39_Actor)
  - ➖ skos:definition: "Time-bounded holding of a hereditary ritual duty by a person or caste group, under the mandate of a Guthi, with the rule by which the duty passes on. The same period pattern as KumariTenure, applied to hereditary offices (priests, chariot builders, musicians)."@en
- **Kumari Tenure** (`hg:KumariTenure`, class)
  - ➕ skos:definition: "Time-bounded role where a person embodies a deity as Living Goddess (Kumari), residing at a god-house or at home and supported by religious institutions. This class captures the unique Nepali tradition of living deity embodiment in young girls selected from Buddhist Shakya/Vajracharya families."@en
  - ➖ rdfs:subClassOf: hg:embodiedDeity min 1
  - ➖ rdfs:subClassOf: hg:residenceStructure min 1
  - ➖ skos:definition: "Time-bounded role where a person embodies a deity as Living Goddess (Kumari), residing at a specific god-house and supported by religious institutions. This class captures the unique Nepali tradition of living deity embodiment in young girls selected from Buddhist Shakya/Vajracharya families."@en
- **Recurrence pattern** (`hg:recurrencePattern`, datatype property)
  - ➕ skos:definition: "How the practice recurs (e.g. annual, monthly), in free text. Given on the practice as a whole, or on an occurrence to describe the practice it belongs to; each dated occurrence is its own RitualEvent with its own time-span."@en
  - ➖ skos:definition: "How the practice this occurrence belongs to recurs (e.g. annual, monthly), in free text. It describes the practice, not the occurrence: each occurrence is its own RitualEvent with its own time-span."@en
- **Ritual Event** (`hg:RitualEvent`, class)
  - ➕ skos:definition: "Intentional ritual activity that activates sacred space, invokes deities, and binds social groups. An instance is either one dated occurrence, e.g. the Indra Jatra of 2025, or the recurring practice as a whole, e.g. Indra Jatra; the occurrences of a Festival are its parts (crm:P9_consists_of). Each is one CIDOC-CRM E7 with at most one time-span: that of the occurrence, or the period over which the practice has been held. hg:recurrencePattern and hg:lunarDateTithi say how the practice recurs (annual, by lunar date)."@en
  - ➖ skos:definition: "Intentional ritual activity that activates sacred space, invokes deities, and binds social groups. An instance is one dated occurrence (one CIDOC-CRM E7 with at most one time-span), e.g. the Indra Jatra of 2025; the recurring practice it belongs to (annual, by lunar date) is described by hg:recurrencePattern and hg:lunarDateTithi, not by the instance's time-span."@en
- **Ritual Office** (`hg:RitualOffice`, class)
  - ➕ skos:definition: "A ritual office or specialist role (e.g. Vajracharya or Rajopadhyaya priest, Karmacharya, chariot builder, festival musician, the Kumari), held by a person or a group (e.g. a caste group), often hereditarily."@en
  - ➖ skos:definition: "A ritual office or specialist role (e.g. Vajracharya or Rajopadhyaya priest, Karmacharya, chariot builder, festival musician, the Kumari), held by a person or a caste group, often hereditarily."@en
- **Role holder** (`hg:roleHolder`, object property)
  - ➕ rdfs:range: (crm:E21_Person or crm:E74_Group) and crm:E39_Actor
  - ➕ skos:definition: "Person or group (e.g. a caste group, a family or a guthi) holding the hereditary duty during this tenure."@en
  - ➖ rdfs:range: (crm:E21_Person or hg:CasteGroup) and crm:E39_Actor
  - ➖ skos:definition: "Person or caste group holding the hereditary duty during this tenure."@en
- **source creator** (`hg:sourceCreator`, object property)
  - ➕ schema1:domainIncludes: crmdig:D1_Digital_Object
  - ➕ skos:definition: "Person or organization primarily responsible for creating the source or the media file; for a scan, who made the scan."@en
  - ➖ skos:definition: "Person or organization primarily responsible for creating the source."@en
