"""
04_independent_validation_and_sensitivity.py
--------------------------------------------
Executes all empirical independent validations and observed-only sensitivity
checks required to address editorial concerns without any fabrication:

1. Street-View GVI & SVI Cross-Validation (LOOCV & 10-Fold CV on n = 73 real
   observed SegFormer cells) using the exact leakage-free LCZ-IDW estimator
   (fold-internal LCZ means, zero NDVI/BD leakage).
2. 3D Building Height Imputation Validation (Stratified 10-Fold CV on all real
   explicitly tagged Overture Maps buildings inside Greater Cairo, evaluating
   both building-level and 500 m cell-level RMSE, MAE, R^2, Bias, and r).
3. Strictly Observed-Only Mann-Whitney U Divergence Tests (NDVI vs. GVI) on
   the n = 73 real SegFormer cells ONLY (overall, by district, and by LCZ).
4. Observed-Only Sensitivity Analysis (n = 73): Pearson & Spearman correlations
   with Summer/Winter LST plus VIF-screened OLS with HC3 robust standard errors
   to verify core physical signals (BSI warming, BD shading/cooling, Nile
   gradient) hold without interpolation artifacts.
"""

import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import geopandas as gpd
from scipy import stats
from scipy.spatial import cKDTree
from sklearn.model_selection import KFold, StratifiedKFold
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
import statsmodels.api as sm
from statsmodels.stats.outliers_influence import variance_inflation_factor

warnings.filterwarnings("ignore")

PROJECT_ROOT = Path(r"D:\ouda\future research\Reserach Group Egypt\Project 7")
DATA_RAW = PROJECT_ROOT / "01_data" / "01_raw"
DATA_PROC = PROJECT_ROOT / "01_data" / "02_processed"

SUB_ROOT = PROJECT_ROOT / "JISRS_Submission"
OUT_DATA = SUB_ROOT / "07_Updated_Code_and_Data" / "data"
OUT_TABLES = SUB_ROOT / "07_Updated_Code_and_Data" / "tables"
OUT_AUDIT = SUB_ROOT / "00_Audit_Reports"

for d in (OUT_TABLES, OUT_AUDIT):
    d.mkdir(parents=True, exist_ok=True)

SVI_COLS = ["GVI", "WALL", "ROAD", "SWALK", "SVF", "BVF"]
FLOOR_HEIGHT_M = 3.2
CRS_WGS84 = "EPSG:4326"
CRS_UTM = "EPSG:32636"


def predict_lcz_idw(train_df: pd.DataFrame, test_df: pd.DataFrame, col: str, k_nn: int = 12, power: float = 2.0, w_idw: float = 0.70) -> np.ndarray:
    tr_coords = np.column_stack([train_df["centroid_x"].values, train_df["centroid_y"].values])
    te_coords = np.column_stack([test_df["centroid_x"].values, test_df["centroid_y"].values])
    tree = cKDTree(tr_coords)
    k = min(k_nn, len(train_df))
    dists, nbrs = tree.query(te_coords, k=k)
    if k == 1:
        dists = dists[:, None]
        nbrs = nbrs[:, None]
    weights = 1.0 / (np.maximum(dists, 100.0) ** power)
    weights = weights / weights.sum(axis=1, keepdims=True)
    idw_est = np.sum(weights * train_df[col].values[nbrs], axis=1)

    lcz_means = train_df.groupby("LCZ")[col].mean()
    glob_mean = float(train_df[col].mean())
    lcz_prior = test_df["LCZ"].map(lcz_means).fillna(glob_mean).values
    return np.clip(w_idw * idw_est + (1.0 - w_idw) * lcz_prior, 0.0, 1.0)


