"""
05_generate_figures_tables.py (v4 — Final Precision Q1 Cartography)
-------------------------------------------------------------------
Upgrades all 8 publication figures (300 DPI PNG + TIFF) in Times New Roman:
  1. Fig. 1 includes an Egypt National Locator Inset Map (GADM 4.1 ADM1 +
     Nile River + Greater Cairo highlighted in red #D62728 + lat/lon ticks +
     scale bar + legend) alongside 9 Greater Cairo districts, LCZ, and
     uniform road network (`linewidth=0.35`, `#4A4A4A`).
  2. Warm topographic basemap (`ctx.providers.Esri.WorldTopoMap`, `alpha=0.55`)
     across Figs. 1, 3, 5, 7, and 8.
  3. Crisp dotted internal district boundaries (`linestyle=(0, (2, 2))`,
     `linewidth=1.1`, `#1A1A1A`) + solid outer metropolitan border
     (`linewidth=1.5`, `#000000`).
  4. Visible 500 m × 500 m grid cell borders (`edgecolor='#555555'`,
     `linewidth=0.18`) across all 15 panels of Fig. 8 (and crisp 500 m grid
     borders on Figs. 3, 5, and 7).
  5. Exact colorbar-to-map height alignment (`make_axes_locatable`), tight
     layout with zero excess white space, and plain three-line B&W tables.
"""

import os
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch
from matplotlib.colors import TwoSlopeNorm
from mpl_toolkits.axes_grid1 import make_axes_locatable
from shapely.geometry import LineString
import seaborn as sns
import contextily as ctx
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

warnings.filterwarnings("ignore")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils_logging import (
    PROJECT_ROOT, DATA_RAW, DATA_PROC, FIG_DIR, TABLE_DIR, CRS_WGS84, append_log
)

FIG_DIR.mkdir(parents=True, exist_ok=True)
TABLE_DIR.mkdir(parents=True, exist_ok=True)
CRS_WEB = "EPSG:3857"

# Universal Times New Roman typography
plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "legend.fontsize": 8.0,
    "text.color": "#000000",
    "axes.labelcolor": "#000000",
    "xtick.color": "#000000",
    "ytick.color": "#000000",
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "axes.spines.top": False,
    "axes.spines.right": False,
})

# Nile River national trace through Egypt (for Egypt locator inset)
NILE_EGYPT_WGS84 = LineString([
    (31.30, 22.00), (32.89, 24.09), (32.64, 25.69), (32.72, 26.16),
    (31.18, 27.18), (30.75, 28.10), (31.09, 29.07), (31.23, 30.05),
    (31.15, 30.18), (30.40, 31.42)  # Rosetta branch
])
NILE_DAMIETTA_WGS84 = LineString([
    (31.15, 30.18), (31.26, 30.79), (31.82, 31.52)  # Damietta branch
])


def save_fig(fig, stem: str):
    png_path = FIG_DIR / f"{stem}.png"
    tif_path = FIG_DIR / f"{stem}.tif"
    jpg_path = FIG_DIR / f"{stem}.jpg"
    for p, kw in [
        (png_path, {}),
        (tif_path, {"pil_kwargs": {"compression": "tiff_lzw"}}),
        (jpg_path, {"pil_kwargs": {"quality": 95}}),
    ]:
        tmp = FIG_DIR / f".tmp_{p.name}"
        fig.savefig(tmp, dpi=300, bbox_inches="tight", pad_inches=0.12, facecolor="white", **kw)
        for _ in range(5):
            try:
                os.replace(tmp, p)
                break
            except OSError:
                time.sleep(0.4)
    plt.close(fig)
    print(f"  Saved {png_path.name}, {tif_path.name} & {jpg_path.name}", flush=True)
    return str(png_path)


def style_legend_top(leg):
    """Ensure legend renders strictly above all map boundaries with opaque crisp frame."""
    leg.set_zorder(20)
    fr = leg.get_frame()
    fr.set_facecolor("white")
    fr.set_edgecolor("#333333")
    fr.set_alpha(0.98)
    fr.set_linewidth(0.8)
    return leg


def add_basemap_and_chrome(
    ax, bounds_3857, title, scale_km=10, add_basemap=True, zoom=11, title_fs=10.5,
    right_pad_frac=0.04, bottom_pad_frac=0.045
):
    minx, miny, maxx, maxy = bounds_3857
    dx0 = maxx - minx
    dy0 = maxy - miny
    pad_l = dx0 * 0.04
    pad_r = dx0 * right_pad_frac
    pad_b = dy0 * bottom_pad_frac
    pad_t = dy0 * 0.045
    ax.set_xlim(minx - pad_l, maxx + pad_r)
    ax.set_ylim(miny - pad_b, maxy + pad_t)
    ax.set_aspect("equal", adjustable="box")

    if add_basemap:
        try:
            ctx.add_basemap(ax, crs=CRS_WEB, source=ctx.providers.Esri.WorldTopoMap, zoom=zoom, alpha=0.55, attribution=False)
        except Exception:
            ax.set_facecolor("#F6F3EC")

    ax.set_title(title, pad=8, fontsize=title_fs, fontweight="bold", color="#000000")
    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(True)
        sp.set_edgecolor("#000000")
        sp.set_linewidth(0.85)

    dx = (maxx + pad_r) - (minx - pad_l)
    dy = (maxy + pad_t) - (miny - pad_b)
    ax.annotate(
        "N",
        xy=(maxx + pad_r - 0.055 * dx, maxy + pad_t - 0.045 * dy),
        xytext=(maxx + pad_r - 0.055 * dx, maxy + pad_t - 0.145 * dy),
        arrowprops=dict(facecolor="#000000", width=2.0, headwidth=6.5, headlength=6.5),
        ha="center", va="center", fontsize=9.0, fontweight="bold", color="#000000", zorder=18,
        bbox=dict(boxstyle="round,pad=0.10", facecolor="white", edgecolor="none", alpha=0.88),
    )
    sb_len = (scale_km * 1000.0) / np.cos(np.deg2rad(30.05))
    x0 = minx - pad_l + 0.035 * dx
    y0 = miny - pad_b + 0.045 * dy
    ax.plot([x0, x0 + sb_len], [y0, y0], color="#000000", linewidth=2.2, zorder=18)
    ax.plot([x0, x0], [y0 - 0.012 * dy, y0 + 0.012 * dy], color="#000000", linewidth=1.3, zorder=18)
    ax.plot([x0 + sb_len, x0 + sb_len], [y0 - 0.012 * dy, y0 + 0.012 * dy], color="#000000", linewidth=1.3, zorder=18)
    ax.text(
        x0 + sb_len / 2.0, y0 + 0.018 * dy, f"{scale_km} km",
        ha="center", va="bottom", fontsize=8.0, fontweight="bold", color="#000000", zorder=18,
        bbox=dict(boxstyle="round,pad=0.08", facecolor="white", edgecolor="none", alpha=0.88),
    )


