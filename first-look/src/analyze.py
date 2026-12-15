"""Which signals came before a sale, how much they raise the odds, and how far ahead.

Outputs (output/):
  signal_lifts.csv         sale rate in the next 12 months with vs without each signal
  adjusted_odds.csv        the same signals with the others held constant (logistic regression)
  lead_time_windows.csv    after an event, the chance of a sale 0-1, 1-3, ... 24-36 months later vs normal
  lead_time_sellers.csv    looking back from each sale: how often and how long before each event happened
  owner_address_test.csv   out-of-state / absentee mailing address test (Oct-Dec of the roll year only)
"""
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm

from common import OUT, PERMIT_CATS, WORK

warnings.filterwarnings("ignore")
M = 30.4375
WINDOWS = [(0, 1), (1, 3), (3, 6), (6, 12), (12, 24), (24, 36)]

NICE = {
    "roof": "Roof permit", "hvac": "HVAC / mechanical permit", "remodel": "Remodel / alteration permit",
    "kitchen": "Kitchen work (permit note)", "bath": "Bathroom work (permit note)",
    "windows_doors": "Windows / doors permit", "pool": "Pool permit", "addition": "Addition / porch / garage permit",
    "accessory": "Shed / accessory building permit", "repipe": "Re-pipe permit", "plumbing": "Plumbing permit",
    "electrical": "Electrical permit", "driveway": "Driveway / slab permit", "solar": "Solar permit",
    "demolition": "Demolition permit", "damage_repair": "Fire / storm damage repair permit",
    "foundation": "Foundation repair permit", "generator": "Generator permit",
    "siding_exterior": "Siding / exterior permit", "new_home": "New-home permit",
    "g_roof": "Gainesville: roof", "g_hvac": "Gainesville: HVAC", "g_electrical": "Gainesville: electrical",
    "g_plumbing": "Gainesville: plumbing", "g_bldg_alteration": "Gainesville: building alteration (remodel)",
    "g_windows_doors": "Gainesville: windows / doors", "g_gas": "Gainesville: gas", "g_solar": "Gainesville: solar",
    "g_accessory": "Gainesville: accessory structure", "g_addition": "Gainesville: addition",
    "g_bldg_repair": "Gainesville: building repair", "g_generator": "Gainesville: generator",
    "g_pool": "Gainesville: pool", "g_driveway": "Gainesville: driveway apron", "g_demolition": "Gainesville: demolition",
    "death": "Death certificate recorded", "probate": "Probate / executor instrument", "order": "Court order recorded",
    "foreclosure": "Foreclosure instrument", "nominal": "Nominal ($0-$100) deed",
}


