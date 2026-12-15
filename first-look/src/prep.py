"""Parse the raw public files into tidy parquet tables under data/work."""
import glob
import re

import numpy as np
import pandas as pd

from common import (ACPA, ACPA_KEYWORD_RX, ACPA_TYPE_CATS, DEATH_INSTR, DOR, FORECLOSURE_INSTR, GNV,
                    HOMESTEAD_CODES, MIN_MARKET_PRICE, ORDER_INSTR, PERMIT_CATS, PROBATE_INSTR,
                    WORK, gnv_category, read_acpa)


def sales():
    s = read_acpa("Sales")
    s["date"] = pd.to_datetime(s.Sale_Date, errors="coerce")
    s["price"] = pd.to_numeric(s.Sale_Price, errors="coerce").fillna(0)
    s["deed"] = s.Sale_Deed_Type.str.strip()
    s["qcode"] = s.DOR_Qual_Code.str[:2]
    s["improved"] = s.Sale_Vac_Imp.str.strip() != "Vac"
    file_date = pd.Timestamp((ACPA / "Sales.txt").stat().st_mtime, unit="s").normalize()
    s = s[s.date.notna() & (s.date <= file_date) & (s.date >= "1950-01-01")]
    q = s.Sale_Qualified.str.strip() == "Q"
    # Arm's-length open-market sale of an improved property: our stand-in for "was listed and sold".
    s["market"] = q & (s.price >= MIN_MARKET_PRICE) & s.improved
    # Any transfer with real money attached (also bank, estate and off-market sales): resets ownership clock.
    s["priced"] = s.price >= MIN_MARKET_PRICE
    s["death"] = s.deed.isin(DEATH_INSTR)
    s["probate"] = s.deed.isin(PROBATE_INSTR) | (s.qcode == "19")
    s["order"] = s.deed.isin(ORDER_INSTR)
    s["foreclosure"] = s.deed.isin(FORECLOSURE_INSTR) | (s.qcode == "12")
    # Nominal deeds: $0/$100 quit-claims, transfers into trusts, between relatives, corrective deeds.
    s["nominal"] = ~s.priced & ~s.death & ~s.probate & ~s.order & ~s.foreclosure
    out = s[["Parcel", "date", "price", "deed", "qcode", "improved", "market", "priced", "death",
             "probate", "order", "foreclosure", "nominal"]].rename(columns={"Parcel": "parcel"})
    out = out.sort_values(["parcel", "date"]).reset_index(drop=True)
    out.to_parquet(WORK / "sales.parquet")
    (WORK / "asof.txt").write_text(str(out.date.max().date()))
    print("sales", len(out), "market", int(out.market.sum()), "as of", out.date.max().date())


def permits():
    m = read_acpa("Permits")
    m["date"] = pd.to_datetime(m.Permit_Issue_Date, errors="coerce")
    m = m[m.date.notna() & (m.date >= "2010-01-01") & (m.date <= pd.Timestamp.today())]
    m["ptype"] = m.Permit_Type.str.strip()
    text = (m.Permit_Desc.fillna("") + " " + m.Permit_Comment.fillna("")).str.upper()
    for c in PERMIT_CATS:
        hit = m.ptype.isin(ACPA_TYPE_CATS.get(c, set()))
        if c in ACPA_KEYWORD_RX:
            hit |= text.str.contains(ACPA_KEYWORD_RX[c])
        m[c] = hit
    # a new-home permit is not a "roof" or "plumbing" job even if the note mentions them
    for c in PERMIT_CATS:
        if c != "new_home":
            m.loc[m.new_home, c] = False
    m["amount"] = pd.to_numeric(m.Permit_Amount, errors="coerce").fillna(0)
    m["any_reno"] = m[[c for c in PERMIT_CATS if c not in ("new_home", "demolition")]].any(axis=1)
    out = m[["Parcel", "date", "ptype", "amount", "any_reno"] + PERMIT_CATS].rename(columns={"Parcel": "parcel"})
    out.to_parquet(WORK / "permits.parquet")
    print("permits", len(out), out[PERMIT_CATS].sum().sort_values(ascending=False).to_dict())


def gnv_permits():
    g = pd.concat([pd.read_csv(f, dtype=str) for f in sorted(glob.glob(str(GNV / "permits_*.csv")))])
    g = g.drop_duplicates("permit")
    g["date"] = pd.to_datetime(g.issue, errors="coerce")
    g["cat"] = [gnv_category(t, s) for t, s in zip(g.type, g.subtype)]
    g["parcel"] = g.parcel.str.strip()
    g = g[g.date.notna() & g.cat.notna() & g.parcel.str.match(r"^\d{5}-\d{3}-\d{3}$", na=False)]
    g[["parcel", "date", "cat"]].to_parquet(WORK / "gnv_permits.parquet")
    print("gainesville permits", len(g), g.cat.value_counts().to_dict(), g.date.min().date(), g.date.max().date())


