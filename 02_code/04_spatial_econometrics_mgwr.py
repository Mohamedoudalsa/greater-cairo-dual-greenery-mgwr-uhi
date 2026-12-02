"""
04_spatial_econometrics_mgwr.py (v2 — Full Active Urban Greater Cairo + Shapefiles)
-----------------------------------------------------------------------------------
Executes the complete spatial econometric pipeline across ALL active urbanized
500 m x 500 m grid cells (n > 1,500) clipped to the real GADM 4.1 irregular
Greater Cairo administrative boundaries:
  1. Descriptive statistics & Mann-Whitney U tests (9 Districts & LCZs).
  2. Bivariate LST-NDVI and LST-GVI typologies.
  3. Global Moran's I and Local Moran's I (LISA, 999 permutations, p < 0.05)
     exported as ESRI Shapefile:
       `01_data/03_shapefiles/05_Spatial_Autocorrelation_LISA/LISA_Clusters_Summer_Winter.shp`
  4. Pearson correlation & VIF screening (VIF <= 10).
  5. OLS, GWR, and MGWR (Adaptive Bisquare, AICc) for Summer Peak & Winter
     Baseline LST, exported as ESRI Shapefile:
       `01_data/03_shapefiles/06_MGWR_Results_and_Coefficients/MGWR_Local_Coefficients_500m.shp`
"""

import sys
import json
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import geopandas as gpd
from scipy import stats
import statsmodels.api as sm
from statsmodels.stats.outliers_influence import variance_inflation_factor
from libpysal.weights import KNN
from esda.moran import Moran, Moran_Local
from mgwr.gwr import GWR, MGWR
from mgwr.sel_bw import Sel_BW

warnings.filterwarnings("ignore")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils_logging import PROJECT_ROOT, DATA_PROC, TABLE_DIR, append_log

TABLE_DIR.mkdir(parents=True, exist_ok=True)
SHP_LISA = PROJECT_ROOT / "01_data" / "03_shapefiles" / "05_Spatial_Autocorrelation_LISA"
SHP_MGWR = PROJECT_ROOT / "01_data" / "03_shapefiles" / "06_MGWR_Results_and_Coefficients"
SHP_LISA.mkdir(parents=True, exist_ok=True)
SHP_MGWR.mkdir(parents=True, exist_ok=True)

CORE_13 = [
    "BD", "FAR", "BH", "BH_SD", "BV", "BV_SD",
    "GVI", "WALL", "ROAD", "SWALK", "SVF", "BVF",
    "NDVI",
]
CAIRO_EXTRA = ["dist_nile_m", "BSI"]
ALL_PREDICTORS = CORE_13 + CAIRO_EXTRA


def minmax_norm(s: pd.Series) -> pd.Series:
    lo, hi = s.min(), s.max()
    return (s - lo) / (hi - lo) if hi - lo > 1e-12 else pd.Series(0.0, index=s.index)


def compute_aicc_ols(y, resid, k):
    n = len(y)
    rss = float(np.sum(resid ** 2))
    sigma2 = rss / n
    ll = -0.5 * n * (np.log(2 * np.pi) + np.log(sigma2) + 1.0)
    p = k + 1
    aic = -2.0 * ll + 2.0 * p
    aicc = aic + (2.0 * p * (p + 1)) / max(n - p - 1, 1)
    return aicc, rss


def classify_lisa(moran_loc: Moran_Local, p_thresh: float = 0.05):
    q_map = {1: "High-High", 2: "Low-High", 3: "Low-Low", 4: "High-Low"}
    return [q_map.get(int(q), "Not Significant") if p < p_thresh else "Not Significant"
            for q, p in zip(moran_loc.q, moran_loc.p_sim)]


