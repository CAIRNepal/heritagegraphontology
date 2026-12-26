"""
Build HeritageGraph <-> LUX (Linked Art / CIDOC-CRM) mapping XLSX.
Output: HeritageGraph_LUX_Mapping.xlsx

Verified against the official Linked Art JSON-LD context
(https://linked.art/ns/v1/linked-art.json) on May 2026.

Important convention (from JSON-LD context):
  - LUX records use SHORT NAMES like "HumanMadeObject", "Person", "Activity"
    in their @type fields. Those short names expand to crm:Enn_* URIs after
    JSON-LD parsing — NOT to la:Xxx URIs.
  - Only seven classes are genuinely under the la: namespace:
        Set, Transfer, Payment, Addition, Removal,
        RightAcquisition, DigitalService.
  - Therefore the alignment binds HG classes to crm:Enn (with dig:/sci: where
    appropriate) and reserves la: for those seven classes.
"""

import os

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

# Always write next to this script so `python mapping/build_mapping.py`
# regenerates mapping/HeritageGraph_LUX_Mapping.xlsx regardless of CWD
# (the previous hard-coded sandbox path broke CI's regenerate-and-diff job).
OUT_XLSX = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "HeritageGraph_LUX_Mapping.xlsx")

# ---------------- Class mapping ----------------
# Cols: HG_Class | HG_Parent | LUX alias (JSON-LD) | URI in LUX data | Mapping_Type | Notes
CLASS_ROWS = [
    # ---- Top entities that map exactly ----
    ("HumanMadeObject",            "(none)",                       "HumanMadeObject",   "crm:E22_Human-Made_Object",       "identity (direct URI reuse)", "alpha5 (July 2026): hg:HumanMadeObject retired, crm:E22 is now the class itself — no wrapper."),
    ("Person",                     "(none)",                       "Person",            "crm:E21_Person",                  "identity (direct URI reuse)", "alpha5 (July 2026): hg:Person retired, crm:E21 is now the class itself — no wrapper."),
    ("Actor",                      "(none)",                       "Actor",             "crm:E39_Actor",                   "identity (direct URI reuse)", "Generic actor (Person OR Group). alpha5 (July 2026): hg:Actor retired, crm:E39 is now the class itself."),
    ("Place",                      "(none)",                       "Place",             "crm:E53_Place",                   "identity (direct URI reuse)", "alpha5 (July 2026): hg:Place retired, crm:E53 is now the class itself."),
    ("TimeSpan",                   "(none)",                       "TimeSpan",          "crm:E52_Time-Span",               "identity (direct URI reuse)", "alpha5 (July 2026): hg:TimeSpan retired, crm:E52 is now the class itself."),
    ("Material",                   "(none)",                       "Material",          "crm:E57_Material",                "identity (direct URI reuse)", "alpha5 (July 2026): hg:Material retired, crm:E57 is now the class itself."),
    ("Production",                 "(none)",                       "Production",        "crm:E12_Production",              "identity (direct URI reuse)", "alpha5 (July 2026): hg:Production retired, crm:E12 is now the class itself."),
    ("DestructionEvent",           "(none)",                       "Destruction",       "crm:E6_Destruction",              "identity (direct URI reuse)", "alpha5 (July 2026): hg:DestructionEvent retired, crm:E6 is now the class itself. (No axiom on crm:E6 is stated: the module makes no statements about external terms.)"),
    ("TransferOfCustody",          "(none)",                       "TransferOfCustody", "crm:E10_Transfer_of_Custody",     "identity (direct URI reuse)", "alpha5 (July 2026): hg:TransferOfCustody retired, crm:E10 is now the class itself."),
    ("Group",                      "(none)",                       "Group",             "crm:E74_Group",                   "identity (direct URI reuse)", "1.1.0: the core reuses crm:E74_Group as Group (super-class of Guthi and CasteGroup); the module's hg:Group wrapper is deprecated (dct:isReplacedBy crm:E74_Group)."),
    ("Death",                      "(none)",                       "Death",             "crm:E69_Death",                   "identity (direct URI reuse)", "1.1.0: the core reuses crm:E69_Death as Death; the module's hg:Death wrapper is deprecated (dct:isReplacedBy crm:E69_Death)."),
    ("GenericActivity",            "(none)",                       "Activity",          "crm:E7_Activity",                 "identity (direct URI reuse)", "1.1.0: the core reuses crm:E7_Activity as GenericActivity; the module's hg:Activity wrapper is deprecated (dct:isReplacedBy crm:E7_Activity)."),
    ('HistoricalEvent', 'Period', 'Event', 'crm:E5_Event', 'subClassOf', 'Internal parent hg:Period (E5 ⊏ E4) added by the module.'),
    ("ConditionState",             "(none)",                       "ConditionState",    "crm:E3_Condition_State",          "identity (direct URI reuse)", "alpha5 (July 2026): hg:ConditionState retired, crm:E3 is now the class itself."),
    ('Deity', '(none)', 'ConceptualObject', 'crm:E28_Conceptual_Object', 'dropped in v1.0.0', 'The core has skos:broadMatch crm:E28; the module adds nothing.'),
    ("ConditionAssessment",        "(none)",                       "ConditionAssessment","crm:E14_Condition_Assessment",   "identity (direct URI reuse)", "alpha5 (July 2026): hg:ConditionAssessment retired, crm:E14 is now the class itself. (No axiom on crm:E14 is stated: the module makes no statements about external terms.)"),

    # ---- Architectural / object hierarchy (LUX uses HumanMadeObject + classified_as Type) ----
    ("ArchitecturalStructure",     "crm:E22_Human-Made_Object",             "HumanMadeObject",   "crm:E22_Human-Made_Object",       "subClassOf",      "In LUX a building is HumanMadeObject classified_as <aat:300004792> 'building'."),
    ("ArchitecturalElement",       "PhysicalFeature",              "HumanMadeFeature",  "crm:E25_Human-Made_Feature",      "subClassOf",      "LUX exposes 'HumanMadeFeature' for embedded architectural elements. E25 ⊏ E26 → internal parent hg:PhysicalFeature (§5)."),
    ("Temple",                     "ReligiousStructure",           "HumanMadeObject",   "crm:E22_Human-Made_Object",       "subClassOf",      "Use classified_as <aat:300007595> 'temple' to mirror LUX style."),
    ('Stupa', 'ReligiousStructure', 'HumanMadeObject', 'crm:E22_Human-Made_Object', 'subClassOf', "classified_as <aat:300007576> 'stupas'."),
    ('Chaitya', 'ReligiousStructure', 'HumanMadeObject', 'crm:E22_Human-Made_Object', 'subClassOf', "classified_as <aat:300007562> 'chaitya'."),
    ('BuddhistMonument', 'ArchitecturalStructure', 'HumanMadeObject', 'crm:E22_Human-Made_Object', 'removed in v1.0.0', 'Modeled with type assignment in LUX. Class not in HeritageGraph v1.0.0.'),
    ("Pati",                       "RestHouse",                    "HumanMadeObject",   "crm:E22_Human-Made_Object",       "subClassOf",      "Newari open-air pavilion; type-classified."),
    ("Sattal",                     "RestHouse",                    "HumanMadeObject",   "crm:E22_Human-Made_Object",       "subClassOf",      "Multi-story rest house; type-classified."),
    ("Dharmashala",                "RestHouse",                    "HumanMadeObject",   "crm:E22_Human-Made_Object",       "subClassOf",      "Pilgrim lodge."),
    ("RestHouse",                  "ArchitecturalStructure",       "HumanMadeObject",   "crm:E22_Human-Made_Object",       "subClassOf",      ""),
    ("DhungeDhara",                "WaterStructure",               "HumanMadeObject",   "crm:E22_Human-Made_Object",       "subClassOf",      "Stone water spout; novel HG class."),
    ("Pokhari",                    "WaterStructure",               "HumanMadeObject",   "crm:E22_Human-Made_Object",       "subClassOf",      "Sacred pond; novel."),
    ("WaterStructure",             "ArchitecturalStructure",       "HumanMadeObject",   "crm:E22_Human-Made_Object",       "subClassOf",      ""),

    # ---- Iconographic / sacred objects ----
    ("IconographicObject",         "crm:E22_Human-Made_Object",             "HumanMadeObject",   "crm:E22_Human-Made_Object",       "subClassOf",      "The PHYSICAL object. Depicted content is VisualItem (E36)."),
    ("Murti",                      "IconographicObject",           "HumanMadeObject",   "crm:E22_Human-Made_Object",       "subClassOf",      "classified_as <aat:300047090> 'sculpture'. Consecration adds 'sacred' aspect."),
    ("Paubha",                     "IconographicObject",           "HumanMadeObject",   "crm:E22_Human-Made_Object",       "subClassOf",      "classified_as <aat:300033666> 'thangka'."),

    # ---- Person / group / actor ----
    ("Guthi",                      "Group (crm:E74_Group)",                        "Group",             "crm:E74_Group",                   "subClassOf",      "Nepal-specific endowed trust. Semantically a Group."),
    ("CasteGroup",                 "Group (crm:E74_Group)",                        "Group",             "crm:E74_Group",                   "subClassOf",      ""),
    ("DataCustodian",              "crm:E39_Actor",                     "Actor",             "crm:E39_Actor",                   "subClassOf",      "Could be Person or Group; LUX models as Actor."),

    # ---- Activities / events ----
    ("RitualEvent",                "GenericActivity (crm:E7_Activity)", "Activity",     "crm:E7_Activity",                 "subClassOf",      "Directly under crm:E7_Activity (the July 2026 hg:Activity parent was dropped in 1.1.0 with that wrapper)."),
    ("Festival",                   "RitualEvent",                  "Activity",          "crm:E7_Activity",                 "subClassOf",      "Festival = Period-spanning Activity in LUX."),
    ("ChariotFestival",            "Festival",                     "Activity",          "crm:E7_Activity",                 "subClassOf",      ""),
    ("MaskedDance",                "RitualEvent",                   "Activity",          "crm:E7_Activity",                 "subClassOf",      ""),
    ("Consecration",               "RitualEvent",                  "Activity",          "crm:E7_Activity",                 "subClassOf",      "Custom HG event; LUX has no specific class. Re-parented under RitualEvent (§5)."),
    ("Enshrinement",               "RitualEvent",                  "Activity",          "crm:E7_Activity",                 "subClassOf",      "Novel HG event. Re-parented under RitualEvent (§5)."),
    ('KumariSelectionEvent', 'KumariLifecycleEvent', 'Activity', 'crm:E7_Activity', 'subClassOf', 'Novel HG event. Renamed from LivingGoddessSelection in v1.0.0.'),
    ('KumariRetirementEvent', 'KumariLifecycleEvent', 'Activity', 'crm:E7_Activity', 'subClassOf', 'Novel HG event. Renamed from LivingGoddessRetirement in v1.0.0.'),
    ('KumariTenure', 'Tenure; Period', 'Period', 'crm:E4_Period', 'subClassOf', 'Renamed from LivingGoddessTenure in v1.0.0. Core parent hg:Tenure; the module adds hg:Period.'),

    # ---- Documentation / source ----
    ("DocumentationActivity",      "GenericActivity (crm:E7_Activity)", "Activity",     "crm:E7_Activity",                 "subClassOf",      "Also prov:Activity in the core. Directly under crm:E7_Activity (the July 2026 hg:Activity parent was dropped in 1.1.0)."),
    ("FieldSurveyActivity",        "DocumentationActivity",        "(no LUX alias)",    "sci:S4_Observation",              "subClassOf",      "CRMsci preferred at deep level. LUX itself uses 'Activity' (E7)."),
    ("OralHistoryInterview",       "DocumentationActivity",        "Creation",          "crm:E65_Creation",                "subClassOf",      ""),
    ("Verification",               "DocumentationActivity",        "AttributeAssignment","crm:E13_Attribute_Assignment",   "subClassOf",      ""),
    ("DataSource",                 "(none)",                       "InformationObject", "crm:E73_Information_Object",      "subClassOf",      "Treat as information carrier (text or digital)."),
    ("InformationObject",          "DataSource",                   "InformationObject", "crm:E73_Information_Object",      "subClassOf",      ""),
    ("FieldSurveyDataset",         "DataSource",                   "Document",          "crm:E31_Document",                "subClassOf",      "If purely digital, use 'DigitalObject' (dig:D1)."),
    ("OralHistoryRecording",       "DataSource",                   "LinguisticObject",  "crm:E33_Linguistic_Object",       "subClassOf",      ""),
    ("ArchivalRecord",             "DataSource",                   "Document",          "crm:E31_Document",                "subClassOf",      "Aligned with rico:Record in HG."),

    # ---- Provenance / assertion ----
    ('Assertion', '(none)', 'AttributeAssignment', 'crm:E13_Attribute_Assignment', 'none (v1.0.0 uses crminf:I2_Belief)', 'LUX uses E13 inside provenance/identification. Renamed from HeritageAssertion in v1.0.0.'),
    ("SyncreticRelationship",      "AttributeAssignment",                       "AttributeAssignment","crm:E13_Attribute_Assignment",   "subClassOf",      "The core has rdfs:subClassOf crm:E13; the module adds the internal parent hg:AttributeAssignment."),
    ('AssertionSubject', '(none)', '(no direct match)', 'crm:E1_CRM_Entity', 'broadMatch', 'Abstract; LUX has no equivalent. skos:broadMatch crm:E1_CRM_Entity (E1 is a CIDOC-CRM class, not CRMinf). Renamed from AssertableEntity in v1.0.0; since 1.1.0 no longer the domain of the module properties.'),

    # ---- Concepts / types ----
    ("ReligiousTradition",         "Concept",                       "Type",              "crm:E55_Type",                    "subClassOf",      "Tradition modeled as a typed Concept (skos:Concept) in LUX."),
    ('Technique', '(none)', 'DesignOrProcedure', 'crm:E29_Design_or_Procedure', 'identity (direct URI reuse)', 'alpha5 (July 2026): hg:Technique retired, crm:E29 is now the class itself. (No axiom on crm:E29 is stated: the module makes no statements about external terms.)'),
    ('CalendarSystem', '(none)', '(no LUX alias)', 'crm:E29_Designated_Reference_System', 'dropped in v1.0.0', 'time:Calendar exact match retained.'),

    # ---- Containers / metadata ----
    ("Container",                  "(none)",                       "(not mapped)",      "(none)",                          "deprecated",      "Deprecated in HeritageGraph 1.1.0: LinkML serialization construct for JSON/YAML data files (HeritageGraph-container.yaml), not a domain class."),
    ("Metadata",                   "(none)",                       "(not mapped)",      "(none)",                          "deprecated",      "Deprecated in HeritageGraph 1.1.0: dataset header of the JSON/YAML Container, not a domain class; hasMetadata ranges over crm:E73_Information_Object."),
    ("PhysicalHeritageThing",      "(none)",                       "HumanMadeObject",   "crm:E22_Human-Made_Object",       "closeMatch",      "Union class — LUX equivalent is HumanMadeObject (closeMatch)."),

    # ---- Enums (treated as concept schemes / Type instances in LUX) ----
    ('DatePrecision', '(none)', 'Type', 'crm:E55_Type', 'subClassOf', 'Enum -> SKOS ConceptScheme of Type instances. Renamed from DatePrecisionEnum in v1.0.0.'),
    ('ConditionType', '(none)', 'Type', 'crm:E55_Type', 'subClassOf', 'Renamed from ConditionTypeEnum in v1.0.0.'),
    ('ExistenceStatus', '(none)', 'Type', 'crm:E55_Type', 'subClassOf', 'Renamed from ExistenceStatusEnum in v1.0.0.'),
    ('GuthiType', '(none)', 'Type', 'crm:E55_Type', 'subClassOf', 'Renamed from GuthiTypeEnum in v1.0.0.'),
    ('RitualType', '(none)', 'Type', 'crm:E55_Type', 'subClassOf', 'Renamed from RitualTypeEnum in v1.0.0.'),
    ('SyncreticType', '(none)', 'Type', 'crm:E55_Type', 'subClassOf', 'Renamed from SyncreticTypeEnum in v1.0.0.'),
]