def history():
    h = read_acpa("HistoryRE")
    out = pd.DataFrame({
        "parcel": h.Parcel,
        "year": pd.to_numeric(h.Hist_Tax_Year, errors="coerce"),
        "use": h.Prop_Use_Code.str.strip(),
        "city": h.City_Name.str.strip(),
        "jv": pd.to_numeric(h.Just_Value, errors="coerce"),
        "assessed": pd.to_numeric(h.County_Assessed_Value, errors="coerce"),
        "land_val": pd.to_numeric(h.Land_Value, errors="coerce"),
        "imp_val": pd.to_numeric(h.Improvement_Value, errors="coerce"),
        "sqft": pd.to_numeric(h.Heated_SquareFeet, errors="coerce"),
    }).dropna(subset=["year"])
    out["year"] = out.year.astype(int)
    out = out.drop_duplicates(["parcel", "year"])
    out.to_parquet(WORK / "history.parquet")
    print("history", len(out), out.year.min(), out.year.max())

    # Homestead only. Every other exemption code is discarded here on purpose.
    x = read_acpa("ExemptionsRE_History", usecols=["Parcel", "Hist_Tax_Year", "Hist_Ex_Code"])
    x = x[x.Hist_Ex_Code.str.strip().isin(HOMESTEAD_CODES)]
    x = pd.DataFrame({"parcel": x.Parcel, "year": pd.to_numeric(x.Hist_Tax_Year, errors="coerce")})
    x = x[x.year > 2000].astype({"year": int}).drop_duplicates()
    x.to_parquet(WORK / "homestead.parquet")
    print("homestead parcel-years", len(x))


def _lead_num(s):
    return pd.to_numeric(s.str.extract(r"^\s*([\d.]+)")[0], errors="coerce")


def parcels():
    p = read_acpa("Property")
    out = pd.DataFrame({
        "parcel": p.Parcel, "use_now": p.Prop_Use_Code.str.strip(), "use_desc": p.Prop_Use_Desc.str.strip(),
        "city": p.City_Desc.str.strip(), "nbhd": p.NBHD_Code.str.strip(), "sbdv": p.SBDV_Code.str.strip(),
        "acres": pd.to_numeric(p.Acres, errors="coerce"),
    }).drop_duplicates("parcel")

    imp = read_acpa("Improvements")
    imp["sq"] = pd.to_numeric(imp.Heated_SquareFeet, errors="coerce").fillna(0)
    imp["yb"] = pd.to_numeric(imp.Actual_YrBlt, errors="coerce")
    main = imp[imp.yb.between(1800, 2030)].sort_values("sq", ascending=False).drop_duplicates("Parcel")
    out = out.merge(main[["Parcel", "Imprv_ID", "yb"]].rename(
        columns={"Parcel": "parcel", "yb": "year_built"}), on="parcel", how="left")

    a = read_acpa("ImprvAttributes")
    a = a[a.Imprv_Attribute.isin(["Bedrooms", "Bathrooms"])]
    a["n"] = _lead_num(a.Imprv_Attr_Desc)
    a = a.pivot_table(index="Imprv_ID", columns="Imprv_Attribute", values="n", aggfunc="max")
    out = out.merge(a.rename(columns={"Bedrooms": "beds", "Bathrooms": "baths"}),
                    left_on="Imprv_ID", right_index=True, how="left").drop(columns="Imprv_ID")

    # Current owner mailing address (appraiser) -> owner-type flags for today's scoring.
    o = read_acpa("Owners").drop_duplicates("Parcel")
    name = o.Owner_Mail_Name.fillna("").str.upper()
    own = pd.DataFrame({
        "parcel": o.Parcel,
        "mail_state": o.Owner_Mail_State.fillna("").str.strip().str.upper(),
        "mail_zip": o.Owner_Mail_Zip.fillna("").str.strip().str[:5],
        "mail_addr": (o.Owner_Mail_Addr2.fillna("").str.strip() + " " + o.Owner_Mail_Addr1.fillna("").str.strip()).str.strip(),
        "mail_foreign": o.Owner_Mail_Country.fillna("").str.strip().ne("") & ~o.Owner_Mail_Country.fillna("").str.upper().str.contains("US"),
        "own_company": name.str.contains(r"\b(?:LLC|L L C|INC|CORP|LTD|LP|LLP|COMPANY|PARTNERS|HOLDINGS|PROPERTIES|INVESTMENTS)\b"),
        "own_trust": name.str.contains(r"\bTRUST(?:EE|EES)?\b|\bTR\b"),
        "own_estate": name.str.contains(r"\bESTATE\b|\bEST\b|\bHEIRS?\b|DECEASED"),
    })
    out = out.merge(own, on="parcel", how="left")

    # Situs address + roll-time owner state from the DOR roll (as of the roll extract, ~early Oct).
    nal = sorted(glob.glob(str(DOR / "NAL*.csv")))[-1]
    n = pd.read_csv(nal, dtype=str, encoding="latin-1",
                    usecols=["PARCEL_ID", "PHY_ADDR1", "PHY_CITY", "PHY_ZIPCD", "OWN_NAME", "OWN_ADDR1", "OWN_STATE", "OWN_ZIPCD"])
    nn = n.OWN_NAME.fillna("").str.upper()
    nal_df = pd.DataFrame({
        "parcel": n.PARCEL_ID.str.strip(),
        "situs": n.PHY_ADDR1.fillna("").str.strip(), "situs_city": n.PHY_CITY.fillna("").str.strip(),
        "situs_zip": n.PHY_ZIPCD.fillna("").str.strip().str[:5],
        "nal_state": n.OWN_STATE.fillna("").str.strip().str.upper(),
        "nal_zip": n.OWN_ZIPCD.fillna("").str.strip().str[:5],
        "nal_addr": n.OWN_ADDR1.fillna("").str.strip().str.upper(),
        "nal_company": nn.str.contains(r"\b(?:LLC|L L C|INC|CORP|LTD|LP|LLP|COMPANY|PARTNERS|HOLDINGS|PROPERTIES|INVESTMENTS)\b"),
        "nal_trust": nn.str.contains(r"\bTRUST(?:EE|EES)?\b|\bTR\b"),
        "nal_estate": nn.str.contains(r"\bESTATE\b|\bEST\b|\bHEIRS?\b|DECEASED"),
    }).drop_duplicates("parcel")
    out = out.merge(nal_df, on="parcel", how="left")

    def street_no(s):
        return s.fillna("").str.extract(r"^\s*(\d+)")[0]
    # "Mailing address differs from the property": different street number or different ZIP.
    out["nal_mail_elsewhere"] = (street_no(out.nal_addr) != street_no(out.situs)) | (out.nal_zip != out.situs_zip)
    out["mail_elsewhere"] = (street_no(out.mail_addr) != street_no(out.situs)) | (out.mail_zip != out.situs_zip)
    out.to_parquet(WORK / "parcels.parquet")
    print("parcels", len(out), "with year built", int(out.year_built.notna().sum()),
          "out-of-state mail now", int((out.mail_state.ne("FL") & out.mail_state.ne("")).sum()))