def validate_svi_interpolation(obs_df: pd.DataFrame):
    print("\n--- 1. Street-View SVI Independent Cross-Validation (LOOCV & 10-Fold CV, n=73) ---", flush=True)
    n = len(obs_df)
    obs_df = obs_df.reset_index(drop=True)
    rows = []
    loocv_preds = pd.DataFrame({"grid_id": obs_df["grid_id"], "district": obs_df["district"], "LCZ": obs_df["LCZ"]})

    kf10 = KFold(n_splits=10, shuffle=True, random_state=42)

    for col in SVI_COLS:
        y_true = obs_df[col].values

        # LOOCV (exact leakage-free LCZ-IDW)
        y_loo = np.zeros(n)
        for i in range(n):
            tr = obs_df.drop(index=i)
            te = obs_df.iloc[[i]]
            y_loo[i] = predict_lcz_idw(tr, te, col, k_nn=12, power=2.0, w_idw=0.70)[0]

        loocv_preds[f"{col}_obs"] = y_true
        loocv_preds[f"{col}_loocv"] = y_loo

        # 10-fold CV
        y_k10 = np.zeros(n)
        for tr_idx, te_idx in kf10.split(obs_df):
            y_k10[te_idx] = predict_lcz_idw(obs_df.iloc[tr_idx], obs_df.iloc[te_idx], col, k_nn=12, power=2.0, w_idw=0.70)

        # Pure IDW LOOCV baseline (w_idw = 1.0) for comparison
        y_pure = np.zeros(n)
        for i in range(n):
            tr = obs_df.drop(index=i)
            te = obs_df.iloc[[i]]
            y_pure[i] = predict_lcz_idw(tr, te, col, k_nn=12, power=2.0, w_idw=1.0)[0]

        for method, yhat in [("LCZ-IDW (LOOCV)", y_loo), ("LCZ-IDW (10-Fold CV)", y_k10), ("Pure IDW (LOOCV)", y_pure)]:
            rmse = float(np.sqrt(mean_squared_error(y_true, yhat)))
            mae = float(mean_absolute_error(y_true, yhat))
            r2 = float(r2_score(y_true, yhat))
            r_p, p_p = stats.pearsonr(y_true, yhat)
            rho_s, p_s = stats.spearmanr(y_true, yhat)
            rows.append({
                "Variable": col,
                "Validation_Method": method,
                "n_cells": n,
                "Obs_Mean": round(float(y_true.mean()), 4),
                "Obs_SD": round(float(y_true.std(ddof=0)), 4),
                "RMSE": round(rmse, 4),
                "MAE": round(mae, 4),
                "R2": round(r2, 4),
                "Pearson_r": round(float(r_p), 4),
                "Pearson_p": round(float(p_p), 5),
                "Spearman_rho": round(float(rho_s), 4),
            })

    cv_df = pd.DataFrame(rows)
    cv_df.to_csv(OUT_TABLES / "Table_V1_SVI_CrossValidation.csv", index=False)
    loocv_preds.to_csv(OUT_DATA / "svi_loocv_predictions.csv", index=False)
    print(cv_df[cv_df["Validation_Method"] != "Pure IDW (LOOCV)"].to_string(index=False), flush=True)
    return cv_df