# ---------------- Property mapping ----------------
PROP_ROWS = [
    # HG property | Range | LUX alias (JSON-LD) | URI in LUX data | Mapping
    ("commissioned_by",          "Actor",                "(commissioning Activity → carried_out_by)", "crm:P14_carried_out_by", "no_direct_match", "No axiom: the core mints commissionedBy (CRM's idiom is a role-qualified P14). LUX models it as a separate 'Activity' carried_out_by Actor."),
    ('carried_out_by', 'Actor', 'carried_out_by', 'crm:P14_carried_out_by', 'identity (direct URI reuse)', ''),
    ('carried_out_activity', 'RitualEvent', 'carried_out', 'crm:P14i_performed', 'identity (direct URI reuse)', ''),
    ("performed_by_group",       "Guthi/CasteGroup",     "carried_out_by",             "crm:P14_carried_out_by",          "subPropertyOf",      "Group-restricted variant."),
    ("performs_ritual",          "RitualEvent",          "carried_out",                "crm:P14i_performed",              "subPropertyOf",      ""),
    ('had_participant', 'Actor', 'participant', 'crm:P11_had_participant', 'closeMatch', ''),
    ("invokes_deity",            "Deity",                "(participant on Activity)",  "crm:P12_occurred_in_the_presence_of", "subPropertyOf", "The core has rdfs:subPropertyOf P12 (restated in the module)."),
    ("is_invoked_in_ritual",     "RitualEvent",          "(inverse: present_at)",      "crm:P12i_was_present_at",         "subPropertyOf",   ""),
    ('took_place_at', 'Place', 'took_place_at', 'crm:P7_took_place_at', 'identity (direct URI reuse)', ''),
    ('has_timespan', 'TimeSpan', 'timespan', 'crm:P4_has_time-span', 'identity (direct URI reuse)', ''),
    ('has_current_location', 'Place', 'current_location', 'crm:P55_has_current_location', 'identity (direct URI reuse)', ''),
    ("hypothesized_location",    "Place",                "(current_location + assertion)","crm:P55_has_current_location", "relatedMatch",    "A hypothesis, not the current location: model it as a provenance assertion (crminf:I2 about a P53 location)."),
    ('has_component', 'ArchitecturalElement', 'part', 'crm:P46_is_composed_of', 'identity (direct URI reuse)', 'P46 for physical (P106 for visual/linguistic).'),
    ('is_component_of', 'ArchitecturalStructure', 'part_of', 'crm:P46i_forms_part_of', 'identity (direct URI reuse)', ''),
    ('contains_structure', 'ArchitecturalStructure', '(no LUX alias)', 'crm:P59i_is_located_on_or_within', 'none (v1.0.0 uses crm:P53i_is_former_or_current_location_of)', ''),
    ('used_materials', 'Material', 'made_of', 'crm:P45_consists_of', 'none (v1.0.0 uses crm:P125_used_object_of_type)', ''),
    ('used_technique', 'Technique', 'technique', 'crm:P32_used_general_technique', 'none (v1.0.0 uses crm:P33_used_specific_technique)', ''),
    ('has_architectural_style', 'ArchitecturalStyle', 'classified_as', 'crm:P2_has_type', 'subPropertyOf', ''),
    ('has_condition_type', 'ConditionType', 'classified_as', 'crm:P2_has_type', 'subPropertyOf', ''),
    ("has_religious_tradition",  "ReligiousTradition",   "classified_as",              "crm:P2_has_type",                 "subPropertyOf",   ""),
    ('guthi_type', 'GuthiType', 'classified_as', 'crm:P2_has_type', 'subPropertyOf', ''),
    ('ritual_type', 'RitualType', 'classified_as', 'crm:P2_has_type', 'subPropertyOf', ''),
    ('place_type', 'xsd:string', 'classified_as', 'crm:P2_has_type', 'seeAlso', 'Make Place classified_as a Type Concept rather than string.'),
    ('custodian_type', 'xsd:string', 'classified_as', 'crm:P2_has_type', 'seeAlso', ''),
    ('syncretic_type', 'SyncreticType', 'classified_as', 'crm:P2_has_type', 'subPropertyOf', ''),
    ('date_precision', 'DatePrecision', 'classified_as', 'crm:P2_has_type', 'subPropertyOf', ''),
    ('source_type', 'xsd:string', 'classified_as', 'crm:P2_has_type', 'removed in v1.0.0', 'Property not in HeritageGraph v1.0.0.'),
    ('existence_status', 'ExistenceStatus', 'classified_as', 'crm:P2_has_type', 'subPropertyOf', ''),

    ('was_produced_by_event', 'Production', 'produced_by', 'crm:P108i_was_produced_by', 'identity (direct URI reuse)', ''),
    ('produced_object', 'PhysicalHeritageThing', 'produced', 'crm:P108_has_produced', 'identity (direct URI reuse)', ''),
    ("destruction_event",        "DestructionEvent",     "destroyed_by",               "crm:P13i_was_destroyed_by",       "equivalentProperty", ""),
    ('transferred_to_actor', 'Actor', 'transferred_custody_to', 'crm:P29_custody_received_by', 'identity (direct URI reuse)', ''),
    ('transferred_from_actor', 'Actor', 'transferred_custody_from', 'crm:P28_custody_surrendered_by', 'identity (direct URI reuse)', ''),
    ("transferred_to_guthi",     "Guthi",                "transferred_custody_to",     "crm:P29_custody_received_by",     "subPropertyOf",      ""),
    ('transferred_object', 'PhysicalHeritageThing', 'transferred_custody_of', 'crm:P30_transferred_custody_of', 'identity (direct URI reuse)', ''),
    ('holds_custody_of', 'ArchitecturalStructure', '(inverse of current_keeper)', 'crm:P49i_is_former_or_current_keeper_of', 'none (v1.0.0 uses crm:P50i_is_current_keeper_of)', ''),

    ('has_membership', 'Person', 'current_or_former_member', 'crm:P107_has_current_or_former_member', 'identity (direct URI reuse)', ''),
    ('member_of_group', 'Guthi', 'member_of', 'crm:P107i_is_current_or_former_member_of', 'identity (direct URI reuse)', ''),
    ('managed_by_guthi', 'Guthi', 'current_keeper / current_owner', 'crm:P49_has_former_or_current_keeper', 'relatedMatch', ''),

    ('birth_timespan', 'TimeSpan', 'born → timespan', 'crm:E67_Birth via P4_has_time-span', 'closeMatch', "Better modeled via 'born' Activity (P98i_was_born) with timespan."),
    ('death_timespan', 'TimeSpan', 'died → timespan', 'crm:E69_Death via P4_has_time-span', 'closeMatch', ''),
    ('publication_timespan', 'TimeSpan', 'created → timespan', 'crm:E65_Creation via P4_has_time-span', 'closeMatch', ''),

    ('documented_in_source', 'DataSource', 'referred_to_by', 'crm:P67i_is_referred_to_by', 'subPropertyOf', ''),
    ('was_documented_by', 'DocumentationActivity', '(provenance)', 'sci:O8i_was_observed_by', 'closeMatch', 'Since 1.1.0 (was crm:P94i_was_created_by): documentation observes the thing, it does not create it.'),
    ('generated', 'InformationObject', 'created', 'crm:P94_has_created', 'none (v1.0.0 uses prov:generated)', 'Renamed from produced_information_object in v1.0.0.'),
    ('was_generated_by', 'DocumentationActivity', 'created_by', 'crm:P94i_was_created_by', 'none (v1.0.0 uses prov:wasGeneratedBy)', 'Renamed from created_by_documentation in v1.0.0.'),

    ('is_about_entity', 'ArchitecturalStructure', 'about', 'crm:P129_is_about', 'removed in v1.0.0', 'Property not in HeritageGraph v1.0.0.'),
    ('is_about_event', 'RitualEvent', 'about', 'crm:P129_is_about', 'removed in v1.0.0', 'Property not in HeritageGraph v1.0.0.'),
    ('subject_entity', 'PhysicalHeritageThing', '(attribute_assigned_to)', 'crm:P140_assigned_attribute_to', 'removed in v1.0.0', 'Property not in HeritageGraph v1.0.0.'),
    ('subject_event', 'RitualEvent', '(assigned)', 'crm:P141_assigned', 'removed in v1.0.0', 'Property not in HeritageGraph v1.0.0.'),

    ('is_part_of_festival', 'Festival', 'part_of', 'crm:P9i_forms_part_of', 'identity (direct URI reuse)', ''),
    ('includes_ritual_event', 'RitualEvent', 'part', 'crm:P9_consists_of', 'identity (direct URI reuse)', ''),
    ('occurred_after', 'RitualEvent', '(no LUX alias)', 'crm:P183i_starts_after_the_end_of', 'removed in v1.0.0', 'Property not in HeritageGraph v1.0.0.'),
    ('occurs_before', 'RitualEvent', '(no LUX alias)', 'crm:P183_ends_before_the_start_of', 'identity (direct URI reuse)', ''),

    ('depicts_deity', 'Deity', 'represents (on VisualItem)', 'crm:P138_represents', 'none (v1.0.0 uses crm:P62_depicts)', 'Object → VisualItem → represents → Deity.'),
    ('is_about_deity', 'Deity', 'represents', 'crm:P138_represents', 'closeMatch', ''),
    ('is_depicted_in', 'IconographicObject', 'representation', 'crm:P138i_has_representation', 'none (v1.0.0 uses crm:P62i_is_depicted_by)', ''),

    ('name', 'xsd:string', 'identified_by → Name', 'crm:P1_is_identified_by', 'none (v1.0.0 uses rdfs:label)', 'LUX uses Name + content.'),
    ('id', 'xsd:anyURI', 'id', 'crm:P1_is_identified_by', 'none (v1.0.0 uses dcterms:identifier)', ''),
    ('note', 'xsd:string', 'referred_to_by → LinguisticObject', 'crm:P3_has_note', 'identity (direct URI reuse)', ''),
    ('source_citation', 'xsd:string', 'referred_to_by', 'crm:P67i_is_referred_to_by', 'seeAlso', ''),
    ("source_url",               "xsd:string",           "digitally_carried_by",       "la:digitally_carried_by",         "no_direct_match",    "No axiom: source_url is a string, la:digitally_carried_by an object property."),
    ('place_coordinates', 'geo:wktLiteral', 'defined_by', 'crm:P168_place_is_defined_by', 'identity (direct URI reuse)', 'Since 1.1.0; v1.0.0 used geo:asWKT.'),

    ('assertion_author', 'Actor', '(carried_out_by on AttributeAssignment)', 'crm:P14_carried_out_by', 'removed in v1.0.0', 'Property not in HeritageGraph v1.0.0.'),
    ('was_attributed_to', 'Person', 'carried_out_by', 'crm:P14_carried_out_by', 'none (v1.0.0 uses prov:wasAttributedTo)', 'Renamed from was_attributed_to_agent in v1.0.0.'),
    ('asserted_property', 'xsd:string', 'assigned_property', 'crm:P177_assigned_property_of_type', 'removed in v1.0.0', 'Property not in HeritageGraph v1.0.0.'),
    ('asserted_value', 'xsd:string', 'assigned', 'crm:P141_assigned', 'removed in v1.0.0', 'Property not in HeritageGraph v1.0.0.'),
    ("generated_at_time",        "xsd:dateTime",         "(AttributeAssignment.timespan)","crm:P4_has_time-span",          "none (v1.0.0 uses prov:generatedAtTime)", "No axiom: a datatype property cannot be a subproperty of crm:P4."),
    ('confidence_score', 'xsd:decimal', '(no LUX equivalent)', '(none)', 'no_direct_match', 'LUX/Linked Art has no built-in confidence score. Keep as HG-specific.'),
]

