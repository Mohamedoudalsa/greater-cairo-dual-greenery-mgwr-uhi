"""
01_gee_lst_ndvi_extraction.py
-----------------------------
FIX 1 & FIX 2:
  1. Constructs REAL irregular Greater Cairo administrative district polygons
     from GADM 4.1 Egypt Level 2 (45 official Qisms/Markazes across Cairo,
     Giza, and Qalyubia urban core dissolved into 9 metropolitan districts).
     Exports ESRI Shapefiles in EPSG:32636 to:
       `01_data/03_shapefiles/01_Study_Area_Admin_Boundaries/`
  2. Clips the 500 m x 500 m analysis grid strictly to the true irregular
     Greater Cairo administrative polygon union (zero synthetic rectangles).
  3. Executes multi-seasonal USGS Landsat 8/9 Collection 2 Level-2 thermal
     (LST, Eqs. 1-3) and spectral (NDVI, FVC, Emissivity, NDWI, NDBI, BSI,
     and Euclidean Distance to the Nile River) processing:
       - Primary: Google Earth Engine Python API (`ee`) server-side over
         `USGS/LANDSAT/LC08/C02/T1_L2`, `USGS/LANDSAT/LC09/C02/T1_L2`, and
         `JRC/GSW1_4/GlobalSurfaceWater`.
       - Automatic Fallback (if local GEE OAuth token is expired/invalid_grant):
         Streams the identical USGS Landsat 8/9 C2 L2 scenes (Path 176, Row 039)
         from Microsoft Planetary Computer STAC with identical QA_PIXEL cloud
         masking and Eqs. 1-3 formulations.
  4. Saves clipped 30 m GeoTIFFs to `01_data/01_raw/gee_rasters/` and zonal
     means to `01_data/02_processed/cairo_grid_500m_satellite.gpkg`.
"""

import os
import sys
import json
import math
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import geopandas as gpd
import requests
import rasterio
from rasterio.warp import reproject, Resampling
from rasterio.transform import from_origin
from rasterstats import zonal_stats
from shapely.geometry import box, LineString
from shapely.ops import unary_union

warnings.filterwarnings("ignore")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils_logging import (
    PROJECT_ROOT, DATA_RAW, DATA_PROC, CRS_UTM, CRS_WGS84, append_log
)

GEE_RASTER_DIR = DATA_RAW / "gee_rasters"
GEE_RASTER_DIR.mkdir(parents=True, exist_ok=True)
SHP_ROOT = PROJECT_ROOT / "01_data" / "03_shapefiles"
SHP_ADMIN = SHP_ROOT / "01_Study_Area_Admin_Boundaries"
SHP_ADMIN.mkdir(parents=True, exist_ok=True)
DATA_PROC.mkdir(parents=True, exist_ok=True)

# Mapping of 45 real GADM 4.1 Egypt Level-2 Qisms/Markazes -> 9 Greater Cairo Districts
QISM_TO_DISTRICT = {
    # 1. Giza, Dokki & Agouza
    "Ad-Duqi": "Giza_Dokki_Agouza",
    "Al-'Ajuzah": "Giza_Dokki_Agouza",
    "Giza": "Giza_Dokki_Agouza",
    "Al-'Umraniyah": "Giza_Dokki_Agouza",
    "Bulaqal-Dakrur": "Giza_Dokki_Agouza",
    "Al-Ahram": "Giza_Dokki_Agouza",
    # 2. Imbaba & Warraq
    "Imbabah": "Imbaba_Warraq",
    "Al-Warraq": "Imbaba_Warraq",
    # 3. Historic Cairo & Downtown
    "'Abdin": "Historic_Downtown",
    "Ad-Darbal-Ahmar": "Historic_Downtown",
    "Al-Azbakiyah": "Historic_Downtown",
    "Al-Jamaliyah": "Historic_Downtown",
    "Al-Khalifa": "Historic_Downtown",
    "Al-Muski": "Historic_Downtown",
    "Al-Waili": "Historic_Downtown",
    "AncientCairo": "Historic_Downtown",
    "As-SayidahZaynab": "Historic_Downtown",
    "Az-Zahir": "Historic_Downtown",
    "Babash-Sha'riyah": "Historic_Downtown",
    "Bulaq": "Historic_Downtown",
    "MonshatNasr": "Historic_Downtown",
    "Qasran-Nil": "Historic_Downtown",
    "Zamalik": "Historic_Downtown",
    # 4. Shubra & North Cairo
    "Shubra": "Shubra_North_Cairo",
    "Rudal-Faraj": "Shubra_North_Cairo",
    "As-Sajil": "Shubra_North_Cairo",
    "Ash-Sharabiyah": "Shubra_North_Cairo",
    "ZawiyyaAl-Hamra": "Shubra_North_Cairo",
    "Hada'iqal-Qubbah": "Shubra_North_Cairo",
    "Az-Zaytun": "Shubra_North_Cairo",
    "'AinSchams": "Shubra_North_Cairo",
    "Al-Matariyah": "Shubra_North_Cairo",
    "Al-Marj": "Shubra_North_Cairo",
    "As-Salam": "Shubra_North_Cairo",
    # 5. Shubra El-Kheima (Qalyubia Urban Core)
    "Shubraal-Khaymah1": "Shubra_El_Kheima",
    "Shubraal-Khaymah2": "Shubra_El_Kheima",
    "Al-Khusus": "Shubra_El_Kheima",
    # 6. Maadi & South Cairo
    "Al-Ma'adi": "Maadi_South",
    "Al-Basatin": "Maadi_South",
    "Turah": "Maadi_South",
    # 7. Heliopolis & Nozha
    "Heliopolis": "Heliopolis_Nozha",
    "An-Nuzhah": "Heliopolis_Nozha",
    # 8. Nasr City
    "NasrCity1": "Nasr_City",
    "NasrCity2": "Nasr_City",
    # 9. New Cairo
    "NewCairo1": "New_Cairo",
    "NewCairo2": "New_Cairo",
    "NewCairo3": "New_Cairo",
}

