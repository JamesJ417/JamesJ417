"""Shared paths, constants and category rules for the First Look likely-to-sell model.

Everything here is derived from public records only. Deliberately NOT used anywhere
in this project: race, religion, national origin, sex, age, disability, marital or
familial status, veteran status, or stand-ins for them (census block, senior /
widow / disability / veteran exemption codes, anything inferred from a person's name).
"""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
WORK = ROOT / "data" / "work"
OUT = ROOT / "output"
ACPA = RAW / "acpa" / "extracted"
DOR = RAW / "dor" / "extracted"
GNV = RAW / "gainesville"

# Date the appraiser's CAMA export was cut (used as "today" for scoring).
# prep.py overwrites WORK/asof.txt with the real value from the data.
FIRST_SNAPSHOT_YEAR = 2016   # first Jan-1 snapshot with two prior years of history
MIN_MARKET_PRICE = 10_000    # below this a deed is treated as a nominal transfer

# Residential "homes": single family (001xx), mobile home (002xx), condo (004xx).
RES_USE_PREFIXES = ("001", "002", "004")

# Exemption codes that mean "this is the owner's primary residence". Nothing else
# from the exemption file is read (senior, widow, disability, veteran, blind etc.
# are personal traits and are intentionally dropped at load time).
HOMESTEAD_CODES = {"HEX"}

# ---- Appraiser (ACPA) permit categories -------------------------------------
# A permit can fall in several categories (e.g. a remodel whose note mentions
# the kitchen). Type-code rules first, then keyword rules on the free-text note.
ACPA_TYPE_CATS = {
    "roof": {"RR"},
    "hvac": {"ME"},
    "remodel": {"BA", "RAD", "RDL"},
    "pool": {"PO", "POE", "SPA"},
    "addition": {"AR", "CP", "SR", "SE", "SCE", "WDK"},
    "accessory": {"SS", "AP", "PB"},
    "repipe": {"RP"},
    "driveway": {"DR", "PAR"},
    "electrical": {"SU"},
    "demolition": {"DE", "DMR", "DEM", "IDM", "DM2"},
    "new_home": {"SFD", "SFA", "TH", "MH", "PMH", "DPX", "MS"},
}
ACPA_KEYWORD_CATS = {
    "roof": r"\bRE-?\s?ROOF|\bROOF",
    "kitchen": r"KITCH",
    "bath": r"\bBATH|SHOWER|\bTUB\b",
    "windows_doors": r"WINDOW|\bDOORS?\b|SLIDER",
    "pool": r"\bPOOL",
    "solar": r"SOLAR|PHOTOVOLT|\bPV\b",
    "repipe": r"RE-?\s?PIPE",
    "plumbing": r"PLUMB|WATER HEATER|SEWER|SEPTIC",
    "electrical": r"ELECTRIC|\bPANEL\b|SERVICE UPGRADE|REWIRE",
    "driveway": r"DRIVEWAY|\bAPRON\b",
    "damage_repair": r"FIRE DAM|WATER DAM|STORM DAM|TREE (FELL|DAM)|HURRICANE|FIRE REPAIR|FIRE RESTOR",
    "foundation": r"FOUNDATION|SINKHOLE|UNDERPIN",
    "generator": r"GENERATOR",
    "siding_exterior": r"SIDING|STUCCO|EXTERIOR PAINT",
}
ACPA_KEYWORD_RX = {k: re.compile(v, re.I) for k, v in ACPA_KEYWORD_CATS.items()}
PERMIT_CATS = sorted(set(ACPA_TYPE_CATS) | set(ACPA_KEYWORD_CATS))

# ---- City of Gainesville open-data permit categories ------------------------
def gnv_category(ptype: str, subtype: str) -> str | None:
    t, s = (ptype or "").lower(), (subtype or "").lower()
    if "roof" in t:
        return "g_roof"
    if "swimming pool" in t:
        return "g_pool"
    if "driveway" in t:
        return "g_driveway"
    if "solar" in s:
        return "g_solar"
    if "generator" in s:
        return "g_generator"
    if "demolition" in t:
        return "g_demolition"
    if t.startswith("building"):
        if "windows" in s:
            return "g_windows_doors"
        if s == "alteration":
            return "g_bldg_alteration"
        if s == "addition":
            return "g_addition"
        if "accessory" in s:
            return "g_accessory"
        if s == "repair":
            return "g_bldg_repair"
        if "new construction" in s or "manufactured" in s:
            return "g_new_home"
        return None
    if t.startswith("mechanical"):
        return "g_hvac" if s in ("alteration", "repair") else None
    if t.startswith("plumbing"):
        return "g_plumbing" if s in ("alteration", "repair") else None
    if t.startswith("electrical"):
        return "g_electrical" if s in ("alteration", "repair") else None
    if t.startswith("gas"):
        return "g_gas"
    return None

# ---- Deed / instrument groupings (appraiser transfer file) -------------------
DEATH_INSTR = {"DH"}                       # death certificate recorded on the parcel
PROBATE_INSTR = {"PO", "WI", "XD"}         # probate, will, executor deed
ORDER_INSTR = {"OD", "FD"}                 # court order / final decree (mostly probate & family orders)
FORECLOSURE_INSTR = {"CT", "FJ", "TD", "CS"}  # certificate of title, final judgment, tax deed


def read_acpa(name: str, **kw):
    import pandas as pd
    return pd.read_csv(ACPA / f"{name}.txt", sep="\t", dtype=str, encoding="latin-1",
                       on_bad_lines="skip", quoting=3, **kw)
