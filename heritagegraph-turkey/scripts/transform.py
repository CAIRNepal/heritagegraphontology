#!/usr/bin/env python3
"""Map the latest raw harvest of each source to HeritageGraph RDF (gzipped N-Quads, one graph per source).

    transform.py [source-id ...]      default: every source with a harvest

Reads only data/raw/<source>/<latest-date>/ and writes data/rdf/<graph>.nq.gz plus
data/rdf/stats.json. Records that a source holds but that are not heritage (hotels in the Gaziantep
tourism list, modern drinking fountains in Konya, aggregate statistics) are counted as skipped.
"""
from __future__ import annotations

import csv
import gzip
import io
import json
import re
import sys

import openpyxl
import yaml
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, RDFS, SKOS, XSD

import hgtr as H
from hgtr import U, Out

CFG = {s["id"]: s for s in yaml.safe_load((H.ROOT / "sources.yaml").read_text())["sources"]}
PLACES = H.Places()
STATS: dict[str, dict] = {}


def read_csv(path) -> list[dict]:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "cp1254"):
        try:
            txt = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    dl = csv.Sniffer().sniff(txt[:5000], delimiters=",;\t").delimiter
    return list(csv.DictReader(io.StringIO(txt), delimiter=dl))


def read_xlsx(path) -> list[dict]:
    ws = openpyxl.load_workbook(path, read_only=True, data_only=True).worksheets[0]
    hdr, rows = None, []
    for row in ws.iter_rows(values_only=True):
        if hdr is None:
            if sum(1 for x in row if x not in (None, "")) >= 2:
                hdr = [str(x).strip() if x is not None else f"c{i}" for i, x in enumerate(row)]
            continue
        if any(x not in (None, "") for x in row):
            rows.append(dict(zip(hdr, row)))
    return rows


def one(run, pattern):
    hits = sorted(run.glob(pattern))
    if not hits:
        raise FileNotFoundError(pattern)
    return hits[0]


def rel(run, path) -> str:
    return str(path.relative_to(run))


def structure_class(text: str):
    """Pick the HeritageGraph structure class from a Turkish type or name."""
    t = H.tr_lower(text or "")
    if re.search(r"cami|camii|mescit|mescid|kilise|sinagog|havra|türbe|tekke|zaviye|dergah|dergâh|"
                 r"manast|şapel|ayazma|kümbet|namazgah|cemevi|church|mosque", t):
        return H.C_RELIG
    if re.search(r"çeşme|sebil|sarnıç|su terazisi|su hazne|maksem|kemer|suyolu|su yolu|kuyu|bent|"
                 r"şadırvan|havuz|fountain|cistern|aqueduct", t):
        return H.C_WATER
    return H.C_STRUCT


def record(out: Out, iri: URIRef, cls, name, src_node, lang="tr"):
    out.a(iri, cls)
    out.ident(iri)
    out.label(iri, name or "(adsız kayıt)", lang=lang)
    out.add(iri, H.P_SOURCE, src_node)


def production(out: Out, thing: URIRef, date_text=None, builders=(), commissioners=(), period=None,
               parsed=None, forward=True, calendar=None):
    """crm:E12 production of `thing`. `forward` writes crm:P108 too, which HG's shape allows only for
    structures, iconographic objects and architectural elements."""
    builders = [b for b in builders if H.clean(b) and H.clean(b).upper() not in ("BİLİNMİYOR", "BILINMIYOR")]
    commissioners = [c for c in commissioners if H.clean(c) and H.clean(c).upper() not in ("BİLİNMİYOR", "BILINMIYOR")]
    has_date = H.clean(date_text) and H.clean(date_text).upper() not in ("BİLİNMİYOR",)
    if not (has_date or parsed or builders or commissioners or period):
        return None
    p = U(f"{thing}/production")
    out.a(p, H.C_PROD)
    out.ident(p)
    out.add(thing, H.P_PRODBY, p)
    if forward:
        out.add(p, H.P_PRODUCED, thing)
    if has_date or parsed:
        ts = H.timespan(out, U(f"{p}/timespan"), date_text if has_date else None, parsed, calendar)
        out.add(p, H.P_TS, ts)
    for b in builders:
        out.add(p, H.P_BY, person(out, b))
    for c in commissioners:
        out.add(p, H.P_COMM, person(out, c))
    if period:
        out.add(p, H.P_WITHIN_PERIOD, period_node(out, period))
    return p