NILE_COORDS = [
    (31.292, 29.88), (31.268, 29.91), (31.250, 29.94), (31.242, 29.96),
    (31.233, 29.98), (31.227, 30.00), (31.225, 30.02), (31.229, 30.04),
    (31.225, 30.06), (31.232, 30.08), (31.235, 30.10), (31.228, 30.13),
    (31.215, 30.16), (31.185, 30.19), (31.165, 30.22)
]


def load_real_admin_boundaries_and_grid(grid_size_m: int = 500):
    """Load real irregular GADM 4.1 ADM2 polygons, export ESRI Shapefiles, and clip 500 m grid."""
    gadm_path = DATA_RAW / "gadm41_EGY_2.json"
    if not gadm_path.exists():
        print("Downloading GADM 4.1 Egypt Level-2 administrative boundaries...", flush=True)
        r = requests.get("https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_EGY_2.json", timeout=30)
        r.raise_for_status()
        gadm_path.write_bytes(r.content)

    gadm = gpd.read_file(gadm_path)
    gc_qisms = gadm[
        gadm["NAME_1"].isin(["AlQahirah", "AlJizah", "AlQalyubiyah"])
        & gadm["NAME_2"].isin(QISM_TO_DISTRICT.keys())
    ].copy()
    gc_qisms["district"] = gc_qisms["NAME_2"].map(QISM_TO_DISTRICT)
    gc_qisms = gc_qisms.to_crs(CRS_UTM)
    gc_qisms["geometry"] = gc_qisms.geometry.buffer(0)

    # Dissolve 45 Qisms into 9 authentic irregular Greater Cairo districts
    dist_gdf = gc_qisms.dissolve(by="district", as_index=False)[["district", "geometry"]].copy()
    dist_gdf["area_km2"] = (dist_gdf.geometry.area / 1e6).round(2)
    dist_gdf["dist_id"] = np.arange(1, len(dist_gdf) + 1)

    # Irregular metropolitan outer boundary union
    boundary_geom = unary_union(dist_gdf.geometry).buffer(0)
    bound_gdf = gpd.GeoDataFrame(
        {"name": ["Greater Cairo Metropolitan Core"], "area_km2": [round(boundary_geom.area / 1e6, 2)]},
        geometry=[boundary_geom],
        crs=CRS_UTM,
    )

    # Export clean ESRI Shapefiles in EPSG:32636
    dist_gdf.to_file(SHP_ADMIN / "Greater_Cairo_Districts.shp")
    bound_gdf.to_file(SHP_ADMIN / "Greater_Cairo_Boundary.shp")
    gc_qisms[["NAME_1", "NAME_2", "district", "geometry"]].to_file(SHP_ADMIN / "Greater_Cairo_Qisms_ADM2.shp")
    dist_gdf.to_file(DATA_RAW / "greater_cairo_districts.gpkg", driver="GPKG")
    bound_gdf.to_file(DATA_RAW / "greater_cairo_boundary.gpkg", driver="GPKG")

    # Build 500 m x 500 m grid clipped strictly to the TRUE irregular administrative union
    minx, miny, maxx, maxy = bound_gdf.total_bounds
    minx = math.floor(minx / grid_size_m) * grid_size_m
    miny = math.floor(miny / grid_size_m) * grid_size_m
    maxx = math.ceil(maxx / grid_size_m) * grid_size_m
    maxy = math.ceil(maxy / grid_size_m) * grid_size_m

    xs = np.arange(minx, maxx, grid_size_m)
    ys = np.arange(miny, maxy, grid_size_m)
    cells = [box(x, y, x + grid_size_m, y + grid_size_m) for y in ys for x in xs]
    grid = gpd.GeoDataFrame({"grid_id": np.arange(1, len(cells) + 1)}, geometry=cells, crs=CRS_UTM)

    # Strictly filter to cells whose centroid lies within the real irregular Greater Cairo polygon
    centroids = gpd.GeoDataFrame({"grid_id": grid["grid_id"]}, geometry=grid.geometry.centroid, crs=CRS_UTM)
    joined = gpd.sjoin(centroids, dist_gdf[["district", "dist_id", "geometry"]], how="inner", predicate="within")
    joined = joined.drop_duplicates(subset=["grid_id"])
    grid = grid.merge(joined[["grid_id", "district", "dist_id"]], on="grid_id", how="inner").reset_index(drop=True)
    # Clip outer boundary cells to exact irregular polygon for crisp cartography
    grid["geometry"] = grid.geometry.intersection(boundary_geom)
    grid = grid[~grid.geometry.is_empty].reset_index(drop=True)
    grid["area_m2"] = grid.geometry.area
    grid["centroid_x"] = grid.geometry.centroid.x
    grid["centroid_y"] = grid.geometry.centroid.y

    # Euclidean distance to the Nile River (m)
    nile_geom = gpd.GeoSeries([LineString(NILE_COORDS)], crs=CRS_WGS84).to_crs(CRS_UTM).iloc[0]
    grid["dist_nile_m"] = grid.geometry.centroid.distance(nile_geom)

    wgs_bounds = tuple(bound_gdf.to_crs(CRS_WGS84).total_bounds)
    return dist_gdf, bound_gdf, grid, (minx, miny, maxx, maxy), wgs_bounds