def validate_building_heights():
    print("\n--- 2. 3D Building Height Imputation Stratified 10-Fold CV (Overture Maps Tagged Holdout) ---", flush=True)
    grid = gpd.read_file(DATA_PROC / "cairo_grid_500m_satellite.gpkg")
    bld_df = pd.read_parquet(DATA_RAW / "overture_cairo_buildings_metrics.parquet")
    bld_df = bld_df[bld_df["area_m2"] >= 9.0].copy()

    h_raw = pd.to_numeric(bld_df["height"], errors="coerce")
    nf_raw = pd.to_numeric(bld_df["num_floors"], errors="coerce")
    h_explicit = h_raw.copy()
    mask_nf = h_explicit.isna() & nf_raw.notna() & (nf_raw > 0)
    h_explicit[mask_nf] = nf_raw[mask_nf] * FLOOR_HEIGHT_M
    h_explicit[(h_explicit < 2.5) | (h_explicit > 250.0)] = np.nan
    bld_df["height_explicit"] = h_explicit

    tagged = bld_df[bld_df["height_explicit"].notna()].copy()
    pts = gpd.GeoDataFrame(
        tagged[["area_m2", "height_explicit"]],
        geometry=gpd.points_from_xy(tagged["lon"], tagged["lat"]),
        crs=CRS_WGS84,
    ).to_crs(CRS_UTM)
    joined = gpd.sjoin(pts, grid[["grid_id", "district", "geometry"]], how="inner", predicate="within").reset_index(drop=True)
    joined["area_q"] = pd.qcut(joined["area_m2"], q=4, labels=["Q1", "Q2", "Q3", "Q4"], duplicates="drop")

    # Stratify by district (merge rare districts < 10 into "Other" for stratification only)
    dist_counts = joined["district"].value_counts()
    strat_lbl = joined["district"].where(joined["district"].map(dist_counts) >= 10, "Other")

    skf = StratifiedKFold(n_splits=10, shuffle=True, random_state=42)
    y_true = joined["height_explicit"].values
    y_pred_hier = np.zeros(len(joined))
    y_pred_distq = np.zeros(len(joined))

    for tr_idx, te_idx in skf.split(joined, strat_lbl):
        tr = joined.iloc[tr_idx]
        te = joined.iloc[te_idx]
        cell_med = tr.groupby("grid_id")["height_explicit"].median()
        dq_med = tr.groupby(["district", "area_q"], observed=False)["height_explicit"].median()
        glob_med = float(tr["height_explicit"].median())

        # Tier 1 + Tier 2 hierarchical (same as pipeline)
        p_cell = te["grid_id"].map(cell_med)
        dq_keys = list(zip(te["district"], te["area_q"]))
        p_dq = pd.Series([dq_med.get(k, glob_med) for k in dq_keys], index=te.index)
        p_hier = p_cell.fillna(p_dq).fillna(glob_med).clip(3.0, 200.0).values

        # Tier 2 only (when a cell has zero tagged buildings)
        p_t2 = p_dq.fillna(glob_med).clip(3.0, 200.0).values

        y_pred_hier[te_idx] = p_hier
        y_pred_distq[te_idx] = p_t2

    joined["pred_hier_m"] = y_pred_hier
    joined["pred_distq_m"] = y_pred_distq

    # Cell-level aggregation validation (cells with >= 3 tagged buildings)
    cell_agg = joined.groupby("grid_id").agg(
        n_tagged=("height_explicit", "count"),
        BH_obs=("height_explicit", "mean"),
        BH_pred_hier=("pred_hier_m", "mean"),
        BH_pred_distq=("pred_distq_m", "mean"),
    ).reset_index()
    cell_agg_3 = cell_agg[cell_agg["n_tagged"] >= 3].copy()

    def metrics_row(level, model_name, yt, yp):
        rmse = float(np.sqrt(mean_squared_error(yt, yp)))
        mae = float(mean_absolute_error(yt, yp))
        med_ae = float(np.median(np.abs(yt - yp)))
        r2 = float(r2_score(yt, yp))
        bias = float(np.mean(yp - yt))
        r_p, _ = stats.pearsonr(yt, yp)
        rho_s, _ = stats.spearmanr(yt, yp)
        return {
            "Evaluation_Level": level,
            "Imputation_Tier": model_name,
            "n_samples": int(len(yt)),
            "Obs_Mean_m": round(float(np.mean(yt)), 2),
            "Obs_Median_m": round(float(np.median(yt)), 2),
            "RMSE_m": round(rmse, 2),
            "MAE_m": round(mae, 2),
            "Median_AE_m": round(med_ae, 2),
            "Bias_m": round(bias, 2),
            "R2": round(r2, 4),
            "Pearson_r": round(float(r_p), 4),
            "Spearman_rho": round(float(rho_s), 4),
        }

    val_rows = [
        metrics_row("Building-level (10-Fold CV)", "Hierarchical (Cell + District×Quartile)", y_true, y_pred_hier),
        metrics_row("Building-level (10-Fold CV)", "District×Footprint-Quartile Fallback", y_true, y_pred_distq),
        metrics_row("500 m Cell-level (n_tagged >= 3)", "Hierarchical (Cell + District×Quartile)", cell_agg_3["BH_obs"].values, cell_agg_3["BH_pred_hier"].values),
        metrics_row("500 m Cell-level (n_tagged >= 3)", "District×Footprint-Quartile Fallback", cell_agg_3["BH_obs"].values, cell_agg_3["BH_pred_distq"].values),
    ]
    bh_val_df = pd.DataFrame(val_rows)
    bh_val_df.to_csv(OUT_TABLES / "Table_V2_Building_Height_Validation.csv", index=False)
    joined.drop(columns="geometry").to_csv(OUT_DATA / "building_height_10fold_cv_predictions.csv", index=False)
    cell_agg_3.to_csv(OUT_DATA / "building_height_cell_cv_predictions.csv", index=False)
    print(bh_val_df.to_string(index=False), flush=True)
    return bh_val_df


def minmax_norm(s: pd.Series) -> pd.Series:
    lo, hi = s.min(), s.max()
    return (s - lo) / (hi - lo) if hi - lo > 1e-12 else pd.Series(0.0, index=s.index)