def person(out: Out, name: str, lang="tr") -> URIRef:
    """Actors named in a source: kept as crm:E39 Actor (the sources do not say person or group)."""
    a = U(f"{H.TR}actor/{H.slug(name)}")
    out.a(a, H.C_ACTOR)
    out.ident(a)
    out.label(a, name, lang=lang)
    return a


def period_node(out: Out, name: str) -> URIRef:
    p = U(f"{H.TR}period/{H.slug(name)}")
    out.a(p, H.C_PERIOD)
    out.ident(p)
    out.label(p, name)
    return p


def stats(name, **kw):
    STATS.setdefault(name, {}).update(kw)


# =========================================================================================== İBB
def t_ibb_envanter():
    src, run = CFG["ibb-envanter"], H.latest_run("ibb-envanter")
    f = one(run, "*/*.csv")
    out = Out("ibb-envanter")
    ds = H.datasource(out, src, run, rel(run, f))
    seen: dict[str, int] = {}
    upper_nodes = {}
    for r in read_csv(f):
        r = {k: H.clean(v) for k, v in r.items()}
        no = r["inventory_number"]
        seen[no] = seen.get(no, 0) + 1
        local = no if seen[no] == 1 else f"{no}-{seen[no]}"
        s = U(f"{H.TR}ibb/{local}")
        name = r["monument_name"]
        typ, upper = r["monument_type"], r["monument_type_upper_group"]
        record(out, s, structure_class(f"{typ} {name}"), name, ds)
        H.identifier(out, s, no, "ibb-envanter-no", "İBB Kültür Varlıkları Envanteri inventory number")
        for alt in (r["other_names"] or "").split(","):
            if H.clean(alt):
                out.add(s, SKOS.altLabel, Literal(H.clean(alt), lang="tr"))
        if upper:
            if upper not in upper_nodes:
                upper_nodes[upper] = H.type_node(out, "ibb-yapi-ust-grubu", upper, H.C_STYPE)
        for t in (typ or "").split(","):
            if H.clean(t):
                out.add(s, H.P_STYPE, H.type_node(out, f"ibb-yapi-turu/{H.slug(upper or 'x')}", H.clean(t),
                                                  H.C_STYPE, broader=upper_nodes.get(upper)))
        if r["monument_function"] or r["monument_function_upper_group"]:
            out.note(s, "Güncel işlev: " + " / ".join(x for x in (r["monument_function_upper_group"],
                                                                 r["monument_function"]) if x))
        out.add(s, H.P_TYPE, H.type_node(out, "tescil-durumu", r["registration_status"] or "TESCİLLİ"))
        if r["group"]:
            out.add(s, H.P_TYPE, H.type_node(out, "ibb-tescil-grubu", f"Tescil grubu {r['group']}"))
        lost = (r["lost_artifact"] or "").upper()
        out.add(s, H.P_EXIST, H.EXIST["Lost"] if lost == "EVET" else H.EXIST["Extant"] if lost == "HAYIR" else None)
        production(out, s, r["construction_date"], [r["builder"]], [r["commissioner"]], r["cultural_period"])
        admin = PLACES.get("İstanbul", r["district_name"], r["neighborhood_name"])
        H.point_place(out, s, r["latitude"], r["longitude"], admin)
        if r["determination_date"]:
            d = U(f"{s}/tespit")
            out.a(d, H.C_DOCACT)
            out.ident(d)
            out.label(d, f"Envanter tespiti {no}", lang=None)
            ts = U(f"{d}/timespan")
            out.a(ts, H.C_TSPAN)
            out.ident(ts)
            out.add(ts, H.P_RECORDED, Literal(r["determination_date"]))
            out.add(ts, H.P_CALENDAR, H.CALENDARS["gregorian"][0])
            if re.match(r"^\d{4}-\d{2}-\d{2}$", r["determination_date"]):
                out.add(ts, H.P_BEGIN, Literal(r["determination_date"] + "T00:00:00", datatype=XSD.dateTime))
                out.add(ts, H.P_END, Literal(r["determination_date"] + "T23:59:59", datatype=XSD.dateTime))
                out.add(ts, H.P_PREC, H.PREC["Exact"])
            out.add(d, H.P_TS, ts)
            out.add(s, H.P_DOCBY, d)
    stats("ibb-envanter", records=sum(seen.values()))
    return [out]