# ---------------- Missing classes (proposed additions for full LUX -> HG migration) ----------------
MISSING_ROWS = [
    # Suggested HG class | LUX alias | URI in LUX data | Why we need it
    # ---- Actor branch ----
    ("hg:Group",              "Group",                "crm:E74_Group",                "DEPRECATED in 1.1.0: replaced by crm:E74_Group, which the core reuses directly as Group (super-class of Guthi and CasteGroup). Kept for data minted by earlier versions."),
    # ---- Object branch ----
    ("hg:DigitalObject",      "DigitalObject",        "dig:D1_Digital_Object",        "LUX top-level type at /data/digital/. LUX uses the older CRMdig address (dig:); same class as crmdig:D1_Digital_Object, used by the core."),
    # ---- Information / work branch ----
    ("hg:VisualItem",         "VisualItem",           "crm:E36_Visual_Item",          "Depicted *content* (scene/deity) separate from the physical Murti/Paubha."),
    ("hg:LinguisticObject",   "LinguisticObject",     "crm:E33_Linguistic_Object",    "Inscriptions, manuscripts, transcribed oral history."),
    ("hg:PropositionalObject","PropositionalObject",  "crm:E89_Propositional_Object", "Abstract works, beliefs, doctrines."),
    ("hg:InformationObject",  "InformationObject",    "crm:E73_Information_Object",   "EXISTING core class (not minted by the module): generic super of LinguisticObject/VisualItem/DigitalObject."),
    ("hg:Set",                "Set",                  "la:Set (closeMatch crm:E78)",  "GENUINE la: class — Linked Art mints la:Set distinct from crm:E78_Curated_Holding."),
    ("hg:CuratedHolding",     "CuratedHolding",       "crm:E78_Curated_Holding",      "Formally curated holding (museum collection, library set)."),
    ("hg:Inscription",        "Inscription",          "crm:E34_Inscription",          "Stone/metal/manuscript inscriptions."),
    ("hg:Title",              "Title",                "crm:E35_Title",                "Titled name of a work or object."),
    # ---- Time / period ----
    ("hg:Period",             "Period",               "crm:E4_Period",                "Generic period (Licchavi, Malla, Shah, Rana). KumariTenure becomes its subclass."),
    # ---- Event / activity branch ----
    ("hg:Birth",              "Birth",                "crm:E67_Birth",                "First-class person life event — LUX exposes 'born' for Person records."),
    ("hg:Death",              "Death",                "crm:E69_Death",                "DEPRECATED in 1.1.0: replaced by crm:E69_Death, which the core reuses directly as Death. Kept for data minted by earlier versions."),
    ("hg:Formation",          "Formation",            "crm:E66_Formation",            "Founding event of a Guthi/Group; LUX uses 'formed_by' on Group records."),
    ("hg:Dissolution",        "Dissolution",          "crm:E68_Dissolution",          "Termination event of a Group; LUX uses 'dissolved_by'."),
    ("hg:BeginningOfExistence","BeginningOfExistence","crm:E63_Beginning_of_Existence","Generic existence-start fallback when no Production/Birth/Formation applies."),
    ("hg:EndOfExistence",     "EndOfExistence",       "crm:E64_End_of_Existence",     "Generic existence-end fallback (mirror)."),
    ("hg:Modification",       "Modification",         "crm:E11_Modification",         "Restoration / alteration events on a Murti or Temple."),
    ("hg:Move",               "Move",                 "crm:E9_Move",                  "Physical relocation of an object — distinct from custody change."),
    ("hg:Acquisition",        "Acquisition",          "crm:E8_Acquisition",           "Title transfer (vs. custody only)."),
    ("hg:Encounter",          "Encounter",            "sci:S19_Encounter_Event",      "CRMsci extension. LUX uses 'Encounter' which expands to sci:S19 — NOT crm:E87."),
    ("hg:CurationActivity",   "CurationActivity",     "crm:E87_Curation_Activity",    "Conservation/inventory/accession activities by a museum or Guthi."),
    ("hg:Measurement",        "Measurement",          "crm:E16_Measurement",          "Act of measuring an object's dimension."),
    ("hg:ProvenanceActivity", "(Activity classified_as Provenance)","crm:E7_Activity","NOT a separate la: class. LUX uses crm:E7_Activity classified_as a 'provenance' Type."),
    # ---- Information sub-classes ----
    ("hg:AttributeAssignment","AttributeAssignment",  "crm:E13_Attribute_Assignment", "Super of Verification / SyncreticRelationship / Measurement / IdentifierAssignment / TypeAssignment (the core's Assertion, crminf:I2, is not under it)."),
    # ---- Concept / type branch ----
    ("hg:Language",           "Language",             "crm:E56_Language",             "Devanagari / Nepali / Newari / Sanskrit / English language tags."),
    ("hg:Currency",           "Currency",             "crm:E98_Currency",             "Used in provenance Acquisition/Payment records."),
    ("hg:MonetaryAmount",     "MonetaryAmount",       "crm:E97_Monetary_Amount",      "Monetary values referenced in Acquisition/Payment."),
    ("hg:LegalObject",        "LegalObject",          "crm:E72_Legal_Object",         "Things subject to legal frameworks (e.g. 'Ancient Monument' under Nepal heritage law). NOTE: HG previously called this 'LegalConcept' which is not a Linked Art class."),
    # ---- Identifier / name ----
    ("hg:Identifier",         "Identifier",           "crm:E42_Identifier",           "Catalogue numbers, DANAM IDs, DOIs as first-class entities."),
    ("hg:Name",               "Name",                 "crm:E33_E41_Linguistic_Appellation","Multilingual names. Linked Art's 'Name' alias expands to the multi-instantiated E33_E41 class."),
    # ---- Dimension / measurement / right ----
    ("hg:MeasurementUnit",    "MeasurementUnit",      "crm:E58_Measurement_Unit",     "For dimensions of structures and objects."),
    ("hg:Dimension",          "Dimension",            "crm:E54_Dimension",            "Height / width / depth / weight values."),
    ("hg:Right",              "Right",                "crm:E30_Right",                "Access / IP rights on photographs and datasets."),

    # ---- July 2026 gap audit (alignment §5) --------------------------------
    # Structural supers:
    ("hg:Activity",           "Activity",             "crm:E7_Activity",              "DEPRECATED in 1.1.0: replaced by crm:E7_Activity, which the core reuses directly as GenericActivity. The former children (CurationActivity, ProvenanceActivity, AttributeAssignment, Encounter, Creation, Joining, Leaving) sit directly under crm:E7_Activity."),
    ("hg:Concept",            "Type",                 "crm:E55_Type",                 "Conceptual top; landing class for /data/concept/ records. Internal parent of Language/Currency/MeasurementUnit/ProductType/ReligiousTradition/enums."),
    ("hg:Appellation",        "Appellation",          "crm:E41_Appellation",          "Super of Identifier and Name; closes unmapped E41."),
    ("hg:Creation",           "Creation",             "crm:E65_Creation",             "Generic creation of information objects (E65 ⊏ E7 ∧ E63)."),
    # The six missing genuine la: classes (only la:Set was mapped before):
    ("hg:Payment",            "Payment",              "la:Payment",                   "GENUINE la: class. Payments inside provenance activities; carries paid_amount."),
    ("hg:Transfer",           "Transfer",             "la:Transfer",                  "GENUINE la: class. Object transfer without title/custody assertion."),
    ("hg:SetAddition",        "Addition",             "la:Addition",                  "GENUINE la: class. Accession of a member into a la:Set. Named SetAddition to avoid clash with crm:E79."),
    ("hg:SetRemoval",         "Removal",              "la:Removal",                   "GENUINE la: class. Deaccession from a la:Set."),
    ("hg:RightAcquisition",   "RightAcquisition",     "la:RightAcquisition",          "GENUINE la: class. Acquisition of a Right over a thing."),
    ("hg:DigitalService",     "DigitalService",       "la:DigitalService",            "GENUINE la: class. IIIF image/presentation services on virtually every digital record."),
    # crm/sci classes observed in LUX data at full scale:
    ("hg:Purchase",           "Purchase",             "crm:E96_Purchase",             "Acquisition with sales price (E96 ⊏ E8)."),
    ("hg:Joining",            "Joining",              "crm:E85_Joining",              "Group-membership join events on person/group records."),
    ("hg:Leaving",            "Leaving",              "crm:E86_Leaving",              "Mirror of Joining."),
    ("hg:TypeCreation",       "TypeCreation",         "crm:E83_Type_Creation",        "Taxonomy-minting events (E83 ⊏ E65)."),
    ("hg:IdentifierAssignment","IdentifierAssignment","crm:E15_Identifier_Assignment","Identifier assignment activities (E15 ⊏ E13)."),
    ("hg:TypeAssignment",     "TypeAssignment",       "crm:E17_Type_Assignment",      "Type assignment activities (E17 ⊏ E13)."),
    ("hg:PartAddition",       "PartAddition",         "crm:E79_Part_Addition",        "Physical part added (E79 ⊏ E11)."),
    ("hg:PartRemoval",        "PartRemoval",          "crm:E80_Part_Removal",         "Physical part removed (E80 ⊏ E11)."),
    ("hg:Transformation",     "Transformation",       "crm:E81_Transformation",       "End of one thing, start of another (E81 ⊏ E63 ∧ E64)."),
    ("hg:BiologicalObject",   "BiologicalObject",     "crm:E20_Biological_Object",    "Natural-history specimens — LUX includes Yale Peabody Museum."),
    ("hg:PhysicalFeature",    "PhysicalFeature",      "crm:E26_Physical_Feature",     "Physical features; internal parent of ArchitecturalElement (E25 ⊏ E26) and Site."),
    ("hg:Site",               "Site",                 "crm:E27_Site",                 "Delimited sites (E27 ⊏ E26). NOTE: a physical thing, not an E53 Place."),
    ("hg:Mark",               "Mark",                 "crm:E37_Mark",                 "Hallmarks / maker's marks (E37 ⊏ E36); internal parent of Inscription (E34 ⊏ E37)."),
    ("hg:AuthorityDocument",  "AuthorityDocument",    "crm:E32_Authority_Document",   "Vocabulary source documents on concept records (E32 ⊏ E31)."),
    ("hg:ProductType",        "ProductType",          "crm:E99_Product_Type",         "Industrial product types (E99 ⊏ E55)."),
    ("hg:Presence",           "Presence",             "crm:E93_Presence",             "Spacetime slice used in provenance/exhibition modeling. Internal parent hg:Period is PRAGMATIC (E93 ⊏ E92); flagged for two-rater review."),
]

