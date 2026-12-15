"""Train the likely-to-sell score, backtest it on the last full year, score every home today.

Backtest A (the headline): learn from 1 Jan 2016..2023 snapshots, tune on 2024, then score
every home as of 1 Jan <last full year> and compare with what actually sold that year.
Backtest B: same recipe rolled forward one year (current year to date).
Final: retrain on everything and score today's snapshot.
"""
import json
import warnings

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from common import OUT, WORK

warnings.filterwarnings("ignore")

GEO = ["city", "nbhd", "sbdv"]
NOT_FEATURES = {"parcel", "year", "snap", "sold", "sold_month", "sold_any_priced", "bnd_chg_latest", *GEO}
PARAMS = dict(objective="binary", learning_rate=0.03, num_leaves=31, min_child_samples=150,
              feature_fraction=0.7, bagging_fraction=0.8, bagging_freq=1, lambda_l2=10.0,
              max_cat_to_onehot=8, verbose=-1, seed=7, num_threads=4)

REASONS = {  # feature prefix -> plain-English reason shown next to a high score
    "death": "death certificate recorded", "probate": "probate / executor paperwork", "order": "court order recorded",
    "foreclosure": "foreclosure paperwork", "bank_owned": "bank / court holds title", "nominal": "recent nominal deed (re-titling)",
    "hs_lost": "homestead exemption dropped", "hs1": "not owner-occupied", "hs2": "occupancy history", "hs3": "occupancy history",
    "hs_years": "occupancy history", "hs_gained": "occupancy history",
    "tenure": "owned 1-8 years (peak turnover range)", "no_sale_on_record": "ownership length",
    "prev_hold": "property changes hands often", "sales_10y": "property changes hands often", "sales_all": "property changes hands often",
    "any_deed_mo": "recent deed activity", "value_vs_paid": "appraised value well above what the owner paid", "last_price": "purchase price profile",
    "soh_gap": "little property-tax lock-in", "jv_chg": "value change last year", "jv": "value profile", "jv_per_sqft": "value profile",
    "land_share": "value profile", "sqft": "size profile", "beds": "size profile", "baths": "size profile", "acres": "lot size",
    "age": "building age", "ptype": "property type",
    "bnd_chg": "lot boundary changed (re-surveyed / re-platted)",
    "p_roof": "recent roof permit", "p_hvac": "recent HVAC permit", "p_remodel": "recent remodel permit",
    "p_kitchen": "recent kitchen work", "p_bath": "recent bathroom work", "p_windows_doors": "recent windows / doors permit",
    "p_repipe": "recent re-pipe", "p_plumbing": "recent plumbing permit", "p_electrical": "recent electrical permit",
    "p_foundation": "recent foundation repair", "p_damage_repair": "recent damage repair", "p_driveway": "recent driveway work",
    "p_siding_exterior": "recent exterior work", "p_demolition": "recent demolition permit", "p_any": "recent permit activity",
    "p_amt": "recent permit spending", "p_cats": "recent permit activity", "p_new_home": "recently built",
}


def feature_list(p, drop_prefixes=(), geo=False):
    cols = [c for c in p.columns if c not in NOT_FEATURES and not c.startswith("g_") and not c.startswith("geo_")]
    cols = [c for c in cols if not any(c.startswith(d) for d in drop_prefixes)]
    if geo:
        cols += ["geo_turnover", "city"]
    return cols


def prep(p):
    p = p.copy()
    p["ptype"] = p.ptype.astype("category")
    p["city"] = p.city.astype("category")
    for c in p.columns:
        if p[c].dtype == bool:
            p[c] = p[c].astype(int)
    # geography ablation only: neighbourhood's sale rate over the prior 3 label years
    r = p[p.sold.notna()].assign(sold=lambda x: x.sold.astype(float)).groupby(["nbhd", "year"]).sold.agg(["sum", "count"]).reset_index()
    out = []
    for y in sorted(p.year.unique()):
        w = r[(r.year < y) & (r.year >= y - 3)].groupby("nbhd")[["sum", "count"]].sum()
        out.append(pd.DataFrame({"nbhd": w.index.values, "year": y, "geo_turnover": ((w["sum"] + 5 * 0.05) / (w["count"] + 5)).values}))
    return p.merge(pd.concat(out), on=["nbhd", "year"], how="left")