def t_ibb_koruma_projeler():
    src, run = CFG["ibb-koruma-projeler"], H.latest_run("ibb-koruma-projeler")
    out = Out("ibb-koruma-projeler")
    n = 0
    for f in sorted(run.glob("*/*.xlsx")):
        ds = H.datasource(out, src, run, rel(run, f))
        pkg = f.parent.name
        for i, r in enumerate(read_xlsx(f)):
            r = {H.tr_lower(k).translate(H._TR_FOLD).replace(" ", "_"): H.clean(v) for k, v in r.items()}
            name = r.get("isin_adi") or r.get("faaliyet_adi")
            if not name:
                continue
            year, ilce = r.get("yil"), r.get("ilce")
            a = U(f"{H.TR}ibb-koruma/{H.slug(pkg, 40)}/{year}-{H.slug(name, 60)}")
            record(out, a, H.C_ACTIVITY, name, ds)
            out.add(a, H.P_TYPE, H.type_node(out, "ibb-koruma-proje-turu", pkg.replace("-", " ")))
            if year and re.match(r"^\d{4}$", str(year)):
                H.timespan(out, U(f"{a}/timespan"), str(year), (int(year), int(year), "Year"))
                out.add(a, H.P_TS, U(f"{a}/timespan"))
            if ilce and "geneli" not in H.tr_lower(ilce):
                out.add(a, H.P_AT, PLACES.get("İstanbul", ilce))
            else:
                out.add(a, H.P_AT, PLACES.get("İstanbul"))
            n += 1
    stats("ibb-koruma-projeler", records=n)
    return [out]


def t_ibb_muzeler():
    src, run = CFG["ibb-muzeler"], H.latest_run("ibb-muzeler")
    f = one(run, "*/*.xlsx")
    out = Out("ibb-muzeler")
    ds = H.datasource(out, src, run, rel(run, f))
    n = 0
    for r in read_xlsx(f):
        name = H.clean(r.get("Müze Adı"))
        if not name:
            continue
        m = U(f"{H.TR}ibb-muze/{H.slug(name)}")
        record(out, m, H.C_GROUP, name, ds)
        out.add(m, H.P_TYPE, H.type_node(out, "kurum-turu", "müze"))
        out.add(m, H.P_RESIDENCE, PLACES.get("İstanbul", r.get("İlçe Adı")))
        if H.clean(r.get("Adres")):
            out.note(m, "Adres: " + H.clean(r.get("Adres")))
        if H.clean(r.get("Açılış Yılı")):
            out.note(m, f"Açılış yılı (kaynakta): {H.clean(r.get('Açılış Yılı'))}")
        n += 1
    stats("ibb-muzeler", records=n)
    return [out]


# =========================================================================================== İzmir
IZMIR = {
    "tarihiyapilar": ("structure", "tarihi yapı"), "tarihisuyapilari": ("water", "tarihi su yapısı"),
    "tarihicarsivehanlar": ("structure", "tarihi çarşı ve han"), "antikkentyapilari": ("ancient", "antik kent yapısı"),
    "kuleanitveheykeller": ("monument", "kule, anıt ve heykel"), "muzeler": ("museum", "müze"),
}


