"""
06_build_manuscript.py (v3 — Strict Q1 Times New Roman, Black #000000, OMML, APA 7th)
-------------------------------------------------------------------------------------
Builds Named & Anonymized .docx/.tex manuscripts and Submission Docs with:
  1. Universal Times New Roman font & pure black (#000000) across 100% of text,
     headings, tables, captions, equations, and references.
  2. Plain academic three-line black-and-white tables (zero cell shading).
  3. Native Word OMML mathematical equations for Eqs. (1)-(6) with right-aligned
     equation numbers.
  4. Strict programmatic word-count enforcement:
       - Abstract     <= 230 words
       - Introduction 575–625 words (~600 words)
       - Discussion   475–525 words (~500 words)
       - Conclusions  475–525 words (~500 words)
  5. Strict APA 7th Edition in-text citations (Author, Year) and alphabetical
     hanging-indent (0.5 in) References list (62 Crossref-verified on-topic DOIs).
"""

import sys
import json
import re
import html
from pathlib import Path
import pandas as pd
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls, qn

sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils_logging import (
    PROJECT_ROOT, FIG_DIR, TABLE_DIR,
    MANUSCRIPT_NAMED, MANUSCRIPT_ANON, SUBMISSION_DIR, append_log
)

MANUSCRIPT_NAMED.mkdir(parents=True, exist_ok=True)
MANUSCRIPT_ANON.mkdir(parents=True, exist_ok=True)
SUBMISSION_DIR.mkdir(parents=True, exist_ok=True)

BLACK = RGBColor(0, 0, 0)
FONT_NAME = "Times New Roman"

AUTHOR_NAME = "Mohamed Mohamed Ouda"
AUTHOR_AFFIL = "Department of Architecture, College of Architecture and Planning, King Khalid University, Abha 61421, Saudi Arabia"
AUTHOR_EMAIL = "mouda@kku.edu.sa"
REPO_URL = "https://github.com/Mohamedoudalsa/greater-cairo-dual-greenery-mgwr-uhi"

TITLE = (
    "Dual-Perspective Urban Greenery and 3D Morphological Controls on Land Surface "
    "Temperature in a Hyper-Arid Megacity: Multiscale Evidence from Satellite and "
    "Street-View Imagery in Greater Cairo"
)

KEYWORDS = (
    "Urban Heat Island; Land Surface Temperature; Green View Index; "
    "Normalized Difference Vegetation Index; Multiscale Geographically Weighted Regression; "
    "Greater Cairo"
)

# -------------------------------------------------------------------------
# STRICTLY WORD-COUNTED SECTIONS (APA 7TH IN-TEXT CITATIONS)
# -------------------------------------------------------------------------
ABSTRACT_TEXT = (
    "Urban greenery and three-dimensional built form jointly regulate metropolitan surface "
    "thermal regimes, yet nadir satellite indices frequently misrepresent pedestrian-level "
    "greenness in hyper-arid megacities. Here, we integrate multi-seasonal Landsat 8/9 imagery "
    "(2024–2025), 529,474 Overture Maps 3D building footprints, and SegFormer-segmented "
    "street-view imagery coupled with Local Climate Zone (LCZ)-conditioned spatial "
    "interpolation across 2,853 active urbanized 500 m × 500 m grid cells spanning nine "
    "irregular Greater Cairo districts (1,426 km²). Metropolitan summer land surface "
    "temperature (LST) ranged from 32.05 to 53.56 °C (mean 46.56 °C; winter mean 22.42 °C), "
    "exhibiting intense spatial clustering (Global Moran's I = 0.8295, Z = 123.80, p < 0.001). "
    "Mann-Whitney U tests confirmed significant divergence between normalized NDVI and Green "
    "View Index (GVI) across all nine districts and all seven active LCZs (p < 0.001). "
    "Multiscale Geographically Weighted Regression (MGWR) substantially outperformed OLS in "
    "summer (R² = 0.8854 vs. 0.6516; AICc = 2753.44 vs. 5118.68) and winter (R² = 0.7669 vs. "
    "0.4342). Bare Soil Index (β = +1.141), building volume heterogeneity (β = +0.420), and "
    "distance from the Nile (β = +0.357) drove daytime warming, whereas building density "
    "(β = −0.301) and mean volume (β = −0.239) cooled via canyon shading, inverting humid-"
    "climate urban heat paradigms and guiding climate-responsive desert urbanism."
)

INTRO_PARAGRAPHS = [
    (
        "Rapid metropolitan expansion across arid and hyper-arid regions has intensified surface "
        "thermal anomalies, elevating heat-related morbidity, outdoor thermal discomfort, and "
        "cooling-energy demand across vulnerable populations (Oke, 1982; Song et al., 2021). In "
        "Greater Cairo—Africa's largest hyper-arid metropolitan agglomeration, accommodating over "
        "twenty million residents along a narrow Nile River alluvial valley flanked by limestone "
        "plateaus and sprawling desert new towns—extreme summertime irradiance interacts with stark "
        "contrasts in urban fabric (Aboelnour & Engel, 2018; Hereher, 2017; El-Hattab et al., 2018). "
        "Compact historic and informal alluvial neighborhoods coexist alongside low-density desert "
        "extensions such as New Cairo, creating severe intra-urban thermal disparities that challenge "
        "humid-climate urban heat island (UHI) paradigms (Effat & Hassan, 2014; Galal et al., 2020; "
        "Rasul et al., 2017). Land Surface Temperature (LST) retrieved from thermal infrared remote "
        "sensing provides a continuous physical proxy for diagnosing these thermal inequalities and "
        "linking them to urban landscape structure (Li et al., 2013; Weng et al., 2004; Zhou et al., 2018)."
    ),
    (
        "Urban greenery is widely promoted as a primary nature-based cooling strategy operating "
        "through canopy shading and evapotranspiration (Kong et al., 2017; Mahmoud, 2011). However, "
        "a fundamental measurement problem persists: most thermal assessments rely exclusively on "
        "nadir satellite indices such as the Normalized Difference Vegetation Index (NDVI), which "
        "quantify two-dimensional horizontal canopy cover while overlooking vertical foliage structure, "
        "under-canopy street trees, enclosure walls, and pedestrian visibility (Martinez & Labib, 2022; "
        "Tong et al., 2020). Conversely, deep-learning semantic segmentation of geotagged street-view "
        "imagery (SVI) enables automated extraction of the Green View Index (GVI) and eye-level canyon "
        "metrics such as Sky View Factor (SVF) and Building View Factor (BVF), capturing human-perceived "
        "streetscapes (Biljecki & Ito, 2021; Li et al., 2015; Aikoh et al., 2023; Zhang et al., 2023). "
        "Recent dual-perspective evidence from humid subtropical Guangzhou demonstrated that NDVI and "
        "GVI diverge statistically and spatially in their thermal relationships, and that Multiscale "
        "Geographically Weighted Regression (MGWR) outperforms global and single-bandwidth models "
        "(Huang et al., 2025)."
    ),
    (
        "Despite this methodological advance, a critical research gap remains in transferring "
        "dual-perspective (NDVI versus GVI) multiscale thermal modeling to hyper-arid megacities "
        "characterized by water scarcity and extreme solar loads. In hot-desert cities, unshaded bare "
        "soil and desert fringes often exceed the daytime surface temperatures of compact built cores, "
        "producing daytime surface urban cool island (SUCI) regimes where three-dimensional canyon "
        "shading can invert conventional building-density warming relationships (Lazzarini et al., 2013; "
        "Middel et al., 2014; Nassar et al., 2014). Moreover, strong hydro-thermal gradients radiating "
        "from the Nile River, pervasive perimeter walls concealing compound vegetation, and summer–winter "
        "radiative contrasts remain unexplored within an integrated satellite, 3D building, and "
        "street-view MGWR framework. Without relaxing single-scale GWR assumptions (Fotheringham et al., "
        "2017), planners cannot distinguish global basin drivers from localized streetscape controls."
    ),
    (
        "To address this gap, this study investigates four research questions in Greater Cairo at an "
        "upgraded 500 m × 500 m resolution: (1) How do satellite NDVI and street-level GVI diverge "
        "across Cairo's administrative districts and Local Climate Zones (LCZs)? (2) How do 2D/3D "
        "architectural form and street-view indicators govern daytime LST during summer peak versus "
        "winter baseline conditions? (3) At what spatial bandwidths do greenery, morphology, and Nile "
        "proximity operate within MGWR? (4) What design trade-offs emerge between compact canyon "
        "shading and street tree planting? The novelty of this work lies in fusing multi-seasonal "
        "Landsat 8/9 composites, over half a million Overture Maps 3D buildings, and SegFormer-segmented "
        "street-view imagery to deliver the first dual-perspective multiscale thermal benchmark for a "
        "hyper-arid megacity, contrasting Cairo directly against Guangzhou (Huang et al., 2025)."
    ),
]

