"""Create legible, page-oriented AMCE figures for the single-column supplement."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from ca_analysis.amce_extensions import _plot_cross_ax, _plot_filtered_panel
from ca_analysis.config import CONDITIONS, DATA_DIR, FIGURES_DIR, TABLES_DIR


SEGMENT_PARTS = {
    "general_with_party": [
        ("age_group", "gender", "area_type", "disability_status"),
        ("ethnicity", "education_level", "political_alignment", "region"),
    ],
    "climate_without_party": [
        ("age_group", "gender", "area_type", "disability_status"),
        ("ethnicity", "education_level", "climate_concern", "region"),
    ],
}

HEATMAP_PARTS = [
    ("age_group", "gender", "area_type", "disability_status"),
    ("ethnicity", "education_level"),
]

STEMS = {
    "general_with_party": "general",
    "climate_without_party": "climate",
}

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


def _save_segment_parts(filtered: pd.DataFrame, condition: str) -> list[Path]:
    outputs: list[Path] = []
    for part_index, attributes in enumerate(SEGMENT_PARTS[condition], start=1):
        if part_index == 2:
            # Political/climate alignment and especially region have many
            # subgroup series. Give the lower row more vertical room so its
            # confidence intervals and markers remain distinguishable.
            fig, axes = plt.subplots(
                2,
                2,
                figsize=(14, 12),
                squeeze=False,
                gridspec_kw={"height_ratios": [1.0, 1.45]},
            )
        else:
            fig, axes = plt.subplots(2, 2, figsize=(14, 9.5), squeeze=False)
        for ax, attribute in zip(axes.ravel(), attributes):
            _plot_filtered_panel(ax, filtered, condition, attribute)
            _enlarge_panel_text(ax)
            if attribute == "region":
                # Reserve a strip above the first data row for the many region
                # labels; the legend must not cover any confidence intervals.
                attribute_count = len(CONDITIONS[condition]["attributes"])
                ax.set_ylim(attribute_count - 0.5, -1.55)
                ax.legend(
                    frameon=False,
                    fontsize=8,
                    ncols=4,
                    loc="upper center",
                    columnspacing=0.8,
                    handletextpad=0.3,
                )
        fig.suptitle(
            f"{CONDITIONS[condition]['label']}: filtered mismatch AMCEs "
            f"(part {part_index})\nN={CONDITION_COUNTS[condition]:,}",
            fontsize=18,
            fontweight="bold",
        )
        fig.tight_layout(rect=[0, 0, 1, 0.96])
        output = FIGURES_DIR / f"appendix_segments_{STEMS[condition]}_{part_index}.png"
        fig.savefig(output, dpi=220, bbox_inches="tight")
        plt.close(fig)
        outputs.append(output)
    return outputs


def _save_heatmap_parts(cross_value: pd.DataFrame, condition: str) -> list[Path]:
    outputs: list[Path] = []
    condition_data = cross_value[cross_value["condition"] == condition]
    for part_index, attributes in enumerate(HEATMAP_PARTS, start=1):
        # Four compact attributes work well in a 2x2 grid. The two attributes
        # in part 2 include long education labels, so stack them vertically
        # rather than forcing labels and the shared color bar into one row.
        if len(attributes) == 4:
            rows, columns = 2, 2
            figure_size = (16, 12)
        else:
            rows, columns = len(attributes), 1
            figure_size = (12.5, 14.5)
        fig, axes = plt.subplots(
            rows,
            columns,
            figsize=figure_size,
            squeeze=False,
        )
        image = None
        for index, (ax, attribute) in enumerate(zip(axes.ravel(), attributes)):
            image = _plot_cross_ax(
                ax,
                condition_data[condition_data["attribute"] == attribute],
                attribute,
            )
            _enlarge_panel_text(ax)
            for text in ax.texts:
                text.set_fontsize(10)
            row, column = divmod(index, columns)
            # Repeated axis titles add clutter and caused the center labels in
            # the 2x2 figures to intrude into the neighboring panel.
            if columns > 1 and column > 0:
                ax.set_ylabel("")
            if rows > 1 and row < rows - 1:
                ax.set_xlabel("")
            ax.xaxis.labelpad = 9
            ax.yaxis.labelpad = 9
        for ax in axes.ravel()[len(attributes):]:
            ax.axis("off")
        fig.suptitle(
            f"{CONDITIONS[condition]['label']}: group-conditioned effects "
            f"(part {part_index})\nN={CONDITION_COUNTS[condition]:,}",
            fontsize=18,
            fontweight="bold",
        )
        if image is not None:
            if columns == 2:
                fig.subplots_adjust(
                    left=0.09,
                    right=0.88,
                    bottom=0.10,
                    top=0.88,
                    hspace=0.48,
                    wspace=0.52,
                )
                colorbar_axis = fig.add_axes([0.92, 0.18, 0.018, 0.62])
            else:
                fig.subplots_adjust(
                    left=0.18,
                    right=0.86,
                    bottom=0.08,
                    top=0.90,
                    hspace=0.55,
                )
                colorbar_axis = fig.add_axes([0.90, 0.18, 0.020, 0.62])
            colorbar = fig.colorbar(
                image,
                cax=colorbar_axis,
                label="Effect (alternative versus own value)",
            )
            colorbar.ax.tick_params(labelsize=10)
            colorbar.set_label("Effect (alternative versus own value)", fontsize=11)
        output = FIGURES_DIR / f"appendix_heatmaps_{STEMS[condition]}_{part_index}.png"
        fig.savefig(output, dpi=220, bbox_inches="tight")
        plt.close(fig)
        outputs.append(output)
    return outputs


def _save_focal_heatmaps(cross_value: pd.DataFrame, condition: str) -> list[Path]:
    outputs: list[Path] = []
    condition_data = cross_value[cross_value["condition"] == condition]
    focal_attributes = [
        attribute
        for attribute in ("political_alignment", "climate_concern", "region")
        if attribute in CONDITIONS[condition]["attributes"]
    ]
    for attribute in focal_attributes:
        figure_size = (14, 11) if attribute == "region" else (12, 9.5)
        fig, ax = plt.subplots(figsize=figure_size)
        image = _plot_cross_ax(
            ax,
            condition_data[condition_data["attribute"] == attribute],
            attribute,
        )
        _enlarge_panel_text(ax)
        for text in ax.texts:
            text.set_fontsize(9)
        ax.set_title(
            f"{CONDITIONS[condition]['label']}: {ax.get_title()}\n"
            f"N={CONDITION_COUNTS[condition]:,}",
            fontsize=16,
            fontweight="bold",
        )
        ax.xaxis.labelpad = 10
        ax.yaxis.labelpad = 10
        if attribute == "region":
            for text in ax.texts:
                text.set_fontsize(7)
        fig.subplots_adjust(
            left=0.20,
            right=0.84,
            bottom=0.20,
            top=0.85,
        )
        colorbar_axis = fig.add_axes([0.88, 0.18, 0.020, 0.64])
        colorbar = fig.colorbar(
            image,
            cax=colorbar_axis,
            label="Effect (alternative versus own value)",
        )
        colorbar.ax.tick_params(labelsize=10)
        colorbar.set_label("Effect (alternative versus own value)", fontsize=11)
        output = (
            FIGURES_DIR
            / f"appendix_heatmap_{STEMS[condition]}_{attribute}.png"
        )
        fig.savefig(output, dpi=220, bbox_inches="tight")
        plt.close(fig)
        outputs.append(output)
    return outputs


def main() -> None:
    filtered = pd.read_csv(TABLES_DIR / "amce_filtered_segments.csv")
    cross_value = pd.read_csv(TABLES_DIR / "amce_cross_value_effects.csv")
    outputs: list[Path] = []
    for condition in STEMS:
        outputs.extend(_save_segment_parts(filtered, condition))
        outputs.extend(_save_heatmap_parts(cross_value, condition))
        outputs.extend(_save_focal_heatmaps(cross_value, condition))
    for output in outputs:
        print(output)


if __name__ == "__main__":
    main()