def t_izmir():
    src, run = CFG["izmir-cbs"], H.latest_run("izmir-cbs")
    out = Out("izmir-cbs")
    n = 0
    for ep, (kind, label) in IZMIR.items():
        f = run / f"{ep}.json"
        ds = H.datasource(out, src, run, rel(run, f))
        for r in json.loads(f.read_text())["onemliyer"]:
            r = {k: H.clean(v) for k, v in r.items()}
            name = r["ADI"]
            s = U(f"{H.TR}izmir/{ep}/{H.slug(name)}")
            if kind == "museum":
                record(out, s, H.C_GROUP, name, ds)
                out.add(s, H.P_TYPE, H.type_node(out, "kurum-turu", "müze"))
                # a museum is an institution: its place is its residence, not a P55 location
                out.add(s, H.P_RESIDENCE, H.make_point(out, U(f"{s}/place"), r["ENLEM"], r["BOYLAM"],
                                                       PLACES.get("İzmir", r["ILCE"], r["MAHALLE"]), name))
            else:
                cls = {"water": H.C_WATER, "monument": H.C_HMO}.get(kind) or structure_class(name)
                if kind == "monument" and re.search(r"kule", H.tr_lower(name)):
                    cls = H.C_STRUCT
                if kind == "ancient":
                    cls = H.C_STRUCT if not re.search(r"antik kent|örenyeri|ören yeri", H.tr_lower(name)) else H.C_PLACE
                record(out, s, cls, name, ds)
                out.add(s, H.P_TYPE, H.type_node(out, "izmir-veri-seti", label))
                H.point_place(out, s, r["ENLEM"], r["BOYLAM"], PLACES.get("İzmir", r["ILCE"], r["MAHALLE"]))
            out.note(s, r["ACIKLAMA"])
            adres = ", ".join(x for x in (r["MAHALLE"] and f"{r['MAHALLE']} Mah.", r["YOL"], r["KAPINO"] and f"No {r['KAPINO']}",
                                          r["ILCE"]) if x)
            if adres:
                out.note(s, "Adres: " + adres)
            n += 1
    stats("izmir-cbs", records=n)
    return [out]


# =========================================================================================== Konya
KONYA_TEXT = {  # package -> (class, Turkish type label)
    "tarihi-yapilar": (None, "tarihi yapı"), "tarihi-mescitler": (H.C_RELIG, "mescit"),
    "tarihi-hamamlar": (H.C_STRUCT, "hamam"), "tarihi-kiliseler": (H.C_RELIG, "kilise"), "hanlar": (H.C_STRUCT, "han"),
}


