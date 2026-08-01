"""Create the focused AMCE figures retained in the paper appendix."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from ca_analysis.amce_extensions import _plot_cross_ax, _plot_filtered_panel
from ca_analysis.config import CONDITIONS, DATA_DIR, FIGURES_DIR, TABLES_DIR


CONDITION_ORDER = (
    "general_with_party",
    "climate_without_party",
    "climate_with_party",
)

STEMS = {
    "general_with_party": "general",
    "climate_without_party": "climate",
}

ORDINAL_HEATMAPS = (
    ("general_with_party", "age_group"),
    ("climate_without_party", "climate_concern"),
)

PARTY_HEATMAP = ("general_with_party", "political_alignment")

_PARTICIPANTS = pd.read_csv(DATA_DIR / "participants.csv")
CONDITION_COUNTS = (
    _PARTICIPANTS.groupby("condition")["respondent_id"].nunique().to_dict()
)


def _enlarge_panel_text(ax: plt.Axes) -> None:
    ax.title.set_fontsize(14)
    ax.xaxis.label.set_fontsize(11)
    ax.yaxis.label.set_fontsize(11)
    ax.tick_params(axis="both", labelsize=10)
    legend = ax.get_legend()
    if legend is not None:
        legend.get_title().set_fontsize(10)
        for text in legend.get_texts():
            text.set_fontsize(9)


def _enlarge_filtered_panel_text(ax: plt.Axes) -> None:
    """Match the paper-scaled typography of the main-body AMCE figure."""
    ax.title.set_fontsize(16)
    ax.tick_params(axis="both", labelsize=14)
    legend = ax.get_legend()
    if legend is not None:
        for text in legend.get_texts():
            text.set_fontsize(12.5)


def _save_filtered_across_conditions(
    filtered: pd.DataFrame, segment_attribute: str,
) -> Path:
    """Save one horizontal three-condition figure for an age or gender filter."""
    fig, axes = plt.subplots(
        1,
        len(CONDITION_ORDER),
        figsize=(18, 6.6),
        squeeze=False,
        sharex=True,
    )
    for ax, condition in zip(axes.ravel(), CONDITION_ORDER):
        _plot_filtered_panel(ax, filtered, condition, segment_attribute)
        ax.set_title(
            f"{CONDITIONS[condition]['label']}\n"
            f"N={CONDITION_COUNTS[condition]:,}",
            fontsize=16,
            fontweight="bold",
        )
        ax.set_xlabel("")
        _enlarge_filtered_panel_text(ax)
    display_filter = "age" if segment_attribute == "age_group" else "gender"
    fig.suptitle(
        f"Mismatch AMCEs filtered by respondent {display_filter}",
        fontsize=20,
        fontweight="bold",
    )
    fig.supxlabel(
        "Mismatch AMCE (different minus same)",
        fontsize=16,
        y=0.015,
    )
    fig.tight_layout(rect=[0, 0.07, 1, 0.90], w_pad=1.8)
    output = FIGURES_DIR / f"appendix_filtered_{display_filter}.png"
    fig.savefig(output, dpi=220, bbox_inches="tight")
    plt.close(fig)
    return output


def _save_selected_heatmap(
    cross_value: pd.DataFrame, condition: str, attribute: str,
) -> Path:
    """Save one selected group-conditioned own-versus-alternative heatmap."""
    if attribute == "political_alignment":
        figure_size = (7.15, 5.45)
    else:
        figure_size = (7.0, 7.0)
    fig, ax = plt.subplots(figsize=figure_size)
    part = cross_value[
        (cross_value["condition"] == condition)
        & (cross_value["attribute"] == attribute)
    ]
    image = _plot_cross_ax(ax, part, attribute)
    if attribute in {"age_group", "climate_concern"}:
        ax.set_aspect("equal", adjustable="box")
    attribute_title = ax.get_title()
    ax.set_title(
        f"{CONDITIONS[condition]['label']}: {attribute_title}\n"
        f"N={CONDITION_COUNTS[condition]:,}",
        fontsize=16,
        fontweight="bold",
    )
    _enlarge_panel_text(ax)
    for text in ax.texts:
        text.set_fontsize(8 if attribute == "political_alignment" else 11)
    ax.xaxis.labelpad = 10
    ax.yaxis.labelpad = 10
    fig.subplots_adjust(
        left=0.22 if attribute == "political_alignment" else 0.18,
        right=0.84,
        bottom=0.23 if attribute == "political_alignment" else 0.19,
        top=0.83,
    )
    colorbar_axis = fig.add_axes([0.88, 0.18, 0.022, 0.64])
    colorbar = fig.colorbar(
        image,
        cax=colorbar_axis,
        label="Effect (alternative versus own value)",
    )
    colorbar.ax.tick_params(labelsize=10)
    colorbar.set_label("Effect (alternative versus own value)", fontsize=11)
    output = FIGURES_DIR / f"appendix_heatmap_{STEMS[condition]}_{attribute}.png"
    fig.savefig(output, dpi=220, bbox_inches="tight")
    plt.close(fig)
    return output


def main() -> None:
    filtered = pd.read_csv(TABLES_DIR / "amce_filtered_segments.csv")
    cross_value = pd.read_csv(TABLES_DIR / "amce_cross_value_effects.csv")
    outputs = [
        _save_filtered_across_conditions(filtered, "age_group"),
        _save_filtered_across_conditions(filtered, "gender"),
        *(
            _save_selected_heatmap(cross_value, condition, attribute)
            for condition, attribute in ORDINAL_HEATMAPS
        ),
        _save_selected_heatmap(cross_value, *PARTY_HEATMAP),
    ]
    for output in outputs:
        print(output)


if __name__ == "__main__":
    main()