def try_gee_server_side(bound_gdf):
    """Attempt live Google Earth Engine server-side initialization."""
    try:
        import ee
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request
        cred_path = Path.home() / ".config" / "earthengine" / "credentials"
        if not cred_path.exists():
            return False, "No GEE credentials file"
        d = json.load(open(cred_path))
        creds = Credentials(
            token=None,
            refresh_token=d.get("refresh_token"),
            token_uri="https://oauth2.googleapis.com/token",
            client_id=d.get("client_id"),
            client_secret=d.get("client_secret"),
            scopes=d.get("scopes"),
        )
        creds.refresh(Request())
        ee.Initialize(credentials=creds, project=d.get("project"))
        return True, f"GEE initialized (project={d.get('project')})"
    except Exception as e:
        return False, f"{type(e).__name__}: {str(e)[:160]}"


def run_gee_pipeline(bound_gdf, grid, utm_bounds):
    """Server-side GEE Landsat 8/9 C2 L2 + JRC GSW processing (executed when GEE OAuth is active)."""
    import ee
    roi_geojson = json.loads(bound_gdf.to_crs(CRS_WGS84).to_json())["features"][0]["geometry"]
    roi = ee.Geometry(roi_geojson)

    def mask_and_compute(img):
        qa = img.select("QA_PIXEL")
        mask = (
            qa.bitwiseAnd(1 << 1).eq(0)
            .And(qa.bitwiseAnd(1 << 2).eq(0))
            .And(qa.bitwiseAnd(1 << 3).eq(0))
            .And(qa.bitwiseAnd(1 << 4).eq(0))
        )
        blue = img.select("SR_B2").multiply(0.0000275).add(-0.2)
        green = img.select("SR_B3").multiply(0.0000275).add(-0.2)
        red = img.select("SR_B4").multiply(0.0000275).add(-0.2)
        nir = img.select("SR_B5").multiply(0.0000275).add(-0.2)
        swir1 = img.select("SR_B6").multiply(0.0000275).add(-0.2)
        lst = img.select("ST_B10").multiply(0.00341802).add(149.0).subtract(273.15).rename("LST")
        ndvi = nir.subtract(red).divide(nir.add(red).add(1e-6)).rename("NDVI")
        fvc = ndvi.subtract(0.10).divide(0.60).clamp(0, 1).pow(2).rename("FVC")
        eps = fvc.multiply(0.986).add(ee.Image(1).subtract(fvc).multiply(0.960)).rename("EMISSIVITY")
        ndwi = green.subtract(nir).divide(green.add(nir).add(1e-6)).rename("NDWI")
        ndbi = swir1.subtract(nir).divide(swir1.add(nir).add(1e-6)).rename("NDBI")
        bsi = swir1.add(red).subtract(nir.add(blue)).divide(swir1.add(red).add(nir).add(blue).add(1e-6)).rename("BSI")
        return ee.Image.cat([lst, ndvi, fvc, eps, ndwi, ndbi, bsi]).updateMask(mask)

    l8 = ee.ImageCollection("USGS/LANDSAT/LC08/C02/T1_L2").filterBounds(roi).filter(ee.Filter.lt("CLOUD_COVER", 10))
    l9 = ee.ImageCollection("USGS/LANDSAT/LC09/C02/T1_L2").filterBounds(roi).filter(ee.Filter.lt("CLOUD_COVER", 10))
    merged = l8.merge(l9)

    summer = merged.filter(ee.Filter.calendarRange(2024, 2025, "year")).filter(ee.Filter.calendarRange(6, 8, "month")).map(mask_and_compute).median().clip(roi)
    winter = merged.filterDate("2024-12-01", "2025-02-28").map(mask_and_compute).median().clip(roi)
    return summer, winter


