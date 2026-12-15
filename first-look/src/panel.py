"""Build the parcel-by-year table.

One row per residential parcel per snapshot date. Every feature uses only records
dated BEFORE the snapshot; the label is whether an arm's-length sale closed in the
12 months AFTER it. Snapshots are 1 January of 2016..2026, plus one "today"
snapshot (the day after the newest record) that has no label and is what we score.
"""
import warnings

import numpy as np
import pandas as pd

from common import FIRST_SNAPSHOT_YEAR, PERMIT_CATS, RES_USE_PREFIXES, WORK

EVENT_FLAGS = ["death", "probate", "order", "foreclosure", "nominal"]
M = 30.4375  # days per month
warnings.filterwarnings("ignore", category=pd.errors.PerformanceWarning)


def months_before(df, snap):
    d = df[df.date < snap]
    return d.assign(mo=(snap - d.date).dt.days / M)


def last_and_counts(ev, name, windows=((0, 12), (12, 24), (24, 36))):
    """Per parcel: months since the latest event, and counts in look-back windows."""
    g = ev.groupby("parcel").mo
    out = pd.DataFrame({f"{name}_mo": g.min()})
    for a, b in windows:
        out[f"{name}_{a}_{b}"] = ev[(ev.mo >= a) & (ev.mo < b)].groupby("parcel").size()
    return out


def snapshot(Y, snap, end, sales, permits, gnv, hist, hs, parcels, bnd):
    h1 = hist[hist.year == Y - 1].set_index("parcel")
    h2 = hist[hist.year == Y - 2].set_index("parcel")
    uni = h1[h1.use.str[:3].isin(RES_USE_PREFIXES) & (h1.imp_val > 0)]
    df = pd.DataFrame(index=uni.index)
    df["year"] = Y
    df["ptype"] = uni.use.str[:3].map({"001": "single_family", "002": "mobile_home", "004": "condo"})
    df["city"] = uni.city
    df["jv"] = uni.jv
    df["sqft"] = uni.sqft.where(uni.sqft > 0)
    df["jv_per_sqft"] = df.jv / df.sqft
    df["jv_chg"] = (uni.jv / h2.jv.reindex(df.index) - 1).clip(-1, 3)
    df["land_share"] = (uni.land_val / uni.jv).clip(0, 1)
    # Save-Our-Homes gap: how far the taxable assessment sits below market value (tax lock-in).
    df["soh_gap"] = (1 - uni.assessed / uni.jv).clip(0, 1)

    st = parcels.set_index("parcel").reindex(df.index)
    df["age"] = (Y - st.year_built).clip(lower=0)
    df["beds"], df["baths"], df["acres"] = st.beds, st.baths, st.acres
    df["nbhd"], df["sbdv"] = st.nbhd, st.sbdv

    # Homestead history (owner-occupied primary residence) for tax years Y-1, Y-2, Y-3
    for k in (1, 2, 3):
        df[f"hs{k}"] = df.index.isin(hs[hs.year == Y - k].parcel)
    df["hs_lost"] = df.hs2 & ~df.hs1          # owner-occupied two rolls ago, not on the last roll
    df["hs_gained"] = ~df.hs2 & df.hs1
    hsy = hs[(hs.year <= Y - 1) & hs.parcel.isin(df.index)].groupby("parcel").year.nunique()
    df["hs_years"] = hsy.reindex(df.index).fillna(0)

    # Survey proxy: lot boundary changed between two yearly DOR parcel maps.
    # map year M compares the Jan M-1 and Jan M maps. Known at the snapshot: M = Y-1 and Y-2.
    # M = Y is only published a few months into year Y, so it is kept for the signal study, not the score.
    have = set(bnd.map_year.unique())
    for name, my in (("bnd_chg", Y - 1), ("bnd_chg_2", Y - 2), ("bnd_chg_latest", Y)):
        df[name] = df.index.isin(bnd[bnd.map_year == my].parcel).astype(float) if my in have else np.nan

    # ---- deed history ----------------------------------------------------------
    s = months_before(sales[sales.parcel.isin(df.index)], snap)
    pr = s[s.priced].sort_values("date")
    last = pr.groupby("parcel").tail(1).set_index("parcel")
    df["tenure"] = (last.mo / 12).reindex(df.index)
    df["no_sale_on_record"] = df.tenure.isna()
    df["last_price"] = last.price.reindex(df.index)
    df["value_vs_paid"] = (df.jv / df.last_price).clip(0, 20)
    prev = pr.groupby("parcel").nth(-2).set_index("parcel") if len(pr) else pr
    df["prev_hold"] = ((prev.mo.reindex(df.index) - last.mo.reindex(df.index)) / 12)
    df["sales_10y"] = s[s.market & (s.mo < 120)].groupby("parcel").size().reindex(df.index).fillna(0)
    df["sales_all"] = s[s.market].groupby("parcel").size().reindex(df.index).fillna(0)
    df["any_deed_mo"] = s.groupby("parcel").mo.min().reindex(df.index)
    # Title events count only if they happened after the current owner took title. (A death
    # certificate is often recorded at the seller's closing to clear title; that one belongs to
    # the previous owner.) Foreclosure paperwork is kept regardless: a home just bought out of
    # foreclosure is usually an investor resale.
    s = s.merge(last[["mo"]].rename(columns={"mo": "own_mo"}), left_on="parcel", right_index=True, how="left")
    mine = s[s.mo < s.own_mo.fillna(1e9)]
    for f in EVENT_FLAGS:
        df = df.join(last_and_counts((s if f == "foreclosure" else mine)[lambda x, f=f: x[f]], f))
    # deeds since the current owner bought (re-titling, adding/removing names, trusts)
    after = s.merge(last[["mo"]].rename(columns={"mo": "last_mo"}), left_on="parcel", right_index=True, how="left")
    after = after[after.nominal & (after.mo < after.last_mo.fillna(1e9))]
    df["nominal_since_purchase"] = after.groupby("parcel").size().reindex(df.index).fillna(0)
    # bank/court-owned right now: the latest deed of any kind is a foreclosure instrument
    latest = s.sort_values("date").groupby("parcel").tail(1).set_index("parcel")
    df["bank_owned"] = latest.foreclosure.reindex(df.index).fillna(False).astype(bool)

    # ---- permits (appraiser file: every jurisdiction) -----------------------------
    p = months_before(permits[permits.parcel.isin(df.index)], snap)
    for c in PERMIT_CATS:
        df = df.join(last_and_counts(p[p[c]], f"p_{c}"))
    reno = p[p.any_reno]
    df = df.join(last_and_counts(reno, "p_any"))
    df["p_amt_0_12"] = reno[reno.mo < 12].groupby("parcel").amount.sum().reindex(df.index).fillna(0)
    df["p_amt_0_36"] = reno[reno.mo < 36].groupby("parcel").amount.sum().reindex(df.index).fillna(0)
    df["p_cats_0_24"] = sum((df[f"p_{c}_0_12"].fillna(0) + df[f"p_{c}_12_24"].fillna(0) > 0).astype(int)
                            for c in PERMIT_CATS if c not in ("new_home", "demolition"))

    # ---- City of Gainesville open-data permits (ends Feb 2023; used for the signal study only)
    g = months_before(gnv[gnv.parcel.isin(df.index)], snap)
    for c in sorted(gnv.cat.unique()):
        gc = g[g.cat == c]
        for a, b in ((0, 12), (12, 24)):
            df[f"{c}_{a}_{b}"] = gc[(gc.mo >= a) & (gc.mo < b)].groupby("parcel").size().reindex(df.index).fillna(0)

    cnt = [c for c in df.columns if c.endswith(("_0_12", "_12_24", "_24_36")) and not c.startswith("p_amt")]
    df[cnt] = df[cnt].fillna(0)

    # ---- labels ---------------------------------------------------------------------
    if end is not None:
        f = sales[(sales.date >= snap) & (sales.date < end) & sales.parcel.isin(df.index)]
        first = f[f.market].groupby("parcel").date.min()
        df["sold"] = df.index.isin(first.index)
        df["sold_month"] = ((first - snap).dt.days / M).reindex(df.index)
        df["sold_any_priced"] = df.index.isin(f[f.priced].parcel)
    else:
        df["sold"], df["sold_month"], df["sold_any_priced"] = np.nan, np.nan, np.nan
    df["snap"] = snap
    return df.reset_index().rename(columns={"index": "parcel"})


