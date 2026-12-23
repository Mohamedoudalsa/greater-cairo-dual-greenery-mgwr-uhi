"""
03_streetview_interpolation_leakage_free.py
-------------------------------------------
Leakage-free street-view indicator aggregation and spatial interpolation for
Greater Cairo (500 m x 500 m grid).

CRITICAL METHODOLOGICAL FIX:
  - Completely removes satellite NDVI and building density (BD) from the SVI
    interpolation formula so that satellite vegetation and building morphology
    NEVER leak into estimated street-level GVI, BVF, or SVF.
  - Uses purely spatial distance (IDW, p=2, k=12 nearest observed SegFormer
    cells) blended 70/30 with empirical LCZ means computed solely from observed
    street-view cells (n = 73, 284 real KartaView + Panoramax photos).
  - Uninhabited bare desert (LCZ_F_Bare_Desert without observed SVI) and open
    water (LCZ_G_Water_Nile) are masked as NoData.
"""

import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import geopandas as gpd
from scipy.spatial import cKDTree

warnings.filterwarnings("ignore")

PROJECT_ROOT = Path(r"D:\ouda\future research\Reserach Group Egypt\Project 7")
DATA_RAW = PROJECT_ROOT / "01_data" / "01_raw"
DATA_PROC = PROJECT_ROOT / "01_data" / "02_processed"

SUB_ROOT = PROJECT_ROOT / "JISRS_Submission"
OUT_DATA = SUB_ROOT / "07_Updated_Code_and_Data" / "data"
OUT_SHP = SUB_ROOT / "07_Updated_Code_and_Data" / "shapefiles"
OUT_AUDIT = SUB_ROOT / "00_Audit_Reports"

for d in (OUT_DATA, OUT_SHP, OUT_AUDIT):
    d.mkdir(parents=True, exist_ok=True)

SVI_COLS = ["GVI", "WALL", "ROAD", "SWALK", "SVF", "BVF"]


def leakage_free_lcz_idw(grid: gpd.GeoDataFrame, k_nn: int = 12, power: float = 2.0, w_idw: float = 0.70) -> gpd.GeoDataFrame:
    """
    Purely spatial + LCZ-conditioned IDW interpolation for unmapped active urban
    cells. ZERO coupling to NDVI, BD, LST, or any other regression predictor.
    """
    grid = grid.copy()
    obs_mask = grid["svi_count"] > 0
    active_urban = (
        obs_mask
        | (
            ((grid["bld_count"] > 0) | (grid["road_len_m"] > 0))
            & (~grid["LCZ"].isin(["LCZ_F_Bare_Desert", "LCZ_G_Water_Nile"]))
        )
    )

    grid["svi_mode"] = "NoData"
    grid.loc[active_urban & (~obs_mask), "svi_mode"] = "Interpolated"
    grid.loc[obs_mask, "svi_mode"] = "Observed"

    obs_df = grid[obs_mask].copy()
    interp_idx = grid.index[grid["svi_mode"] == "Interpolated"]
    if len(obs_df) == 0 or len(interp_idx) == 0:
        return grid

    obs_coords = np.column_stack([obs_df["centroid_x"].values, obs_df["centroid_y"].values])
    tgt_coords = np.column_stack([grid.loc[interp_idx, "centroid_x"].values, grid.loc[interp_idx, "centroid_y"].values])

    tree = cKDTree(obs_coords)
    k = min(k_nn, len(obs_df))
    dists, nbrs = tree.query(tgt_coords, k=k)
    weights = 1.0 / (np.maximum(dists, 100.0) ** power)
    weights = weights / weights.sum(axis=1, keepdims=True)

    lcz_means = obs_df.groupby("LCZ")[SVI_COLS].mean()
    global_means = obs_df[SVI_COLS].mean()

    w_lcz = 1.0 - w_idw
    for col in SVI_COLS:
        obs_vals = obs_df[col].values
        idw_est = np.sum(weights * obs_vals[nbrs], axis=1)
        lcz_prior = grid.loc[interp_idx, "LCZ"].map(lcz_means[col]).fillna(global_means[col]).values
        blended = w_idw * idw_est + w_lcz * lcz_prior
        grid.loc[interp_idx, col] = np.clip(blended, 0.0, 1.0)

    return grid