# ---------------- LUX -> HG Migration Coverage ----------------
LUX_COVERAGE = [
    # ---- Object branch -----------------------------------------------------------------
    ("HumanMadeObject",      "crm:E22_Human-Made_Object",   "/data/object/  (top-level)",
        "crm:E22_Human-Made_Object",                           "IDENTITY",
        "alpha5 (July 2026): hg:HumanMadeObject retired; the imported node is typed crm:E22 directly."),
    ("DigitalObject",        "dig:D1_Digital_Object",       "/data/digital/ (top-level)",
        "hg:DigitalObject",                                    "NEW",
        "IIIF images, 3D scans, audio. Note CRMdig prefix is 'dig:' in LUX."),

    # ---- Actor branch ------------------------------------------------------------------
    ("Person",               "crm:E21_Person",              "/data/person/  (top-level)",
        "crm:E21_Person",                                      "IDENTITY", "alpha5 (July 2026): hg:Person retired; typed crm:E21 directly."),
    ("Group",                "crm:E74_Group",               "/data/group/   (top-level)",
        "crm:E74_Group",                                       "IDENTITY",
        "1.1.0: typed crm:E74_Group directly (the core's Group, super-class of Guthi and CasteGroup); hg:Group is deprecated."),
    ("Actor",                "crm:E39_Actor",               "(union; not its own endpoint)",
        "crm:E39_Actor",                                       "IDENTITY", "Generic actor — Person OR Group. alpha5 (July 2026): hg:Actor retired; typed crm:E39 directly."),

    # ---- Place branch ------------------------------------------------------------------
    ("Place",                "crm:E53_Place",               "/data/place/   (top-level)",
        "crm:E53_Place",                                       "IDENTITY", "alpha5 (July 2026): hg:Place retired; typed crm:E53 directly."),

    # ---- Concept branch -----------------------------------------------------------------
    ("Type",                 "crm:E55_Type",                "/data/concept/ (top-level)",
        "hg:* (enum classes) ⊑ E55", "EXISTING",
        "All HG enum classes become subclasses of crm:E55_Type."),
    ("Material",             "crm:E57_Material",            "embedded (rare top-level)",
        "crm:E57_Material",                                    "IDENTITY", "alpha5 (July 2026): hg:Material retired; typed crm:E57 directly."),
    ("Language",             "crm:E56_Language",            "embedded",
        "hg:Language",                                         "NEW",
        "LUX tags every Name/text with a Language."),
    ("Currency",             "crm:E98_Currency",            "embedded (in Acquisition/Payment)",
        "hg:Currency",                                         "NEW",
        "Even if HG rarely uses currency, LUX provenance records carry purchase prices."),
    ("MonetaryAmount",       "crm:E97_Monetary_Amount",     "embedded (in Acquisition/Payment)",
        "hg:MonetaryAmount",                                   "NEW",     "Goes hand-in-hand with Currency."),
    ("MeasurementUnit",      "crm:E58_Measurement_Unit",    "embedded (in Dimension)",
        "hg:MeasurementUnit",                                  "NEW",     "Required by every Dimension."),
    ("LegalObject",          "crm:E72_Legal_Object",        "embedded (in Right)",
        "hg:LegalObject",                                      "NEW",
        "Replaces the original (incorrect) hg:LegalConcept proposal — LegalObject is the actual Linked Art class name."),

    # ---- Time / Period -----------------------------------------------------------------
    ("TimeSpan",             "crm:E52_Time-Span",           "embedded",
        "crm:E52_Time-Span",                                   "IDENTITY", "alpha5 (July 2026): hg:TimeSpan retired; typed crm:E52 directly."),
    ("Period",               "crm:E4_Period",               "/data/event/ (subset)",
        "hg:Period",                                           "NEW",
        "Generic historical period. hg:KumariTenure becomes its subclass."),

    # ---- Event / Activity branch -------------------------------------------------------
    ("Event",                "crm:E5_Event",                "/data/event/   (top-level)",
        "hg:HistoricalEvent",                                  "EXISTING", "Generic event."),
    ("Activity",             "crm:E7_Activity",             "/data/event/   (top-level)",
        "crm:E7_Activity (fallback) + subclasses",             "IDENTITY",
        "1.1.0: generic E7 records are typed crm:E7_Activity directly (the core's GenericActivity; guarded fallback in template t6); hg:Activity is deprecated."),

    ("Production",           "crm:E12_Production",          "embedded (in Object)",
        "crm:E12_Production",                                  "IDENTITY", "alpha5 (July 2026): hg:Production retired; typed crm:E12 directly."),
    ("Modification",         "crm:E11_Modification",        "embedded",
        "hg:Modification",                                     "NEW",
        "Restoration / alteration events on a Murti or Temple."),
    ("Move",                 "crm:E9_Move",                 "embedded (in ProvenanceActivity)",
        "hg:Move",                                             "NEW",
        "Physical relocation of an object — distinct from custody change."),
    ("TransferOfCustody",    "crm:E10_Transfer_of_Custody", "embedded",
        "crm:E10_Transfer_of_Custody",                         "IDENTITY", "alpha5 (July 2026): hg:TransferOfCustody retired; typed crm:E10 directly."),
    ("Acquisition",          "crm:E8_Acquisition",          "embedded (in ProvenanceActivity)",
        "hg:Acquisition",                                      "NEW",     "Title transfer (vs. custody only)."),
    ("Birth",                "crm:E67_Birth",               "embedded (on Person)",
        "hg:Birth",                                            "NEW",     "First-class person life event."),
    ("Death",                "crm:E69_Death",               "embedded (on Person)",
        "crm:E69_Death",                                       "IDENTITY", "1.1.0: typed crm:E69_Death directly (the core's Death); hg:Death is deprecated."),
    ("Formation",            "crm:E66_Formation",           "embedded (on Group)",
        "hg:Formation",                                        "NEW",     "Founding event of a Guthi/Group."),
    ("Dissolution",          "crm:E68_Dissolution",         "embedded (on Group)",
        "hg:Dissolution",                                      "NEW",     "Termination event of a Group."),
    ("BeginningOfExistence", "crm:E63_Beginning_of_Existence","embedded",
        "hg:BeginningOfExistence",                             "NEW",
        "Generic existence-start fallback."),
    ("EndOfExistence",       "crm:E64_End_of_Existence",    "embedded",
        "hg:EndOfExistence",                                   "NEW",     "Generic existence-end fallback."),
    ("Destruction",          "crm:E6_Destruction",          "embedded",
        "crm:E6_Destruction",                                  "IDENTITY", "alpha5 (July 2026): hg:DestructionEvent retired; typed crm:E6 directly."),
    ("Encounter",            "sci:S19_Encounter_Event",     "embedded",
        "hg:Encounter",                                        "NEW",
        "CRITICAL: LUX 'Encounter' expands to CRMsci sci:S19, NOT crm:E87."),
    ("CurationActivity",     "crm:E87_Curation_Activity",   "embedded",
        "hg:CurationActivity",                                 "NEW",
        "Distinct from Encounter — this is the museum/Guthi conservation/inventory activity."),
    ("Measurement",          "crm:E16_Measurement",         "embedded (in Dimension)",
        "hg:Measurement",                                      "NEW",
        "Act of measuring; carries the Dimension."),
    ("ProvenanceActivity",   "crm:E7_Activity (classified_as 'Provenance')",  "/data/event/ (subset)",
        "hg:ProvenanceActivity",                               "NEW",
        "NOT a separate la: class. LUX models as crm:E7_Activity classified_as 'provenance' Type."),
    ("AttributeAssignment",  "crm:E13_Attribute_Assignment","embedded",
        "hg:AttributeAssignment",                              "NEW",
        "Super of Verification / SyncreticRelationship / Measurement / IdentifierAssignment / TypeAssignment (the core's Assertion, crminf:I2, is not under it)."),

    # ---- Information / Work branch -----------------------------------------------------
    ("LinguisticObject",     "crm:E33_Linguistic_Object",   "/data/work/    (top-level)",
        "hg:LinguisticObject",                                 "NEW",     "Inscriptions, manuscripts, transcribed oral history."),
    ("VisualItem",           "crm:E36_Visual_Item",         "/data/work/    (top-level)",
        "hg:VisualItem",                                       "NEW",
        "Depicted *content* — separated from the physical Murti/Paubha."),
    ("PropositionalObject",  "crm:E89_Propositional_Object","/data/work/    (top-level)",
        "hg:PropositionalObject",                              "NEW",     "Abstract works, doctrines, beliefs."),
    ("InformationObject",    "crm:E73_Information_Object",  "embedded super-class",
        "hg:InformationObject",                                "EXISTING (re-rooted)",
        "HG already has hg:InformationObject; we re-parent under crm:E73."),
    ("Set",                  "la:Set  (genuine la: class)", "/data/set/     (top-level)",
        "hg:Set",                                              "NEW",
        "ONE OF SEVEN GENUINE la: CLASSES. la:Set is distinct from crm:E78 (Curated Holding) — Linked Art deliberately mints la:Set as a more general grouping."),
    ("CuratedHolding",       "crm:E78_Curated_Holding",     "embedded / occasional top-level",
        "hg:CuratedHolding",                                   "NEW",
        "Distinct from Set (E78 is formal curated holding)."),
    ("Inscription",          "crm:E34_Inscription",         "embedded (on Object)",
        "hg:Inscription",                                      "NEW",
        "Stone/metal/manuscript inscriptions on temples and artifacts."),
    ("Title",                "crm:E35_Title",               "embedded (on every record)",
        "hg:Title",                                            "NEW",     "Titled name of a work."),

    # ---- Identifier / Name -------------------------------------------------------------
    ("Identifier",           "crm:E42_Identifier",          "embedded (on every record)",
        "hg:Identifier",                                       "NEW",     "Catalogue numbers, DANAM IDs, DOIs."),
    ("Name",                 "crm:E33_E41_Linguistic_Appellation","embedded (on every record)",
        "hg:Name",                                             "NEW",
        "Multilingual names. Linked Art's 'Name' alias points to the multi-instantiated E33_E41 class."),

    # ---- Dimension / Right -------------------------------------------------------------
    ("Dimension",            "crm:E54_Dimension",           "embedded (on Object)",
        "hg:Dimension",                                        "NEW",     "Height / width / depth / weight values."),
    ("Right",                "crm:E30_Right",               "embedded",
        "hg:Right",                                            "NEW",     "Access / IP rights on photographs and datasets."),

    # ---- July 2026 gap audit — previously UNMAPPED (V1 risk at full scale) --------------
    ("Payment",              "la:Payment (genuine la:)",    "embedded (in provenance)",
        "hg:Payment",                                          "NEW",
        "One of the six missing genuine la: classes; carries paid_amount/paid_from/paid_to."),
    ("Transfer",             "la:Transfer (genuine la:)",   "embedded (in provenance)",
        "hg:Transfer",                                         "NEW",     "Transfer without title/custody assertion."),
    ("Addition",             "la:Addition (genuine la:)",   "embedded (on Set)",
        "hg:SetAddition",                                      "NEW",     "Accession into a la:Set."),
    ("Removal",              "la:Removal (genuine la:)",    "embedded (on Set)",
        "hg:SetRemoval",                                       "NEW",     "Deaccession from a la:Set."),
    ("RightAcquisition",     "la:RightAcquisition (genuine la:)", "embedded (in provenance)",
        "hg:RightAcquisition",                                 "NEW",     "Acquisition of a Right."),
    ("DigitalService",       "la:DigitalService (genuine la:)", "embedded (on DigitalObject)",
        "hg:DigitalService",                                   "NEW",
        "IIIF services — present on virtually every LUX digital record; highest-volume former gap."),
    ("Purchase",             "crm:E96_Purchase",            "embedded (in provenance)",
        "hg:Purchase",                                         "NEW",     "E96 ⊏ E8; museum purchases."),
    ("Joining",              "crm:E85_Joining",             "embedded (on Group/Person)",
        "hg:Joining",                                          "NEW",     "Group membership joins."),
    ("Leaving",              "crm:E86_Leaving",             "embedded (on Group/Person)",
        "hg:Leaving",                                          "NEW",     "Group membership departures."),
    ("TypeCreation",         "crm:E83_Type_Creation",       "embedded (on Concept)",
        "hg:TypeCreation",                                     "NEW",     "E83 ⊏ E65."),
    ("IdentifierAssignment", "crm:E15_Identifier_Assignment","embedded",
        "hg:IdentifierAssignment",                             "NEW",     "E15 ⊏ E13."),
    ("TypeAssignment",       "crm:E17_Type_Assignment",     "embedded",
        "hg:TypeAssignment",                                   "NEW",     "E17 ⊏ E13."),
    ("PartAddition",         "crm:E79_Part_Addition",       "embedded (on Object)",
        "hg:PartAddition",                                     "NEW",     "E79 ⊏ E11."),
    ("PartRemoval",          "crm:E80_Part_Removal",        "embedded (on Object)",
        "hg:PartRemoval",                                      "NEW",     "E80 ⊏ E11."),
    ("Transformation",       "crm:E81_Transformation",      "embedded",
        "hg:Transformation",                                   "NEW",     "E81 ⊏ E63 ∧ E64."),
    ("Creation",             "crm:E65_Creation",            "embedded (on Work)",
        "hg:Creation",                                         "NEW",
        "Generic creation events now land on hg:Creation (OralHistoryInterview stays the HG-native subclass)."),
    ("BiologicalObject",     "crm:E20_Biological_Object",   "/data/object/ (Peabody subset)",
        "hg:BiologicalObject",                                 "NEW",     "Yale Peabody natural-history specimens."),
    ("PhysicalFeature",      "crm:E26_Physical_Feature",    "embedded",
        "hg:PhysicalFeature",                                  "NEW",     "Internal parent of ArchitecturalElement and Site."),
    ("Site",                 "crm:E27_Site",                "embedded",
        "hg:Site",                                             "NEW",     "E27 ⊏ E26; physical thing, not Place."),
    ("Mark",                 "crm:E37_Mark",                "embedded (on Object)",
        "hg:Mark",                                             "NEW",     "E37 ⊏ E36; hallmarks/stamps."),
    ("AuthorityDocument",    "crm:E32_Authority_Document",  "embedded (on Concept)",
        "hg:AuthorityDocument",                                "NEW",     "E32 ⊏ E31; vocabulary sources."),
    ("ProductType",          "crm:E99_Product_Type",        "embedded (rare)",
        "hg:ProductType",                                      "NEW",     "E99 ⊏ E55."),
    ("Presence",             "crm:E93_Presence",            "embedded (rare)",
        "hg:Presence",                                         "NEW",     "Pragmatic parent hg:Period; flagged for review."),
    ("Appellation",          "crm:E41_Appellation",         "embedded (on every record)",
        "hg:Appellation",                                      "NEW",     "Super of Identifier and Name; generic E41 instances land here."),
]