def plot_dotted_and_outer_boundaries(ax, districts_3857, bound_3857, inner_lw=0.65, outer_lw=1.0):
    """Plot crisp thin dotted internal district borders (zorder=6) and solid outer perimeter (zorder=7)."""
    districts_3857.plot(
        ax=ax, facecolor="none", edgecolor="#222222",
        linestyle=(0, (1.5, 2.0)), linewidth=inner_lw, zorder=6
    )
    bound_3857.plot(
        ax=ax, facecolor="none", edgecolor="#000000",
        linestyle="-", linewidth=outer_lw, zorder=7
    )


def add_matched_colorbar(fig, ax, mappable, label="", size="3.5%", pad=0.04, fontsize=8.5):
    divider = make_axes_locatable(ax)
    cax = divider.append_axes("right", size=size, pad=pad)
    cb = fig.colorbar(mappable, cax=cax)
    if label:
        cb.set_label(label, fontsize=fontsize, color="#000000")
    cb.ax.tick_params(labelsize=fontsize - 0.5, colors="#000000")
    cb.outline.set_edgecolor("#000000")
    cb.outline.set_linewidth(0.75)
    return cb


def plot_district_numbers(ax, districts_3857, fontsize=10.0):
    for _, row in districts_3857.iterrows():
        c = row.geometry.representative_point()
        ax.text(
            c.x, c.y, str(int(row["dist_id"])),
            fontsize=fontsize, fontweight="bold", ha="center", va="center", color="#000000",
            bbox=dict(boxstyle="circle,pad=0.22", facecolor="white", edgecolor="#000000", linewidth=0.9, alpha=0.95),
        )


def district_footer_text(districts):
    parts = [f"{int(r['dist_id'])}: {r['district'].replace('_', ' ')}" for _, r in districts.sort_values("dist_id").iterrows()]
    return "Districts — " + "  |  ".join(parts)