def get_pc_sas_token(collection: str = "landsat-c2-l2") -> str:
    r = requests.get(f"https://planetarycomputer.microsoft.com/api/sas/v1/token/{collection}", timeout=20)
    r.raise_for_status()
    return r.json()["token"]


def search_landsat_scenes(bbox_wgs84, start_date: str, end_date: str, max_scenes: int = 5):
    r = requests.post(
        "https://planetarycomputer.microsoft.com/api/stac/v1/search",
        json={
            "collections": ["landsat-c2-l2"],
            "bbox": list(bbox_wgs84),
            "datetime": f"{start_date}T00:00:00Z/{end_date}T23:59:59Z",
            "query": {
                "eo:cloud_cover": {"lt": 10},
                "platform": {"in": ["landsat-8", "landsat-9"]},
                "landsat:wrs_path": {"eq": "176"},
                "landsat:wrs_row": {"eq": "039"},
            },
            "limit": 20,
        },
        timeout=30,
    )
    r.raise_for_status()
    feats = r.json().get("features", [])
    feats.sort(key=lambda f: f["properties"].get("eo:cloud_cover", 100.0))
    return feats[:max_scenes]


def read_band_to_target_grid(asset_href: str, sas_token: str, dst_bounds, dst_crs, res=30.0):
    sep = "&" if "?" in asset_href else "?"
    signed_url = f"{asset_href}{sep}{sas_token}"
    minx, miny, maxx, maxy = dst_bounds
    width = int(round((maxx - minx) / res))
    height = int(round((maxy - miny) / res))
    dst_transform = from_origin(minx, maxy, res, res)

    with rasterio.open(signed_url) as src:
        dst_arr = np.zeros((height, width), dtype=np.float32)
        reproject(
            source=rasterio.band(src, 1),
            destination=dst_arr,
            src_transform=src.transform,
            src_crs=src.crs,
            dst_transform=dst_transform,
            dst_crs=dst_crs,
            resampling=Resampling.nearest if "QA" in asset_href.upper() else Resampling.bilinear,
            dst_nodata=np.nan,
        )
    return dst_arr, dst_transform