NOTES = [
    "Context",
    "  This workbook fills the column requested by Tek Raj on 8.04.2026 ('which of our class maps to the one from LUX?')",
    "  AND closes the broader requirement: every LUX class must have a HeritageGraph migration target so that",
    "  the LUX dataset can be ingested losslessly. LUX is the master data source; HG is the receiver.",
    "",
    "Critical convention (verified May 2026 against linked.art/ns/v1/linked-art.json)",
    "  LUX records use SHORT NAMES like 'HumanMadeObject' / 'Person' / 'Activity' in their @type fields.",
    "  Those short names expand to crm: / dig: / sci: URIs after JSON-LD parsing — NOT to la: URIs.",
    "  Only seven classes are genuinely under the la: namespace:",
    "      Set, Transfer, Payment, Addition, Removal, RightAcquisition, DigitalService.",
    "  The 'URI in LUX data' column shows the ACTUAL URI that appears in LUX data after parsing.",
    "",
    "Mapping_Type values",
    "  identity (direct URI reuse)          -> HeritageGraph uses the CRM class/property itself; no hg: term, no axiom.",
    "  equivalentProperty                   -> identical semantics (owl:equivalentProperty; one case, destructionEvent ≡ crm:P13i).",
    "                                          HeritageGraph 1.1.0 states no owl:equivalentClass to external classes.",
    "  subClassOf / subPropertyOf            -> HG class is more specific; rdfs:subClassOf to the CRM class.",
    "  closeMatch                            -> not strictly equivalent but semantically close; use skos:closeMatch.",
    "  broadMatch                            -> HG class is BROADER than the CRM target; use skos:broadMatch.",
    "  relatedMatch / seeAlso                -> related but not hierarchical; skos:relatedMatch / rdfs:seeAlso.",
    "  deprecated                            -> deprecated term (owl:deprecated); not mapped anew.",
    "  dropped / removed in v1.0.0           -> mapping or term no longer present.",
    "  none (v1.0.0 uses ...)                -> the core's slot is itself the external property named.",
    "  no_direct_match                       -> no usable LUX/CRM class; keep HG-only, document rationale.",
    "",
    "Property names",
    "  Property rows use the LinkML slot names (snake_case); the IRIs in the TTL are camelCase (e.g. was_documented_by -> hg:documentedBy).",
    "",
    "Special-case mappings",
    "  Encounter        -> sci:S19_Encounter_Event  (CRMsci, NOT crm:E87 Curation Activity)",
    "  CurationActivity -> crm:E87_Curation_Activity",
    "  DigitalObject    -> dig:D1_Digital_Object   (older CRMdig address in LUX; the core uses crmdig:)",
    "  Set              -> la:Set                  (one of the seven genuine la: classes; closeMatch crm:E78)",
    "  Name             -> crm:E33_E41_Linguistic_Appellation  (multi-instantiated CRM class)",
    "  LegalObject      -> crm:E72_Legal_Object    (HG previously called this LegalConcept which is not a LA class)",
    "  ProvenanceActivity -> crm:E7_Activity classified_as 'Provenance'  (NOT a separate la: class)",
    "",
    "What's already in HeritageGraph.ttl",
    "  HeritageGraph 1.1.0 reuses 15 CIDOC-CRM classes directly (Person, HumanMadeObject, Actor, Place, TimeSpan,",
    "  Material, Production, Destruction, TransferOfCustody, ConditionAssessment, ConditionState, Technique, Group,",
    "  Death, GenericActivity) and aligns its own classes by rdfs:subClassOf or skos:* mappings.",
    "  The module states no owl:equivalentClass and no axioms on external terms, and defines 59 classes",
    "  (3 of them, hg:Group, hg:Death and hg:Activity, deprecated in 1.1.0) and 33 object properties (rdfs:isDefinedBy the module).",
    "",
    "How to apply the alignment",
    "  1) Append heritagegraph-lux-alignment.ttl to HeritageGraph.ttl (or owl:imports).",
    "  2) Validate with rapper or rdflib: rapper -i turtle HeritageGraph.ttl alignment.ttl",
    "  3) Run the CONSTRUCT queries in lux_to_hg_migration.sparql.",
    "  4) Run the sanity-check query — should return zero rows if every LUX class has a HG target.",
    "",
    "July 2026 gap audit (alignment §5)",
    "  Closed two gap families found after the pilot run:",
    "  (a) Unmapped LUX classes — six genuine la: classes (Payment, Transfer, Addition, Removal,",
    "      RightAcquisition, DigitalService) plus E96/E85/E86/E20/E37/E26/E27/E32/E15/E17/E79/E80/E81/E93/E99/E41.",
    "  (b) Taxonomy orphans — 20 Section-3 classes had object-property edges but no HG-internal",
    "      subClassOf parent; re-parented with CRM-consistent internal edges (see alignment §5.4).",
    "  Deliberate documented HG roots: Period, Concept, Dimension, LegalObject, Appellation.",
    "  (Since 1.1.0 the activity tops sit directly under crm:E7_Activity, the core's GenericActivity.)",
    "  Abstract CRM supers (E1, E2, E18, E19, E24, E70, E71, E77, E90, E92) remain deliberately",
    "  unmapped — LUX never uses them as @type on instances.",
]


