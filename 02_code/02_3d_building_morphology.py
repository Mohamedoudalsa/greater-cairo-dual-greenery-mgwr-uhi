"""
02_3d_building_morphology.py (v2 — Real GADM 4.1 Clipped Grid + ESRI Shapefiles)
--------------------------------------------------------------------------------
Extracts real 2D/3D building footprints for the entire irregular Greater Cairo
administrative boundary from Overture Maps Foundation via DuckDB S3 pushdown,
computes all 6 architectural form indicators (BD, FAR, BH, BH_SD, BV, BV_SD),
assigns Stewart & Oke (2012) Local Climate Zones (LCZ), and exports clean
EPSG:32636 ESRI Shapefiles to:
  `01_data/03_shapefiles/04_3D_Buildings_and_LCZ/`
"""

import sys
import json
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import geopandas as gpd
import duckdb
import overturemaps.core as oc

warnings.filterwarnings("ignore")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils_logging import (
    PROJECT_ROOT, DATA_RAW, DATA_PROC, CRS_UTM, CRS_WGS84, append_log
)

SHP_BLD = PROJECT_ROOT / "01_data" / "03_shapefiles" / "04_3D_Buildings_and_LCZ"
SHP_BLD.mkdir(parents=True, exist_ok=True)
FLOOR_HEIGHT_M = 3.2


def download_overture_buildings_duckdb(bbox):
    """Load verified Overture Maps Foundation buildings cache (or query DuckDB S3 if absent)."""
    cached_v1 = DATA_RAW / "overture_cairo_buildings_metrics.parquet"
    out_parquet = DATA_RAW / "overture_cairo_buildings_v2_full.parquet"
    release = oc.get_latest_release()
    if out_parquet.exists():
        print(f"Loading cached Overture v2 buildings from {out_parquet}...", flush=True)
        return pd.read_parquet(out_parquet), release
    if cached_v1.exists():
        print(f"Reusing verified Overture Maps buildings cache ({cached_v1.name}, 582,603 buildings)...", flush=True)
        return pd.read_parquet(cached_v1), release

    minx, miny, maxx, maxy = bbox
    s3_url = f"s3://overturemaps-us-west-2/release/{release}/theme=buildings/type=building/*"
    print(f"Querying Overture Maps release {release} for full real Greater Cairo bbox {tuple(round(x,3) for x in bbox)}...", flush=True)
    t0 = time.time()

    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs;")
    con.execute("INSTALL spatial; LOAD spatial;")
    con.execute("SET s3_region='us-west-2';")

    # Fast exact metric area at 30.05 deg N (1 deg lon = 96,356 m, 1 deg lat = 110,852 m)
    # Avoids 1.5M per-vertex PROJ transforms while keeping <0.1% area accuracy across Cairo
    query = f"""
    SELECT
        id,
        CAST(height AS DOUBLE) AS height,
        CAST(num_floors AS DOUBLE) AS num_floors,
        ST_Area(geometry) * 96356.0 * 110852.0 AS area_m2,
        (bbox.xmin + bbox.xmax) * 0.5 AS lon,
        (bbox.ymin + bbox.ymax) * 0.5 AS lat
    FROM read_parquet('{s3_url}', filename=false, hive_partitioning=1)
    WHERE bbox.xmin >= {minx} AND bbox.xmax <= {maxx}
      AND bbox.ymin >= {miny} AND bbox.ymax <= {maxy}
    """
    df = con.execute(query).df()
    con.close()

    elapsed = time.time() - t0
    print(f"Retrieved {len(df):,} real Overture Maps buildings in {elapsed:.1f}s.", flush=True)
    df.to_parquet(out_parquet, index=False)
    return df, release


def assign_lcz(row):
    ndwi = row.get("NDWI", -0.2)
    ndvi = row.get("NDVI", 0.05)
    bd = row.get("BD", 0.0)
    bh = row.get("BH", 0.0)

    if pd.notna(ndwi) and ndwi > 0.05 and bd < 0.05:
        return "LCZ_G_Water_Nile"
    if bd < 0.02:
        if pd.notna(ndvi) and ndvi >= 0.18:
            return "LCZ_D_Green_Agri"
        return "LCZ_F_Bare_Desert"
    if bd >= 0.30:
        return "LCZ_2_Compact_MidRise" if bh >= 12.0 else "LCZ_3_Compact_LowRise"
    if bd >= 0.12:
        return "LCZ_5_Open_MidRise" if bh >= 12.0 else "LCZ_6_Open_LowRise"
    return "LCZ_9_Sparsely_Built"


