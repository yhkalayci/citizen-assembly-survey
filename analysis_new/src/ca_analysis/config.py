"""Shared definitions for the citizens' assembly analysis pipeline."""

from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
ANALYSIS_DIR = ROOT / "analysis"
DATA_DIR = ANALYSIS_DIR / "data"
RESULTS_DIR = ANALYSIS_DIR / "results"
FIGURES_DIR = RESULTS_DIR / "figures"
TABLES_DIR = RESULTS_DIR / "tables"

INDEPENDENT_SOURCE = ROOT / "analysis2" / "clean" / "data2.json"
CORRELATED_SOURCE = (
    ROOT / "analysis2" / "correlated" / "batch2"
    / "filtered_data_2_98.json"
)
CORRELATED_FILTER_SUMMARY = (
    ROOT / "analysis2" / "correlated" / "batch2"
    / "duration_filter_summary.json"
)

GENERAL_TOPIC = "General Citizens' Assembly"
CLIMATE_TOPIC = "Citizens' Assembly on Climate Change"

CONDITIONS = {
    "general_with_party": {
        "label": "General-purpose",
        "source": "independent",
        "topic": GENERAL_TOPIC,
        "attributes": (
            "gender", "age_group", "area_type", "ethnicity", "disability_status",
            "education_level", "region", "political_alignment",
        ),
    },
    "climate_without_party": {
        "label": "Climate-focused, concern only",
        "source": "independent",
        "topic": CLIMATE_TOPIC,
        "attributes": (
            "gender", "age_group", "area_type", "ethnicity", "disability_status",
            "education_level", "region", "climate_concern",
        ),
    },
    "climate_with_party": {
        "label": "Climate-focused, both cues",
        "source": "correlated",
        "topic": CLIMATE_TOPIC,
        "attributes": (
            "gender", "age_group", "area_type", "ethnicity", "disability_status",
            "education_level", "region", "political_alignment", "climate_concern",
        ),
    },
}

DEMOGRAPHIC_ATTRIBUTES = (
    "gender", "age_group", "area_type", "ethnicity", "disability_status",
    "education_level", "region",
)

INDEPENDENT_DEMOGRAPHIC_MAP = {
    "1": "prolific_id", "2": "age_group", "3": "gender",
    "4": "disability_status", "5": "country", "6": "ethnicity",
    "7": "ethnicity_other", "8": "region", "9": "area_type",
    "10": "education_other", "11": "education_level",
    "12": "political_alignment", "13": "political_alignment_other",
    "14": "climate_concern",
}

CORRELATED_DEMOGRAPHIC_MAP = {
    "29": "prolific_id", "30": "age_group", "31": "gender",
    "32": "disability_status", "33": "ethnicity", "34": "region",
    "35": "area_type", "36": "education_level",
    "37": "political_alignment", "38": "climate_concern",
}

CANDIDATE_ATTRIBUTE_MAP = {
    "Gender": "gender", "Age group": "age_group", "Area type": "area_type",
    "Ethnicity-UK": "ethnicity", "Ethnicity-Other": "ethnicity_other",
    "Disability status": "disability_status", "Education level-UK": "education_level",
    "Education level-Other": "education_other", "Country of Residence": "country",
    "Region of residence-UK": "region", "Political alignment-UK": "political_alignment",
    "Political alignment-Other": "political_alignment_other",
    "Climate Concern Level": "climate_concern",
}

ORDERS = {
    "age_group": ("16-29", "30-44", "45-60", "60+"),
    "education_level": (
        "No qualifications", "GCSEs or equivalent", "A-levels or equivalent",
        "Apprenticeship qualification", "Bachelor's degree", "Postgraduate degree",
    ),
    "climate_concern": (
        "Not at all", "Not Very Concerned", "Fairly Concerned", "Very Concerned",
    ),
}

ALL_ATTRIBUTES = tuple(dict.fromkeys(
    attribute for condition in CONDITIONS.values() for attribute in condition["attributes"]
))


def ensure_output_dirs() -> None:
    for path in (DATA_DIR, RESULTS_DIR, FIGURES_DIR, TABLES_DIR):
        path.mkdir(parents=True, exist_ok=True)