def fit(train, feats, valid=None, rounds=None):
    dtr = lgb.Dataset(train[feats], train.sold.astype(int))
    if valid is not None:
        dv = lgb.Dataset(valid[feats], valid.sold.astype(int))
        m = lgb.train(PARAMS, dtr, 3000, valid_sets=[dv], callbacks=[lgb.early_stopping(150, verbose=False)])
        return m, m.best_iteration
    return lgb.train(PARAMS, dtr, rounds), rounds


def evaluate(df, score, label="sold"):
    y = df[label].astype(int).values
    order = np.argsort(-score)
    base = y.mean()
    rows = []
    for top in (0.01, 0.02, 0.05, 0.10, 0.20, 0.30, 0.50):
        k = int(len(y) * top)
        hit = y[order[:k]].sum()
        rows.append(dict(top_share=top, homes=k, sold=int(hit), hit_rate=hit / k, lift=hit / k / base, share_of_all_sales=hit / y.sum()))
    return dict(homes=len(y), sales=int(y.sum()), base_rate=base, auc=roc_auc_score(y, score),
                avg_precision=average_precision_score(y, score)), pd.DataFrame(rows)


def backtest(p, test_year, feats, tag):
    tr = p[(p.year < test_year - 1)]
    va = p[p.year == test_year - 1]
    te = p[p.year == test_year].copy()
    m, it = fit(tr, feats, va)
    m2, _ = fit(p[p.year < test_year], feats, rounds=int(it * 1.1))     # refit including the tuning year
    te["score"] = m2.predict(te[feats])
    summ, tab = evaluate(te, te.score.values)
    summ.update(test_year=test_year, tag=tag, trees=it)
    return summ, tab, te, m2