def t_konya():
    src, run = CFG["konya"], H.latest_run("konya")
    out = Out("konya")
    n, skipped = 0, {}
    konya = PLACES.get("Konya")
    for pkg, (cls, label) in KONYA_TEXT.items():  # Title / Content / Lat / Lon CSVs
        f = one(run, f"{pkg}/*.csv")
        ds = H.datasource(out, src, run, rel(run, f))
        for r in read_csv(f):
            name = H.clean(r["Title"])
            s = U(f"{H.TR}konya/{pkg}/{H.slug(name)}")
            record(out, s, cls or structure_class(name), name, ds)
            out.add(s, H.P_STYPE if (cls or structure_class(name)) != H.C_PLACE else H.P_TYPE,
                    H.type_node(out, "konya-tur", label, H.C_STYPE))
            out.note(s, H.strip_html(r.get("Content")))
            H.point_place(out, s, r.get("Lat"), r.get("Lon"), konya)
            n += 1
    for pkg, col, cls, label in (("tarihi-camiler", "isim", H.C_RELIG, "cami"), ("tarihi-turbeler", "turbe", H.C_RELIG, "türbe")):
        f = one(run, f"{pkg}/*.xlsx")
        ds = H.datasource(out, src, run, rel(run, f))
        for r in read_xlsx(f):
            name = H.clean(str(r[col]).replace("_", " ")) if r.get(col) else None
            if not name:
                continue
            s = U(f"{H.TR}konya/{pkg}/{H.slug(name)}")
            record(out, s, cls, name, ds)
            out.add(s, H.P_STYPE, H.type_node(out, "konya-tur", label, H.C_STYPE))
            out.note(s, r.get("aciklama"))
            out.add(s, H.P_LOC, konya)
            n += 1
    f = one(run, "muzeler/*.xlsx")
    ds = H.datasource(out, src, run, rel(run, f))
    for r in read_xlsx(f):
        name = H.clean(r.get("muze"))
        if not name:
            continue
        s = U(f"{H.TR}konya/muzeler/{H.slug(name)}")
        record(out, s, H.C_GROUP, name, ds)
        out.add(s, H.P_TYPE, H.type_node(out, "kurum-turu", "müze"))
        out.note(s, r.get("aciklama"))
        ll = [x.strip() for x in str(r.get("enlem-boylam") or "").split(",")]
        out.add(s, H.P_RESIDENCE, H.make_point(out, U(f"{s}/place"), *(ll if len(ll) == 2 else (None, None)),
                                               konya, name))
        n += 1
    f = one(run, "selcuklu-belediyesi-muzeler/*.csv")
    ds = H.datasource(out, src, run, rel(run, f))
    for r in read_csv(f):
        name = H.clean(r["muze_adi"])
        s = U(f"{H.TR}konya/muzeler/{H.slug(name)}")
        record(out, s, H.C_GROUP, name, ds)
        out.add(s, H.P_TYPE, H.type_node(out, "kurum-turu", "müze"))
        out.note(s, "Adres: " + (H.clean(r.get("adres")) or ""))
        out.note(s, "Sorumlu kurum: " + (H.clean(r.get("sorumlu_kurum")) or ""))
        n += 1
    for f in sorted(run.glob("arkeolojik-kazi-alanlari/*.geojson")):
        ds = H.datasource(out, src, run, rel(run, f))
        for feat in json.loads(f.read_text())["features"]:
            pr = feat.get("properties") or {}
            name = H.clean(pr.get("Name") or pr.get("name"))
            s = U(f"{H.TR}konya/arkeolojik-alan/{H.slug(name)}")
            record(out, s, H.C_PLACE, name, ds)
            out.add(s, H.P_PLACETYPE, Literal("arkeolojik kazı alanı"))
            if "aktif" in f.name:
                out.note(s, "2025 yılında aktif kazı alanı (kaynak: 2025 Aktif Arkeolojik Kazı Alanları)")
            lon, lat = (feat.get("geometry") or {}).get("coordinates", [None, None])[:2]
            if lat:
                out.add(s, H.P_WKT, Literal(f"POINT({float(lon):.7f} {float(lat):.7f})", datatype=U(H.GEO + "wktLiteral")))
            out.add(s, H.P_FALLS, konya)
            n += 1
    f = one(run, "ilce-mahalle-bazli-arkeolojik-alan/*.csv")
    ds = H.datasource(out, src, run, rel(run, f))
    for r in read_csv(f):
        if (H.clean(r.get("arkeolojik_alan")) or "").upper() != "VAR":
            continue
        pl = PLACES.get("Konya", r["ilce_adi"], r["mahalle_adi"])
        s = U(f"{H.TR}konya/arkeolojik-alan-mahalle/{H.slug(r['ilce_adi'])}-{H.slug(r['mahalle_adi'])}")
        record(out, s, H.C_PLACE, f"{H.clean(r['mahalle_adi'])} ({H.clean(r['ilce_adi'])}) arkeolojik alanı", ds)
        out.add(s, H.P_PLACETYPE, Literal("arkeolojik alan (mahalle düzeyinde kayıt)"))
        out.add(s, H.P_FALLS, pl)
        n += 1
    f = one(run, "magaralar/*.xlsx")
    ds = H.datasource(out, src, run, rel(run, f))
    for r in read_xlsx(f):
        name = H.clean(r.get("magara_adi"))
        if not name:
            continue
        s = U(f"{H.TR}konya/magara/{H.slug(name)}")
        record(out, s, H.C_PLACE, name, ds)
        out.add(s, H.P_PLACETYPE, Literal("mağara (doğal miras)"))
        out.note(s, r.get("aciklama"))
        out.add(s, H.P_FALLS, konya)
        n += 1
    skipped["tatli-su-cesmeleri"] = "modern drinking-water fountains with codes such as 'M.31'; not heritage"
    stats("konya", records=n, skipped=skipped)
    return [out]


# =========================================================================================== Gaziantep, Trabzon
GAZ_KEEP = {"Hamam": (H.C_STRUCT, "hamam"), "Anit": (H.C_HMO, "anıt"), "Antik Kentler": (H.C_PLACE, "antik kent"),
            "Kale": (H.C_STRUCT, "kale"), "Tarihi Eser": (None, "tarihi eser")}