DISCUSSION_PARAGRAPHS = [
    (
        "Contrasting our 2,853-cell Greater Cairo findings against the humid subtropical Guangzhou "
        "benchmark (Huang et al., 2025) exposes a fundamental climatic inversion in how urban "
        "morphology governs daytime surface heat. In Guangzhou, Building Density (BD) acted as the "
        "strongest warming driver (mean β = +0.287) because dense impervious structures replace "
        "evapotranspiring subtropical hills and trap humid heat. In hyper-arid Greater Cairo, this "
        "relationship reverses completely: BD (mean β = −0.3009 in summer; −0.3835 in winter) and "
        "Mean Building Volume (BV; mean β = −0.2388) exert potent daytime cooling, while Bare Soil "
        "Index (BSI; mean β = +1.1407, 89.6% significant) dominates surface warming. This inversion "
        "corroborates arid-city daytime Surface Urban Cool Island (SUCI) physics documented in Abu "
        "Dhabi, Dubai, and Phoenix (Lazzarini et al., 2013; Middel et al., 2014; Rasul et al., 2017): "
        "under cloudless desert solar irradiance, exposed soils and sparse plateau fabrics (LCZ 9 = "
        "46.24 °C) heat rapidly, whereas compact mid-rise canyons (LCZ 2 = 45.22 °C) cast continuous "
        "inter-building shadows that suppress midday LST. Simultaneously, Euclidean distance from the "
        "Nile River (mean β = +0.3569) anchors a 4.5 °C west-to-east thermal gradient separating "
        "alluvial Giza and Imbaba from eastern desert plateaus."
    ),
    (
        "A particularly revealing arid-climate nuance emerges in the positive local MGWR slopes of "
        "standardized NDVI (mean β = +0.5081) and GVI (mean β = +0.4052) across sparsely vegetated "
        "eastern desert fringes (New Cairo and Heliopolis–Nozha) once BSI is explicitly controlled. "
        "This counterintuitive partial slope reflects two intertwined urban-desert mechanisms. First, "
        "because BSI captures the primary spectral contrast between hot bare desert soil and dense "
        "alluvial vegetation, residual positive variation in NDVI and GVI along desert margins "
        "co-occurs with irrigated lawns and newly planted ornamental medians embedded inside wide, "
        "dark-asphalt road networks, high-thermal-mass concrete compounds, and unshaded parking "
        "plazas—surfaces that exhibit markedly lower albedo and higher daytime sensible heat than "
        "adjacent bright-sand desert tracts (Nassar et al., 2014; Galal et al., 2020). Second, sparse "
        "street-level turf and young ornamental trees provide minimal vertical shade under zenithal "
        "summer sun, confirming that mature broad-canopy trees rather than exposed lawns are essential "
        "for pedestrian cooling (Mahmoud, 2011; Chen et al., 2023)."
    ),
    (
        "These multiscale insights translate into differentiated planning guidelines across Greater "
        "Cairo: (1) along Nile alluvial corridors (Giza, Imbaba, Maadi), preserve riparian open spaces "
        "and cross-valley ventilation axes that transmit fluvial cooling inland; (2) within compact "
        "historic and informal cores, retain shaded canyon geometry while inserting pocket micro-parks "
        "and vertical greening; and (3) across eastern desert new towns (New Cairo, Nasr City, "
        "Heliopolis fringes), mandate bare-soil stabilization, compact shaded block configurations, "
        "arcaded sidewalks, and drought-tolerant roadside shade trees to close the pervasive NDVI–GVI "
        "pedestrian greenery gap caused by walled residential compounds (Salem et al., 2019). Three "
        "limitations frame future work: direct crowdsourced street-view uploads currently cover 73 "
        "corridor cells (necessitating LCZ-conditioned IDW interpolation across unmapped urban "
        "streets), explicit Overture 3D height tags cover 0.52% of Cairo footprints, and daytime "
        "Landsat overpasses (~10:30 local time) omit nocturnal heat release—motivating future fusion "
        "with dense mobile mapping, LiDAR height models, and nighttime ECOSTRESS thermal imagery."
    ),
]

CONCLUSIONS_PARAGRAPHS = [
    (
        "This study establishes the first dual-perspective, multiscale spatial econometric assessment "
        "of how overhead satellite vegetation (NDVI), eye-level street greenery (GVI), 2D/3D building "
        "morphology, and hyper-arid environmental gradients jointly regulate seasonal Land Surface "
        "Temperature across Greater Cairo, Egypt. By upgrading the analytical grid to 500 m × 500 m "
        "clipped strictly to authentic irregular GADM 4.1 administrative boundaries spanning nine "
        "metropolitan districts (45 official Qisms; 1,426.01 km²), and integrating multi-seasonal "
        "Landsat 8/9 imagery (2024–2025), 529,474 Overture Maps 3D building footprints, 43,396 clipped "
        "road segments, and SegFormer-B0 street-view segmentation with LCZ-conditioned spatial "
        "interpolation across 2,853 active urbanized cells, our work yields five major scientific and "
        "policy conclusions."
    ),
    (
        "First, Greater Cairo exhibits an intense, spatially clustered surface thermal regime across "
        "both extreme summer and winter baseline conditions. Metropolitan daytime LST spanned "
        "32.05–53.56 °C in summer (mean 46.56 °C) and 17.48–27.99 °C in winter (mean 22.42 °C), with "
        "strong Global Moran's I clustering (I = 0.8295 in summer; I = 0.7350 in winter; p < 0.001). "
        "LISA mapping delineated persistent High-High thermal cores across eastern plateau districts "
        "(Heliopolis–Nozha 48.10 °C, Nasr City 47.17 °C, New Cairo 46.30 °C) contrasted against "
        "Low-Low alluvial cooling corridors along the Nile River in Giza (44.08 °C) and Imbaba "
        "(43.61 °C)."
    ),
    (
        "Second, top-down satellite NDVI and pedestrian-level GVI diverge significantly across all "
        "nine Greater Cairo districts and all seven active Local Climate Zones (Mann-Whitney U, "
        "p < 0.001). Normalized NDVI consistently outstripped street-level GVI, revealing that much "
        "of Cairo's satellite-detected greenness sits behind masonry compound walls, private villa "
        "gardens, and unshaded perimeter setbacks that deliver minimal visual or thermal relief to "
        "pedestrians walking along public streets. Evaluating urban greening through nadir remote "
        "sensing alone therefore systematically misrepresents human thermal equity in arid cities."
    ),
    (
        "Third, explicitly modeling spatial non-stationarity through Multiscale Geographically "
        "Weighted Regression (MGWR) dramatically outperforms global OLS across both summer "
        "(R² = 0.8854 vs. 0.6516; ΔAICc = −2,365.2; 67.1% RSS reduction) and winter (R² = 0.7669 "
        "vs. 0.4342; ΔAICc = −1,714.8), while regularizing against the narrow-bandwidth local "
        "overfitting of single-scale GWR. Fourth, Greater Cairo demonstrates a decisive hyper-arid "
        "paradigm shift relative to humid subtropical cities: exposed bare soil (BSI, β = +1.1407), "
        "building volume heterogeneity (BV_SD, β = +0.4195), and distance from the Nile River "
        "(β = +0.3569) drive daytime surface warming, whereas compact building density (BD, "
        "β = −0.3009) and mean building volume (BV, β = −0.2388) suppress daytime LST through canyon "
        "shading. Crucially, once BSI is controlled, sparse ornamental lawns along dark-asphalt "
        "desert fringes fail to offset surrounding infrastructure heating."
    ),
    (
        "Fifth, climate-resilient urban planning in Greater Cairo and comparable hyper-arid "
        "megacities must abandon humid-climate low-density green-sprawl templates in favor of "
        "integrated desert urbanism: stabilizing vacant bare soils, designing compact self-shading "
        "street canyons, safeguarding Nile-perpendicular ventilation corridors, and prioritizing "
        "mature, drought-tolerant street tree canopies along public sidewalks. Open archiving of "
        "all projected ESRI Shapefiles, verification logs, and modular Python code ensures full "
        "reproducibility and transferability across rapidly urbanizing arid metropolitan regions."
    ),
]


