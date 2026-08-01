"""Shared definitions for the citizens' assembly analysis pipeline."""

from __future__ import annotations

from pathlib import Path


REPOSITORY_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = REPOSITORY_DIR / "data"
RESULTS_DIR = REPOSITORY_DIR / "generated"
FIGURES_DIR = RESULTS_DIR / "figures"
TABLES_DIR = RESULTS_DIR / "tables"
MODEL_RESULTS_DIR = RESULTS_DIR / "models"
REPORTS_DIR = RESULTS_DIR / "reports"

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
    for path in (
        RESULTS_DIR,
        FIGURES_DIR,
        TABLES_DIR,
        MODEL_RESULTS_DIR,
        REPORTS_DIR,
    ):
        path.mkdir(parents=True, exist_ok=True)