def t_gaziantep():
    src, run = CFG["gaziantep"], H.latest_run("gaziantep")
    out = Out("gaziantep")
    n, skipped = 0, {}
    f = run / "sitalanlari.json"
    ds = H.datasource(out, src, run, rel(run, f))
    for r in json.loads(f.read_text())["data"]:
        r = {k: H.clean(v) for k, v in r.items()}
        key = "|".join(str(r.get(k)) for k in ("adi", "derece", "mahalleId", "alan"))
        s = U(f"{H.TR}gaziantep/sit/{H.slug(r['ilceAdi'])}-{H.slug(r['mahalleAdi'])}-{H.hashlib.sha1(key.encode()).hexdigest()[:10]}")
        record(out, s, H.C_PLACE, f"{r['adi']} — {r['mahalleAdi']}, {r['ilceAdi']}", ds)
        out.add(s, H.P_PLACETYPE, Literal("sit alanı"))
        out.add(s, H.P_TYPE, H.type_node(out, "sit-derecesi", r["derece"]))
        out.add(s, H.P_TYPE, H.type_node(out, "sit-alani-turu", r["adi"]))
        if r.get("alan"):
            out.note(s, f"Alan: {r['alan']} m²", lang=None)
        out.add(s, H.P_FALLS, PLACES.get("Gaziantep", r["ilceAdi"], r["mahalleAdi"]))
        n += 1
    f = run / "tarihituristik.json"
    ds = H.datasource(out, src, run, rel(run, f))
    for r in json.loads(f.read_text()):
        r = {k: H.clean(v) for k, v in r.items()}
        kat = r.get("kategori")
        if kat not in GAZ_KEEP:
            skipped[kat] = skipped.get(kat, 0) + 1
            continue
        cls, label = GAZ_KEEP[kat]
        name = r["adi"]
        s = U(f"{H.TR}gaziantep/tarihi/{r['id']}")
        cls = cls or structure_class(name)
        record(out, s, cls, name, ds)
        out.add(s, H.P_TYPE, H.type_node(out, "gaziantep-kategori", label))
        admin = PLACES.get("Gaziantep", r.get("ilce"), r.get("mahalle"))
        m = re.match(r"POINT\s*\(([-\d.]+)\s+([-\d.]+)\)", r.get("koordinat") or "")
        if cls == H.C_PLACE:
            if m:
                out.add(s, H.P_WKT, Literal(f"POINT({float(m.group(1)):.7f} {float(m.group(2)):.7f})",
                                            datatype=U(H.GEO + "wktLiteral")))
            out.add(s, H.P_FALLS, admin)
        else:
            H.point_place(out, s, m.group(2) if m else None, m.group(1) if m else None, admin)
        out.note(s, r.get("aciklama"))
        if r.get("adres"):
            out.note(s, "Adres: " + r["adres"])
        n += 1
    stats("gaziantep", records=n, skipped={k: v for k, v in skipped.items()})
    return [out]


def t_trabzon():
    src, run = CFG["trabzon"], H.latest_run("trabzon")
    out = Out("trabzon")
    n = 0
    for f in sorted(run.glob("*/*.geojson")):
        ds = H.datasource(out, src, run, rel(run, f))
        museum = "muze" in f.name
        for feat in json.loads(f.read_text())["features"]:
            pr = feat["properties"]
            name = H.clean(pr["ADI"])
            s = U(f"{H.TR}trabzon/{f.parent.name}/{pr['OBJECTID']}")
            lon, lat = feat["geometry"]["coordinates"][:2]
            if museum and not re.search(r"kilise|konak|köşk|kale|cami|manast|ev", H.tr_lower(name)):
                record(out, s, H.C_GROUP, name, ds)
                out.add(s, H.P_TYPE, H.type_node(out, "kurum-turu", "müze"))
                out.add(s, H.P_RESIDENCE, H.make_point(out, U(f"{s}/place"), lat, lon, PLACES.get("Trabzon"), name))
            else:
                record(out, s, structure_class(name), name, ds)
                out.add(s, H.P_TYPE, H.type_node(out, "trabzon-veri-seti", "müze" if museum else "hamam"))
                H.point_place(out, s, lat, lon, PLACES.get("Trabzon"))
            n += 1
    stats("trabzon", records=n)
    return [out]


# =========================================================================================== Kahve Tabela
KT_CLASS = {"museum": H.C_GROUP, "archaeological_site": H.C_PLACE, "mosque": H.C_RELIG, "church": H.C_RELIG,
            "monument": H.C_HMO, "historic_building": H.C_STRUCT, "castle": H.C_STRUCT, "fountain": H.C_WATER,
            "ruins": H.C_PLACE, "tomb": H.C_RELIG, "bridge": H.C_STRUCT}