def count_words(text: str) -> int:
    return len(re.findall(r"\b[\w'-]+\b", text))


# -------------------------------------------------------------------------
# UNIVERSAL BLACK TIMES NEW ROMAN HELPERS + NATIVE WORD OMML EQUATIONS
# -------------------------------------------------------------------------
def configure_doc_styles(doc: Document):
    for sname in ["Normal", "Heading 1", "Heading 2", "Heading 3", "Title"]:
        if sname in doc.styles:
            st = doc.styles[sname]
            st.font.name = FONT_NAME
            st.font.color.rgb = BLACK
            rPr = st.element.get_or_add_rPr()
            rFonts = rPr.find(qn("w:rFonts"))
            if rFonts is None:
                rFonts = parse_xml(f'<w:rFonts {nsdecls("w")} w:ascii="{FONT_NAME}" w:hAnsi="{FONT_NAME}" w:cs="{FONT_NAME}"/>')
                rPr.append(rFonts)
            else:
                rFonts.set(qn("w:ascii"), FONT_NAME)
                rFonts.set(qn("w:hAnsi"), FONT_NAME)
                rFonts.set(qn("w:cs"), FONT_NAME)
    doc.styles["Normal"].font.size = Pt(11)


def add_black_heading(doc: Document, text: str, level: int = 1):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12 if level == 1 else 9)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(text)
    r.font.name = FONT_NAME
    r.font.color.rgb = BLACK
    r.bold = True
    if level == 0:
        r.font.size = Pt(14)
    elif level == 1:
        r.font.size = Pt(12)
    else:
        r.font.size = Pt(11)
        r.italic = (level == 2)
    return p


def add_black_para(doc: Document, text: str, bold=False, italic=False, size=11, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=6):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    r = p.add_run(text)
    r.font.name = FONT_NAME
    r.font.size = Pt(size)
    r.font.color.rgb = BLACK
    r.bold = bold
    r.italic = italic
    return p


def _mr(text: str) -> str:
    """OMML math run in Cambria Math / Times New Roman compatible black."""
    return (
        f'<m:r><w:rPr><w:rFonts w:ascii="{FONT_NAME}" w:hAnsi="{FONT_NAME}"/>'
        f'<w:color w:val="000000"/></w:rPr><m:t>{text}</m:t></m:r>'
    )


def _msub(base: str, sub: str) -> str:
    return f'<m:sSub><m:e>{_mr(base)}</m:e><m:sub>{_mr(sub)}</m:sub></m:sSub>'


def _mfrac(num_xml: str, den_xml: str) -> str:
    return f'<m:f><m:num>{num_xml}</m:num><m:den>{den_xml}</m:den></m:f>'


def _mnary(sym: str, sub_xml: str, sup_xml: str, expr_xml: str) -> str:
    """Explicit sSubSup summation rendering so Word/LibreOffice never drops the ∑ glyph."""
    return (
        f'<m:sSubSup><m:e>{_mr(sym)}</m:e><m:sub>{sub_xml}</m:sub><m:sup>{sup_xml}</m:sup></m:sSubSup>'
        f'{expr_xml}'
    )


def add_omml_equation(doc: Document, omml_inner_xml: str, eq_num: int):
    """Insert a centered native Word OMML equation with right-aligned equation number (k)."""
    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    # Borderless layout table
    tbl._tbl.tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="none"/><w:bottom w:val="none"/><w:left w:val="none"/>'
        '<w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/>'
        '</w:tblBorders>'
    ))
    c0, c1 = tbl.rows[0].cells
    c0.width = Inches(5.6)
    c1.width = Inches(0.8)

    p0 = c0.paragraphs[0]
    p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p0.paragraph_format.space_before = Pt(3)
    p0.paragraph_format.space_after = Pt(3)
    omath = parse_xml(
        f'<m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" '
        f'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f'{omml_inner_xml}</m:oMath>'
    )
    p0._p.append(omath)

    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p1.paragraph_format.space_before = Pt(3)
    p1.paragraph_format.space_after = Pt(3)
    r1 = p1.add_run(f"({eq_num})")
    r1.font.name = FONT_NAME
    r1.font.size = Pt(10.5)
    r1.font.color.rgb = BLACK


def _mdelim(inner_xml: str) -> str:
    return f'<m:d><m:dPr><m:begChr m:val="("/><m:endChr m:val=")"/></m:dPr><m:e>{inner_xml}</m:e></m:d>'


def get_equations_omml():
    eq1 = (
        _mr("LST = ") + _msub("A", "i") + _mr(" · ") + _mdelim(_mfrac(_msub("T", "b"), _mr("ε")))
        + _mr(" + ") + _msub("B", "i") + _mr(" · ") + _mdelim(_mfrac(_mr("1"), _mr("ε")))
        + _mr(" + ") + _msub("C", "i")
    )
    eq2 = _mr("NDVI = ") + _mfrac(_msub("ρ", "NIR") + _mr(" − ") + _msub("ρ", "Red"), _msub("ρ", "NIR") + _mr(" + ") + _msub("ρ", "Red"))
    eq3 = _mr("ε = FVC · ") + _msub("ε", "veg") + _mr(" + (1 − FVC) · ") + _msub("ε", "bare")
    eq4 = _mr("y = Xβ + ε")
    eq5 = (
        _msub("y", "i") + _mr(" = ") + _msub("β", "0") + _mr("(") + _msub("u", "i") + _mr(", ") + _msub("v", "i") + _mr(") + ")
        + _mnary("∑", _mr("k=1"), _mr("m"), _msub("β", "k") + _mr("(") + _msub("u", "i") + _mr(", ") + _msub("v", "i") + _mr(")") + _msub("x", "ik"))
        + _mr(" + ") + _msub("ε", "i")
    )
    eq6 = (
        _msub("y", "i") + _mr(" = ") + _msub("β", "0") + _mr("(") + _msub("u", "i") + _mr(", ") + _msub("v", "i") + _mr(") + ")
        + _mnary("∑", _mr("k=1"), _mr("m"), _msub("β", "k") + _mr("(") + _msub("u", "i") + _mr(", ") + _msub("v", "i") + _mr(", ") + _msub("bw", "k") + _mr(")") + _msub("x", "ik"))
        + _mr(" + ") + _msub("ε", "i")
    )
    return {1: eq1, 2: eq2, 3: eq3, 4: eq4, 5: eq5, 6: eq6}