# -------------------------------------------------------------------------
# FIG 1: Egypt National Locator Inset + 9 Dotted Districts + LCZ + Uniform Roads
# -------------------------------------------------------------------------
def make_fig1(egypt_wgs, bound_wgs, districts_3857, bound_3857, full_3857, svi_3857, roads_3857):
    fig = plt.figure(figsize=(16.5, 9.2))
    gs = gridspec.GridSpec(2, 2, figure=fig, wspace=0.08, hspace=0.14, width_ratios=[1.0, 1.0])
    bounds = districts_3857.total_bounds

    # Panel (a): Egypt National Locator Inset Map
    ax0 = fig.add_subplot(gs[0, 0])
    egypt_wgs.plot(ax=ax0, facecolor="#EFECE4", edgecolor="#666666", linewidth=0.5)
    gpd.GeoSeries([NILE_EGYPT_WGS84, NILE_DAMIETTA_WGS84], crs=CRS_WGS84).plot(ax=ax0, color="#3B82C4", linewidth=1.2)
    bound_wgs.plot(ax=ax0, facecolor="#D62728", edgecolor="#8B0000", linewidth=1.0, zorder=5)
    ax0.set_xlim(24.5, 37.2)
    ax0.set_ylim(21.6, 32.0)
    ax0.set_aspect("equal", adjustable="box")
    ax0.set_facecolor("#DCEBF7")
    ax0.set_title("(a) Location of Greater Cairo in Egypt", pad=8, fontsize=10.5, fontweight="bold")
    ax0.set_xticks([26, 28, 30, 32, 34, 36])
    ax0.set_xticklabels([f"{x}°E" for x in [26, 28, 30, 32, 34, 36]], fontsize=8.0)
    ax0.set_yticks([22, 24, 26, 28, 30, 32])
    ax0.set_yticklabels([f"{y}°N" for y in [22, 24, 26, 28, 30, 32]], fontsize=8.0)
    for sp in ax0.spines.values():
        sp.set_visible(True); sp.set_edgecolor("#000000"); sp.set_linewidth(0.85)
    ax0.text(30.0, 26.8, "EGYPT", fontsize=11, fontweight="bold", ha="center", color="#333333", alpha=0.8)
    ax0.annotate("Greater Cairo", xy=(31.35, 30.05), xytext=(33.4, 30.8),
                 arrowprops=dict(arrowstyle="->", color="#D62728", lw=1.2),
                 fontsize=8.5, fontweight="bold", color="#B91C1C",
                 bbox=dict(boxstyle="round,pad=0.15", facecolor="white", edgecolor="#D62728", lw=0.7))
    # 200 km scale bar (~2.0 deg lon at 26N)
    ax0.plot([25.2, 27.2], [22.4, 22.4], color="#000000", lw=2.2)
    ax0.text(26.2, 22.65, "200 km", ha="center", va="bottom", fontsize=8.0, fontweight="bold",
             bbox=dict(boxstyle="round,pad=0.08", facecolor="white", edgecolor="none", alpha=0.85))
    ax0.annotate("N", xy=(36.4, 31.4), xytext=(36.4, 30.3),
                 arrowprops=dict(facecolor="#000000", width=2.0, headwidth=6, headlength=6),
                 ha="center", va="center", fontsize=8.8, fontweight="bold")
    h_eg = [
        mpatches.Patch(facecolor="#D62728", edgecolor="#8B0000", label="Study area (Greater Cairo)"),
        mpatches.Patch(facecolor="#EFECE4", edgecolor="#666666", label="Egypt Governorates (GADM 4.1)"),
        plt.Line2D([0], [0], color="#3B82C4", lw=1.3, label="Nile River"),
    ]
    style_legend_top(ax0.legend(handles=h_eg, loc="lower right", fontsize=7.5, frameon=True))

    # Panel (b): 9 Greater Cairo Administrative Districts (Expanded right/bottom pad for clean legend)
    ax1 = fig.add_subplot(gs[0, 1])
    districts_3857.plot(ax=ax1, column="district", cmap="Set2", edgecolor="none", alpha=0.72)
    plot_dotted_and_outer_boundaries(ax1, districts_3857, bound_3857)
    plot_district_numbers(ax1, districts_3857, fontsize=10.0)
    add_basemap_and_chrome(
        ax1, bounds, "(b) Greater Cairo Administrative Districts (9 Districts)",
        scale_km=10, right_pad_frac=0.15, bottom_pad_frac=0.07
    )
    dist_lines = "\n".join([f"{int(r['dist_id'])}: {r['district'].replace('_', ' ')}" for _, r in districts_3857.sort_values("dist_id").iterrows()])
    ax1.text(0.988, 0.022, dist_lines, transform=ax1.transAxes, ha="right", va="bottom",
             fontsize=7.0, fontweight="bold", color="#000000", linespacing=1.18, zorder=20,
             bbox=dict(boxstyle="round,pad=0.30", facecolor="white", edgecolor="#333333", lw=0.8, alpha=0.98))

    # Panel (c): Local Climate Zones (500 m Clipped Grid)
    ax2 = fig.add_subplot(gs[1, 0])
    lcz_palette = {
        "LCZ_2_Compact_MidRise": "#8B0000", "LCZ_3_Compact_LowRise": "#D73027",
        "LCZ_5_Open_MidRise": "#F46D43", "LCZ_6_Open_LowRise": "#FDAE61",
        "LCZ_9_Sparsely_Built": "#FEE08B", "LCZ_F_Bare_Desert": "#D9C7A3",
        "LCZ_D_Green_Agri": "#1A9850", "LCZ_G_Water_Nile": "#2B83BA",
    }
    lcz_order = [k for k in lcz_palette if k in full_3857["LCZ"].unique()]
    full_3857.plot(ax=ax2, color=full_3857["LCZ"].map(lcz_palette).fillna("#CCCCCC"), edgecolor="#666666", linewidth=0.10, alpha=0.92)
    plot_dotted_and_outer_boundaries(ax2, districts_3857, bound_3857)
    handles = [mpatches.Patch(color=lcz_palette[k], label=k.replace("_", " ")) for k in lcz_order]
    style_legend_top(ax2.legend(handles=handles, loc="lower right", fontsize=6.9, frameon=True))
    add_basemap_and_chrome(
        ax2, bounds, "(c) Local Climate Zones (500 m Clipped Grid)",
        scale_km=10, right_pad_frac=0.22, bottom_pad_frac=0.10
    )

    # Panel (d): Uniform Road Network & Street-View Sampling
    ax3 = fig.add_subplot(gs[1, 1])
    nodata_cells = full_3857[full_3857["svi_mode"] == "NoData"]
    active_cells = full_3857[full_3857["svi_mode"] != "NoData"]
    if len(active_cells) > 0:
        active_cells.plot(ax=ax3, facecolor="#E8F5E9", edgecolor="none", alpha=0.68)
    if len(nodata_cells) > 0:
        nodata_cells.plot(ax=ax3, facecolor="#F2F2F2", edgecolor="#AAAAAA", hatch="///", linewidth=0.2, alpha=0.72)
    if roads_3857 is not None and len(roads_3857) > 0:
        roads_3857.plot(ax=ax3, color="#555555", linewidth=0.30, alpha=0.70, zorder=4)
    if len(svi_3857) > 0:
        svi_3857.plot(ax=ax3, color="#D55E00", markersize=3.2, alpha=0.88, zorder=5)
    plot_dotted_and_outer_boundaries(ax3, districts_3857, bound_3857)
    h3 = [
        mpatches.Patch(facecolor="#E8F5E9", edgecolor="#4CAF50", label=f"Active Urban Grid (n = {len(active_cells):,})"),
        mpatches.Patch(facecolor="#F2F2F2", edgecolor="#888888", hatch="///", label="Desert/Water NoData"),
        plt.Line2D([0], [0], color="#555555", lw=0.9, label="Overture/OSM Road Network"),
        plt.Line2D([0], [0], marker="o", color="w", markerfacecolor="#D55E00", markersize=5, label=f"SegFormer SVI (n = {len(svi_3857):,})"),
    ]
    style_legend_top(ax3.legend(handles=h3, loc="lower right", fontsize=7.0, frameon=True))
    add_basemap_and_chrome(
        ax3, bounds, "(d) Uniform Road Network & Street-View Sampling",
        scale_km=10, right_pad_frac=0.22, bottom_pad_frac=0.10
    )

    return save_fig(fig, "Fig1_Study_Area_LCZ_SVI")