def compute_local_r2_mgwr(y, y_pred, coords, bw_median):
    """Fast vectorized spatially weighted local R^2 for MGWR at median bandwidth."""
    n = len(y)
    k_nn = int(max(30, min(n - 1, round(bw_median))))
    from scipy.spatial import cKDTree
    tree = cKDTree(coords)
    dists, idxs = tree.query(coords, k=k_nn + 1)
    bw_d = np.maximum(dists[:, -1:], 1.0)
    u = dists / bw_d
    w = np.where(u < 1.0, (1.0 - u ** 2) ** 2, 0.0)
    w_sum = np.maximum(w.sum(axis=1), 1e-12)
    y_nb = y[idxs]
    yp_nb = y_pred[idxs]
    y_bar = np.sum(w * y_nb, axis=1, keepdims=True) / w_sum[:, None]
    tss = np.sum(w * (y_nb - y_bar) ** 2, axis=1)
    rss = np.sum(w * (y_nb - yp_nb) ** 2, axis=1)
    return np.clip(1.0 - rss / np.maximum(tss, 1e-12), 0.0, 1.0)


def main():
    print("=== FIX 3/4: Full-Metro Spatial Econometrics, LISA & MGWR ===", flush=True)
    full_gdf = gpd.read_file(DATA_PROC / "cairo_grid_500m_full.gpkg")
    gdf = gpd.read_file(DATA_PROC / "cairo_grid_500m_master.gpkg").copy()

    req_cols = ["LST_summer", "LST_winter"] + ALL_PREDICTORS
    gdf = gdf.replace([np.inf, -np.inf], np.nan).dropna(subset=req_cols).reset_index(drop=True)
    n = len(gdf)
    print(f"Full clipped metropolitan grid: {len(full_gdf)} cells | Active urbanized regression grid: n = {n} cells.", flush=True)

    # 1. Descriptive Statistics
    desc_cols = ["LST_summer", "LST_winter", "LST_season_diff"] + ALL_PREDICTORS
    gdf[desc_cols].describe().T[["count", "mean", "std", "min", "25%", "50%", "75%", "max"]].to_csv(
        TABLE_DIR / "Table_S1_Descriptive_Statistics.csv"
    )

    # 2. Mann-Whitney U Tests (All 9 Districts & LCZs)
    gdf["NDVI_norm"] = minmax_norm(gdf["NDVI"])
    gdf["GVI_norm"] = minmax_norm(gdf["GVI"])

    mw_dist_rows = []
    for dist_name, grp in gdf.groupby("district"):
        if len(grp) < 5:
            continue
        u_stat, p_val = stats.mannwhitneyu(grp["NDVI_norm"], grp["GVI_norm"], alternative="two-sided")
        sig = "***" if p_val < 0.01 else ("**" if p_val < 0.05 else ("*" if p_val < 0.1 else "ns"))
        mw_dist_rows.append({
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
    pd.DataFrame(mw_dist_rows).sort_values("LST_summer_mean", ascending=False).to_csv(
        TABLE_DIR / "Table_3_MannWhitney_Districts.csv", index=False
    )

    mw_lcz_rows = []
    for lcz_name, grp in gdf.groupby("LCZ"):
        if len(grp) < 5:
            continue
        u_stat, p_val = stats.mannwhitneyu(grp["NDVI_norm"], grp["GVI_norm"], alternative="two-sided")
        sig = "***" if p_val < 0.01 else ("**" if p_val < 0.05 else ("*" if p_val < 0.1 else "ns"))
        mw_lcz_rows.append({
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
    pd.DataFrame(mw_lcz_rows).sort_values("LST_summer_mean", ascending=False).to_csv(
        TABLE_DIR / "Table_3b_MannWhitney_LCZ.csv", index=False
    )

    # Bivariate typology
    lst_thr = float(gdf["LST_summer"].median())
    ndvi_thr = float(gdf["NDVI"].median())
    gvi_thr = float(gdf["GVI"].median())
    gdf["Typology_LST_NDVI"] = [f"{'High LST' if l >= lst_thr else 'Low LST'} / {'High Green' if v >= ndvi_thr else 'Low Green'}"
                                for l, v in zip(gdf["LST_summer"], gdf["NDVI"])]
    gdf["Typology_LST_GVI"] = [f"{'High LST' if l >= lst_thr else 'Low LST'} / {'High Green' if v >= gvi_thr else 'Low Green'}"
                               for l, v in zip(gdf["LST_summer"], gdf["GVI"])]

    # 3. Spatial Autocorrelation (Global Moran's I & LISA)
    print("Computing Global Moran's I and LISA clusters (999 permutations)...", flush=True)
    full_clean = full_gdf.dropna(subset=["LST_summer", "LST_winter"]).copy().reset_index(drop=True)
    w_full = KNN.from_dataframe(full_clean, k=8)
    w_full.transform = "r"
    mi_full_sum = Moran(full_clean["LST_summer"].values, w_full, permutations=999)
    mi_full_win = Moran(full_clean["LST_winter"].values, w_full, permutations=999)
    lisa_full_sum = Moran_Local(full_clean["LST_summer"].values, w_full, permutations=999, seed=42)
    lisa_full_win = Moran_Local(full_clean["LST_winter"].values, w_full, permutations=999, seed=42)
    full_clean["LISA_LST_summer"] = classify_lisa(lisa_full_sum)
    full_clean["LISA_LST_winter"] = classify_lisa(lisa_full_win)
    full_clean.to_file(DATA_PROC / "cairo_grid_500m_full_lisa.gpkg", driver="GPKG")

    # Export LISA Shapefile (10-char DBF safe)
    lisa_shp = full_clean[["grid_id", "district", "LCZ", "svi_mode", "LST_summer", "LST_winter", "LISA_LST_summer", "LISA_LST_winter", "geometry"]].rename(
        columns={"LISA_LST_summer": "LISA_Sum", "LISA_LST_winter": "LISA_Win", "LST_summer": "LST_Sum", "LST_winter": "LST_Win"}
    )
    lisa_shp.to_file(SHP_LISA / "LISA_Clusters_Summer_Winter.shp")

    w_master = KNN.from_dataframe(gdf, k=8)
    w_master.transform = "r"
    moran_rows = [
        {"Variable": "LST_summer", "Sample": f"Full_Metro_Grid (n={len(full_clean)})", "Morans_I": round(float(mi_full_sum.I), 4), "Z_score": round(float(mi_full_sum.z_norm), 2), "p_value": round(float(mi_full_sum.p_sim), 4)},
        {"Variable": "LST_winter", "Sample": f"Full_Metro_Grid (n={len(full_clean)})", "Morans_I": round(float(mi_full_win.I), 4), "Z_score": round(float(mi_full_win.z_norm), 2), "p_value": round(float(mi_full_win.p_sim), 4)},
    ]
    for var in ["LST_summer", "LST_winter", "NDVI", "GVI"]:
        mi = Moran(gdf[var].values, w_master, permutations=999)
        ml = Moran_Local(gdf[var].values, w_master, permutations=999, seed=42)
        gdf[f"LISA_{var}"] = classify_lisa(ml)
        moran_rows.append({
            "Variable": var, "Sample": f"Active_Urban_Grid (n={n})",
            "Morans_I": round(float(mi.I), 4), "Z_score": round(float(mi.z_norm), 2), "p_value": round(float(mi.p_sim), 4),
        })
    pd.DataFrame(moran_rows).to_csv(TABLE_DIR / "Table_S2_Spatial_Autocorrelation_MoransI.csv", index=False)

    # 4. Multicollinearity Screening (Pearson r & VIF)
    print("Screening multicollinearity (Pearson r & VIF)...", flush=True)
    gdf[ALL_PREDICTORS].corr(method="pearson").to_csv(TABLE_DIR / "Table_S3_Correlation_Matrix.csv")

    X_raw_df = gdf[ALL_PREDICTORS].copy()
    X_std_df = (X_raw_df - X_raw_df.mean()) / X_raw_df.std(ddof=0)
    X_const = sm.add_constant(X_std_df)
    vif_df = pd.DataFrame([
        {"Indicator": col, "VIF_All": round(float(variance_inflation_factor(X_const.values, i + 1)), 3)}
        for i, col in enumerate(X_std_df.columns)
    ])

    selected_preds = list(ALL_PREDICTORS)
    dropped_preds = []
    while True:
        Xc = sm.add_constant(X_std_df[selected_preds])
        vifs = {col: variance_inflation_factor(Xc.values, i + 1) for i, col in enumerate(selected_preds)}
        max_col = max(vifs, key=vifs.get)
        if vifs[max_col] > 10.0 and len(selected_preds) > 8:
            dropped_preds.append((max_col, round(float(vifs[max_col]), 2)))
            selected_preds.remove(max_col)
        else:
            break

    vif_final = {col: round(float(variance_inflation_factor(sm.add_constant(X_std_df[selected_preds]).values, i + 1)), 3)
                 for i, col in enumerate(selected_preds)}
    vif_df["VIF_Final_Model"] = vif_df["Indicator"].map(vif_final)
    vif_df["Retained_in_MGWR"] = vif_df["Indicator"].isin(selected_preds)
    vif_df.to_csv(TABLE_DIR / "Table_S4_Multicollinearity_VIF.csv", index=False)
    print(f"Predictors retained (VIF <= 10): {len(selected_preds)}/{len(ALL_PREDICTORS)}; dropped: {dropped_preds}", flush=True)

    # 5. OLS, GWR, and MGWR (Summer Peak & Winter Baseline)
    coords = np.column_stack([gdf["centroid_x"].values, gdf["centroid_y"].values])
    X = X_std_df[selected_preds].values
    y_sum = ((gdf["LST_summer"].values - gdf["LST_summer"].mean()) / gdf["LST_summer"].std(ddof=0)).reshape(-1, 1)
    y_win = ((gdf["LST_winter"].values - gdf["LST_winter"].mean()) / gdf["LST_winter"].std(ddof=0)).reshape(-1, 1)

    print("Fitting Summer Peak OLS...", flush=True)
    ols_sum = sm.OLS(y_sum.ravel(), sm.add_constant(X)).fit()
    ols_sum_aicc, ols_sum_rss = compute_aicc_ols(y_sum.ravel(), ols_sum.resid, X.shape[1])
    print(f"  Summer OLS  -> R2={ols_sum.rsquared:.4f}, AdjR2={ols_sum.rsquared_adj:.4f}, AICc={ols_sum_aicc:.2f}, RSS={ols_sum_rss:.2f}", flush=True)

    print("Fitting Summer Peak GWR (Adaptive Bisquare, AICc)...", flush=True)
    t0 = time.time()
    gwr_sel = Sel_BW(coords, y_sum, X, kernel="bisquare", fixed=False)
    gwr_bw = gwr_sel.search(criterion="AICc", bw_min=max(60, X.shape[1] * 4))
    gwr_res = GWR(coords, y_sum, X, bw=gwr_bw, kernel="bisquare", fixed=False).fit()
    gwr_rss = float(np.sum(gwr_res.resid_response ** 2))
    print(f"  Summer GWR  -> R2={gwr_res.R2:.4f}, AdjR2={gwr_res.adj_R2:.4f}, AICc={gwr_res.aicc:.2f}, RSS={gwr_rss:.2f}, bw={gwr_bw} ({time.time()-t0:.1f}s)", flush=True)

    import os
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    os.environ["OMP_NUM_THREADS"] = "1"
    os.environ["MKL_NUM_THREADS"] = "1"
    print("Fitting Summer Peak MGWR (Adaptive Bisquare, n_jobs=1, rss_score=True)...", flush=True)
    t0 = time.time()
    bw_min_m = max(120, int(n * 0.05))
    mgwr_sel = Sel_BW(coords, y_sum, X, multi=True, kernel="bisquare", fixed=False, n_jobs=1)
    mgwr_bws = mgwr_sel.search(criterion="AICc", multi_bw_min=[bw_min_m], tol_multi=1e-2, max_iter_multi=8, rss_score=True)
    mgwr_res = MGWR(coords, y_sum, X, selector=mgwr_sel, kernel="bisquare", fixed=False, n_jobs=1).fit()
    mgwr_rss = float(np.sum(mgwr_res.resid_response ** 2))
    print(f"  Summer MGWR -> R2={mgwr_res.R2:.4f}, AdjR2={mgwr_res.adj_R2:.4f}, AICc={mgwr_res.aicc:.2f}, RSS={mgwr_rss:.2f} ({time.time()-t0:.1f}s)", flush=True)

    print("Fitting Winter Baseline OLS, GWR, and MGWR (n_jobs=1, rss_score=True)...", flush=True)
    ols_win = sm.OLS(y_win.ravel(), sm.add_constant(X)).fit()
    ols_win_aicc, ols_win_rss = compute_aicc_ols(y_win.ravel(), ols_win.resid, X.shape[1])
    gwr_win_sel = Sel_BW(coords, y_win, X, kernel="bisquare", fixed=False, n_jobs=1)
    gwr_win_bw = gwr_win_sel.search(criterion="AICc", bw_min=max(80, X.shape[1] * 5))
    gwr_win_res = GWR(coords, y_win, X, bw=gwr_win_bw, kernel="bisquare", fixed=False, n_jobs=1).fit()
    mgwr_win_sel = Sel_BW(coords, y_win, X, multi=True, kernel="bisquare", fixed=False, n_jobs=1)
    mgwr_win_bws = mgwr_win_sel.search(criterion="AICc", multi_bw_min=[bw_min_m], tol_multi=1e-2, max_iter_multi=6, rss_score=True)
    mgwr_win_res = MGWR(coords, y_win, X, selector=mgwr_win_sel, kernel="bisquare", fixed=False, n_jobs=1).fit()
    print(f"  Winter MGWR -> R2={mgwr_win_res.R2:.4f}, AdjR2={mgwr_win_res.adj_R2:.4f}, AICc={mgwr_win_res.aicc:.2f}", flush=True)

    model_comp = pd.DataFrame([
        {"Season": "Summer Peak", "Model": "OLS", "R2": round(float(ols_sum.rsquared), 4), "Adj_R2": round(float(ols_sum.rsquared_adj), 4), "AICc": round(float(ols_sum_aicc), 2), "RSS": round(float(ols_sum_rss), 2), "Bandwidth_Info": "Global"},
        {"Season": "Summer Peak", "Model": "GWR", "R2": round(float(gwr_res.R2), 4), "Adj_R2": round(float(gwr_res.adj_R2), 4), "AICc": round(float(gwr_res.aicc), 2), "RSS": round(float(gwr_rss), 2), "Bandwidth_Info": f"Single adaptive={int(gwr_bw)}"},
        {"Season": "Summer Peak", "Model": "MGWR", "R2": round(float(mgwr_res.R2), 4), "Adj_R2": round(float(mgwr_res.adj_R2), 4), "AICc": round(float(mgwr_res.aicc), 2), "RSS": round(float(mgwr_rss), 2), "Bandwidth_Info": f"Multiscale ({int(min(mgwr_bws))}–{int(max(mgwr_bws))})"},
        {"Season": "Winter Baseline", "Model": "OLS", "R2": round(float(ols_win.rsquared), 4), "Adj_R2": round(float(ols_win.rsquared_adj), 4), "AICc": round(float(ols_win_aicc), 2), "RSS": round(float(ols_win_rss), 2), "Bandwidth_Info": "Global"},
        {"Season": "Winter Baseline", "Model": "GWR", "R2": round(float(gwr_win_res.R2), 4), "Adj_R2": round(float(gwr_win_res.adj_R2), 4), "AICc": round(float(gwr_win_res.aicc), 2), "RSS": round(float(np.sum(gwr_win_res.resid_response**2)), 2), "Bandwidth_Info": f"Single adaptive={int(gwr_win_bw)}"},
        {"Season": "Winter Baseline", "Model": "MGWR", "R2": round(float(mgwr_win_res.R2), 4), "Adj_R2": round(float(mgwr_win_res.adj_R2), 4), "AICc": round(float(mgwr_win_res.aicc), 2), "RSS": round(float(np.sum(mgwr_win_res.resid_response**2)), 2), "Bandwidth_Info": f"Multiscale ({int(min(mgwr_win_bws))}–{int(max(mgwr_win_bws))})"},
    ])
    model_comp.to_csv(TABLE_DIR / "Table_4_Model_Comparison_OLS_GWR_MGWR.csv", index=False)

    param_names = ["Intercept"] + selected_preds
    filtered_t = mgwr_res.filter_tvals(alpha=0.05)
    mgwr_rows = []
    for j, pname in enumerate(param_names):
        betas = mgwr_res.params[:, j]
        sig_mask = filtered_t[:, j] != 0
        bw_val = int(round(mgwr_bws[j]))
        scale_cat = "Local" if bw_val < n * 0.25 else ("Regional" if bw_val < n * 0.65 else "Global")
        mgwr_rows.append({
            "Indicator": pname,
            "Minimum": round(float(betas.min()), 4),
            "Maximum": round(float(betas.max()), 4),
            "Mean": round(float(betas.mean()), 4),
            "SD": round(float(betas.std()), 4),
            "Bandwidth_NN": bw_val,
            "Pct_Significant_p05": round(float(100.0 * np.mean(sig_mask)), 1),
            "Spatial_Scale": scale_cat,
            "Winter_Mean_Beta": round(float(mgwr_win_res.params[:, j].mean()), 4),
            "Winter_Bandwidth_NN": int(round(mgwr_win_bws[j])),
        })
        gdf[f"beta_{pname}"] = betas
        gdf[f"sig_{pname}"] = sig_mask.astype(int)

    pd.DataFrame(mgwr_rows).to_csv(TABLE_DIR / "Table_5_MGWR_Coefficients_Bandwidths.csv", index=False)

    gdf["GWR_local_R2"] = gwr_res.localR2.ravel()
    gdf["MGWR_local_R2"] = compute_local_r2_mgwr(y_sum.ravel(), mgwr_res.predy.ravel(), coords, np.median(mgwr_bws))
    gdf["MGWR_resid"] = mgwr_res.resid_response.ravel()

    out_gpkg = DATA_PROC / "cairo_grid_500m_mgwr_results.gpkg"
    gdf.to_file(out_gpkg, driver="GPKG")
    gdf.drop(columns="geometry").to_csv(DATA_PROC / "cairo_grid_500m_mgwr_results.csv", index=False)

    # Export clean ESRI Shapefile for 06_MGWR_Results_and_Coefficients/ (<=10-char DBF fields)
    shp_export = gdf[["grid_id", "district", "LCZ", "LST_summer", "LST_winter", "GWR_local_R2", "MGWR_local_R2", "MGWR_resid", "geometry"]].rename(
        columns={"LST_summer": "LST_Sum", "LST_winter": "LST_Win", "GWR_local_R2": "GWR_LocR2", "MGWR_local_R2": "MGWR_LocR2"}
    ).copy()
    for pname in param_names:
        short = pname.replace("Intercept", "Int").replace("dist_nile_m", "Nile").replace("BH_SD", "BHSD").replace("BV_SD", "BVSD")[:6]
        shp_export[f"b_{short}"] = gdf[f"beta_{pname}"].values
        shp_export[f"s_{short}"] = gdf[f"sig_{pname}"].values
    shp_export.to_file(SHP_MGWR / "MGWR_Local_Coefficients_500m.shp")

    summary = {
        "n_cells_full_metro": int(len(full_clean)),
        "n_cells_active_urban_mgwr": int(n),
        "selected_predictors": selected_preds,
        "dropped_collinear_predictors": dropped_preds,
        "morans_i_full_summer_lst": round(float(mi_full_sum.I), 4),
        "morans_i_full_summer_z": round(float(mi_full_sum.z_norm), 2),
        "summer_ols_r2": round(float(ols_sum.rsquared), 4),
        "summer_ols_aicc": round(float(ols_sum_aicc), 2),
        "summer_gwr_r2": round(float(gwr_res.R2), 4),
        "summer_gwr_aicc": round(float(gwr_res.aicc), 2),
        "summer_mgwr_r2": round(float(mgwr_res.R2), 4),
        "summer_mgwr_adj_r2": round(float(mgwr_res.adj_R2), 4),
        "summer_mgwr_aicc": round(float(mgwr_res.aicc), 2),
        "summer_mgwr_rss": round(float(mgwr_rss), 2),
        "winter_mgwr_r2": round(float(mgwr_win_res.R2), 4),
        "winter_mgwr_aicc": round(float(mgwr_win_res.aicc), 2),
        "shapefiles_exported": [
            str(SHP_LISA / "LISA_Clusters_Summer_Winter.shp"),
            str(SHP_MGWR / "MGWR_Local_Coefficients_500m.shp"),
        ],
    }
    print(json.dumps(summary, indent=2), flush=True)
    append_log("04_spatial_econometrics_mgwr_v2", "SUCCESS", summary)


if __name__ == "__main__":
    main()