def add_table(ws, header, rows, col_widths):
    bold = Font(name="Arial", size=11, bold=True, color="FFFFFF")
    head_fill = PatternFill("solid", start_color="305496")
    body = Font(name="Arial", size=10)
    thin = Side(style="thin", color="BFBFBF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    align_wrap = Alignment(vertical="top", wrap_text=True)

    ws.append(header)
    for c in range(1, len(header) + 1):
        cell = ws.cell(row=1, column=c)
        cell.font = bold
        cell.fill = head_fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border

    for row in rows:
        ws.append(row)

    last_row = ws.max_row
    for r in range(2, last_row + 1):
        for c in range(1, len(header) + 1):
            cell = ws.cell(row=r, column=c)
            cell.font = body
            cell.alignment = align_wrap
            cell.border = border
            if r % 2 == 0:
                cell.fill = PatternFill("solid", start_color="F2F2F2")

    for i, w in enumerate(col_widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w

    ws.freeze_panes = "A2"
    ws.row_dimensions[1].height = 32


def main():
    wb = Workbook()

    ws1 = wb.active
    ws1.title = "Class Mapping"
    add_table(
        ws1,
        ["HeritageGraph Class", "HG Parent", "LUX alias (JSON-LD)", "URI in LUX data", "Mapping Type", "Notes"],
        CLASS_ROWS,
        col_widths=[28, 24, 24, 38, 18, 60],
    )

    ws2 = wb.create_sheet("Property Mapping")
    add_table(
        ws2,
        ["HeritageGraph Property", "HG Range", "LUX alias (JSON-LD)", "URI in LUX data", "Mapping Type", "Notes"],
        PROP_ROWS,
        col_widths=[28, 22, 30, 40, 18, 60],
    )

    ws3 = wb.create_sheet("HG New Classes")
    add_table(
        ws3,
        ["Suggested HG Class", "LUX alias", "URI in LUX data", "Why HG should add it (migration rationale)"],
        MISSING_ROWS,
        col_widths=[26, 26, 40, 75],
    )

    ws4 = wb.create_sheet("LUX → HG Coverage")
    add_table(
        ws4,
        ["LUX alias", "URI in LUX data", "LUX endpoint", "HG target", "HG status", "Migration notes"],
        LUX_COVERAGE,
        col_widths=[24, 38, 32, 30, 18, 60],
    )
    status_col = 5
    fills = {
        "EXISTING":             PatternFill("solid", start_color="C6EFCE"),
        "EXISTING (re-rooted)": PatternFill("solid", start_color="C6EFCE"),
        "NEW":                  PatternFill("solid", start_color="FFEB9C"),
        "PARENT-ONLY":          PatternFill("solid", start_color="FCD5B4"),
    }
    for r in range(2, ws4.max_row + 1):
        v = ws4.cell(row=r, column=status_col).value
        if v in fills:
            ws4.cell(row=r, column=status_col).fill = fills[v]

    ws_n = wb.create_sheet("Notes")
    ws_n.column_dimensions["A"].width = 110
    body = Font(name="Arial", size=11)
    bold = Font(name="Arial", size=12, bold=True)
    for i, line in enumerate(NOTES, start=1):
        c = ws_n.cell(row=i, column=1, value=line)
        is_heading = (line and not line.startswith(" ") and not line.endswith("."))
        c.font = bold if is_heading else body
        c.alignment = Alignment(wrap_text=True, vertical="top")

    wb.save(OUT_XLSX)
    print(f"Wrote {OUT_XLSX}")
    print(f"Sheets: Class Mapping ({len(CLASS_ROWS)}) | Property Mapping ({len(PROP_ROWS)}) | "
          f"HG New Classes ({len(MISSING_ROWS)}) | LUX → HG Coverage ({len(LUX_COVERAGE)}) | Notes")


if __name__ == "__main__":
    main()
