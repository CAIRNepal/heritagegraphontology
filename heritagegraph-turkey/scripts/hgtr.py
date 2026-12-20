"""Shared helpers for mapping Turkish heritage sources to HeritageGraph RDF.

IRIs (TR = `namespaces.data` in sources.yaml; HGTR_DATA overrides it)
  <TR><source>/<local-id>                    records of one source
  <TR>place/<il>[/<ilce>[/<mahalle>]]        administrative places
  <TR>source/<source>/<date>/<file>          harvested files (DataSource)

Named graphs (GRAPH = `namespaces.graphs`; HGTR_GRAPHS overrides it)
  <GRAPH><source>     one per source
  <GRAPH>places       shared administrative places
  <GRAPH>links        cross-source identity links

No blank nodes are minted: every node has an IRI, so graphs can be merged, diffed and re-loaded.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import pathlib
import re
import unicodedata

import yaml
from rdflib import Literal, URIRef
from rdflib.namespace import OWL, RDF, RDFS, SKOS, XSD, DCTERMS

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "rdf"

HG = "https://w3id.org/heritagegraph/"  # the ontology's namespace (2.0.0 on): fixed
_NS = yaml.safe_load((ROOT / "sources.yaml").read_text())["namespaces"]
TR = os.environ.get("HGTR_DATA", _NS["data"])        # the graph's own data IRIs: movable
GRAPH = os.environ.get("HGTR_GRAPHS", _NS["graphs"])
assert TR.endswith("/") and GRAPH.endswith("/"), "namespaces in sources.yaml must end with /"
CRM = "http://www.cidoc-crm.org/cidoc-crm/"
PROV = "http://www.w3.org/ns/prov#"
GEO = "http://www.opengis.net/ont/geosparql#"
SCHEMA = "http://schema.org/"
WD = "http://www.wikidata.org/entity/"


def U(x: str) -> URIRef:
    return URIRef(x)


def hg(x: str) -> URIRef:
    return URIRef(HG + x)


def crm(x: str) -> URIRef:
    return URIRef(CRM + x)


# Classes and properties used (all from HeritageGraph 2.0.0 or CIDOC-CRM, which HG reuses directly)
C_STRUCT = hg("ArchitecturalStructure")
C_RELIG = hg("ReligiousStructure")
C_WATER = hg("WaterStructure")
C_HMO = crm("E22_Human-Made_Object")
C_PLACE = crm("E53_Place")
C_GROUP = crm("E74_Group")
C_PERSON = crm("E21_Person")
C_ACTOR = crm("E39_Actor")
C_PROD = crm("E12_Production")
C_ACTIVITY = crm("E7_Activity")
C_TSPAN = crm("E52_Time-Span")
C_PERIOD = crm("E4_Period")
C_TYPE = crm("E55_Type")
C_STYPE = hg("StructureType")
C_IDENT = crm("E42_Identifier")
C_SOURCE = hg("DataSource")
C_DOCACT = hg("DocumentationActivity")
C_DESTR = crm("E6_Destruction")
C_MATERIAL = crm("E57_Material")
C_RELTRAD = hg("ReligiousTradition")
C_PRODUCT_TYPE = crm("E99_Product_Type")
C_COND_ASSESS = crm("E14_Condition_Assessment")
C_COND_STATE = crm("E3_Condition_State")
C_FIELD_SURVEY = hg("FieldSurveyDataset")

P_NOTE = crm("P3_has_note")
P_TYPE = crm("P2_has_type")
P_ID = crm("P1_is_identified_by")
P_LOC = crm("P55_has_current_location")
P_WKT = crm("P168_place_is_defined_by")
P_FALLS = crm("P89_falls_within")
P_PRODBY = crm("P108i_was_produced_by")
P_PRODUCED = crm("P108_has_produced")
P_BY = crm("P14_carried_out_by")
P_COMM = hg("commissionedBy")
P_TS = crm("P4_has_time-span")
P_AT = crm("P7_took_place_at")
P_WITHIN_PERIOD = crm("P10_falls_within")
P_BEGIN = crm("P82a_begin_of_the_begin")
P_END = crm("P82b_end_of_the_end")
P_RECORDED = hg("recordedDate")
P_PREC = hg("datePrecision")
P_STYPE = hg("structureType")
P_SOURCE = hg("mentionedInSource")
P_DOCBY = hg("documentedBy")
P_EXIST = hg("existenceStatus")
P_DESTR = hg("destructionEvent")
P_DESTROYED = crm("P13_destroyed")
P_PLACETYPE = hg("placeType")
P_BROADER = crm("P127_has_broader_term")
P_KEEPER = crm("P50_has_current_keeper")
P_RESIDENCE = crm("P74_has_current_or_former_residence")
P_DEPICTS = crm("P62_depicts")
P_PART = crm("P46i_forms_part_of")
P_MATERIAL = crm("P45_consists_of")
P_RELTRAD = hg("hasReligiousTradition")
P_SRCURL = hg("sourceUrl")
P_PUBLISHER = hg("sourcePublisher")
P_PID = hg("persistentIdentifier")
P_PIDTYPE = hg("identifierScheme")
P_RESTYPE = hg("resourceType")
P_LANG = U(SCHEMA + "inLanguage")
P_IMAGE = U(SCHEMA + "image")
P_GENAT = U(PROV + "generatedAtTime")
P_DERIVED = U(PROV + "wasDerivedFrom")
P_LICENSE = DCTERMS.license
P_RIGHTS = DCTERMS.rights
P_IDENT = DCTERMS.identifier

P_CALENDAR = hg("calendarSystem")
P_ASSESSED = crm("P34i_was_assessed_by")
P_IDENTIFIED = crm("P35_has_identified")
P_CONDTYPE = hg("hasConditionType")
C_CALENDAR = hg("CalendarSystem")
# Calendars in which Turkish sources write dates (hg:CalendarSystem individuals, defined in the places graph).
CALENDARS = {
    "gregorian": (URIRef(TR + "calendar/gregorian"), "Miladi takvim (Gregoryen)", 0,
                  "Dates written as Common Era years."),
    "julian": (URIRef(TR + "calendar/julian"), "Jülyen takvim", 0,
               "Julian calendar (Wikidata calendar model Q1985786); year numbers as in the Common Era."),
    "hijri": (URIRef(TR + "calendar/hijri"), "Hicri takvim", None,
              "Islamic lunar calendar counted from 622 CE; a Hijri year is about 11 days shorter than a solar year, "
              "so there is no fixed year offset."),
    "rumi": (URIRef(TR + "calendar/rumi"), "Rumi takvim", -584,
             "Ottoman fiscal (Julian-based) calendar used 1840-1926; Rumi year + 584 = Gregorian year (from 1 March); hg:yearOffsetFromGregorian is the calendar year minus the Gregorian year."),
}
COND = {k: hg(f"ConditionType#{k}") for k in ("Good", "Damaged", "Ruined", "Restored")}
EXIST = {k: hg(f"ExistenceStatus#{k}") for k in ("Extant", "PartiallyExtant", "Destroyed", "Lost", "Unknown")}
PREC = {k: hg(f"DatePrecision#{k}") for k in ("Exact", "Year", "Month", "Decade", "Century", "Circa")}

_TR_FOLD = str.maketrans({"ı": "i", "İ": "i", "ş": "s", "Ş": "s", "ğ": "g", "Ğ": "g", "ü": "u", "Ü": "u",
                          "ö": "o", "Ö": "o", "ç": "c", "Ç": "c", "â": "a", "î": "i", "û": "u", "Â": "a",
                          "Î": "i", "Û": "u"})


def tr_lower(s: str) -> str:
    return s.replace("I", "ı").replace("İ", "i").lower()


def slug(s: str, maxlen: int = 80) -> str:
    s = tr_lower(str(s).strip()).translate(_TR_FOLD)
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    if len(s) > maxlen:
        s = s[:maxlen].rstrip("-") + "-" + hashlib.sha1(s.encode()).hexdigest()[:6]
    return s or "x"


def clean(v) -> str | None:
    if v is None:
        return None
    s = re.sub(r"\s+", " ", str(v).replace("\xa0", " ")).strip()
    return s if s and s.lower() not in {"null", "none", "nan", "-", "--"} else None


def strip_html(s: str | None) -> str | None:
    if not s:
        return s
    import html
    s = re.sub(r"<br\s*/?>|</p>", "\n", s)
    s = re.sub(r"<[^>]+>", "", s)
    return clean(html.unescape(s).replace("\n", " "))


def latest_run(source_id: str) -> pathlib.Path:
    runs = sorted(p for p in (RAW / source_id).iterdir() if p.is_dir())
    if not runs:
        raise FileNotFoundError(f"no harvest for {source_id}")
    return runs[-1]


# ------------------------------------------------------------------------------------ output
_ESC = str.maketrans({"\\": "\\\\", '"': '\\"', "\n": "\\n", "\r": "\\r"})


def nt(o) -> str:
    """N-Triples form of a term. rdflib's n3() writes multi-line literals Turtle-style (\"\"\"...\"\"\"),
    which N-Quads does not allow; literals are escaped here instead, so every quad stays on one line."""
    if not isinstance(o, Literal):
        return o.n3()
    q = '"' + str(o).translate(_ESC) + '"'
    if o.language:
        return f"{q}@{o.language}"
    if o.datatype and str(o.datatype) != str(XSD.string):
        return f"{q}^^<{o.datatype}>"
    return q


class Out:
    """Collects triples of one named graph and writes them as gzipped N-Quads."""

    def __init__(self, name: str):
        self.name = name
        self.g = URIRef(GRAPH + name)
        self.lines: set[str] = set()
        self.typed: dict[str, int] = {}
        self._labelled: dict[tuple, str] = {}

    def add(self, s, p, o):
        if o is None or s is None:
            return
        if isinstance(o, str) and not isinstance(o, (URIRef, Literal)):
            o = Literal(o)
        self.lines.add(f"{s.n3()} {p.n3()} {nt(o)} {self.g.n3()} .")
        if p == RDF.type:
            self.typed[str(o)] = self.typed.get(str(o), 0) + 1

    def a(self, s, cls):
        self.add(s, RDF.type, cls)

    def label(self, s, text, lang="tr"):
        """One rdfs:label per language (HG's shape is uniqueLang); later variants become skos:altLabel."""
        t = clean(text)
        if not t:
            return
        lit = Literal(t, lang=lang) if lang else Literal(t)
        key = (str(s), lang)
        if key not in self._labelled:
            self._labelled[key] = t
            self.add(s, RDFS.label, lit)
        elif self._labelled[key] != t:
            self.add(s, SKOS.altLabel, lit)

    def note(self, s, text, lang="tr"):
        t = clean(text)
        if t:
            self.add(s, P_NOTE, Literal(t, lang=lang) if lang else Literal(t))

    def ident(self, s):
        self.add(s, P_IDENT, Literal(str(s), datatype=XSD.anyURI))

    def write(self) -> pathlib.Path:
        OUT.mkdir(parents=True, exist_ok=True)
        p = OUT / f"{self.name}.nq.gz"
        with gzip.open(p, "wt", encoding="utf-8") as fh:
            for line in sorted(self.lines):
                fh.write(line + "\n")
        return p


# ------------------------------------------------------------------------------------ provenance
LICENSES: dict[str, str] = {}


_CFG = yaml.safe_load((ROOT / "sources.yaml").read_text())


def describe_graph(out: Out, title: str, srcs: list[dict] = (), run: str | None = None) -> None:
    """Statements about the named graph itself, inside it: title, the licence it is released under, and the
    sources it is derived from. Per-record licences stay on each record's hg:DataSource."""
    g = out.g
    lic = next((s["graph_license"] for s in srcs if s.get("graph_license")), None) or _CFG["release"]["license"]
    out.add(g, DCTERMS.title, Literal(title, lang="en"))
    out.add(g, DCTERMS.license, U(lic["url"]))
    out.add(g, DCTERMS.rights, Literal(lic["name"]))
    out.add(g, DCTERMS.publisher, Literal("CAIR-Nepal HeritageGraph"))
    for s in srcs:
        if s.get("landing"):
            out.add(g, DCTERMS.source, U(s["landing"]))
        if s.get("license", {}).get("name"):
            out.add(g, DCTERMS.rights, Literal(f"Source {s['id']}: {s['license']['name']}"))
    if run:
        out.add(g, DCTERMS.created, Literal(run, datatype=XSD.date))


def datasource(out: Out, src: dict, run: pathlib.Path, file_rel: str) -> URIRef:
    """A hg:DataSource node for one harvested file, carrying URL, checksum, licence and date."""
    man = json.loads((run / "manifest.json").read_text())
    entry = next((f for f in man["files"] if f["file"] == file_rel), None)
    iri = U(f"{TR}source/{src['id']}/{run.name}/{slug(file_rel, 120)}")
    # `source_class: FieldSurveyDataset` in sources.yaml for an inventory recorded in the field
    out.a(iri, hg(src["source_class"]) if src.get("source_class") else C_SOURCE)
    out.ident(iri)
    out.label(iri, f"{src['title']} — {file_rel} ({run.name})", lang=None)
    pub = U(f"{TR}agent/{slug(src['publisher'])}")
    out.a(pub, C_GROUP)
    out.label(pub, src["publisher"], lang=None)
    out.add(iri, P_PUBLISHER, pub)
    out.add(iri, P_RESTYPE, Literal("Dataset"))
    lic = src.get("license") or {}
    if lic.get("url"):
        out.add(iri, P_LICENSE, U(lic["url"]))
    if lic.get("name"):
        out.add(iri, P_RIGHTS, Literal(lic["name"]))
    if src.get("landing"):
        out.add(iri, RDFS.seeAlso, U(src["landing"]))
    if entry:
        out.add(iri, P_SRCURL, Literal(entry["url"]))
        out.add(iri, P_PID, Literal("sha256:" + entry["sha256"]))
        out.add(iri, P_PIDTYPE, Literal("SHA-256 of the harvested file"))
        out.add(iri, P_GENAT, Literal(entry["retrieved_at"].replace("+00:00", "Z"), datatype=XSD.dateTime))
        out.note(iri, f"Raw file kept at data/raw/{src['id']}/{run.name}/{file_rel}", lang=None)
    return iri


def identifier(out: Out, thing: URIRef, value: str, scheme: str, scheme_label: str):
    """crm:P1 identifier node (an IRI, never a blank node) typed by its scheme."""
    i = U(f"{thing}/id/{slug(scheme)}")
    out.add(thing, P_ID, i)
    out.a(i, C_IDENT)
    out.add(i, RDFS.label, Literal(str(value)))
    t = U(f"{TR}idtype/{slug(scheme)}")
    out.add(i, P_TYPE, t)
    out.a(t, C_TYPE)
    out.label(t, scheme_label, lang="en")
    return i


def type_node(out: Out, scheme: str, value: str, cls=C_TYPE, lang="tr", broader: URIRef | None = None) -> URIRef:
    t = U(f"{TR}type/{slug(scheme)}/{slug(value)}")
    out.a(t, cls)
    out.label(t, value, lang=lang)
    if broader is not None:
        out.add(t, P_BROADER, broader)
    return t


# ------------------------------------------------------------------------------------ places
class Places:
    """Administrative places shared by all sources: il / ilçe / mahalle."""

    def __init__(self):
        self.labels: dict[str, set[str]] = {}
        self.parent: dict[str, str] = {}
        self.kind: dict[str, str] = {}

    def get(self, il: str | None, ilce: str | None = None, mahalle: str | None = None) -> URIRef | None:
        il, ilce, mahalle = clean(il), clean(ilce), clean(mahalle)
        if not il:
            return None
        path, prev = [], None
        for level, name in (("il", il), ("ilçe", ilce), ("mahalle", mahalle)):
            if not name:
                break
            path.append(slug(name))
            iri = f"{TR}place/" + "/".join(path)
            self.labels.setdefault(iri, set()).add(name)
            self.kind[iri] = level
            if prev:
                self.parent[iri] = prev
            prev = iri
        return U(prev)

    @staticmethod
    def best(labels: set[str]) -> str:
        # Prefer a label that is not all upper case and carries Turkish letters.
        return sorted(labels, key=lambda s: (s.isupper(), -sum(c in "çğıöşüÇĞİÖŞÜ" for c in s), s))[0]

    def write(self) -> Out:
        out = Out("places")
        kind_label = {"il": "il (province)", "ilçe": "ilçe (district)", "mahalle": "mahalle / köy (neighbourhood)"}
        for iri, labels in self.labels.items():
            s = U(iri)
            out.a(s, C_PLACE)
            out.ident(s)
            out.label(s, self.best(labels))
            for alt in labels - {self.best(labels)}:
                out.add(s, SKOS.altLabel, Literal(alt, lang="tr"))
            out.add(s, P_PLACETYPE, Literal(kind_label[self.kind[iri]]))
            if iri in self.parent:
                out.add(s, P_FALLS, U(self.parent[iri]))
            else:
                out.add(s, P_FALLS, U(f"{TR}place"))
        tr = U(f"{TR}place")
        out.a(tr, C_PLACE)
        out.ident(tr)
        out.label(tr, "Türkiye")
        out.add(tr, P_PLACETYPE, Literal("country"))
        out.add(tr, OWL.sameAs, U(WD + "Q43"))
        for iri, label, offset, note in CALENDARS.values():
            out.a(iri, C_CALENDAR)
            out.ident(iri)
            out.label(iri, label)
            out.note(iri, note, lang="en")
            if offset is not None:
                out.add(iri, hg("yearOffsetFromGregorian"), Literal(offset))
        return out


def wkt(lat, lon) -> Literal | None:
    """GeoSPARQL WKT point (lon lat order) for coordinates inside Türkiye's bounding box, else None."""
    try:
        la, lo = float(str(lat).replace(",", ".")), float(str(lon).replace(",", "."))
    except (TypeError, ValueError):
        return None
    if not (35.0 <= la <= 42.5 and 25.0 <= lo <= 45.5):
        return None
    return Literal(f"POINT({lo:.7f} {la:.7f})", datatype=U(GEO + "wktLiteral"))


def make_point(out: Out, iri: URIRef, lat, lon, within: URIRef | None, label: str | None = None) -> URIRef | None:
    """A place node at `iri` for a pair of coordinates, inside its admin place; `within` if no coordinates."""
    w = wkt(lat, lon)
    if w is None:
        return within
    out.a(iri, C_PLACE)
    out.ident(iri)
    if label:
        out.label(iri, label)
    out.add(iri, P_WKT, w)
    if within is not None:
        out.add(iri, P_FALLS, within)
    return iri


def point_place(out: Out, owner: URIRef, lat, lon, within: URIRef | None, label: str | None = None) -> URIRef | None:
    """crm:P55 current location of a physical thing: its own point place, or the admin place."""
    p = make_point(out, U(f"{owner}/place"), lat, lon, within, label)
    out.add(owner, P_LOC, p)
    return p


# ------------------------------------------------------------------------------------ dates
def _dt(year: int, end: bool = False) -> Literal | None:
    if year < 1 or year > 2100:
        return None
    return Literal(f"{year:04d}-12-31T23:59:59" if end else f"{year:04d}-01-01T00:00:00", datatype=XSD.dateTime)


_CENT = re.compile(r"(\d{1,2})\s*\.?\s*YY\.?\s*(İN|IN)?\s*(SONU|BAŞI|ORTASI|ORTALARI|İLK YARISI|İKİNCİ YARISI|SON ÇEYREĞİ|İLK ÇEYREĞİ)?")


def _century(c: int, mod: str | None) -> tuple[int, int]:
    s, e = (c - 1) * 100 + 1, c * 100
    return {None: (s, e), "BAŞI": (s, s + 32), "SONU": (e - 32, e), "ORTASI": (s + 33, s + 66),
            "ORTALARI": (s + 33, s + 66), "İLK YARISI": (s, s + 49), "İKİNCİ YARISI": (s + 50, e),
            "İLK ÇEYREĞİ": (s, s + 24), "SON ÇEYREĞİ": (e - 24, e)}[mod]


def parse_tr_date(text: str | None):
    """Turkish free-text dating -> (earliest_year|None, latest_year|None, precision) or None.

    Handles '19. YY SONU - 20. YY BAŞI', '16. YÜZYIL', '20. YÜZYILIN İLK YARISI', '1550-1557',
    '1609-1617 (H. 1018-1025)', 'H. 1245 (1829-1830)', '1905 ÖNCESİ', '1927 YILINDAN SONRA', '1890'.
    Anything else (unknown, BCE, regnal, ...) returns None and only the text is recorded.
    """
    if not text:
        return None
    t = text.replace("i", "İ").replace("ı", "I").upper()
    t = re.sub(r"Y\s*\.\s*Y\s*\.?", "YY", t)
    t = re.sub(r"YÜZYIL(IN)?", lambda m: "YY" + ("İN" if m.group(1) else ""), t)
    t = re.sub(r"\s+", " ", t).strip()
    if re.search(r"M\.?\s*Ö|BİLİNMİYOR|BELİRSİZ|\?", t):
        return None
    # Gregorian part of a Hijri pair
    m = re.match(r"^H\.?\s*\d{3,4}(?:\s*-\s*\d{3,4})?\s*\((.+)\)$", t)
    if m:
        t = m.group(1).strip()
    t = re.sub(r"\(\s*H\.?.*?\)", "", t).strip()
    cents = _CENT.findall(t)
    if cents:
        spans = [_century(int(c), mod or None) for c, _, mod in cents if 1 <= int(c) <= 21]
        if not spans:
            return None
        return min(s for s, _ in spans), max(e for _, e in spans), "Century"
    m = re.match(r"^(\d{3,4})\s*(?:-|–|/)\s*(\d{2,4})(?:\s*YILLARI ARASI(?:NDA)?)?$", t)
    if m:
        a, b = int(m.group(1)), m.group(2)
        b = int(b) if len(b) >= 3 else int(str(a)[: 4 - len(b)] + b)
        if 300 <= a <= b <= 2030:
            return a, b, "Year"
        return None
    m = re.match(r"^(\d{3,4})\s*(?:YILINDAN|YILI)?\s*(ÖNCESİ|ÖNCE)$", t)
    if m and 300 <= int(m.group(1)) <= 2030:
        return None, int(m.group(1)), "Year"
    m = re.match(r"^(\d{3,4})\s*(?:YILINDAN|YILI)?\s*(SONRASI|SONRA)$", t)
    if m and 300 <= int(m.group(1)) <= 2030:
        return int(m.group(1)), None, "Year"
    m = re.match(r"^(?:CA\.?\s*|YAKLAŞIK\s*)?(\d{3,4})(?:\s*YILI)?$", t)
    if m and 300 <= int(m.group(1)) <= 2030:
        y = int(m.group(1))
        return y, y, "Circa" if re.match(r"^(CA|YAKLAŞIK)", t) else "Year"
    return None


def timespan(out: Out, iri: URIRef, text: str | None, parsed=None, calendar: str | None = None) -> URIRef | None:
    """crm:E52 time-span with the source text kept in hg:recordedDate and Gregorian bounds when known."""
    text = clean(text)
    parsed = parsed if parsed is not None else parse_tr_date(text)
    if not text and not parsed:
        return None
    out.a(iri, C_TSPAN)
    out.ident(iri)
    if text:
        out.add(iri, P_RECORDED, Literal(text))
        cal = calendar or ("hijri" if re.match(r"^\s*H\s*\.", text.upper()) else "gregorian")
        out.add(iri, P_CALENDAR, CALENDARS[cal][0])
    if parsed:
        a, b, prec = parsed
        if a is not None:
            out.add(iri, P_BEGIN, _dt(a))
        if b is not None:
            out.add(iri, P_END, _dt(b, end=True))
        out.add(iri, P_PREC, PREC[prec])
    return iri


def wd_time(v: dict):
    """Wikidata time value -> (earliest, latest, precision) in years, or None."""
    m = re.match(r"^([+-])(\d+)-", v.get("time", ""))
    if not m or m.group(1) == "-":
        return None
    y, p = int(m.group(2)), v.get("precision", 9)
    if y < 1:
        return None
    if p >= 9:
        return y, y, "Year" if p == 9 else ("Month" if p == 10 else "Exact")
    if p == 8:
        d = y - y % 10
        return d, d + 9, "Decade"
    if p == 7:
        c = (y - 1) // 100 + 1 if y % 100 else y // 100
        return (c - 1) * 100 + 1, c * 100, "Century"
    return None