def signals(p):
    """Named yes/no signals as of each snapshot. Returns {label: (group, boolean Series)}."""
    s = {}
    t = p.tenure
    s["Owned under 2 years"] = ("Ownership length", t < 2)
    s["Owned 2-5 years"] = ("Ownership length", (t >= 2) & (t < 5))
    s["Owned 5-10 years"] = ("Ownership length", (t >= 5) & (t < 10))
    s["Owned 10-20 years"] = ("Ownership length", (t >= 10) & (t < 20))
    s["Owned 20-30 years"] = ("Ownership length", (t >= 20) & (t < 30))
    s["Owned 30+ years"] = ("Ownership length", t >= 30)
    s["No sale on record (very long / inherited)"] = ("Ownership length", p.no_sale_on_record)
    s["Not owner-occupied (no homestead)"] = ("Occupancy", ~p.hs1)
    s["Owner-occupied (homestead)"] = ("Occupancy", p.hs1)
    s["Homestead dropped in the last year"] = ("Occupancy", p.hs_lost)
    s["Homestead newly added in the last year"] = ("Occupancy", p.hs_gained)
    s["Not owner-occupied AND owned 5+ years"] = ("Occupancy", ~p.hs1 & (t >= 5))
    s["Sold 2+ times in the past 10 years"] = ("Property history", p.sales_10y >= 2)
    s["Condo"] = ("Property type", p.ptype == "condo")
    s["Mobile home"] = ("Property type", p.ptype == "mobile_home")
    for k, lab in (("death", "Death certificate recorded"), ("probate", "Probate / executor instrument"),
                   ("order", "Court order recorded"), ("nominal", "Nominal ($0-$100) deed"),
                   ("foreclosure", "Foreclosure instrument")):
        for a, b in ((0, 12), (12, 24), (24, 36)):
            s[f"{lab}, {a}-{b} mo ago"] = ("Death, probate and title events", p[f"{k}_{a}_{b}"] > 0)
    s["Bank / court currently holds title"] = ("Death, probate and title events", p.bank_owned)
    s["Death cert. in past 24 mo AND homestead dropped"] = ("Death, probate and title events",
                                                          ((p.death_0_12 + p.death_12_24) > 0) & p.hs_lost)
    g = "Surveys (lot boundary changed on the yearly parcel map)"
    s["Boundary changed 1-2 years ago (known on scoring day)"] = (g, p.bnd_chg == 1)
    s["Boundary changed 2-3 years ago"] = (g, p.bnd_chg_2 == 1)
    s["Boundary changed in the past year (map published ~4 months after scoring day)"] = (g, p.bnd_chg_latest == 1)
    s["Boundary changed 1-2 years ago AND not owner-occupied"] = (g, (p.bnd_chg == 1) & ~p.hs1)
    for c in PERMIT_CATS:
        if c == "new_home":
            continue
        for a, b in ((0, 12), (12, 24)):
            s[f"{NICE[c]}, {a}-{b} mo ago"] = ("Permits (all jurisdictions)", p[f"p_{c}_{a}_{b}"] > 0)
    s["Any renovation permit, 0-12 mo ago"] = ("Permits (all jurisdictions)", p.p_any_0_12 > 0)
    s["2+ kinds of permit in past 24 mo"] = ("Permit combinations", p.p_cats_0_24 >= 2)
    s["3+ kinds of permit in past 24 mo"] = ("Permit combinations", p.p_cats_0_24 >= 3)
    reno12 = (p.p_remodel_0_12 + p.p_kitchen_0_12 + p.p_bath_0_12) > 0
    s["Remodel permit 0-12 mo AND owned under 2 years (flip pattern)"] = ("Permit combinations", reno12 & (t < 2))
    s["Remodel permit 0-12 mo AND not owner-occupied"] = ("Permit combinations", reno12 & ~p.hs1)
    s["Roof permit 0-12 mo AND not owner-occupied"] = ("Permit combinations", (p.p_roof_0_12 > 0) & ~p.hs1)
    s["Roof permit 0-12 mo AND owner-occupied 10+ years"] = ("Permit combinations", (p.p_roof_0_12 > 0) & p.hs1 & (t >= 10))
    s["Any renovation permit 0-12 mo AND owned 10+ years"] = ("Permit combinations", (p.p_any_0_12 > 0) & (t >= 10))
    for c in sorted(x[:-5] for x in p.columns if x.startswith("g_") and x.endswith("_0_12")):
        if c == "g_new_home":
            continue
        for a, b in ((0, 12), (12, 24)):
            s[f"{NICE[c]}, {a}-{b} mo ago"] = ("Permits (City of Gainesville open data, 2012-2022)", p[f"{c}_{a}_{b}"] > 0)
    return s


def lift_table(p):
    full = p[p.year <= p.year[p.sold.notna()].max() - 1]     # complete 12-month label years
    rows = []
    for lab, (grp, mask) in signals(full).items():
        d = full
        if grp.startswith("Permits (City of Gainesville"):
            d = full[(full.city == "GAINESVILLE") & (full.year.between(2013, 2023))]
            mask = mask.loc[d.index]
        if grp.startswith("Surveys"):
            d = d[d.year >= (2019 if "2-3" in lab else 2018)]
            mask = mask.loc[d.index]
        if lab.startswith(("Death certificate", "Death cert.")):
            d = d[d.year >= 2023]                               # death certs only reliably recorded from 2021
            mask = mask.loc[d.index]
        mask = mask.fillna(False).astype(bool)
        n, k = int(mask.sum()), int(d.sold[mask].sum())
        base_n, base_k = int((~mask).sum()), int(d.sold[~mask].sum())
        if n < 50:
            continue
        rate, base = k / n, d.sold.mean()
        yr = d.assign(m=mask).groupby("year").apply(
            lambda g: (g.sold[g.m].mean() / g.sold.mean()) if g.m.sum() >= 30 and g.sold.mean() > 0 else np.nan)
        se = np.sqrt(max(1 / max(k, 1) - 1 / n + 1 / max(base_k, 1) - 1 / max(base_n, 1), 0))
        rr = rate / (base_k / base_n) if base_k else np.nan
        rows.append(dict(group=grp, signal=lab, homes_per_year=round(n / d.year.nunique()),
                         share_of_homes=n / len(d), sold_next_12mo=rate, all_homes_rate=base,
                         lift=rate / base, lift_low=rr * np.exp(-1.96 * se) * (base_k / base_n) / base,
                         lift_high=rr * np.exp(1.96 * se) * (base_k / base_n) / base,
                         sales_per_year=round(k / d.year.nunique()),
                         years_lift_above_1=int((yr > 1).sum()), years_measured=int(yr.notna().sum()),
                         years=f"{d.year.min()}-{d.year.max()}"))
    out = pd.DataFrame(rows)
    out.to_csv(OUT / "signal_lifts.csv", index=False)
    return out