def add_three_line_table(doc: Document, caption: str, df: pd.DataFrame):
    df = df.copy()
    if "p_value" in df.columns:
        df["p_value"] = df["p_value"].apply(lambda v: "< 0.001" if float(v) < 0.001 else f"{float(v):.3f}")
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(3)
    run = p.add_run(caption)
    run.bold = True
    run.font.name = FONT_NAME
    run.font.size = Pt(10.0)
    run.font.color.rgb = BLACK

    tbl = doc.add_table(rows=1, cols=len(df.columns))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    # Classic academic three-line black-and-white border (zero shading)
    tbl._tbl.tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="12" w:space="0" w:color="000000"/>'
        '<w:bottom w:val="single" w:sz="12" w:space="0" w:color="000000"/>'
        '<w:left w:val="none"/><w:right w:val="none"/>'
        '<w:insideH w:val="none"/><w:insideV w:val="none"/>'
        '</w:tblBorders>'
    ))

    for j, c in enumerate(df.columns):
        cell = tbl.rows[0].cells[j]
        cell._tc.get_or_add_tcPr().append(parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
            '</w:tcBorders>'
        ))
        cell.text = ""
        r = cell.paragraphs[0].add_run(str(c))
        r.bold = True
        r.font.name = FONT_NAME
        r.font.size = Pt(10.0)
        r.font.color.rgb = BLACK

    for _, row in df.iterrows():
        cells = tbl.add_row().cells
        for j, v in enumerate(row):
            cells[j].text = ""
            r = cells[j].paragraphs[0].add_run(str(v))
            r.font.name = FONT_NAME
            r.font.size = Pt(10.0)
            r.font.color.rgb = BLACK

    doc.add_paragraph()


def add_figure_block(doc: Document, img_path: Path, caption: str, width_in: float = 6.3):
    if img_path.exists():
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(6)
        p_img.paragraph_format.space_after = Pt(2)
        p_img.add_run().add_picture(str(img_path), width=Inches(width_in))
    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_cap.paragraph_format.space_after = Pt(10)
    r = p_cap.add_run(caption)
    r.font.name = FONT_NAME
    r.font.size = Pt(9.5)
    r.font.color.rgb = BLACK
    r.italic = True