def main():
    OUT.mkdir(exist_ok=True)
    panel = prep(pd.read_parquet(WORK / "panel.parquet"))
    parcels = pd.read_parquet(WORK / "parcels.parquet")
    asof = pd.Timestamp((WORK / "asof.txt").read_text().strip())
    lab = panel[panel.sold.notna()].copy()
    lab["sold"] = lab.sold.astype(int)
    today = panel[panel.sold.isna()].copy()
    last_full = int(lab.year.max()) - 1                      # last complete calendar year
    feats = feature_list(panel)
    print(len(feats), "features; last full year", last_full)

    # ---- Backtest A: last full year -------------------------------------------------
    sA, tA, teA, mA = backtest(lab, last_full, feats, "full model")
    print(json.dumps(sA, default=float)); print(tA.round(3).to_string())
    tA.to_csv(OUT / f"backtest_{last_full}.csv", index=False)

    # Sales that closed in the first 90 days were probably already listed on scoring day.
    later = teA[~(teA.sold_month < 3)]
    sA2, tA2 = evaluate(later, later.score.values)
    print("excluding closings in first 90 days:", json.dumps(sA2, default=float)); print(tA2.round(3).to_string())
    tA2.to_csv(OUT / f"backtest_{last_full}_excl_first_90_days.csv", index=False)

    # Simple yardsticks on the same test year
    yard = []
    te = teA
    for name, sc in (("Ownership length only (2-5 yrs first)", -(te.tenure.fillna(40) - 3.5).abs().values),
                     ("Not owner-occupied first", (1 - te.hs1).values + np.random.RandomState(0).rand(len(te)) * 1e-6),
                     ("Recent permit first", -te.p_any_mo.fillna(999).values)):
        s, t = evaluate(te, sc)
        yard.append(dict(model=name, auc=s["auc"], lift_top_5pct=t.lift[2], lift_top_10pct=t.lift[3], capture_top_10pct=t.share_of_all_sales[3], capture_top_20pct=t.share_of_all_sales[4]))
    yard.append(dict(model="First Look score", auc=sA["auc"], lift_top_5pct=tA.lift[2], lift_top_10pct=tA.lift[3], capture_top_10pct=tA.share_of_all_sales[3], capture_top_20pct=tA.share_of_all_sales[4]))

    # Ablations: what each family of signals adds
    for name, drop, geo in (("without permits", ("p_",), False),
                            ("without death / probate / title events", ("death", "probate", "order", "foreclosure", "nominal", "bank_owned"), False),
                            ("without occupancy (homestead) history", ("hs",), False),
                            ("without survey / boundary changes", ("bnd",), False),
                            ("plus neighbourhood turnover + city (NOT used in the score)", (), True)):
        s, t, _, _ = backtest(lab, last_full, feature_list(panel, drop, geo), name)
        yard.append(dict(model="Score " + name, auc=s["auc"], lift_top_5pct=t.lift[2], lift_top_10pct=t.lift[3], capture_top_10pct=t.share_of_all_sales[3], capture_top_20pct=t.share_of_all_sales[4]))
    yard = pd.DataFrame(yard)
    print(yard.round(3).to_string())
    yard.to_csv(OUT / f"backtest_{last_full}_comparisons.csv", index=False)

    # By property type and decile table
    teA["decile"] = pd.qcut(teA.score.rank(method="first"), 10, labels=False) + 1
    dec = teA.groupby("decile").agg(homes=("sold", "size"), sold=("sold", "sum"), rate=("sold", "mean")).sort_index(ascending=False)
    print(dec.round(4)); dec.to_csv(OUT / f"backtest_{last_full}_deciles.csv")

    # ---- Backtest B: current year to date -----------------------------------------------
    sB, tB, teB, mB = backtest(lab, last_full + 1, feats, "current year to date")
    print(json.dumps(sB, default=float)); print(tB.round(3).to_string())
    tB.to_csv(OUT / f"backtest_{last_full + 1}_ytd.csv", index=False)

    # ---- Owner mailing-address add-on (only one short window of evidence exists) ---------------
    sales = pd.read_parquet(WORK / "sales.parquet")
    cut = pd.Timestamp(f"{last_full + 1}-10-07")
    d = teB.merge(parcels[["parcel", "nal_state", "nal_mail_elsewhere"]], on="parcel")
    d = d[~d.parcel.isin(sales[sales.priced & (sales.date >= f"{last_full + 1}-01-01") & (sales.date < cut)].parcel) & d.nal_state.ne("")]
    d["y"] = d.parcel.isin(sales[sales.market & (sales.date >= cut)].parcel).astype(int)
    oos = d.nal_state.ne("FL")
    groups = {"hs_out_of_state": (d.hs1 == 1) & oos, "nonhs_out_of_state": (d.hs1 == 0) & oos,
              "hs_mail_elsewhere_fl": (d.hs1 == 1) & ~oos & d.nal_mail_elsewhere,
              "nonhs_mail_elsewhere_fl": (d.hs1 == 0) & ~oos & d.nal_mail_elsewhere}
    # expected sales in each group if the address told us nothing beyond the score
    scale = d.y.sum() / d.score.sum()
    addon = {}
    for g, m in groups.items():
        obs, exp, n = int(d.y[m].sum()), float(d.score[m].sum() * scale), int(m.sum())
        raw = obs / exp if exp else np.nan
        shrunk = (obs + 10) / (exp + 10)            # pull toward 1.0: ten "pseudo-sales" of caution
        addon[g] = dict(homes=n, sales=obs, expected_from_score=round(exp, 1), ratio=round(raw, 2), multiplier_used=round(float(np.clip(shrunk, 0.8, 4.0)), 2))
    print(json.dumps(addon, indent=1))
    pd.DataFrame(addon).T.to_csv(OUT / "owner_address_addon.csv")

    # ---- Final model: everything we have, then score today ------------------------------------
    final, _ = fit(lab, feats, rounds=int(sB["trees"] * 1.1))
    today["p_raw"] = final.predict(today[feats])
    contrib = final.predict(today[feats], pred_contrib=True)[:, :-1]

    t = today.merge(parcels[["parcel", "situs", "situs_city", "situs_zip", "mail_state", "mail_elsewhere", "use_desc"]], on="parcel", how="left")
    oos = t.mail_state.ne("FL") & t.mail_state.ne("")
    # The roll's homestead flag describes whoever owned the home on 1 Jan, so the address add-on is
    # only applied where the home has not changed hands since then (same rule as in the test above).
    roll_date = pd.Timestamp(f"{last_full + 1}-01-01")
    same_owner = ~(t.tenure < (asof - roll_date).days / 365.25 + 0.01)
    mult = np.ones(len(t))
    flag = np.array([""] * len(t), dtype=object)
    for g, m, text in (("hs_out_of_state", (t.hs1 == 1) & oos, "homesteaded but owner's mail now goes out of state"),
                       ("nonhs_out_of_state", (t.hs1 == 0) & oos, "out-of-state owner"),
                       ("hs_mail_elsewhere_fl", (t.hs1 == 1) & ~oos & t.mail_elsewhere.fillna(False), "homesteaded but mail goes to another address"),
                       ("nonhs_mail_elsewhere_fl", (t.hs1 == 0) & ~oos & t.mail_elsewhere.fillna(False), "absentee owner (in-state)")):
        k = addon[g]["multiplier_used"]
        m = (m & same_owner).values
        mult[m] = k
        if k >= 1.15:
            flag[m] = text
    odds = t.p_raw / (1 - t.p_raw) * mult
    p = odds / (1 + odds)
    # anchor the average to the most recent 12 months' actual sale rate
    recent = lab[lab.year == last_full + 1].sold.mean() * 365 / max((asof - pd.Timestamp(f"{last_full + 1}-01-01")).days, 1)
    k = recent / p.mean()
    t["chance_12mo"] = (p * k).clip(0, 0.95)
    t["score"] = (t.chance_12mo.rank(pct=True) * 100).round(1)
    t["times_average"] = (t.chance_12mo / t.chance_12mo.mean()).round(2)

    EVENT_KEYS = ("death", "probate", "order", "foreclosure", "nominal")

    def present(key, i):
        """Only name an event or permit as a reason if it is really on the record for this home."""
        if key.startswith("p_") or key in EVENT_KEYS:
            col = "p_any_mo" if key in ("p_amt", "p_cats") else f"{key}_mo"
            v = t[col].iat[i] if col in t.columns else np.nan
            return pd.notna(v) and v <= 36
        if key == "bnd_chg":
            return t.bnd_chg.iat[i] == 1 or t.bnd_chg_2.iat[i] == 1
        if key in ("hs_lost", "bank_owned"):
            return t[key].iat[i] == 1
        if key == "hs1":
            return t.hs1.iat[i] == 0
        if key == "tenure":
            return 1 <= (t.tenure.iat[i] if pd.notna(t.tenure.iat[i]) else 99) < 8
        if key == "any_deed_mo":
            return pd.notna(t.any_deed_mo.iat[i]) and t.any_deed_mo.iat[i] <= 24
        if key == "value_vs_paid":
            return pd.notna(t.value_vs_paid.iat[i]) and t.value_vs_paid.iat[i] >= 1.3
        return True

    skip = ("occupancy history", "ownership length", "building age", "lot size", "property type")
    keys = sorted(REASONS, key=len, reverse=True)

    def reasons(i):
        c = contrib[i]
        out = [flag[i]] if flag[i] else []
        if pd.notna(t.tenure.iat[i]) and t.tenure.iat[i] < 1:
            out.append("bought within the past year")
        for j in np.argsort(-c)[:10]:
            if c[j] <= 0.05 or len(out) >= 3:
                break
            f = feats[j]
            key = next((k2 for k2 in keys if f == k2 or f.startswith(k2 + "_")), None)
            txt = REASONS.get(key)
            if txt and txt not in out and "profile" not in txt and txt not in skip and present(key, i):
                out.append(txt)
        return "; ".join(out)
    t["top_reasons"] = [reasons(i) for i in range(len(t))]
    t["owner_occupied"] = t.hs1.map({1: "yes", 0: "no"})
    cols = ["parcel", "situs", "situs_city", "situs_zip", "ptype", "score", "chance_12mo", "times_average", "top_reasons",
            "owner_occupied", "tenure", "jv", "sqft", "age"]
    out = t[cols].rename(columns={"situs": "address", "situs_city": "city", "situs_zip": "zip", "ptype": "type",
                                  "tenure": "years_owned", "jv": "appraiser_value", "age": "building_age"})
    out["chance_12mo"] = out.chance_12mo.round(4)
    out["years_owned"] = out.years_owned.round(1)
    out = out.sort_values("score", ascending=False)
    out.to_csv(OUT / "scores_current.csv", index=False)
    print(out.head(15).to_string())
    print(out.chance_12mo.describe().round(4).to_dict())

    imp = pd.DataFrame({"feature": feats, "gain": final.feature_importance("gain")}).sort_values("gain", ascending=False)
    imp["share"] = imp.gain / imp.gain.sum()
    imp.to_csv(OUT / "feature_importance.csv", index=False)
    print(imp.head(25).round(3).to_string())

    tiers = out.assign(tier=pd.cut(out.score, [0, 50, 80, 90, 95, 99, 100], labels=["bottom half", "50-80", "80-90", "90-95", "95-99", "top 1%"]))
    ts = tiers.groupby("tier").agg(homes=("parcel", "size"), avg_chance=("chance_12mo", "mean"), expected_sales=("chance_12mo", "sum")).round(3)
    print(ts); ts.to_csv(OUT / "score_tiers_current.csv")
    json.dump(dict(asof=str(asof.date()), last_full_year=last_full, backtest=sA, backtest_excl_90d=sA2, backtest_ytd=sB,
                   homes_scored=len(out), features=len(feats)), open(OUT / "model_summary.json", "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