def adjusted_odds(p):
    """Each signal's effect with the others held constant."""
    d = p[(p.year >= 2023) & (p.year <= p.year[p.sold.notna()].max() - 1)].copy()
    t = d.tenure
    X = pd.DataFrame({
        "Owned under 2 years": t < 2, "Owned 2-5 years": (t >= 2) & (t < 5), "Owned 5-10 years": (t >= 5) & (t < 10),
        "Owned 20-30 years": (t >= 20) & (t < 30), "Owned 30+ years": t >= 30,
        "No sale on record": d.no_sale_on_record,
        "Not owner-occupied (no homestead)": ~d.hs1, "Homestead dropped in the last year": d.hs_lost,
        "Sold 2+ times in past 10 years": d.sales_10y >= 2, "Condo": d.ptype == "condo", "Mobile home": d.ptype == "mobile_home",
        "Death certificate, past 12 mo": d.death_0_12 > 0, "Death certificate, 12-36 mo ago": (d.death_12_24 + d.death_24_36) > 0,
        "Court order, past 24 mo": (d.order_0_12 + d.order_12_24) > 0,
        "Nominal deed, past 12 mo": d.nominal_0_12 > 0, "Nominal deed, 12-24 mo ago": d.nominal_12_24 > 0,
        "Foreclosure instrument, past 24 mo": (d.foreclosure_0_12 + d.foreclosure_12_24) > 0,
        "Roof permit, past 12 mo": d.p_roof_0_12 > 0, "Roof permit, 12-24 mo ago": d.p_roof_12_24 > 0,
        "HVAC permit, past 12 mo": d.p_hvac_0_12 > 0, "Remodel permit, past 12 mo": d.p_remodel_0_12 > 0,
        "Remodel permit, 12-24 mo ago": d.p_remodel_12_24 > 0,
        "Kitchen work, past 24 mo": (d.p_kitchen_0_12 + d.p_kitchen_12_24) > 0,
        "Bathroom work, past 24 mo": (d.p_bath_0_12 + d.p_bath_12_24) > 0,
        "Windows / doors, past 12 mo": d.p_windows_doors_0_12 > 0, "Pool permit, past 24 mo": (d.p_pool_0_12 + d.p_pool_12_24) > 0,
        "Re-pipe, past 24 mo": (d.p_repipe_0_12 + d.p_repipe_12_24) > 0, "Solar, past 24 mo": (d.p_solar_0_12 + d.p_solar_12_24) > 0,
        "Electrical, past 24 mo": (d.p_electrical_0_12 + d.p_electrical_12_24) > 0,
    }).astype(float)
    for y in sorted(d.year.unique())[1:]:
        X[f"_year_{y}"] = (d.year == y).astype(float)
    res = sm.Logit(d.sold.astype(float), sm.add_constant(X)).fit(disp=0)
    ci = res.conf_int()
    out = pd.DataFrame({"signal": X.columns, "odds_ratio": np.exp(res.params[X.columns]).values,
                        "low": np.exp(ci.loc[X.columns, 0]).values, "high": np.exp(ci.loc[X.columns, 1]).values,
                        "p_value": res.pvalues[X.columns].values})
    out = out[~out.signal.str.startswith("_")]
    out.to_csv(OUT / "adjusted_odds.csv", index=False)
    return out