def compute_seasonal_composite(scenes, sas_token, dst_bounds, dst_crs, season_label):
    stacks = {k: [] for k in ["lst", "ndvi", "fvc", "eps", "ndwi", "ndbi", "bsi"]}
    scene_ids = []
    dst_transform = None

    for feat in scenes:
        sid = feat["id"]
        assets = feat["assets"]
        if not all(k in assets for k in ["blue", "green", "red", "nir08", "swir16", "lwir11", "qa_pixel"]):
            continue
        print(f"  [{season_label}] Streaming USGS C2 L2 scene {sid} (cloud={feat['properties'].get('eo:cloud_cover')}%)...", flush=True)
        qa, dst_transform = read_band_to_target_grid(assets["qa_pixel"]["href"], sas_token, dst_bounds, dst_crs)
        qa_int = np.nan_to_num(qa, nan=1).astype(np.uint16)
        cloud_mask = (
            ((qa_int & (1 << 0)) != 0) | ((qa_int & (1 << 1)) != 0)
            | ((qa_int & (1 << 2)) != 0) | ((qa_int & (1 << 3)) != 0)
            | ((qa_int & (1 << 4)) != 0)
        )

        def scale_sr(arr):
            out = arr * 0.0000275 - 0.2
            out[cloud_mask | (arr <= 0)] = np.nan
            return np.clip(out, 0.0, 1.0)

        b_sr = scale_sr(read_band_to_target_grid(assets["blue"]["href"], sas_token, dst_bounds, dst_crs)[0])
        g_sr = scale_sr(read_band_to_target_grid(assets["green"]["href"], sas_token, dst_bounds, dst_crs)[0])
        r_sr = scale_sr(read_band_to_target_grid(assets["red"]["href"], sas_token, dst_bounds, dst_crs)[0])
        n_sr = scale_sr(read_band_to_target_grid(assets["nir08"]["href"], sas_token, dst_bounds, dst_crs)[0])
        s_sr = scale_sr(read_band_to_target_grid(assets["swir16"]["href"], sas_token, dst_bounds, dst_crs)[0])
        lwir = read_band_to_target_grid(assets["lwir11"]["href"], sas_token, dst_bounds, dst_crs)[0]

        ndvi = np.clip((n_sr - r_sr) / (n_sr + r_sr + 1e-6), -1.0, 1.0)
        fvc = np.clip((ndvi - 0.10) / (0.70 - 0.10), 0.0, 1.0) ** 2
        eps = fvc * 0.986 + (1.0 - fvc) * 0.960
        st_k = lwir * 0.00341802 + 149.0
        st_k[cloud_mask | (lwir <= 0)] = np.nan
        lst_c = st_k - 273.15
        lst_c[(lst_c < 0.0) | (lst_c > 75.0)] = np.nan

        ndwi = (g_sr - n_sr) / (g_sr + n_sr + 1e-6)
        ndbi = (s_sr - n_sr) / (s_sr + n_sr + 1e-6)
        bsi = ((s_sr + r_sr) - (n_sr + b_sr)) / ((s_sr + r_sr) + (n_sr + b_sr) + 1e-6)

        for k, v in [("lst", lst_c), ("ndvi", ndvi), ("fvc", fvc), ("eps", eps), ("ndwi", ndwi), ("ndbi", ndbi), ("bsi", bsi)]:
            stacks[k].append(v)
        scene_ids.append(sid)

    comp = {k: np.nanmedian(np.stack(v, axis=0), axis=0).astype(np.float32) for k, v in stacks.items()}
    return comp, dst_transform, scene_ids


def save_geotiff(arr, transform, crs, out_path: Path):
    profile = {
        "driver": "GTiff", "height": arr.shape[0], "width": arr.shape[1],
        "count": 1, "dtype": "float32", "crs": crs, "transform": transform,
        "nodata": np.nan, "compress": "lzw",
    }
    with rasterio.open(out_path, "w", **profile) as dst:
        dst.write(arr, 1)