def province_place(city, district=None):
    """Admin place for a Kahve Tabela city value; 'Türkiye' is the country, 'Yurtdışı' (abroad) is none."""
    c = H.slug(city or "")
    if c.startswith("yurtdisi"):
        return None
    if c.startswith("turkiye"):
        return U(f"{H.TR}place")
    return PLACES.get(city, district)


def t_kahvetabela():
    src, run = CFG["kahvetabela"], H.latest_run("kahvetabela")
    out = Out("kahvetabela")
    f = one(run, "files/heritage-lite-*.csv")
    ds = H.datasource(out, src, run, rel(run, f))
    n, cats = 0, {}
    for r in read_csv(f):
        r = {k: H.clean(v) for k, v in r.items()}
        cat = r["category"]
        cats[cat] = cats.get(cat, 0) + 1
        cls = KT_CLASS.get(cat, H.C_STRUCT)
        s = U(f"{H.TR}kahvetabela/{r['id']}")
        record(out, s, cls, r["name"], ds)
        out.add(s, H.P_TYPE, H.type_node(out, "kahvetabela-kategori", cat, lang="en"))
        H.identifier(out, s, r["id"], "kahvetabela-id", "Kahve Tabela atlas record id")
        admin = province_place(r["city"], r["district"])
        if cls == H.C_PLACE:
            try:
                out.add(s, H.P_WKT, Literal(f"POINT({float(r['lon']):.7f} {float(r['lat']):.7f})",
                                            datatype=U(H.GEO + "wktLiteral")))
            except (TypeError, ValueError):
                pass
            out.add(s, H.P_FALLS, admin)
        elif cls == H.C_GROUP:
            out.add(s, H.P_RESIDENCE, H.make_point(out, U(f"{s}/place"), r["lat"], r["lon"], admin, r["name"]))
        else:
            H.point_place(out, s, r["lat"], r["lon"], admin)
        if r["wikidata_id"] and re.match(r"^Q\d+$", r["wikidata_id"]):
            out.add(s, SKOS.exactMatch, U(H.WD + r["wikidata_id"]))
        n += 1
    gi = Out("kahvetabela-gi")
    f = one(run, "files/yore-sofrasi-gi-*.json")
    ds = H.datasource(gi, src, run, rel(run, f))
    m = 0
    for r in json.loads(f.read_text()):
        s = U(f"{H.TR}cografi-isaret/{r['slug']}")
        gi.a(s, H.C_PRODUCT_TYPE)
        gi.ident(s)
        gi.label(s, r["name"])
        gi.add(s, H.P_SOURCE, ds)
        gi.add(s, H.P_TYPE, H.type_node(gi, "cografi-isaret-turu", f"coğrafi işaret: {r.get('gi_type') or 'belirtilmemiş'}"))
        gi.add(s, H.P_TYPE, H.type_node(gi, "cografi-isaret-kategori", r.get("category") or "diğer"))
        H.identifier(gi, s, r["gi_number"], "turkpatent-cografi-isaret-no", "TÜRKPATENT geographical indication registration number")
        for prov in r.get("provinces") or []:
            gi.add(s, DCTERMS.spatial, province_place(prov))
        for u in r.get("source_urls") or []:
            gi.add(s, RDFS.seeAlso, U(u))
        m += 1
    stats("kahvetabela", records=n, categories=cats)
    stats("kahvetabela-gi", records=m)
    return [out, gi]