def lead_times(p, sales, permits, gnv, asof):
    """Forward view: after an event, how likely is a sale in each window, vs a normal home?"""
    resid = p.groupby("parcel").year.agg(["min", "max"])          # years the parcel is in the residential universe
    mk = sales[sales.market & sales.parcel.isin(resid.index)][["parcel", "date"]].sort_values("date")
    pr = sales[sales.priced & sales.parcel.isin(resid.index)][["parcel", "date"]].sort_values("date")

    def study(ev, label, group):
        ev = ev[ev.parcel.isin(resid.index)].copy()
        r = resid.reindex(ev.parcel)
        ev = ev[(ev.date.dt.year.values >= r["min"].values - 1) & (ev.date.dt.year.values <= r["max"].values)]
        ev = ev.sort_values("date")
        nxt = pd.merge_asof(ev, mk.rename(columns={"date": "sale"}), left_on="date", right_on="sale",
                            by="parcel", direction="forward", allow_exact_matches=False)
        prev = pd.merge_asof(ev, pr.rename(columns={"date": "bought"}), left_on="date", right_on="bought",
                             by="parcel", direction="backward")
        nxt["mo"] = (nxt.sale - nxt.date).dt.days / M
        nxt["fu"] = (asof - nxt.date).dt.days / M
        nxt["owned_yrs"] = ((nxt.date - prev.bought.values).dt.days / 365.25)
        rows = []
        for who, d in (("all owners", nxt), ("owner there 2+ years", nxt[~(nxt.owned_yrs < 2)])):
            row = dict(group=group, event=label, owners=who, events=len(d))
            for a, b in WINDOWS:
                e = d[d.fu >= b]
                row[f"sold_{a}_{b}mo"] = ((e.mo >= a) & (e.mo < b)).mean() if len(e) else np.nan
            e = d[d.fu >= 36]
            row["sold_within_36mo"] = (e.mo < 36).mean() if len(e) else np.nan
            rows.append(row)
        return rows

    # Baseline: every home, measured from 1 Jan and 1 Jul of each year
    base_ev = pd.concat([p[p.sold.notna()][["parcel", "snap"]].rename(columns={"snap": "date"}),
                         p[p.sold.notna()][["parcel", "snap"]].assign(date=lambda x: x.snap + pd.Timedelta(days=181))[["parcel", "date"]]])
    rows = study(base_ev, "ANY HOME (baseline)", "Baseline")
    for c in PERMIT_CATS:
        if c != "new_home":
            rows += study(permits[permits[c] & (permits.date >= "2012-01-01")][["parcel", "date"]], NICE[c], "Permits (all jurisdictions)")
    for c in sorted(gnv.cat.unique()):
        if c != "g_new_home":
            rows += study(gnv[gnv.cat == c][["parcel", "date"]], NICE[c], "Permits (Gainesville open data)")
    for k, start in (("death", "2021-01-01"), ("probate", "2012-01-01"), ("order", "2012-01-01"),
                     ("nominal", "2012-01-01"), ("foreclosure", "2012-01-01")):
        rows += study(sales[sales[k] & (sales.date >= start)][["parcel", "date"]], NICE[k], "Death, probate and title events")
    out = pd.DataFrame(rows)
    b = out[(out.event == "ANY HOME (baseline)") & (out.owners == "all owners")].iloc[0]
    for a, bb in WINDOWS:
        out[f"lift_{a}_{bb}mo"] = out[f"sold_{a}_{bb}mo"] / b[f"sold_{a}_{bb}mo"]
    out["lift_within_36mo"] = out.sold_within_36mo / b.sold_within_36mo
    out.to_csv(OUT / "lead_time_windows.csv", index=False)

    # Seller-side view: looking back from each sale
    sold = sales[sales.market & (sales.date >= "2016-01-01") & sales.parcel.isin(resid.index)][["parcel", "date"]]
    r = resid.reindex(sold.parcel)
    sold = sold[(sold.date.dt.year.values >= r["min"].values) & (sold.date.dt.year.values <= r["max"].values)].sort_values("date")
    rows2 = []

    def back(ev, label, group, since="2016-01-01"):
        s2 = sold[sold.date >= pd.Timestamp(since) + pd.Timedelta(days=1096)] if since != "2016-01-01" else sold
        ev = ev.sort_values("date").rename(columns={"date": "ev"})
        j = pd.merge_asof(s2, ev, left_on="date", right_on="ev", by="parcel", direction="backward", allow_exact_matches=False)
        mo = ((j.date - j.ev).dt.days / M)
        w = mo[mo < 36]
        rows2.append(dict(group=group, event=label, sales=len(s2), share_with_event_prior_36mo=len(w) / len(s2),
                          share_prior_12mo=(mo < 12).mean(), median_months_before_sale=w.median(),
                          p25_months=w.quantile(.25), p75_months=w.quantile(.75),
                          share_of_those_inside_3mo=(w < 3).mean() if len(w) else np.nan))
    for c in PERMIT_CATS:
        if c != "new_home":
            back(permits[permits[c]][["parcel", "date"]], NICE[c], "Permits (all jurisdictions)")
    back(permits[permits.any_reno][["parcel", "date"]], "Any renovation permit", "Permits (all jurisdictions)")
    for k, since in (("death", "2021-01-01"), ("probate", "2016-01-01"), ("order", "2016-01-01"),
                     ("nominal", "2016-01-01"), ("foreclosure", "2016-01-01")):
        back(sales[sales[k]][["parcel", "date"]], NICE[k], "Death, probate and title events", since)
    out2 = pd.DataFrame(rows2)
    out2.to_csv(OUT / "lead_time_sellers.csv", index=False)
    return out, out2