# -------------------------------------------------------------------------
# FIG 2: Methodological Workflow Diagram (Times New Roman)
# -------------------------------------------------------------------------
def make_fig2():
    fig, ax = plt.subplots(figsize=(13.5, 8.8))
    ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")

    def dashed_phase(x, y, w, h, title, bg="#FFFFFF"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.4",
                                    facecolor=bg, edgecolor="#1F2937", linewidth=1.3, linestyle="--"))
        ax.add_patch(FancyBboxPatch((x + 1.2, y + h - 3.6), w - 2.4, 3.0, boxstyle="round,pad=0.2,rounding_size=0.6",
                                    facecolor="#1F2937", edgecolor="none"))
        ax.text(x + w / 2.0, y + h - 2.1, title, ha="center", va="center", color="white", fontsize=9.5, fontweight="bold")

    def icon_card(x, y, w, h, badge_txt, badge_fc, title, subtitle):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.2,rounding_size=0.8", facecolor="#F9FAFB", edgecolor="#374151", linewidth=0.9))
        ax.add_patch(FancyBboxPatch((x + 0.8, y + 1.0), 6.2, h - 2.0, boxstyle="round,pad=0.1,rounding_size=0.5", facecolor=badge_fc, edgecolor="#111827", linewidth=0.7))
        ax.text(x + 3.9, y + h / 2.0, badge_txt, ha="center", va="center", color="white", fontsize=7.8, fontweight="bold")
        ax.text(x + 8.0, y + h * 0.65, title, ha="left", va="center", fontsize=8.5, fontweight="bold", color="#000000")
        ax.text(x + 8.0, y + h * 0.28, subtitle, ha="left", va="center", fontsize=7.4, color="#222222")

    def chip(x, y, w, h, txt, fc="#E5E7EB"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.12,rounding_size=0.4", facecolor=fc, edgecolor="#111827", linewidth=0.75))
        ax.text(x + w / 2.0, y + h / 2.0, txt, ha="center", va="center", fontsize=7.6, fontweight="bold", color="#000000")

    ax.text(50, 97.6, "Research Framework: Dual-Perspective Greenery & 3D Morphology MGWR for Greater Cairo",
            ha="center", va="center", fontsize=12.0, fontweight="bold", color="#000000")

    dashed_phase(1.5, 64.5, 44.0, 30.0, "Part 1: Multi-Source Open Data Acquisition", bg="#FAFBFD")
    icon_card(3.0, 82.0, 41.0, 7.2, "SAT", "#1D4ED8", "Landsat 8/9 OLI/TIRS C2 L2 (2024–2025)", "Summer Peak (Jun–Aug) & Winter Baseline (Dec–Feb)")
    icon_card(3.0, 73.8, 41.0, 7.2, "SVI", "#047857", "Geotagged Street-View Imagery (KartaView + Panoramax)", "4,071 photos | 43,396 Overture/OSM roads (112k 50 m nodes)")
    icon_card(3.0, 65.6, 41.0, 7.2, "3D", "#B45309", "Overture Maps 3D Buildings & GADM 4.1 Boundaries", "529,474 buildings | 45 Qisms dissolved into 9 irregular districts")
    ax.text(47.8, 79.5, ">>>", ha="center", va="center", fontsize=11, fontweight="bold")

    dashed_phase(50.2, 64.5, 48.3, 30.0, "Part 2: Thermal & Hyper-Arid Spectral Retrieval (500 m Grid)", bg="#FFFDF8")
    chip(52.0, 83.2, 21.0, 5.2, "QA_PIXEL Cloud Mask\n& Median Compositing", "#FEF3C7")
    chip(75.5, 83.2, 21.2, 5.2, "NDVI (Eq. 2) & FVC\nSurface Emissivity ε (Eq. 3)", "#DCFCE7")
    chip(52.0, 75.2, 21.0, 5.2, "SMW / C2 L2 LST (Eq. 1)\nSummer & Winter (°C)", "#FEE2E2")
    chip(75.5, 75.2, 21.2, 5.2, "Arid Context Covariates\nNDWI | NDBI | BSI | Dist_Nile", "#DBEAFE")
    chip(52.0, 66.2, 44.7, 6.2, "Clipped Irregular 500 m × 500 m Grid (EPSG:32636): 5,698 Total Cells | 2,853 Active Urban Cells", "#F3F4F6")

    ax.annotate("", xy=(25.5, 60.8), xytext=(25.5, 64.2), arrowprops=dict(arrowstyle="-|>", lw=1.6, color="#000000"))
    ax.annotate("", xy=(74.5, 60.8), xytext=(74.5, 64.2), arrowprops=dict(arrowstyle="-|>", lw=1.6, color="#000000"))

    dashed_phase(1.5, 31.0, 52.0, 29.5, "Part 3: Urban Morphology & Street-View Indicators", bg="#F9FCFA")
    ax.text(3.2, 54.5, "Street-View Indicators (SegFormer-B0 Cityscapes + LCZ-IDW):", fontsize=8.2, fontweight="bold")
    for idx, c_txt in enumerate(["GVI", "WALL", "ROAD", "SWALK", "SVF", "BVF"]):
        chip(3.2 + idx * 8.2, 48.2, 7.5, 4.4, c_txt, "#D1FAE5")
    ax.text(3.2, 45.2, "2D/3D Building Form Indicators (Overture 3D + 8-Class LCZ):", fontsize=8.2, fontweight="bold")
    for idx, c_txt in enumerate(["BD", "FAR", "BH", "BH_SD", "BV", "BV_SD"]):
        chip(3.2 + idx * 8.2, 39.0, 7.5, 4.4, c_txt, "#FEF3C7")
    ax.text(3.2, 36.2, "Hyper-Arid & Hydro-Spatial Indicators:", fontsize=8.2, fontweight="bold")
    for idx, c_txt in enumerate(["NDVI", "BSI", "NDWI", "NDBI", "Dist_Nile"]):
        chip(3.2 + idx * 9.8, 32.0, 9.0, 3.3, c_txt, "#DBEAFE")
    ax.text(55.5, 45.5, ">>>", ha="center", va="center", fontsize=11, fontweight="bold")

    dashed_phase(57.5, 31.0, 41.0, 29.5, "Part 4: NDVI vs. GVI Divergence & LISA", bg="#FDFBFF")
    chip(59.3, 49.0, 37.4, 5.8, "Statistical Divergence (Min-Max Normalized)\nMann-Whitney U Tests across 9 Districts & 7 LCZs", "#EDE9FE")
    chip(59.3, 41.2, 37.4, 5.8, "Bivariate Spatial Typology Mapping\nSummer LST–NDVI vs. Summer LST–GVI", "#FCE7F3")
    chip(59.3, 33.4, 37.4, 5.8, "Spatial Autocorrelation & Collinearity\nGlobal Moran's I, LISA (p < 0.05), Pearson r & VIF ≤ 10", "#E0E7FF")

    ax.annotate("", xy=(27.5, 27.2), xytext=(27.5, 30.6), arrowprops=dict(arrowstyle="-|>", lw=1.6, color="#000000"))
    ax.annotate("", xy=(78.0, 27.2), xytext=(78.0, 30.6), arrowprops=dict(arrowstyle="-|>", lw=1.6, color="#000000"))

    dashed_phase(1.5, 2.5, 97.0, 24.5, "Part 5: Multiscale Spatial Econometrics (OLS vs. GWR vs. MGWR) & Desert Urban Planning", bg="#FFFBFB")
    chip(3.5, 11.2, 22.0, 9.6, "Global OLS (Eq. 4)\n14 VIF-Screened Predictors\nSummer R² = 0.652", "#F3F4F6")
    ax.text(28.2, 16.0, ">>>", ha="center", va="center", fontsize=11, fontweight="bold")
    chip(30.8, 11.2, 22.5, 9.6, "Single-Scale GWR (Eq. 5)\nAdaptive Bisquare (bw = 102)\nSummer R² = 0.936", "#FEF3C7")
    ax.text(56.0, 16.0, ">>>", ha="center", va="center", fontsize=11, fontweight="bold")
    chip(58.6, 11.2, 38.0, 9.6, "Multiscale MGWR (Eq. 6) — Optimal Framework\nVariable-Specific bw_k | Summer R² = 0.885, Winter R² = 0.767\nLocal β_k (p < 0.05) → Hyper-Arid Cooling Guidelines", "#FEE2E2")
    ax.text(50.0, 5.6, "Model Evaluation: Global & Local R², Corrected Akaike Information Criterion (AICc), Residual Sum of Squares (RSS), and Seasonal Robustness",
            ha="center", va="center", fontsize=8.3, style="italic")
    return save_fig(fig, "Fig2_Methodological_Workflow")


# -------------------------------------------------------------------------
# FIG 3: Summer vs Winter LST & LISA (500 m Grid + Dotted Borders + TopoMap)
# -------------------------------------------------------------------------
def make_fig3(full_lisa_3857, districts_3857, bound_3857):
    fig, axes = plt.subplots(2, 2, figsize=(14.0, 9.4))
    fig.subplots_adjust(wspace=0.12, hspace=0.14, bottom=0.05, top=0.95, left=0.01, right=0.96)
    bounds = districts_3857.total_bounds
    lisa_colors = {
        "High-High": "#D7191C", "High-Low": "#FDAE61",
        "Low-High": "#ABD9E9", "Low-Low": "#2C7BB6", "Not Significant": "#E6E6E6",
    }

    ax = axes[0, 0]
    vmin_s, vmax_s = float(full_lisa_3857["LST_summer"].min()), float(full_lisa_3857["LST_summer"].max())
    full_lisa_3857.plot(ax=ax, column="LST_summer", cmap="RdYlBu_r", vmin=vmin_s, vmax=vmax_s, alpha=0.92, edgecolor="#666666", linewidth=0.10)
    plot_dotted_and_outer_boundaries(ax, districts_3857, bound_3857, inner_lw=1.0, outer_lw=1.4)
    plot_district_numbers(ax, districts_3857, fontsize=10.0)
    add_basemap_and_chrome(ax, bounds, "(a) Summer Peak LST (Jun–Aug 2024–2025)", scale_km=10)
    add_matched_colorbar(fig, ax, plt.cm.ScalarMappable(cmap="RdYlBu_r", norm=plt.Normalize(vmin=vmin_s, vmax=vmax_s)), label="Summer LST (°C)")

    ax = axes[0, 1]
    full_lisa_3857.plot(ax=ax, color=full_lisa_3857["LISA_LST_summer"].map(lisa_colors).fillna("#E6E6E6"), edgecolor="#666666", linewidth=0.10, alpha=0.92)
    plot_dotted_and_outer_boundaries(ax, districts_3857, bound_3857)
    handles = [mpatches.Patch(color=c, label=k) for k, c in lisa_colors.items()]
    style_legend_top(ax.legend(handles=handles, loc="lower right", fontsize=7.6, frameon=True))
    add_basemap_and_chrome(ax, bounds, "(b) Summer Peak LST LISA Clusters (p < 0.05)", scale_km=10, right_pad_frac=0.16, bottom_pad_frac=0.08)

    ax = axes[1, 0]
    vmin_w, vmax_w = float(full_lisa_3857["LST_winter"].min()), float(full_lisa_3857["LST_winter"].max())
    full_lisa_3857.plot(ax=ax, column="LST_winter", cmap="RdYlBu_r", vmin=vmin_w, vmax=vmax_w, alpha=0.92, edgecolor="#666666", linewidth=0.10)
    plot_dotted_and_outer_boundaries(ax, districts_3857, bound_3857)
    plot_district_numbers(ax, districts_3857, fontsize=10.0)
    add_basemap_and_chrome(ax, bounds, "(c) Winter Baseline LST (Dec 2024–Feb 2025)", scale_km=10)
    add_matched_colorbar(fig, ax, plt.cm.ScalarMappable(cmap="RdYlBu_r", norm=plt.Normalize(vmin=vmin_w, vmax=vmax_w)), label="Winter LST (°C)")

    ax = axes[1, 1]
    full_lisa_3857.plot(ax=ax, color=full_lisa_3857["LISA_LST_winter"].map(lisa_colors).fillna("#E6E6E6"), edgecolor="#666666", linewidth=0.10, alpha=0.92)
    plot_dotted_and_outer_boundaries(ax, districts_3857, bound_3857)
    style_legend_top(ax.legend(handles=handles, loc="lower right", fontsize=7.6, frameon=True))
    add_basemap_and_chrome(ax, bounds, "(d) Winter Baseline LST LISA Clusters (p < 0.05)", scale_km=10, right_pad_frac=0.16, bottom_pad_frac=0.08)

    fig.text(0.5, 0.01, district_footer_text(districts_3857), ha="center", va="bottom", fontsize=9.0, fontweight="bold")
    return save_fig(fig, "Fig3_LST_Summer_Winter_LISA")


# -------------------------------------------------------------------------
# FIG 4: Normalized NDVI vs GVI across 9 Districts & 7 LCZs
# -------------------------------------------------------------------------
def make_fig4(mgwr_gdf, mw_dist, mw_lcz):
    fig, axes = plt.subplots(2, 1, figsize=(13.2, 8.6))
    df_d = mgwr_gdf[["district", "NDVI_norm", "GVI_norm"]].copy()
    df_d["District"] = df_d["district"].str.replace("_", " ")
    m_d = df_d.melt(id_vars="District", value_vars=["NDVI_norm", "GVI_norm"], var_name="Metric", value_name="Normalized Value")
    m_d["Metric"] = m_d["Metric"].map({"NDVI_norm": "Satellite NDVI (Normalized)", "GVI_norm": "Street-View GVI (Normalized)"})
    order_d = mw_dist["District"].tolist()
    ax = axes[0]
    sns.boxplot(data=m_d, x="District", y="Normalized Value", hue="Metric", order=order_d,
                palette=["#2B83BA", "#D95F02"], width=0.62, fliersize=2.0, ax=ax)
    sig_d = dict(zip(mw_dist["District"], mw_dist["Significance"]))
    for i, dl in enumerate(order_d):
        ax.text(i, 1.03, sig_d.get(dl, ""), ha="center", va="bottom", fontsize=9.5, fontweight="bold")
    ax.set_ylim(-0.02, 1.13); ax.set_xlabel("")
    ax.set_title("(a) Statistical Disparities between Normalized NDVI and GVI across Nine Greater Cairo Districts")
    ax.tick_params(axis="x", rotation=16); ax.legend(loc="upper right", frameon=True, edgecolor="#000000")
    ax.grid(axis="y", linestyle="--", alpha=0.35)

    df_l = mgwr_gdf[["LCZ", "NDVI_norm", "GVI_norm"]].copy()
    df_l["LCZ_clean"] = df_l["LCZ"].str.replace("_", " ")
    m_l = df_l.melt(id_vars="LCZ_clean", value_vars=["NDVI_norm", "GVI_norm"], var_name="Metric", value_name="Normalized Value")
    m_l["Metric"] = m_l["Metric"].map({"NDVI_norm": "Satellite NDVI (Normalized)", "GVI_norm": "Street-View GVI (Normalized)"})
    order_l = mw_lcz["LCZ"].tolist()
    ax = axes[1]
    sns.boxplot(data=m_l, x="LCZ_clean", y="Normalized Value", hue="Metric", order=order_l,
                palette=["#2B83BA", "#D95F02"], width=0.62, fliersize=2.0, ax=ax)
    sig_l = dict(zip(mw_lcz["LCZ"], mw_lcz["Significance"]))
    for i, ll in enumerate(order_l):
        ax.text(i, 1.03, sig_l.get(ll, ""), ha="center", va="bottom", fontsize=9.5, fontweight="bold")
    ax.set_ylim(-0.02, 1.13); ax.set_xlabel("Local Climate Zone (LCZ)")
    ax.set_title("(b) Statistical Disparities between Normalized NDVI and GVI across Local Climate Zones (LCZ)")
    ax.tick_params(axis="x", rotation=14); ax.legend(loc="upper right", frameon=True, edgecolor="#000000")
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    plt.tight_layout()
    return save_fig(fig, "Fig4_NDVI_GVI_Disparities_Districts_LCZ")


# -------------------------------------------------------------------------
# FIG 5: Bivariate Typology Maps (LST-NDVI & LST-GVI)
# -------------------------------------------------------------------------
def make_fig5(mgwr_3857, nodata_3857, districts_3857, bound_3857):
    fig, axes = plt.subplots(1, 2, figsize=(15.0, 5.2))
    fig.subplots_adjust(wspace=0.06, bottom=0.09, top=0.92, left=0.01, right=0.99)
    bounds = districts_3857.total_bounds
    typ_colors = {
        "High LST / Low Green": "#D7191C", "High LST / High Green": "#FDB863",
        "Low LST / Low Green": "#92C5DE", "Low LST / High Green": "#1A9641",
    }
    lst_med, ndvi_med, gvi_med = mgwr_3857["LST_summer"].median(), mgwr_3857["NDVI"].median(), mgwr_3857["GVI"].median()

    for ax, col, title in [
        (axes[0], "Typology_LST_NDVI", f"(a) Summer LST vs. NDVI Typology (Medians: {lst_med:.1f} °C, {ndvi_med:.3f})"),
        (axes[1], "Typology_LST_GVI", f"(b) Summer LST vs. GVI Typology (Medians: {lst_med:.1f} °C, {gvi_med:.3f})"),
    ]:
        if len(nodata_3857) > 0:
            nodata_3857.plot(ax=ax, facecolor="#F5F5F5", edgecolor="#999999", hatch="///", linewidth=0.2, alpha=0.85)
        mgwr_3857.plot(ax=ax, color=mgwr_3857[col].map(typ_colors), edgecolor="#555555", linewidth=0.12, alpha=0.92)
        plot_dotted_and_outer_boundaries(ax, districts_3857, bound_3857)
        plot_district_numbers(ax, districts_3857, fontsize=10.0)
        handles = [mpatches.Patch(color=c, label=k) for k, c in typ_colors.items()]
        handles.append(mpatches.Patch(facecolor="#F5F5F5", edgecolor="#888888", hatch="///", label="NoData (Desert/Water)"))
        style_legend_top(ax.legend(handles=handles, loc="lower right", fontsize=7.4, frameon=True))
        add_basemap_and_chrome(ax, bounds, title, scale_km=10, right_pad_frac=0.18, bottom_pad_frac=0.09)

    fig.text(0.5, 0.015, district_footer_text(districts_3857), ha="center", va="bottom", fontsize=9.0, fontweight="bold")
    return save_fig(fig, "Fig5_Bivariate_Typology_LST_NDVI_GVI")


# -------------------------------------------------------------------------
# FIG 6: Correlation Heatmap & VIF
# -------------------------------------------------------------------------
def make_fig6(corr_df, vif_df):
    fig, axes = plt.subplots(1, 2, figsize=(14.5, 6.2), gridspec_kw={"width_ratios": [1.55, 1.0]})
    ax = axes[0]
    sns.heatmap(corr_df, annot=True, fmt=".2f", cmap="RdBu_r", vmin=-1, vmax=1, center=0,
                square=True, linewidths=0.4, annot_kws={"size": 7.0}, cbar_kws={"shrink": 0.78, "label": "Pearson r"}, ax=ax)
    ax.set_title("(a) Pearson Correlation Matrix of Urban Morphology & Environmental Indicators")
    ax.tick_params(axis="x", rotation=45)

    ax = axes[1]
    v_plot = vif_df.sort_values("VIF_All", ascending=True)
    bars = ax.barh(v_plot["Indicator"], v_plot["VIF_All"], color=["#2B83BA" if r else "#D7191C" for r in v_plot["Retained_in_MGWR"]], edgecolor="#000000", linewidth=0.6)
    ax.axvline(10.0, color="#000000", linestyle="--", linewidth=1.3, label="Collinearity Threshold (VIF = 10)")
    for bar, val in zip(bars, v_plot["VIF_All"]):
        ax.text(val + 0.15, bar.get_y() + bar.get_height() / 2.0, f"{val:.2f}", va="center", ha="left", fontsize=8.0)
    ax.set_xlabel("Variance Inflation Factor (VIF)"); ax.set_title("(b) Multicollinearity Screening (VIF Diagnostics)")
    ax.legend(loc="lower right", fontsize=8.2, frameon=True, edgecolor="#000000"); ax.grid(axis="x", linestyle="--", alpha=0.35)
    plt.tight_layout()
    return save_fig(fig, "Fig6_Correlation_Heatmap_VIF")


# -------------------------------------------------------------------------
# FIG 7: Local R^2 Comparison (GWR vs MGWR) with 500 m Grid & Matched Colorbars
# -------------------------------------------------------------------------
def make_fig7(mgwr_3857, nodata_3857, districts_3857, bound_3857):
    fig, axes = plt.subplots(1, 2, figsize=(15.6, 5.4))
    fig.subplots_adjust(wspace=0.12, bottom=0.09, top=0.92, left=0.01, right=0.96)
    bounds = districts_3857.total_bounds
    vmin = float(min(mgwr_3857["GWR_local_R2"].quantile(0.02), mgwr_3857["MGWR_local_R2"].quantile(0.02)))
    vmax = float(max(mgwr_3857["GWR_local_R2"].quantile(0.98), mgwr_3857["MGWR_local_R2"].quantile(0.98)))

    for ax, col, title in [
        (axes[0], "GWR_local_R2", f"(a) GWR Local R² (Mean = {mgwr_3857['GWR_local_R2'].mean():.3f})"),
        (axes[1], "MGWR_local_R2", f"(b) MGWR Local R² (Mean = {mgwr_3857['MGWR_local_R2'].mean():.3f})"),
    ]:
        if len(nodata_3857) > 0:
            nodata_3857.plot(ax=ax, facecolor="#F5F5F5", edgecolor="#999999", hatch="///", linewidth=0.2, alpha=0.85)
        mgwr_3857.plot(ax=ax, column=col, cmap="YlOrRd", vmin=vmin, vmax=vmax, edgecolor="#555555", linewidth=0.12, alpha=0.93)
        plot_dotted_and_outer_boundaries(ax, districts_3857, bound_3857)
        plot_district_numbers(ax, districts_3857, fontsize=10.0)
        h_nd = [mpatches.Patch(facecolor="#F5F5F5", edgecolor="#888888", hatch="///", label="NoData (Desert/Water)")]
        style_legend_top(ax.legend(handles=h_nd, loc="lower right", fontsize=7.5, frameon=True))
        add_basemap_and_chrome(ax, bounds, title, scale_km=10, right_pad_frac=0.10, bottom_pad_frac=0.08)
        add_matched_colorbar(fig, ax, plt.cm.ScalarMappable(cmap="YlOrRd", norm=plt.Normalize(vmin=vmin, vmax=vmax)), label="Local R²", size="3.5%", pad=0.04)

    fig.text(0.5, 0.015, district_footer_text(districts_3857), ha="center", va="bottom", fontsize=9.0, fontweight="bold")
    return save_fig(fig, "Fig7_Local_R2_GWR_vs_MGWR")


# -------------------------------------------------------------------------
# FIG 8: Enlarged 5x3 MGWR Spatial Coefficients with Visible 500 m Grid Mesh
# -------------------------------------------------------------------------
def make_fig8(mgwr_3857, nodata_3857, districts_3857, bound_3857, mgwr_tbl):
    inds = mgwr_tbl["Indicator"].tolist()
    ncols = 3
    nrows = int(np.ceil(len(inds) / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(16.8, 3.85 * nrows))
    fig.subplots_adjust(wspace=0.07, hspace=0.14, bottom=0.01, top=0.98, left=0.005, right=0.97)
    axes = np.array(axes).reshape(-1)
    bounds = districts_3857.total_bounds

    for i, row in mgwr_tbl.iterrows():
        ax = axes[i]
        ind = row["Indicator"]
        bw = int(row["Bandwidth_NN"])
        mean_b = row["Mean"]
        pct_s = row["Pct_Significant_p05"]
        beta_col = f"beta_{ind}"
        sig_col = f"sig_{ind}"

        if len(nodata_3857) > 0:
            nodata_3857.plot(ax=ax, facecolor="#F4F4F4", edgecolor="#AAAAAA", hatch="///", linewidth=0.22, alpha=0.8)

        ns_sub = mgwr_3857[mgwr_3857[sig_col] == 0]
        sig_sub = mgwr_3857[mgwr_3857[sig_col] == 1]

        max_abs = max(abs(mgwr_3857[beta_col].quantile(0.02)), abs(mgwr_3857[beta_col].quantile(0.98)), 0.05)
        norm = TwoSlopeNorm(vmin=-max_abs, vcenter=0.0, vmax=max_abs)

        # Crisper 500 m x 500 m grid cell borders (edgecolor='#444444', linewidth=0.22)
        if len(ns_sub) > 0:
            ns_sub.plot(ax=ax, color="#DCDCDC", edgecolor="#444444", linewidth=0.22, alpha=0.78)
        if len(sig_sub) > 0:
            sig_sub.plot(ax=ax, column=beta_col, cmap="RdBu_r", norm=norm, edgecolor="#444444", linewidth=0.22, alpha=0.93)
        else:
            mgwr_3857.plot(ax=ax, column=beta_col, cmap="RdBu_r", norm=norm, edgecolor="#444444", linewidth=0.22, alpha=0.55)

        plot_dotted_and_outer_boundaries(ax, districts_3857, bound_3857, inner_lw=0.65, outer_lw=1.0)

        lbl = f"({chr(97 + i)}) {ind}  [bw = {bw}, μ = {mean_b:+.3f}, sig = {pct_s:.0f}%]"
        add_basemap_and_chrome(ax, bounds, lbl, scale_km=10, add_basemap=True, zoom=10, title_fs=9.2)
        add_matched_colorbar(fig, ax, plt.cm.ScalarMappable(cmap="RdBu_r", norm=norm), label="", size="3.5%", pad=0.04, fontsize=8.0)

    for j in range(len(inds), len(axes)):
        axes[j].axis("off")

    return save_fig(fig, "Fig8_MGWR_Spatial_Coefficients_Bandwidths")


def format_pval_col(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "p_value" in out.columns:
        out["p_value"] = out["p_value"].apply(lambda v: "< 0.001" if float(v) < 0.001 else f"{float(v):.3f}")
    return out


def apply_three_line_table_style(table):
    table._tbl.tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="12" w:space="0" w:color="000000"/>'
        '<w:bottom w:val="single" w:sz="12" w:space="0" w:color="000000"/>'
        '<w:left w:val="none"/><w:right w:val="none"/>'
        '<w:insideH w:val="none"/><w:insideV w:val="none"/>'
        '</w:tblBorders>'
    ))
    for cell in table.rows[0].cells:
        cell._tc.get_or_add_tcPr().append(parse_xml(
            f'<w:tcBorders {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="0" w:color="000000"/></w:tcBorders>'
        ))


def add_bw_table(doc: Document, title: str, df: pd.DataFrame):
    df = format_pval_col(df)
    p = doc.add_paragraph()
    r = p.add_run(title); r.bold = True; r.font.name = "Times New Roman"; r.font.size = Pt(10.5); r.font.color.rgb = RGBColor(0, 0, 0)
    table = doc.add_table(rows=1, cols=len(df.columns))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    apply_three_line_table_style(table)
    for j, col in enumerate(df.columns):
        cell = table.rows[0].cells[j]; cell.text = ""
        run = cell.paragraphs[0].add_run(str(col).replace("_", " "))
        run.bold = True; run.font.name = "Times New Roman"; run.font.size = Pt(9.5); run.font.color.rgb = RGBColor(0, 0, 0)
    for _, row in df.iterrows():
        cells = table.add_row().cells
        for j, val in enumerate(row):
            cells[j].text = ""
            run = cells[j].paragraphs[0].add_run(str(val))
            run.font.name = "Times New Roman"; run.font.size = Pt(9.5); run.font.color.rgb = RGBColor(0, 0, 0)
    doc.add_paragraph()


def build_tables_docx(mw_dist, mw_lcz, model_comp, mgwr_tbl, moran_df, vif_df):
    doc = Document()
    doc.styles["Normal"].font.name = "Times New Roman"
    doc.styles["Normal"].font.color.rgb = RGBColor(0, 0, 0)
    h = doc.add_paragraph()
    rh = h.add_run("Greater Cairo Dual-Perspective UHI Study — Formatted Academic Tables")
    rh.bold = True; rh.font.name = "Times New Roman"; rh.font.size = Pt(13); rh.font.color.rgb = RGBColor(0, 0, 0)
    add_bw_table(doc, "Table 3a. Mann-Whitney U test comparing normalized NDVI and GVI across nine Greater Cairo districts.", mw_dist)
    add_bw_table(doc, "Table 3b. Mann-Whitney U test comparing normalized NDVI and GVI across Local Climate Zones (LCZ).", mw_lcz)
    add_bw_table(doc, "Table 4. Model performance diagnostics comparing OLS, GWR, and MGWR (Summer Peak & Winter Baseline).", model_comp)
    add_bw_table(doc, "Table 5. MGWR local regression coefficients, optimal spatial bandwidths (bw_k), and significance rates.", mgwr_tbl)
    add_bw_table(doc, "Table S2. Global Moran's I spatial autocorrelation diagnostics.", moran_df)
    add_bw_table(doc, "Table S4. Multicollinearity screening (Variance Inflation Factors).", vif_df)
    out_docx = TABLE_DIR / "All_Tables_Formatted.docx"
    doc.save(out_docx)
    return str(out_docx)


def main():
    print("=== FINAL PRECISION CARTOGRAPHY: Egypt Inset, WorldTopoMap, Dotted Borders & 500 m Grid ===", flush=True)
    egypt_wgs = gpd.read_file(DATA_RAW / "gadm41_EGY_1.json")
    districts = gpd.read_file(DATA_RAW / "greater_cairo_districts.gpkg")
    bound = gpd.read_file(DATA_RAW / "greater_cairo_boundary.gpkg")
    full_lisa = gpd.read_file(DATA_PROC / "cairo_grid_500m_full_lisa.gpkg")
    mgwr_gdf = gpd.read_file(DATA_PROC / "cairo_grid_500m_mgwr_results.gpkg")
    svi_pts = gpd.read_file(DATA_PROC / "cairo_streetview_segmented_points.gpkg")
    roads_path = DATA_RAW / "cairo_osm_roads_v2.gpkg"
    roads = gpd.read_file(roads_path) if roads_path.exists() else None

    bound_wgs = bound.to_crs(CRS_WGS84)
    districts_3857 = districts.to_crs(CRS_WEB)
    bound_3857 = bound.to_crs(CRS_WEB)
    full_lisa_3857 = full_lisa.to_crs(CRS_WEB)
    mgwr_3857 = mgwr_gdf.to_crs(CRS_WEB)
    svi_3857 = svi_pts.to_crs(CRS_WEB)
    roads_3857 = roads.to_crs(CRS_WEB) if roads is not None else None
    nodata_3857 = full_lisa_3857[~full_lisa_3857["grid_id"].isin(mgwr_gdf["grid_id"])].copy()

    mw_dist = pd.read_csv(TABLE_DIR / "Table_3_MannWhitney_Districts.csv")
    mw_lcz = pd.read_csv(TABLE_DIR / "Table_3b_MannWhitney_LCZ.csv")
    model_comp = pd.read_csv(TABLE_DIR / "Table_4_Model_Comparison_OLS_GWR_MGWR.csv")
    mgwr_tbl = pd.read_csv(TABLE_DIR / "Table_5_MGWR_Coefficients_Bandwidths.csv")
    moran_df = pd.read_csv(TABLE_DIR / "Table_S2_Spatial_Autocorrelation_MoransI.csv")
    corr_df = pd.read_csv(TABLE_DIR / "Table_S3_Correlation_Matrix.csv", index_col=0)
    vif_df = pd.read_csv(TABLE_DIR / "Table_S4_Multicollinearity_VIF.csv")

    figs = [
        make_fig1(egypt_wgs, bound_wgs, districts_3857, bound_3857, full_lisa_3857, svi_3857, roads_3857),
        make_fig2(),
        make_fig3(full_lisa_3857, districts_3857, bound_3857),
        make_fig4(mgwr_gdf, mw_dist, mw_lcz),
        make_fig5(mgwr_3857, nodata_3857, districts_3857, bound_3857),
        make_fig6(corr_df, vif_df),
        make_fig7(mgwr_3857, nodata_3857, districts_3857, bound_3857),
        make_fig8(mgwr_3857, nodata_3857, districts_3857, bound_3857, mgwr_tbl),
    ]
    docx_path = build_tables_docx(mw_dist, mw_lcz, model_comp, mgwr_tbl, moran_df, vif_df)
    append_log("05_generate_figures_tables_v4_precision", "SUCCESS", {"figures": figs, "tables_docx": docx_path})
    print("All 8 precision 300-DPI figures and formatted tables completed.", flush=True)


if __name__ == "__main__":
    main()