# =========================================================================================== Europeana
def t_europeana():
    src, run = CFG["europeana"], H.latest_run("europeana")
    out = Out("europeana")
    n = 0
    for f in sorted(run.glob("search/page-*.json")):
        ds = H.datasource(out, src, run, rel(run, f))
        for it in json.loads(f.read_text()).get("items", []):
            eid = it["id"]
            s = U(f"{H.TR}europeana{eid}")
            title = (it.get("title") or ["(başlıksız)"])[0]
            record(out, s, H.C_HMO, title, ds, lang=None)
            for lang, vals in (it.get("dcTitleLangAware") or {}).items():
                for v in vals:
                    if lang != "def":
                        out.add(s, RDFS.label, Literal(v, lang=lang[:2]))
            for d in (it.get("dcDescription") or [])[:3]:
                out.note(s, d, lang=None)
            out.add(s, OWL.sameAs, U(f"http://data.europeana.eu/item{eid}"))
            if it.get("guid"):
                out.add(s, RDFS.seeAlso, U(it["guid"].split("?")[0]))
            for r in it.get("rights") or []:
                out.add(s, H.P_RIGHTS, U(r))
            out.add(s, H.P_TYPE, H.type_node(out, "europeana-type", it.get("type", "UNKNOWN"), lang="en"))
            for dp in it.get("dataProvider") or []:
                k = U(f"{H.TR}agent/{H.slug(dp)}")
                out.a(k, H.C_GROUP)
                out.label(k, dp, lang=None)
                out.add(s, H.P_KEEPER, k)
            years = [int(y) for y in (it.get("year") or []) if str(y).isdigit()]
            if years:
                H.timespan(out, U(f"{s}/production/timespan"), ", ".join(map(str, it.get("year"))),
                           (min(years), max(years), "Year"))
                p = U(f"{s}/production")
                out.a(p, H.C_PROD)
                out.ident(p)
                out.add(s, H.P_PRODBY, p)  # P108 forward is reserved by HG's shape for structures and icons
                out.add(p, H.P_TS, U(f"{p}/timespan"))
            lat, lon = (it.get("edmPlaceLatitude") or [None])[0], (it.get("edmPlaceLongitude") or [None])[0]
            if lat and lon:
                pl = U(f"{s}/depicted-place")
                try:
                    out.a(pl, H.C_PLACE)
                    out.ident(pl)
                    out.add(pl, H.P_WKT, Literal(f"POINT({float(lon):.7f} {float(lat):.7f})", datatype=U(H.GEO + "wktLiteral")))
                    out.label(pl, ((it.get("edmPlaceLabel") or [{}])[0] or {}).get("def"), lang=None)
                    out.add(s, H.P_DEPICTS, pl)
                except ValueError:
                    pass
            for sub in ((it.get("dcSubjectLangAware") or {}).get("tr") or [])[:10]:
                out.add(s, H.P_TYPE, H.type_node(out, "europeana-konu", sub))
            n += 1
    stats("europeana", records=n)
    return [out]


TRANSFORMS = {
    "ibb-envanter": t_ibb_envanter, "ibb-koruma-projeler": t_ibb_koruma_projeler, "ibb-muzeler": t_ibb_muzeler,
    "izmir-cbs": t_izmir, "konya": t_konya, "gaziantep": t_gaziantep, "trabzon": t_trabzon,
    "kahvetabela": t_kahvetabela, "europeana": t_europeana,
}


def main(argv):
    try:
        import transform_wikidata
        TRANSFORMS["wikidata"] = lambda: transform_wikidata.run(PLACES, STATS)
    except ImportError:
        pass
    wanted = argv or list(TRANSFORMS)
    for sid in wanted:
        try:
            H.latest_run(sid)
        except FileNotFoundError:
            print(f"-- {sid}: no harvest, skipped")
            continue
        for out in TRANSFORMS[sid]():
            H.describe_graph(out, f"HeritageGraph Türkiye: {out.name}", [CFG[sid]], H.latest_run(sid).name)
            p = out.write()
            stats(out.name, triples=len(out.lines), classes=dict(sorted(out.typed.items(), key=lambda kv: -kv[1])))
            print(f"{out.name:22} {len(out.lines):>9} quads  -> {p.relative_to(H.ROOT)}")
    if set(wanted) >= set(TRANSFORMS):
        # the shared places graph collects places from every source, so it is written only on a full run
        pl = PLACES.write()
        H.describe_graph(pl, "HeritageGraph Türkiye: shared administrative places and calendars")
        pl.write()
        stats("places", triples=len(pl.lines), places=len(PLACES.labels))
        print(f"{'places':22} {len(pl.lines):>9} quads")
    else:
        print("places graph not rewritten (partial run)")
    old = {}
    sp = H.OUT / "stats.json"
    if sp.exists() and argv:
        old = json.loads(sp.read_text())
    old.update(STATS)
    sp.write_text(json.dumps(old, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