def main():
    sales = pd.read_parquet(WORK / "sales.parquet")
    permits = pd.read_parquet(WORK / "permits.parquet")
    gnv = pd.read_parquet(WORK / "gnv_permits.parquet")
    hist = pd.read_parquet(WORK / "history.parquet")
    hs = pd.read_parquet(WORK / "homestead.parquet")
    parcels = pd.read_parquet(WORK / "parcels.parquet")
    bnd = pd.read_parquet(WORK / "boundary.parquet")
    asof = pd.Timestamp((WORK / "asof.txt").read_text().strip())
    last_year = hist.year.max()                      # newest roll year in the appraiser history

    frames = []
    for Y in range(FIRST_SNAPSHOT_YEAR, last_year + 1):
        snap = pd.Timestamp(f"{Y}-01-01")
        end = min(pd.Timestamp(f"{Y + 1}-01-01"), asof + pd.Timedelta(days=1))
        frames.append(snapshot(Y, snap, end, sales, permits, gnv, hist, hs, parcels, bnd))
        d = frames[-1]
        print(Y, len(d), "sold", int(d.sold.sum()), f"rate {d.sold.mean():.3%}", flush=True)
    # today's snapshot: newest roll year is "last year's roll" for a snapshot one year on
    today = snapshot(last_year + 1, asof + pd.Timedelta(days=1), None, sales, permits, gnv, hist, hs, parcels, bnd)
    print("today", len(today))
    frames.append(today)
    panel = pd.concat(frames, ignore_index=True)
    panel.to_parquet(WORK / "panel.parquet")
    print("panel", panel.shape)


if __name__ == "__main__":
    main()