def main():
    print("=== Running Leakage-Free Street-View Aggregation & Interpolation ===", flush=True)
    grid = gpd.read_file(DATA_PROC / "cairo_grid_500m_buildings.gpkg")
    roads = gpd.read_file(DATA_RAW / "cairo_osm_roads_v2.gpkg")
    pts_seg = gpd.read_file(DATA_PROC / "cairo_streetview_segmented_points.gpkg")

    # Compute road length per 500 m cell
    edges_pts = gpd.GeoDataFrame(
        {"length_m": roads["length_m"]},
        geometry=roads.geometry.representative_point(),
        crs=roads.crs,
    )
    rj = gpd.sjoin(edges_pts, grid[["grid_id", "geometry"]], how="inner", predicate="within")
    road_len = rj.groupby("grid_id")["length_m"].sum()
    grid["road_len_m"] = grid["grid_id"].map(road_len).fillna(0.0)

    # Aggregate exact observed SegFormer-B0 values per 500 m cell
    svi_agg = pts_seg.groupby("grid_id").agg(
        svi_count=("photo_id", "count"),
        GVI=("GVI", "mean"),
        WALL=("WALL", "mean"),
        ROAD=("ROAD", "mean"),
        SWALK=("SWALK", "mean"),
        SVF=("SVF", "mean"),
        BVF=("BVF", "mean"),
    ).reset_index()

    master = grid.merge(svi_agg, on="grid_id", how="left")
    master["svi_count"] = master["svi_count"].fillna(0).astype(int)

    # Leakage-free spatial + LCZ interpolation (NO NDVI, NO BD)
    master = leakage_free_lcz_idw(master, k_nn=12, power=2.0, w_idw=0.70)

    # Save full grid and active-urban regression grid
    master.to_file(OUT_DATA / "cairo_grid_500m_full_leakage_free.gpkg", driver="GPKG")
    master.drop(columns="geometry").to_csv(OUT_DATA / "cairo_grid_500m_full_leakage_free.csv", index=False)

    reg_ready = master[master["svi_mode"].isin(["Observed", "Interpolated"])].dropna(
        subset=["LST_summer", "LST_winter", "NDVI", "GVI", "SVF", "BVF", "BD"]
    ).copy()
    reg_ready.to_file(OUT_DATA / "cairo_grid_500m_master_leakage_free.gpkg", driver="GPKG")
    reg_ready.drop(columns="geometry").to_csv(OUT_DATA / "cairo_grid_500m_master_leakage_free.csv", index=False)

    # Save observed-only subset explicitly
    obs_only = reg_ready[reg_ready["svi_mode"] == "Observed"].copy()
    obs_only.to_file(OUT_DATA / "cairo_grid_500m_observed_svi_only.gpkg", driver="GPKG")
    obs_only.drop(columns="geometry").to_csv(OUT_DATA / "cairo_grid_500m_observed_svi_only.csv", index=False)

    # Export ESRI Shapefile
    shp_dir = OUT_SHP / "01_Grid_500m_Leakage_Free"
    shp_dir.mkdir(parents=True, exist_ok=True)
    shp_cols = [
        "grid_id", "district", "LCZ", "svi_mode", "svi_count", "bld_count",
        "LST_summer", "LST_winter", "NDVI", "FVC", "NDWI", "NDBI", "BSI",
        "dist_nile_m", "BD", "FAR", "BH", "BH_SD", "BV", "BV_SD",
        "GVI", "WALL", "ROAD", "SWALK", "SVF", "BVF", "geometry"
    ]
    master[shp_cols].rename(columns={"dist_nile_m": "dist_nile"}).to_file(shp_dir / "Greater_Cairo_Grid_500m_LeakageFree.shp")

    summary = {
        "leakage_free_formula": "0.70 * IDW(k=12, p=2) + 0.30 * LCZ_empirical_mean (ZERO NDVI, ZERO BD)",
        "segmented_svi_photos": int(len(pts_seg)),
        "cells_svi_observed": int((master["svi_mode"] == "Observed").sum()),
        "cells_svi_interpolated": int((master["svi_mode"] == "Interpolated").sum()),
        "cells_nodata_desert_water": int((master["svi_mode"] == "NoData").sum()),
        "active_urban_regression_cells": int(len(reg_ready)),
        "observed_GVI_mean": round(float(obs_only["GVI"].mean()), 4),
        "observed_GVI_median": round(float(obs_only["GVI"].median()), 4),
        "interpolated_GVI_mean": round(float(reg_ready.loc[reg_ready["svi_mode"] == "Interpolated", "GVI"].mean()), 4),
        "active_urban_GVI_mean": round(float(reg_ready["GVI"].mean()), 4),
        "corr_NDVI_GVI_observed_only": round(float(obs_only["NDVI"].corr(obs_only["GVI"])), 4),
        "corr_NDVI_GVI_active_urban": round(float(reg_ready["NDVI"].corr(reg_ready["GVI"])), 4),
    }
    (OUT_AUDIT / "leakage_free_interpolation_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