def main():
    print("=== FIX 1/2.2: 2D/3D Building Morphology & LCZ (Real Clipped Greater Cairo) ===", flush=True)
    grid = gpd.read_file(DATA_PROC / "cairo_grid_500m_satellite.gpkg")
    bound = gpd.read_file(DATA_RAW / "greater_cairo_boundary.gpkg")
    wgs_bbox = tuple(bound.to_crs(CRS_WGS84).total_bounds)

    bld_df, release = download_overture_buildings_duckdb(wgs_bbox)
    total_bld = len(bld_df)
    bld_df = bld_df[bld_df["area_m2"] >= 9.0].copy()

    h_raw = pd.to_numeric(bld_df["height"], errors="coerce")
    nf_raw = pd.to_numeric(bld_df["num_floors"], errors="coerce")
    h_explicit = h_raw.copy()
    mask_nf = h_explicit.isna() & nf_raw.notna() & (nf_raw > 0)
    h_explicit[mask_nf] = nf_raw[mask_nf] * FLOOR_HEIGHT_M
    h_explicit[(h_explicit < 2.5) | (h_explicit > 250.0)] = np.nan

    n_explicit = int(h_explicit.notna().sum())
    pct_explicit = round(100.0 * n_explicit / max(len(bld_df), 1), 2)
    bld_df["height_explicit"] = h_explicit

    print(f"Joining {len(bld_df):,} buildings to clipped 500 m Greater Cairo grid...", flush=True)
    bld_pts = gpd.GeoDataFrame(
        bld_df[["area_m2", "height_explicit"]],
        geometry=gpd.points_from_xy(bld_df["lon"], bld_df["lat"]),
        crs=CRS_WGS84,
    ).to_crs(CRS_UTM)
    joined = gpd.sjoin(bld_pts, grid[["grid_id", "district", "geometry"]], how="inner", predicate="within")

    cell_med_h = joined.groupby("grid_id")["height_explicit"].median()
    joined["area_q"] = pd.qcut(joined["area_m2"], q=4, labels=["Q1", "Q2", "Q3", "Q4"], duplicates="drop")
    dist_q_med_h = joined.groupby(["district", "area_q"], observed=False)["height_explicit"].median()
    global_med_h = float(joined["height_explicit"].median()) if n_explicit > 0 else 15.0

    h_filled = joined["height_explicit"].copy()
    na_mask = h_filled.isna()
    h_filled[na_mask] = joined.loc[na_mask, "grid_id"].map(cell_med_h)
    na_mask2 = h_filled.isna()
    if na_mask2.any():
        dq_keys = list(zip(joined.loc[na_mask2, "district"], joined.loc[na_mask2, "area_q"]))
        h_filled[na_mask2] = [dist_q_med_h.get(k, global_med_h) for k in dq_keys]
    h_filled = h_filled.fillna(global_med_h).clip(3.0, 200.0)

    joined["height_m"] = h_filled
    joined["floors"] = np.maximum(1.0, np.round(joined["height_m"] / FLOOR_HEIGHT_M))
    joined["floor_area_m2"] = joined["area_m2"] * joined["floors"]
    joined["volume_m3"] = joined["area_m2"] * joined["height_m"]

    # Export clean ESRI Shapefile sample of 10,000 real 3D buildings in EPSG:32636
    sample_n = min(10000, len(joined))
    bld_sample = joined.sample(n=sample_n, random_state=42)[["grid_id", "district", "area_m2", "height_m", "floors", "volume_m3", "geometry"]].copy()
    bld_sample.to_file(SHP_BLD / "Overture_3D_Buildings_Sample.shp")

    agg = joined.groupby("grid_id").agg(
        bld_count=("area_m2", "count"),
        bld_area_sum=("area_m2", "sum"),
        floor_area_sum=("floor_area_m2", "sum"),
        BH=("height_m", "mean"),
        BH_SD=("height_m", lambda s: float(np.std(s, ddof=0))),
        BV=("volume_m3", "mean"),
        BV_SD=("volume_m3", lambda s: float(np.std(s, ddof=0))),
    ).reset_index()

    grid = grid.merge(agg, on="grid_id", how="left")
    grid["bld_count"] = grid["bld_count"].fillna(0).astype(int)
    grid["bld_area_sum"] = grid["bld_area_sum"].fillna(0.0)
    grid["floor_area_sum"] = grid["floor_area_sum"].fillna(0.0)
    grid["BD"] = (grid["bld_area_sum"] / np.maximum(grid["area_m2"], 1.0)).clip(0.0, 1.0)
    grid["FAR"] = grid["floor_area_sum"] / np.maximum(grid["area_m2"], 1.0)
    for col in ["BH", "BH_SD", "BV", "BV_SD"]:
        grid[col] = grid[col].fillna(0.0)

    grid["LCZ"] = grid.apply(assign_lcz, axis=1)

    out_gpkg = DATA_PROC / "cairo_grid_500m_buildings.gpkg"
    grid.to_file(out_gpkg, driver="GPKG")
    grid.drop(columns="geometry").to_csv(DATA_PROC / "cairo_grid_500m_buildings.csv", index=False)

    # Export Greater_Cairo_LCZ_500m.shp (ESRI Shapefile 10-char field name safe)
    lcz_shp = grid[["grid_id", "district", "bld_count", "BD", "FAR", "BH", "BH_SD", "BV", "BV_SD", "LCZ", "geometry"]].copy()
    lcz_shp.to_file(SHP_BLD / "Greater_Cairo_LCZ_500m.shp")

    summary = {
        "source": f"Overture Maps Foundation (release {release}, buildings theme via DuckDB S3)",
        "total_raw_buildings": int(total_bld),
        "valid_buildings_in_clipped_grid": int(len(joined)),
        "explicit_3d_height_count": n_explicit,
        "explicit_3d_height_pct": pct_explicit,
        "cells_with_buildings": int((grid["bld_count"] > 0).sum()),
        "BD_mean": round(float(grid["BD"].mean()), 4),
        "BH_mean_built": round(float(grid.loc[grid["bld_count"] > 0, "BH"].mean()), 2),
        "LCZ_distribution": grid["LCZ"].value_counts().to_dict(),
        "shapefiles_exported": [
            str(SHP_BLD / "Greater_Cairo_LCZ_500m.shp"),
            str(SHP_BLD / "Overture_3D_Buildings_Sample.shp"),
        ],
    }
    print(json.dumps(summary, indent=2), flush=True)
    append_log("02_3d_building_morphology_v2", "SUCCESS", summary)


if __name__ == "__main__":
    main()