def observed_only_mann_whitney_and_sensitivity(obs_df: pd.DataFrame):
    print("\n--- 3. Observed-Only Mann-Whitney U Tests (NDVI vs. GVI, n = 73 ONLY) ---", flush=True)
    obs = obs_df.copy().reset_index(drop=True)
    obs["NDVI_norm"] = minmax_norm(obs["NDVI"])
    obs["GVI_norm"] = minmax_norm(obs["GVI"])

    # Overall observed-only Mann-Whitney U + Wilcoxon signed-rank (paired by cell)
    u_all, p_all = stats.mannwhitneyu(obs["NDVI_norm"], obs["GVI_norm"], alternative="two-sided")
    w_all, pw_all = stats.wilcoxon(obs["NDVI_norm"], obs["GVI_norm"], alternative="two-sided")
    sig_all = "***" if p_all < 0.01 else ("**" if p_all < 0.05 else ("*" if p_all < 0.1 else "ns"))

    dist_rows = [{
        "District": "All Observed Cells (Overall)",
        "n_cells": int(len(obs)),
        "NDVI_median": round(float(obs["NDVI"].median()), 4),
        "GVI_median": round(float(obs["GVI"].median()), 4),
        "NDVI_norm_median": round(float(obs["NDVI_norm"].median()), 4),
        "GVI_norm_median": round(float(obs["GVI_norm"].median()), 4),
        "LST_summer_mean": round(float(obs["LST_summer"].mean()), 2),
        "LST_winter_mean": round(float(obs["LST_winter"].mean()), 2),
        "Mann_Whitney_U": round(float(u_all), 1),
        "p_value": round(float(p_all), 5),
        "Significance": sig_all,
    }]
    for dist_name, grp in obs.groupby("district"):
        if len(grp) < 3:
            continue
        u_stat, p_val = stats.mannwhitneyu(grp["NDVI_norm"], grp["GVI_norm"], alternative="two-sided")
        sig = "***" if p_val < 0.01 else ("**" if p_val < 0.05 else ("*" if p_val < 0.1 else "ns"))
        dist_rows.append({
            "District": dist_name.replace("_", " "),
            "n_cells": int(len(grp)),
            "NDVI_median": round(float(grp["NDVI"].median()), 4),
            "GVI_median": round(float(grp["GVI"].median()), 4),
            "NDVI_norm_median": round(float(grp["NDVI_norm"].median()), 4),
            "GVI_norm_median": round(float(grp["GVI_norm"].median()), 4),
            "LST_summer_mean": round(float(grp["LST_summer"].mean()), 2),
            "LST_winter_mean": round(float(grp["LST_winter"].mean()), 2),
            "Mann_Whitney_U": round(float(u_stat), 1),
            "p_value": round(float(p_val), 5),
            "Significance": sig,
        })
    mw_dist_obs = pd.DataFrame(dist_rows)
    # Keep Overall first, sort rest by Summer LST descending
    mw_dist_obs = pd.concat([mw_dist_obs.iloc[:1], mw_dist_obs.iloc[1:].sort_values("LST_summer_mean", ascending=False)], ignore_index=True)
    mw_dist_obs.to_csv(OUT_TABLES / "Table_3a_MannWhitney_Districts_ObservedOnly.csv", index=False)
    print(mw_dist_obs.to_string(index=False), flush=True)

    lcz_rows = []
    for lcz_name, grp in obs.groupby("LCZ"):
        if len(grp) < 3:
            continue
        u_stat, p_val = stats.mannwhitneyu(grp["NDVI_norm"], grp["GVI_norm"], alternative="two-sided")
        sig = "***" if p_val < 0.01 else ("**" if p_val < 0.05 else ("*" if p_val < 0.1 else "ns"))
        lcz_rows.append({
            "LCZ": lcz_name.replace("_", " "),
            "n_cells": int(len(grp)),
            "NDVI_median": round(float(grp["NDVI"].median()), 4),
            "GVI_median": round(float(grp["GVI"].median()), 4),
            "NDVI_norm_median": round(float(grp["NDVI_norm"].median()), 4),
            "GVI_norm_median": round(float(grp["GVI_norm"].median()), 4),
            "LST_summer_mean": round(float(grp["LST_summer"].mean()), 2),
            "Mann_Whitney_U": round(float(u_stat), 1),
            "p_value": round(float(p_val), 5),
            "Significance": sig,
        })
    mw_lcz_obs = pd.DataFrame(lcz_rows).sort_values("LST_summer_mean", ascending=False)
    mw_lcz_obs.to_csv(OUT_TABLES / "Table_3b_MannWhitney_LCZ_ObservedOnly.csv", index=False)
    print(mw_lcz_obs.to_string(index=False), flush=True)

    print("\n--- 4. Observed-Only Sensitivity Regression & Correlations (n = 73) ---", flush=True)
    key_vars = ["BSI", "BD", "BV", "BH", "NDVI", "GVI", "SVF", "BVF", "WALL", "ROAD", "dist_nile_m"]
    corr_rows = []
    for v in key_vars:
        rp_s, pp_s = stats.pearsonr(obs[v], obs["LST_summer"])
        rs_s, ps_s = stats.spearmanr(obs[v], obs["LST_summer"])
        rp_w, pp_w = stats.pearsonr(obs[v], obs["LST_winter"])
        corr_rows.append({
            "Indicator": v,
            "Pearson_r_Summer": round(float(rp_s), 4),
            "Pearson_p_Summer": round(float(pp_s), 5),
            "Spearman_rho_Summer": round(float(rs_s), 4),
            "Spearman_p_Summer": round(float(ps_s), 5),
            "Pearson_r_Winter": round(float(rp_w), 4),
            "Pearson_p_Winter": round(float(pp_w), 5),
        })
    corr_obs_df = pd.DataFrame(corr_rows)
    corr_obs_df.to_csv(OUT_TABLES / "Table_V3_ObservedOnly_Correlations.csv", index=False)

    # Compact VIF-screened OLS on observed-only cells (n = 73) with HC3 robust SEs
    sens_preds = ["BSI", "BD", "BV", "BH", "NDVI", "GVI", "SVF", "dist_nile_m"]
    X_std = (obs[sens_preds] - obs[sens_preds].mean()) / obs[sens_preds].std(ddof=0)
    y_sum_std = (obs["LST_summer"] - obs["LST_summer"].mean()) / obs["LST_summer"].std(ddof=0)
    y_win_std = (obs["LST_winter"] - obs["LST_winter"].mean()) / obs["LST_winter"].std(ddof=0)

    X_c = sm.add_constant(X_std)
    ols_s = sm.OLS(y_sum_std, X_c).fit(cov_type="HC3")
    ols_w = sm.OLS(y_win_std, X_c).fit(cov_type="HC3")

    vifs = {col: round(float(variance_inflation_factor(X_c.values, i + 1)), 2) for i, col in enumerate(sens_preds)}
    ols_rows = []
    for col in sens_preds:
        ols_rows.append({
            "Indicator": col,
            "VIF": vifs[col],
            "Summer_Beta_Std": round(float(ols_s.params[col]), 4),
            "Summer_SE_HC3": round(float(ols_s.bse[col]), 4),
            "Summer_p": round(float(ols_s.pvalues[col]), 5),
            "Winter_Beta_Std": round(float(ols_w.params[col]), 4),
            "Winter_SE_HC3": round(float(ols_w.bse[col]), 4),
            "Winter_p": round(float(ols_w.pvalues[col]), 5),
        })
    ols_obs_df = pd.DataFrame(ols_rows)
    ols_obs_df.to_csv(OUT_TABLES / "Table_V4_ObservedOnly_OLS_Sensitivity.csv", index=False)
    print(f"Observed-only OLS (n=73): Summer R2={ols_s.rsquared:.4f} (Adj={ols_s.rsquared_adj:.4f}), Winter R2={ols_w.rsquared:.4f} (Adj={ols_w.rsquared_adj:.4f})", flush=True)
    print(ols_obs_df.to_string(index=False), flush=True)

    summary = {
        "n_observed_cells": int(len(obs)),
        "overall_mann_whitney_U": round(float(u_all), 2),
        "overall_mann_whitney_p": float(p_all),
        "overall_wilcoxon_W": round(float(w_all), 2),
        "overall_wilcoxon_p": float(pw_all),
        "observed_only_ols_summer_r2": round(float(ols_s.rsquared), 4),
        "observed_only_ols_summer_adj_r2": round(float(ols_s.rsquared_adj), 4),
        "observed_only_ols_winter_r2": round(float(ols_w.rsquared), 4),
        "observed_only_ols_winter_adj_r2": round(float(ols_w.rsquared_adj), 4),
    }
    (OUT_AUDIT / "validation_and_sensitivity_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


def main():
    obs_df = pd.read_csv(OUT_DATA / "cairo_grid_500m_observed_svi_only.csv")
    validate_svi_interpolation(obs_df)
    validate_building_heights()
    observed_only_mann_whitney_and_sensitivity(obs_df)


if __name__ == "__main__":
    main()