def owner_address_test(p, sales, parcels, asof):
    """Out-of-state / absentee mailing address. DOR posts only the current roll, whose owner
    fields are as of the roll extract (early October). So the only clean test available is:
    owner address in early October -> sale between then and the newest record."""
    Y = int(p.year[p.sold.notna()].max())
    cut = pd.Timestamp(f"{Y}-10-07")
    d = p[p.year == Y].merge(parcels[["parcel", "nal_state", "nal_mail_elsewhere", "nal_company", "nal_trust", "nal_estate"]], on="parcel")
    changed = sales[sales.priced & (sales.date >= f"{Y}-01-01") & (sales.date < cut)].parcel
    d = d[~d.parcel.isin(changed) & d.nal_state.ne("")]
    y = d.parcel.isin(sales[sales.market & (sales.date >= cut)].parcel)
    oos = d.nal_state.ne("FL")
    tests = {
        "Owner mailing address out of state": oos,
        "Mailing address elsewhere in Florida (not the property)": ~oos & d.nal_mail_elsewhere,
        "Mailing address is the property": ~d.nal_mail_elsewhere & ~oos,
        "Not owner-occupied, mail goes to the property": ~d.hs1 & ~d.nal_mail_elsewhere & ~oos,
        "Not owner-occupied, in-state mailing elsewhere": ~d.hs1 & d.nal_mail_elsewhere & ~oos,
        "Not owner-occupied, out-of-state mailing": ~d.hs1 & oos,
        "On the roll as owner-occupied, but mail now goes out of state": d.hs1 & oos,
        "On the roll as owner-occupied, but mail goes elsewhere in Florida": d.hs1 & d.nal_mail_elsewhere & ~oos,
        "Owner is a company (LLC / Inc / LP)": d.nal_company.fillna(False),
        "Owner is a trust": d.nal_trust.fillna(False),
        "Owner name shows an estate / heirs": d.nal_estate.fillna(False),
        "Out of state AND owned 10+ years": oos & (d.tenure >= 10),
    }
    rows = []
    for lab, m in tests.items():
        m = m.astype(bool)
        n, k = int(m.sum()), int(y[m].sum())
        if n == 0:
            continue
        se = np.sqrt(1 / max(k, 1) - 1 / n + 1 / y.sum() - 1 / len(d))
        rows.append(dict(signal=lab, homes=n, share_of_homes=n / len(d), sales_in_window=k, sale_rate=k / n,
                         all_homes_rate=y.mean(), lift=(k / n) / y.mean(),
                         lift_low=(k / n) / y.mean() * np.exp(-1.96 * se), lift_high=(k / n) / y.mean() * np.exp(1.96 * se)))
    out = pd.DataFrame(rows)
    out.attrs["window"] = f"{cut.date()} to {asof.date()}"
    out.attrs["n_sales"] = int(y.sum())
    out.to_csv(OUT / "owner_address_test.csv", index=False)
    return out


def main():
    OUT.mkdir(exist_ok=True)
    p = pd.read_parquet(WORK / "panel.parquet")
    sales = pd.read_parquet(WORK / "sales.parquet")
    permits = pd.read_parquet(WORK / "permits.parquet")
    gnv = pd.read_parquet(WORK / "gnv_permits.parquet")
    parcels = pd.read_parquet(WORK / "parcels.parquet")
    asof = pd.Timestamp((WORK / "asof.txt").read_text().strip())
    lab = p[p.sold.notna()].copy()
    lab["sold"] = lab.sold.astype(bool)
    pd.set_option("display.width", 250, "display.max_rows", 400, "display.max_colwidth", 70)

    lt = lift_table(lab)
    print(lt.sort_values("lift", ascending=False)[["signal", "homes_per_year", "sold_next_12mo", "all_homes_rate", "lift", "lift_low", "lift_high", "years_lift_above_1", "years_measured"]].round(3).to_string())
    ao = adjusted_odds(lab)
    print(ao.round(3).to_string())
    w, s2 = lead_times(lab, sales, permits, gnv, asof)
    cols = ["event", "owners", "events"] + [c for c in w.columns if c.startswith("lift_")]
    print(w[cols].round(2).to_string())
    print(w[w.event.str.startswith("ANY")].round(4).T)
    print(s2.round(3).to_string())
    oa = owner_address_test(lab, sales, parcels, asof)
    print(oa.attrs, "\n", oa.round(3).to_string())


if __name__ == "__main__":
    main()