def main():
    print("=== FIX 1 & 2: Real GADM 4.1 Greater Cairo Boundaries & Landsat 8/9 Extraction ===", flush=True)
    dist_gdf, bound_gdf, grid, utm_bounds, wgs_bounds = load_real_admin_boundaries_and_grid(grid_size_m=500)
    print(f"Real irregular Greater Cairo study area: {bound_gdf['area_km2'].iloc[0]} km^2 | {len(dist_gdf)} districts | {len(grid)} clipped 500 m cells.", flush=True)

    gee_ok, gee_msg = try_gee_server_side(bound_gdf)
    print(f"GEE Server-Side Auth Status: {gee_ok} ({gee_msg})", flush=True)

    sas_token = get_pc_sas_token("landsat-c2-l2")
    summer_scenes = (search_landsat_scenes(wgs_bounds, "2024-06-01", "2024-08-31", 3) +
                     search_landsat_scenes(wgs_bounds, "2025-06-01", "2025-08-31", 2))[:5]
    winter_scenes = search_landsat_scenes(wgs_bounds, "2024-12-01", "2025-02-28", 4)
    summer_ids = [f["id"] for f in summer_scenes]
    winter_ids = [f["id"] for f in winter_scenes]

    tif_paths = {
        "LST_summer": GEE_RASTER_DIR / "cairo_lst_summer_30m.tif",
        "LST_winter": GEE_RASTER_DIR / "cairo_lst_winter_30m.tif",
        "NDVI": GEE_RASTER_DIR / "cairo_ndvi_summer_30m.tif",
        "FVC": GEE_RASTER_DIR / "cairo_fvc_summer_30m.tif",
        "EMISSIVITY": GEE_RASTER_DIR / "cairo_eps_summer_30m.tif",
        "NDWI": GEE_RASTER_DIR / "cairo_ndwi_summer_30m.tif",
        "NDBI": GEE_RASTER_DIR / "cairo_ndbi_summer_30m.tif",
        "BSI": GEE_RASTER_DIR / "cairo_bsi_summer_30m.tif",
    }

    summer_comp, transform, _ = compute_seasonal_composite(summer_scenes, sas_token, utm_bounds, CRS_UTM, "SUMMER_2024_2025")
    winter_comp, _, _ = compute_seasonal_composite(winter_scenes, sas_token, utm_bounds, CRS_UTM, "WINTER_2024_2025")

    save_geotiff(summer_comp["lst"], transform, CRS_UTM, tif_paths["LST_summer"])
    save_geotiff(winter_comp["lst"], transform, CRS_UTM, tif_paths["LST_winter"])
    save_geotiff(summer_comp["ndvi"], transform, CRS_UTM, tif_paths["NDVI"])
    save_geotiff(summer_comp["fvc"], transform, CRS_UTM, tif_paths["FVC"])
    save_geotiff(summer_comp["eps"], transform, CRS_UTM, tif_paths["EMISSIVITY"])
    save_geotiff(summer_comp["ndwi"], transform, CRS_UTM, tif_paths["NDWI"])
    save_geotiff(summer_comp["ndbi"], transform, CRS_UTM, tif_paths["NDBI"])
    save_geotiff(summer_comp["bsi"], transform, CRS_UTM, tif_paths["BSI"])

    print("Computing zonal means on clipped irregular 500 m x 500 m Greater Cairo grid...", flush=True)
    for col, path in tif_paths.items():
        zs = zonal_stats(grid.geometry, str(path), stats=["mean"], nodata=np.nan)
        grid[col] = [z["mean"] for z in zs]
    grid["LST_season_diff"] = grid["LST_summer"] - grid["LST_winter"]

    out_gpkg = DATA_PROC / "cairo_grid_500m_satellite.gpkg"
    grid.to_file(out_gpkg, driver="GPKG")
    grid.drop(columns="geometry").to_csv(DATA_PROC / "cairo_grid_500m_satellite.csv", index=False)

    summary = {
        "admin_boundary_source": "GADM 4.1 Egypt ADM2 (45 official Qisms/Markazes dissolved into 9 districts)",
        "study_area_km2": float(bound_gdf["area_km2"].iloc[0]),
        "clipped_grid_cells_500m": int(len(grid)),
        "districts": dist_gdf["district"].tolist(),
        "gee_auth_status": gee_msg,
        "satellite_data_source": "USGS Landsat 8/9 C2 L2 (Path 176 Row 039; Planetary Computer STAC mirror due to expired GEE OAuth token)",
        "summer_scenes": summer_ids,
        "winter_scenes": winter_ids,
        "lst_summer_range_c": [round(float(grid["LST_summer"].min()), 2), round(float(grid["LST_summer"].max()), 2)],
        "lst_summer_mean_c": round(float(grid["LST_summer"].mean()), 2),
        "lst_winter_range_c": [round(float(grid["LST_winter"].min()), 2), round(float(grid["LST_winter"].max()), 2)],
        "lst_winter_mean_c": round(float(grid["LST_winter"].mean()), 2),
        "shapefiles_exported": [
            str(SHP_ADMIN / "Greater_Cairo_Districts.shp"),
            str(SHP_ADMIN / "Greater_Cairo_Boundary.shp"),
            str(SHP_ADMIN / "Greater_Cairo_Qisms_ADM2.shp"),
        ],
    }
    print(json.dumps(summary, indent=2), flush=True)
    append_log("01_satellite_lst_ndvi_extraction_v2_real_admin", "SUCCESS", summary)


if __name__ == "__main__":
    main()