if __name__ == "__main__":
    WORK.mkdir(parents=True, exist_ok=True)
    sales(); permits(); gnv_permits(); history(); parcels(); boundaries()


def boundaries():
    """Survey proxy. Private boundary surveys are not public records, but a changed lot line is:
    DOR publishes each county's parcel map every year. A parcel whose mapped area moved by more
    than 3% (and 200 sq ft) between two yearly maps was re-surveyed, split, combined or re-platted."""
    import pyogrio
    from common import RAW
    areas = {}
    for shp in sorted(glob.glob(str(RAW / "dor_maps" / "x*" / "**" / "*pin.shp"), recursive=True)):
        year = int(re.search(r"x(\d{4})", shp).group(1))
        g = pyogrio.read_dataframe(shp)
        if g.crs is not None and g.crs.to_epsg() != 2238:
            g = g.to_crs(2238)
        col = next(c for c in g.columns if c.upper() in ("PARCELNO", "PARCEL_NO", "PARCELID", "PIN"))
        g["parcel"] = g[col].astype(str).str.strip()
        areas[year] = g.assign(a=g.geometry.area).groupby("parcel").a.sum()
    rows = []
    for y in sorted(areas)[1:]:
        if y - 1 not in areas:
            continue
        m = pd.concat([areas[y - 1].rename("a0"), areas[y].rename("a1")], axis=1, join="inner")
        pct = m.a1 / m.a0 - 1
        chg = (pct.abs() > 0.03) & ((m.a1 - m.a0).abs() > 200)
        share = chg.mean()
        print(f"maps {y - 1}->{y}: {len(m):,} parcels on both, {int(chg.sum()):,} boundary changes ({share:.2%})")
        if share > 0.02:     # a county-wide re-draw, not individual surveys: ignore that pair
            print("   skipped: looks like a map-wide re-digitisation")
            continue
        rows.append(pd.DataFrame({"parcel": m.index[chg], "map_year": y, "pct": pct[chg].values}))
    pd.concat(rows).to_parquet(WORK / "boundary.parquet")