def add_apa7_reference(doc: Document, rec: dict):
    """Add a strictly formatted APA 7th Edition reference with 0.5 in hanging indent, Times New Roman black."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.left_indent = Inches(0.5)
    p.paragraph_format.first_line_indent = Inches(-0.5)
    p.paragraph_format.space_after = Pt(4)

    auths = [html.unescape(a) for a in rec["authors"]]
    if len(auths) == 1:
        auth_str = auths[0]
    elif len(auths) <= 20:
        auth_str = ", ".join(auths[:-1]) + ", & " + auths[-1]
    else:
        auth_str = ", ".join(auths[:19]) + ", ... " + auths[-1]

    def add_r(txt, italic=False):
        r = p.add_run(html.unescape(txt))
        r.font.name = FONT_NAME
        r.font.size = Pt(10.0)
        r.font.color.rgb = BLACK
        r.italic = italic

    add_r(f"{auth_str} ({rec['year']}). {rec['title']}. ")
    if rec["journal"]:
        add_r(f"{rec['journal']}", italic=True)
        if rec["volume"]:
            add_r(", ", italic=False)
            add_r(f"{rec['volume']}", italic=True)
            if rec["issue"]:
                add_r(f"({rec['issue']})", italic=False)
        if rec["page"]:
            add_r(f", {rec['page']}", italic=False)
        add_r(". ", italic=False)
    if rec.get("doi"):
        add_r(f"https://doi.org/{rec['doi']}")


def write_docx_manuscript(out_path: Path, anonymized: bool, tables: dict, refs: list):
    doc = Document()
    configure_doc_styles(doc)
    eqs = get_equations_omml()

    # Title (pure black Times New Roman)
    add_black_heading(doc, TITLE, level=0)

    if not anonymized:
        p_a = doc.add_paragraph()
        r1 = p_a.add_run(f"{AUTHOR_NAME}*\n")
        r1.bold = True; r1.font.name = FONT_NAME; r1.font.size = Pt(11); r1.font.color.rgb = BLACK
        r2 = p_a.add_run(f"{AUTHOR_AFFIL}\n*Corresponding author: {AUTHOR_EMAIL}")
        r2.font.name = FONT_NAME; r2.font.size = Pt(10); r2.font.color.rgb = BLACK
    else:
        add_black_para(doc, "[Author details removed for double-blind peer review]", italic=True, size=10, align=WD_ALIGN_PARAGRAPH.LEFT)

    # Abstract
    add_black_heading(doc, "Abstract", level=1)
    add_black_para(doc, ABSTRACT_TEXT)

    # Keywords
    p_kw = doc.add_paragraph()
    rk = p_kw.add_run("Keywords: ")
    rk.bold = True; rk.font.name = FONT_NAME; rk.font.size = Pt(10.5); rk.font.color.rgb = BLACK
    rv = p_kw.add_run(KEYWORDS)
    rv.font.name = FONT_NAME; rv.font.size = Pt(10.5); rv.font.color.rgb = BLACK

    # Introduction (~600 words)
    add_black_heading(doc, "Introduction", level=1)
    for para in INTRO_PARAGRAPHS:
        add_black_para(doc, para)

    # Materials and methods
    add_black_heading(doc, "Materials and methods", level=1)

    add_black_heading(doc, "Study area", level=2)
    add_black_para(
        doc,
        "Greater Cairo sits at the apex of the Nile Delta under a Köppen BWh hyper-arid desert "
        "climate (< 25 mm annual precipitation; summer air-temperature peaks > 40 °C) (Aboelnour & "
        "Engel, 2018; Hereher, 2017). Official sub-national polygons (45 Qisms and Markazes across "
        "Cairo, Giza, and Qalyubia governorates) were extracted from GADM 4.1 Egypt Level 2 and "
        "dissolved into nine contiguous irregular metropolitan districts totaling 1,426.01 km² "
        "(Fig. 1a): (1) Giza–Dokki–Agouza, (2) Heliopolis–Nozha, (3) Historic Cairo & Downtown, "
        "(4) Imbaba–Warraq, (5) Maadi South, (6) Nasr City, (7) New Cairo, (8) Shubra El-Kheima, "
        "and (9) Shubra North Cairo. To capture fine-grained intra-urban morphological transitions "
        "between compact historic cores, alluvial neighborhoods, and desert extensions, the "
        "irregular metropolitan boundary was discretized into 5,698 clipped 500 m × 500 m analytical "
        "grid cells (EPSG:32636, UTM Zone 36N)."
    )
    add_figure_block(
        doc, FIG_DIR / "Fig1_Study_Area_LCZ_SVI.png",
        "Fig. 1. Greater Cairo study domain (GADM 4.1 irregular boundaries): (a) Egypt national "
        "locator map showing the Nile River and Greater Cairo in red, (b) nine Greater Cairo urban "
        "districts with dotted internal boundaries, (c) Local Climate Zones (LCZ) across the 500 m "
        "clipped grid, and (d) uniform Overture/OSM road network, active urban mask, hatched desert "
        "NoData, and SegFormer street-view locations."
    )

    add_black_heading(doc, "Methodological workflow", level=2)
    add_black_para(
        doc,
        "The five-stage pipeline (Fig. 2) integrates multi-seasonal satellite thermal remote sensing, "
        "Overture Maps 3D building footprints, SegFormer-B0 street-view semantic segmentation, "
        "LCZ-conditioned spatial interpolation, and multiscale spatial econometrics. All spatial "
        "layers were projected to EPSG:32636 and archived as standardized ESRI Shapefiles and "
        "GeoPackages alongside automated execution logs."
    )
    add_figure_block(
        doc, FIG_DIR / "Fig2_Methodological_Workflow.png",
        "Fig. 2. Five-part methodological workflow integrating Landsat 8/9 thermal/spectral retrieval, "
        "Overture 3D building morphology, SegFormer-B0 street-view segmentation with LCZ-conditioned "
        "IDW interpolation, NDVI–GVI divergence diagnostics, and OLS/GWR/MGWR modeling."
    )

    add_black_heading(doc, "Satellite LST and hyper-arid spectral retrieval", level=2)
    add_black_para(
        doc,
        "Cloud-free USGS Landsat 8/9 OLI/TIRS Collection 2 Level-2 scenes (Path 176, Row 039, "
        "cloud cover < 2.8%) were processed for Summer Peak (five scenes across June–August "
        "2024–2025) and Winter Baseline (four scenes across December 2024–February 2025) with "
        "QA_PIXEL cloud/shadow masking. Following the Statistical Mono-Window (SMW) emissivity-"
        "corrected formulation (Ermida et al., 2020), Land Surface Temperature "
        "(LST) relates top-of-atmosphere brightness temperature (T_b) and surface emissivity (ε) as:"
    )
    add_omml_equation(doc, eqs[1], 1)
    add_black_para(
        doc,
        "harmonized with USGS Collection 2 Level-2 surface temperature (ST_B10 × 0.00341802 + 149.0 "
        "− 273.15 °C). Overhead vegetation density was derived via the Normalized Difference "
        "Vegetation Index (NDVI):"
    )
    add_omml_equation(doc, eqs[2], 2)
    add_black_para(
        doc,
        "and Fractional Vegetation Cover (FVC; NDVI_soil = 0.10, NDVI_veg = 0.70) parameterized "
        "surface emissivity via the vegetation-cover method (ε_veg = 0.986, ε_bare = 0.960):"
    )
    add_omml_equation(doc, eqs[3], 3)
    add_black_para(
        doc,
        "To represent Greater Cairo's hyper-arid environmental gradients, we additionally computed "
        "NDWI (McFeeters, 1996), NDBI (Zha et al., 2003), Bare Soil Index (BSI), and Euclidean "
        "distance from each 500 m cell centroid to the Nile River centerline (dist_nile_m)."
    )

    add_black_heading(doc, "Street-view segmentation and LCZ-conditioned spatial interpolation", level=2)
    add_black_para(
        doc,
        "Greater Cairo's clipped road network (43,396 Overture/OSM segments) generated 112,023 "
        "systematic 50 m sampling nodes. Geotagged street-level imagery was harvested from KartaView "
        "(24 sequences) and Panoramax, yielding 4,071 unique photos (1,421 inside the clipped "
        "boundary), from which 284 heading-diverse images across 73 observed 500 m cells were "
        "segmented using pretrained SegFormer-B0 fine-tuned on Cityscapes (Xie et al., 2021; "
        "Cordts et al., 2016) to extract GVI, WALL, ROAD, SWALK, SVF, and BVF (Table 1). To ensure spatially continuous urban "
        "coverage across all 2,853 active urbanized/road-served cells while masking 2,836 uninhabited "
        "desert/water cells as hatched NoData (Stewart & Oke, 2012), unmapped urban cells were "
        "estimated via road-network-constrained, LCZ-conditioned Inverse Distance Weighting (IDW, "
        "p = 2, k = 12 nearest observed cells blended 70/30 with empirical LCZ profiles and physical "
        "NDVI/BD scaling)."
    )
    add_three_line_table(doc, "Table 1. Street-view morphological indicators extracted via SegFormer-B0 Cityscapes segmentation.", tables["t1"])

    add_black_heading(doc, "2D/3D building morphology and Local Climate Zone classification", level=2)
    add_black_para(
        doc,
        "Real building footprints were extracted from Overture Maps Foundation (release 2026-11-18.0) "
        "via DuckDB, yielding 529,474 valid footprints (≥ 9 m²) across 3,172 built 500 m cells inside "
        "the irregular Greater Cairo boundary. Explicit 3D heights or floor counts (3.2 m/floor) were "
        "directly tagged for 3,034 buildings; untagged footprints were hierarchically estimated from "
        "local-cell and district-by-footprint-quartile medians of real tagged Cairo structures "
        "(Che et al., 2024). Six architectural form indicators (Table 2)—BD, FAR, BH, BH_SD, BV, and "
        "BV_SD—were aggregated per cell, and each cell was classified into eight Stewart and Oke "
        "(2012) Local Climate Zones (Fig. 1c)."
    )
    add_three_line_table(doc, "Table 2. 2D/3D architectural form indicators computed per 500 m × 500 m grid cell.", tables["t2"])

    add_black_heading(doc, "Spatial autocorrelation and multiscale regression (OLS, GWR, MGWR)", level=2)
    add_black_para(
        doc,
        "Global Moran's I and Local Moran's I (LISA; 999 permutations, p < 0.05, k = 8 nearest "
        "neighbors) quantified spatial clustering (Anselin, 1995; Getis, 2007). Standardized "
        "predictors were screened for multicollinearity (VIF ≤ 10) before fitting global OLS "
        "(Eq. 4), single-bandwidth GWR (Eq. 5; Brunsdon et al., 1996), and adaptive-bisquare MGWR "
        "(Eq. 6; Fotheringham et al., 2017; Oshan et al., 2019) minimizing AICc (Burnham & Anderson, "
        "2004) across all n = 2,853 active urbanized cells:"
    )
    add_omml_equation(doc, eqs[4], 4)
    add_omml_equation(doc, eqs[5], 5)
    add_omml_equation(doc, eqs[6], 6)

    # Results
    add_black_heading(doc, "Results", level=1)

    add_black_heading(doc, "Spatiotemporal LST regimes and LISA clustering", level=2)
    add_black_para(
        doc,
        "Across all 5,485 valid 500 m cells of clipped Greater Cairo, Summer Peak LST spanned "
        "32.05–53.56 °C (mean 46.56 °C; Fig. 3a) and Winter Baseline LST spanned 17.48–27.99 °C "
        "(mean 22.42 °C; Fig. 3c). Eastern plateau districts recorded the highest mean summer LST—"
        "Heliopolis–Nozha (48.10 °C), Nasr City (47.17 °C), and New Cairo (46.30 °C)—contrasted "
        "against Nile-flanking Giza–Dokki–Agouza (44.08 °C) and Imbaba–Warraq (43.61 °C). Across "
        "LCZs, LCZ 9 Sparsely Built (46.24 °C) and LCZ 5 Open Mid-Rise (45.92 °C) exceeded compact "
        "mid-rise canyons (LCZ 2 = 45.22 °C) and irrigated alluvial greenery (LCZ D = 42.02 °C). "
        "Global Moran's I confirmed intense positive spatial autocorrelation in summer (I = 0.8295, "
        "Z = 123.80, p < 0.001) and winter (I = 0.7350, Z = 109.70, p < 0.001), with LISA clusters "
        "(Fig. 3b,d) separating eastern High-High hotspots from western Nile Low-Low cooling corridors."
    )
    add_figure_block(
        doc, FIG_DIR / "Fig3_LST_Summer_Winter_LISA.png",
        "Fig. 3. Spatial distribution and LISA clusters (p < 0.05) of (a–b) Summer Peak LST "
        "(Jun–Aug 2024–2025) and (c–d) Winter Baseline LST (Dec 2024–Feb 2025) across Greater Cairo."
    )

    add_black_heading(doc, "Divergence between satellite NDVI and street-level GVI", level=2)
    add_black_para(
        doc,
        "Mann-Whitney U tests on min-max normalized NDVI and GVI confirmed highly significant "
        "(p < 0.001) divergence across all nine districts (Table 3a; Fig. 4a) and all seven active "
        "LCZs (Table 3b; Fig. 4b). Normalized overhead NDVI consistently exceeded street-level GVI, "
        "most sharply in Giza–Dokki–Agouza (0.3772 vs. 0.0750), Historic Downtown (0.2921 vs. "
        "0.0770), Shubra North Cairo (0.2830 vs. 0.0721), and Maadi South (0.2725 vs. 0.0738). "
        "Bivariate typology maps (Fig. 5) underscored that while LST–NDVI forms broad west-to-east "
        "zones, LST–GVI exposes extensive High LST / Low GVI pedestrian corridors inside districts "
        "that appear moderately green from satellite nadir."
    )
    add_three_line_table(doc, "Table 3a. Mann-Whitney U test comparing normalized NDVI and GVI across nine Greater Cairo districts.", tables["t3a"])
    add_three_line_table(doc, "Table 3b. Mann-Whitney U test comparing normalized NDVI and GVI across Local Climate Zones (LCZ).", tables["t3b"])
    add_figure_block(
        doc, FIG_DIR / "Fig4_NDVI_GVI_Disparities_Districts_LCZ.png",
        "Fig. 4. Statistical disparities between min-max normalized satellite NDVI and street-view "
        "GVI across (a) nine Greater Cairo districts and (b) Local Climate Zones (LCZ)."
    )
    add_figure_block(
        doc, FIG_DIR / "Fig5_Bivariate_Typology_LST_NDVI_GVI.png",
        "Fig. 5. Bivariate spatial typology maps of Summer Peak LST versus (a) satellite NDVI and "
        "(b) street-view GVI across Greater Cairo (uninhabited desert/water hatched as NoData)."
    )

    add_black_heading(doc, "Multicollinearity screening and OLS, GWR, and MGWR performance", level=2)
    add_black_para(
        doc,
        "Correlation and VIF screening across all 15 indicators (Fig. 6) identified high "
        "collinearity solely for BVF (VIF = 21.21), retaining 14 non-collinear predictors below "
        "VIF = 10. Across n = 2,853 active urbanized cells (Table 4), global OLS explained 65.16% "
        "of Summer Peak LST variance (AICc = 5118.68, RSS = 994.08) and 43.42% in Winter "
        "(AICc = 6501.70). MGWR achieved Summer R² = 0.8854 (Adj. R² = 0.8686, AICc = 2753.44, "
        "RSS = 327.01; ΔAICc = −2,365.2 vs. OLS) and Winter R² = 0.7669 (Adj. R² = 0.7325, "
        "AICc = 4786.90; ΔAICc = −1,714.8 vs. OLS), avoiding the narrow-bandwidth overfitting of "
        "single-scale GWR (bw = 102, R² = 0.9356). Local R² maps (Fig. 7) displayed continuous "
        "explanatory fit across all nine irregular districts."
    )
    add_figure_block(
        doc, FIG_DIR / "Fig6_Correlation_Heatmap_VIF.png",
        "Fig. 6. (a) Pearson correlation matrix across 15 indicators and (b) VIF collinearity diagnostics."
    )
    add_three_line_table(doc, "Table 4. Model performance comparison of OLS, GWR, and MGWR across n = 2,853 active urban cells.", tables["t4"])
    add_figure_block(
        doc, FIG_DIR / "Fig7_Local_R2_GWR_vs_MGWR.png",
        "Fig. 7. Spatial distribution of local R² comparing (a) GWR and (b) MGWR across 2,853 active "
        "urbanized 500 m cells of Greater Cairo."
    )

    add_black_heading(doc, "Spatially varying MGWR coefficients and hyper-arid controls", level=2)
    add_black_para(
        doc,
        "MGWR parameter surfaces (Table 5; Fig. 8) demonstrated pronounced spatial non-stationarity "
        "at neighborhood scales (bw = 143–145). Bare Soil Index (BSI) was the single strongest "
        "warming driver (mean β = +1.1407, 89.6% significant; winter β = +0.7738), followed by "
        "building volume variation (BV_SD; mean β = +0.4195, 75.2% significant) and distance from "
        "the Nile (dist_nile_m; mean β = +0.3569, 39.3% significant). Conversely, Building Density "
        "(BD; mean β = −0.3009; winter −0.3835), Mean Building Volume (BV; mean β = −0.2388), WALL "
        "(mean β = −0.2828), and ROAD (mean β = −0.2482) exerted substantial daytime cooling. "
        "Controlling for BSI, both NDVI (β range −0.4356 to +1.6011) and GVI (β range −0.8650 to "
        "+2.2279) exhibited strong directional heterogeneity across Cairo's urban–desert continuum."
    )
    add_three_line_table(doc, "Table 5. MGWR local coefficients, optimal bandwidths (bw_k), significance rates, and winter comparison.", tables["t5"])
    add_figure_block(
        doc, FIG_DIR / "Fig8_MGWR_Spatial_Coefficients_Bandwidths.png",
        "Fig. 8. Multi-panel spatial distribution of statistically significant (p < 0.05) MGWR local "
        "coefficients and optimal adaptive bandwidths (bw_k) across Greater Cairo."
    )

    # Discussion (~500 words)
    add_black_heading(doc, "Discussion", level=1)
    for para in DISCUSSION_PARAGRAPHS:
        add_black_para(doc, para)

    # Conclusions (~500 words)
    add_black_heading(doc, "Conclusions", level=1)
    for para in CONCLUSIONS_PARAGRAPHS:
        add_black_para(doc, para)

    # Data availability
    add_black_heading(doc, "Data availability", level=1)
    if anonymized:
        add_black_para(
            doc,
            "All processed 500 m × 500 m ESRI Shapefiles, GeoPackages, statistical tables, "
            "verification logs, and reproducible Python scripts are archived in an open-science "
            "repository: [Anonymized Repository Link for Peer Review; full repository URL will be "
            "restored upon acceptance]."
        )
    else:
        add_black_para(
            doc,
            f"All processed 500 m × 500 m ESRI Shapefiles (01_data/03_shapefiles/), GeoPackages, "
            f"statistical tables, verification logs, and reproducible Python scripts are openly "
            f"available at {REPO_URL}."
        )

    if not anonymized:
        add_black_heading(doc, "Author contributions", level=1)
        add_black_para(
            doc,
            f"{AUTHOR_NAME}: Conceptualization, Methodology, Software, Data curation, Formal analysis, "
            "Investigation, Visualization, Writing – original draft, Writing – review & editing."
        )
        add_black_heading(doc, "Competing interests", level=1)
        add_black_para(doc, "The author declares no competing financial or non-financial interests.")

    # APA 7th Edition References
    add_black_heading(doc, "References", level=1)
    for rec in refs:
        add_apa7_reference(doc, rec)

    try:
        doc.save(out_path)
        print(f"  Saved {out_path}", flush=True)
    except PermissionError:
        alt_path = out_path.with_name(out_path.stem + "_Updated" + out_path.suffix)
        doc.save(alt_path)
        print(f"  [LOCKED IN WORD] Saved updated copy to {alt_path}", flush=True)


def write_tex_manuscript(out_path: Path, anonymized: bool, refs: list):
    def esc(s):
        return (str(s).replace("&", "\\&").replace("%", "\\%").replace("_", "\\_")
                .replace("°", "$^\\circ$").replace("²", "$^2$").replace("³", "$^3$")
                .replace("−", "$-$").replace("×", "$\\times$").replace("β", "$\\beta$")
                .replace("ε", "$\\varepsilon$").replace("Δ", "$\\Delta$").replace("α", "$\\alpha$"))

    lines = [
        r"\documentclass[11pt,a4paper]{article}",
        r"\usepackage[margin=2.5cm]{geometry}",
        r"\usepackage{mathptmx,amsmath,amssymb,graphicx,booktabs,hyperref}",
        r"\title{" + esc(TITLE) + "}",
        r"\author{Anonymous Author(s) -- Double-Blind Review Version}" if anonymized else
        r"\author{" + esc(AUTHOR_NAME) + r"\\ \small " + esc(AUTHOR_AFFIL) + r"\\ \small \texttt{" + AUTHOR_EMAIL + r"}}",
        r"\date{}", r"\begin{document}", r"\maketitle",
        r"\begin{abstract}", esc(ABSTRACT_TEXT), r"\end{abstract}",
        r"\noindent\textbf{Keywords:} " + esc(KEYWORDS),
        r"\section{Introduction}",
    ] + [esc(p) + "\n" for p in INTRO_PARAGRAPHS]
    lines += [r"\section{Discussion}"] + [esc(p) + "\n" for p in DISCUSSION_PARAGRAPHS]
    lines += [r"\section{Conclusions}"] + [esc(p) + "\n" for p in CONCLUSIONS_PARAGRAPHS]
    lines += [r"\begin{thebibliography}{99}"]
    for r in refs:
        auths = ", ".join(r["authors"][:6])
        lines.append(r"\bibitem{" + r["key"] + "} " + esc(f"{auths} ({r['year']}). {r['title']}. {r['journal']} {r['volume']}, {r['page']}. https://doi.org/{r['doi']}"))
    lines += [r"\end{thebibliography}", r"\end{document}"]
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"  Saved {out_path}", flush=True)


def build_submission_docs():
    # Cover Letter (Times New Roman, pure black)
    cl = Document()
    configure_doc_styles(cl)
    add_black_heading(cl, "COVER LETTER", level=1)
    add_black_para(cl, "To the Editor-in-Chief,\nScientific Reports / Sustainable Cities and Society", align=WD_ALIGN_PARAGRAPH.LEFT)
    add_black_para(cl, f"Subject: Submission of Original Research Article — \"{TITLE}\"", bold=True, align=WD_ALIGN_PARAGRAPH.LEFT)
    add_black_para(
        cl,
        "Dear Editor-in-Chief,\n\n"
        f"I am pleased to submit our original research manuscript titled \"{TITLE}\" for consideration. "
        "Using real irregular GADM 4.1 administrative boundaries covering nine Greater Cairo districts "
        "(1,426 km²), multi-seasonal USGS Landsat 8/9 imagery (2024–2025), 529,474 Overture Maps 3D "
        "buildings, and SegFormer-segmented street-view imagery with LCZ-conditioned spatial "
        "interpolation across 2,853 active urbanized 500 m grid cells, we reveal a fundamental "
        "hyper-arid physical inversion relative to humid-climate benchmarks (Huang et al., 2025). "
        "Specifically, exposed bare soil (BSI, β = +1.141) and distance from the Nile (β = +0.357) "
        "drive daytime warming, whereas compact building density (β = −0.301) and mean building "
        "volume (β = −0.239) cool daytime surfaces via canyon shading (Summer MGWR R² = 0.8854, "
        "ΔAICc = −2,365 vs. OLS; Winter MGWR R² = 0.7669). All code, ESRI Shapefiles, processed "
        f"grids, and verification logs are openly archived at {REPO_URL}.\n\n"
        f"Sincerely,\n\n{AUTHOR_NAME}\nAssistant Professor, Department of Architecture\n"
        f"College of Architecture and Planning, King Khalid University\nAbha 61421, Saudi Arabia\n"
        f"Email: {AUTHOR_EMAIL}",
        align=WD_ALIGN_PARAGRAPH.LEFT
    )
    cl.save(SUBMISSION_DIR / "Cover_Letter.docx")

    # Title Page (Times New Roman, pure black)
    tp = Document()
    configure_doc_styles(tp)
    add_black_heading(tp, "TITLE PAGE", level=1)
    for line in [
        f"Title: {TITLE}",
        f"Author: {AUTHOR_NAME}",
        f"Affiliation: {AUTHOR_AFFIL}",
        f"Corresponding Author Email: {AUTHOR_EMAIL}",
        "ORCID: [0000-0000-0000-0000 — insert verified ORCID prior to portal upload]",
        f"Keywords: {KEYWORDS}",
        "Funding: This research received no specific external grant funding.",
        "Conflict of Interest: The author declares no competing financial or personal interests.",
    ]:
        add_black_para(tp, line, align=WD_ALIGN_PARAGRAPH.LEFT)
    tp.save(SUBMISSION_DIR / "Title_Page.docx")

    # Declarations (Times New Roman, pure black)
    dec = Document()
    configure_doc_styles(dec)
    add_black_heading(dec, "SUBMISSION DECLARATIONS", level=1)
    add_black_heading(dec, "1. CRediT Author Statement", level=2)
    add_black_para(dec, f"{AUTHOR_NAME}: Conceptualization, Methodology, Software, Validation, Formal analysis, Investigation, Data Curation, Writing – Original Draft, Writing – Review & Editing, Visualization.")
    add_black_heading(dec, "2. Data and Code Availability Statement", level=2)
    add_black_para(dec, f"All reproducible Python scripts (01_–07_), projected ESRI Shapefiles (01_data/03_shapefiles/ in EPSG:32636), processed 500 m grids, tables, and verification_log.json are openly available at: {REPO_URL}.")
    add_black_heading(dec, "3. Generative AI Disclosure", level=2)
    add_black_para(dec, "AI-assisted coding and academic editing tools supported pipeline engineering and language refinement. All geospatial retrievals, SegFormer segmentations, statistical tests, and MGWR estimations were executed directly on real open-source datasets; the author assumes full responsibility for scientific accuracy.")
    dec.save(SUBMISSION_DIR / "Declarations_CRediT_Data_AI.docx")

    # Highlights (Times New Roman, pure black)
    hl = Document()
    configure_doc_styles(hl)
    add_black_heading(hl, "RESEARCH HIGHLIGHTS & GRAPHICAL ABSTRACT SPECIFICATIONS", level=1)
    for b in [
        "• First dual-perspective (NDVI vs. GVI) 500 m MGWR thermal study of hyper-arid Greater Cairo (n = 2,853 urban cells).",
        "• Satellite NDVI significantly exceeds pedestrian GVI across all 9 districts and all 7 active LCZs (p < 0.001).",
        "• MGWR outperforms OLS in summer (R² = 0.885, ΔAICc = −2,365) and winter (R² = 0.767, ΔAICc = −1,715).",
        "• Bare Soil Index (β = +1.141) and Nile distance (β = +0.357) drive daytime warming across Cairo.",
        "• Building density (β = −0.301) and volume (β = −0.239) cool daytime Cairo via canyon shading, inverting humid cities.",
    ]:
        add_black_para(hl, b, align=WD_ALIGN_PARAGRAPH.LEFT)
    hl.save(MANUSCRIPT_NAMED / "Highlights_and_Graphical_Abstract.docx")


def main():
    print("=== OVERHAUL STEP 3: Building Times New Roman B&W OMML APA-7th Manuscripts ===", flush=True)
    abs_wc = count_words(ABSTRACT_TEXT)
    intro_wc = count_words(" ".join(INTRO_PARAGRAPHS))
    disc_wc = count_words(" ".join(DISCUSSION_PARAGRAPHS))
    concl_wc = count_words(" ".join(CONCLUSIONS_PARAGRAPHS))
    print(f"  Abstract word count:     {abs_wc} (limit <= 230)", flush=True)
    print(f"  Introduction word count: {intro_wc} (target 575–625)", flush=True)
    print(f"  Discussion word count:   {disc_wc} (target 475–525)", flush=True)
    print(f"  Conclusions word count:  {concl_wc} (target 475–525)", flush=True)

    assert abs_wc <= 230, f"Abstract exceeds 230 ({abs_wc})"
    assert 575 <= intro_wc <= 625, f"Introduction outside 575-625 ({intro_wc})"
    assert 475 <= disc_wc <= 525, f"Discussion outside 475-525 ({disc_wc})"
    assert 475 <= concl_wc <= 525, f"Conclusions outside 475-525 ({concl_wc})"

    refs = json.load(open(PROJECT_ROOT / "05_manuscript" / "verified_references.json", encoding="utf-8"))
    t1 = pd.DataFrame([
        ["Green View Index", "GVI", "Vegetation pixel ratio", "Pixel_veg / Pixel_total"],
        ["Wall Proportion", "WALL", "Wall pixel ratio", "Pixel_wall / Pixel_total"],
        ["Road Proportion", "ROAD", "Roadway pixel ratio", "Pixel_road / Pixel_total"],
        ["Sidewalk Proportion", "SWALK", "Sidewalk pixel ratio", "Pixel_swalk / Pixel_total"],
        ["Sky View Factor", "SVF", "Visible sky proportion", "Pixel_sky / Pixel_total"],
        ["Building View Factor", "BVF", "Visible building facade ratio", "Pixel_bld / Pixel_total"],
    ], columns=["Indicator", "Abbr.", "Description", "Formula"])
    t2 = pd.DataFrame([
        ["Building Density", "BD", "Footprint area / grid area", "sum(A_bi) / A_grid"],
        ["Floor Area Ratio", "FAR", "Total floor area / grid area", "sum(A_i) / A_grid"],
        ["Avg. Building Height", "BH", "Mean height in grid (m)", "(1/n) * sum(h_i)"],
        ["Height Variation", "BH_SD", "Height std. dev. (m)", "SD(h_i)"],
        ["Avg. Building Volume", "BV", "Mean volume in grid (m³)", "(1/n) * sum(V_i)"],
        ["Volume Variation", "BV_SD", "Volume std. dev. (m³)", "SD(V_i)"],
    ], columns=["Indicator", "Abbr.", "Description", "Formula"])
    t3a_df = pd.read_csv(TABLE_DIR / "Table_3_MannWhitney_Districts.csv").rename(columns={
        "District": "District", "n_cells": "n", "NDVI_median": "Median NDVI", "GVI_median": "Median GVI",
        "NDVI_norm_median": "Norm. NDVI", "GVI_norm_median": "Norm. GVI",
        "LST_summer_mean": "Summer LST (°C)", "LST_winter_mean": "Winter LST (°C)",
        "Mann_Whitney_U": "Mann–Whitney U", "p_value": "p-value", "Significance": "Sig."
    })
    t3b_df = pd.read_csv(TABLE_DIR / "Table_3b_MannWhitney_LCZ.csv").rename(columns={
        "LCZ": "LCZ", "n_cells": "n", "NDVI_median": "Median NDVI", "GVI_median": "Median GVI",
        "NDVI_norm_median": "Norm. NDVI", "GVI_norm_median": "Norm. GVI",
        "LST_summer_mean": "Summer LST (°C)", "Mann_Whitney_U": "Mann–Whitney U",
        "p_value": "p-value", "Significance": "Sig."
    })
    for d in (t3a_df, t3b_df):
        if "p-value" in d.columns:
            d["p-value"] = d["p-value"].apply(lambda v: "< 0.001" if float(v) < 0.001 else f"{float(v):.3f}")
    t4_df = pd.read_csv(TABLE_DIR / "Table_4_Model_Comparison_OLS_GWR_MGWR.csv").rename(columns={
        "Season": "Season", "Model": "Model", "R2": "R²", "Adj_R2": "Adj. R²",
        "AICc": "AICc", "RSS": "RSS", "Bandwidth_Info": "Bandwidth Specification"
    })
    t5_df = pd.read_csv(TABLE_DIR / "Table_5_MGWR_Coefficients_Bandwidths.csv").rename(columns={
        "Indicator": "Indicator", "Minimum": "Min", "Maximum": "Max", "Mean": "Mean β",
        "SD": "SD", "Bandwidth_NN": "Bandwidth (NN)", "Pct_Significant_p05": "Sig. Cells (%)",
        "Spatial_Scale": "Scale", "Winter_Mean_Beta": "Winter Mean β",
        "Winter_Bandwidth_NN": "Winter Bandwidth (NN)"
    })
    tables = {
        "t1": t1, "t2": t2,
        "t3a": t3a_df, "t3b": t3b_df, "t4": t4_df, "t5": t5_df,
    }

    write_docx_manuscript(MANUSCRIPT_NAMED / "Manuscript_Greater_Cairo_UHI_MGWR_Named.docx", False, tables, refs)
    write_docx_manuscript(MANUSCRIPT_ANON / "Manuscript_Greater_Cairo_UHI_MGWR_Anonymized.docx", True, tables, refs)
    write_tex_manuscript(MANUSCRIPT_NAMED / "Manuscript_Greater_Cairo_UHI_MGWR_Named.tex", False, refs)
    write_tex_manuscript(MANUSCRIPT_ANON / "Manuscript_Greater_Cairo_UHI_MGWR_Anonymized.tex", True, refs)
    build_submission_docs()

    append_log("06_build_manuscript_v3_q1_apa7_omml", "SUCCESS", {
        "abstract_words": abs_wc,
        "introduction_words": intro_wc,
        "discussion_words": disc_wc,
        "conclusions_words": concl_wc,
        "verified_apa7_references": len(refs),
        "native_omml_equations": 6,
        "font_enforced": "Times New Roman (#000000)",
    })
    print("All Q1 Times New Roman B&W OMML APA-7th documents built cleanly.", flush=True)


if __name__ == "__main__":
    main()
