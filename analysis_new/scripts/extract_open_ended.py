"""Build a deidentified, response-level report of filtered Survey 2 answers.

Initial multi-label coding was done on the 602 otherwise-complete records in
``analysis2/correlated/batch2``. This script validates those codes against that
source, retains only respondents passing the duration screen, applies reviewed
corrections, and writes the report and machine-readable count tables.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "analysis2/correlated/batch2/data_08_06_26.json"
FILTERED_SOURCE = (
    ROOT / "analysis2/correlated/batch2/filtered_data_2_98.json"
)
INITIAL_CODES = (
    ROOT
    / "analysis2/correlated/batch2/tables/open_ended_feature_answers_coded.csv"
)
REPORT = ROOT / "analysis/open_ended.md"
COUNT_TABLE = ROOT / "analysis/results/tables/open_ended_cluster_counts.csv"


SHORT_NAMES = {
    "No additional feature suggested": "No additional attribute suggested",
    "Political ideology, party, voting history, or policy views": "Political alignment or political views",
    "Climate concern, beliefs, commitment, or willingness to act": "Climate concern or commitment",
    "Climate/environment knowledge, expertise, or evidence orientation": "Climate knowledge or evidence orientation",
    "Past climate/environment action or group involvement": "Past environmental action or involvement",
    "Occupation, employment status, industry, or work experience": "Occupation or work experience",
    "Socioeconomic status, class, income, wealth, or housing": "Socioeconomic position",
    "Family, parental, marital, or household status": "Family or household status",
    "Locality, community connection, or accessibility": "Local or community connection",
    "Personal values, morals, religion, or worldview": "Personal values or religion",
    "Deliberative character, listening, respect, honesty, or openness": "Deliberative qualities",
    "Life experience, upbringing, or varied background": "Life experience or upbringing",
    "Other policy issue views": "Other policy views",
    "Transport or car use": "Transport behavior",
    "Diet or veganism": "Diet",
    "Demographic identity detail not otherwise captured": "Additional identity characteristics",
    "Criminal record or personal safety/legal background": "Legal or safety background",
    "General capability, intelligence, education, or communication skill": "General capability or education",
    "Age, generation, or life stage": "Age or life stage",
}


DESCRIPTIONS = {
    "Climate concern or commitment": "Climate beliefs, concern, commitment, proposed action, or willingness to act.",
    "Political alignment or political views": "Party, left--right position, voting history, Brexit, or political alignment.",
    "Deliberative qualities": "Listening, openness, honesty, respect, empathy, fairness, or willingness to deliberate.",
    "Socioeconomic position": "Income, wealth, class, financial circumstances, benefits, or housing tenure.",
    "Occupation or work experience": "Occupation, employment status, sector, industry, or work experience.",
    "General capability or education": "Education, intelligence, communication ability, competence, or general experience.",
    "Family or household status": "Children, parenthood, marital status, or household composition.",
    "Climate knowledge or evidence orientation": "Scientific or environmental knowledge, relevant expertise, or evidence-based reasoning.",
    "Past environmental action or involvement": "Personal climate action, recycling, petitions, activism, initiatives, or group involvement.",
    "Other policy views": "Views on substantive issues other than climate, including immigration and welfare.",
    "Local or community connection": "Local residence, community roots, service, accessibility, or community involvement.",
    "Personal values or religion": "Morals, values, religion, kindness, or a broader worldview.",
    "Additional identity characteristics": "Sexuality, neurotype, immigration background, or other identity details.",
    "Life experience or upbringing": "Upbringing, lived experience, or breadth of background.",
    "Diet": "Veganism, vegetarianism, or other dietary practices.",
    "Age or life stage": "Age, generation, grandchildren, or future-oriented life-stage considerations.",
    "Institutional experience or conflicts of interest": "Prior assembly or public-affairs experience, willingness to serve, elected office, or vested interests.",
    "Critique or de-emphasis of displayed demographics": "A comment that displayed demographic attributes were irrelevant, overemphasized, or poorly specified.",
    "Transport behavior": "Driving, flying, or reliance on particular forms of transport.",
    "Legal or safety background": "Criminal history, victimization, or related legal and safety experience.",
}


# These were already displayed in Survey 2. We preserve their internal codes
# to audit the verbatim answers, but do not present them as additional items.
DISPLAYED_ATTITUDINAL_THEMES = {
    "Climate concern or commitment",
    "Political alignment or political views",
}
NON_ADDITIONAL_THEMES = DISPLAYED_ATTITUDINAL_THEMES | {
    "No additional attribute suggested"
}


# These responses were inspected after the original keyword pass.  Overrides
# correct negation/context errors and identify a small institutional theme that
# the original taxonomy did not include.
REVIEWED_OVERRIDES = {
    30: ["No additional attribute suggested", "Age or life stage", "Local or community connection"],
    141: ["No additional attribute suggested", "General capability or education", "Age or life stage", "Climate concern or commitment", "Political alignment or political views"],
    142: ["No additional attribute suggested", "Local or community connection", "Political alignment or political views", "Climate concern or commitment", "Age or life stage"],
    150: ["No additional attribute suggested", "Political alignment or political views"],
    187: ["No additional attribute suggested", "Local or community connection", "Climate concern or commitment"],
    200: ["No additional attribute suggested", "Climate concern or commitment"],
    246: ["No additional attribute suggested", "Other policy views"],
    263: ["No additional attribute suggested", "Age or life stage", "Local or community connection", "Climate concern or commitment"],
    296: ["No additional attribute suggested", "Age or life stage", "Local or community connection", "General capability or education"],
    298: ["Climate concern or commitment", "Critique or de-emphasis of displayed demographics"],
    302: ["Deliberative qualities", "General capability or education", "Critique or de-emphasis of displayed demographics"],
    308: ["Deliberative qualities", "General capability or education", "Institutional experience or conflicts of interest"],
    327: ["Other policy views", "Critique or de-emphasis of displayed demographics"],
    368: ["General capability or education", "Climate knowledge or evidence orientation"],
    385: ["Climate concern or commitment", "Critique or de-emphasis of displayed demographics"],
    386: ["Critique or de-emphasis of displayed demographics"],
    408: ["Other policy views"],
    416: ["Climate knowledge or evidence orientation"],
    417: ["Institutional experience or conflicts of interest"],
    419: ["No additional attribute suggested"],
    437: ["Deliberative qualities", "Climate knowledge or evidence orientation", "Personal values or religion"],
    450: ["Climate concern or commitment"],
    506: ["Other policy views"],
    523: ["Deliberative qualities", "Critique or de-emphasis of displayed demographics"],
    529: ["Political alignment or political views", "Climate concern or commitment", "Critique or de-emphasis of displayed demographics"],
    564: ["Climate concern or commitment", "Other policy views"],
    571: ["Occupation or work experience"],
    577: ["Past environmental action or involvement", "Climate concern or commitment"],
    588: ["Deliberative qualities", "General capability or education", "Institutional experience or conflicts of interest"],
    594: ["Family or household status", "Institutional experience or conflicts of interest"],
    504: ["Institutional experience or conflicts of interest"],
}


def source_answers() -> tuple[
    int, dict[int, str], dict[int, str], set[int], Counter[str]
]:
    records = json.loads(SOURCE.read_text(encoding="utf-8"))
    retained_browser_ids = {
        str(record.get("browser_id", ""))
        for record in json.loads(FILTERED_SOURCE.read_text(encoding="utf-8"))
    }
    all_answers: dict[int, str] = {}
    retained_answers: dict[int, str] = {}
    retained_indices: set[int] = set()
    question_counts: Counter[str] = Counter()
    for index, record in enumerate(records, start=1):
        retained = str(record.get("browser_id", "")) in retained_browser_ids
        value = record.get("open_ended_response")
        if isinstance(value, dict):
            question = str(value.get("question") or "").strip()
            answer = str(value.get("answer") or "").strip()
            if retained and question:
                question_counts[question] += 1
        elif isinstance(value, str):
            answer = value.strip()
        else:
            answer = ""
        if answer:
            all_answers[index] = answer
            if retained:
                retained_answers[index] = answer
        if retained:
            retained_indices.add(index)
    if len(retained_indices) != len(retained_browser_ids):
        raise RuntimeError("Filtered Survey 2 IDs do not map one-to-one to the coded source")
    return (
        len(retained_browser_ids), all_answers, retained_answers,
        retained_indices, question_counts,
    )


def reviewed_rows() -> tuple[int, list[dict[str, object]], Counter[str]]:
    (
        total_records, all_answers, retained_answers,
        retained_indices, question_counts,
    ) = source_answers()
    with INITIAL_CODES.open(encoding="utf-8", newline="") as handle:
        initial = list(csv.DictReader(handle))

    if len(initial) != len(all_answers):
        raise RuntimeError(
            f"Expected {len(all_answers)} coded non-empty answers, found {len(initial)}"
        )

    rows: list[dict[str, object]] = []
    seen_all: set[int] = set()
    for row in initial:
        index = int(row["response_index"])
        if index in seen_all:
            raise RuntimeError(f"Duplicate response index: {index}")
        seen_all.add(index)
        if all_answers.get(index) != row["answer"].strip():
            raise RuntimeError(f"Source/coding answer mismatch at response {index}")
        if index not in retained_indices:
            continue

        themes = [SHORT_NAMES[name] for name in row["themes"].split("; ")]
        themes = REVIEWED_OVERRIDES.get(index, themes)
        rows.append(
            {
                "response_id": f"R{index:03d}",
                "response_index": index,
                "answer": retained_answers[index],
                "themes": list(dict.fromkeys(themes)),
            }
        )

    if seen_all != set(all_answers):
        raise RuntimeError("Coded responses do not exactly cover the source answers")
    if {int(row["response_index"]) for row in rows} != set(retained_answers):
        raise RuntimeError("Filtered coded responses do not cover retained answers")
    return total_records, sorted(rows, key=lambda row: int(row["response_index"])), question_counts


def escape_markdown(value: str) -> str:
    return value.replace("|", "\\|").replace("\r\n", "<br>").replace("\n", "<br>")


def write_count_table(rows: list[dict[str, object]], counts: Counter[str]) -> None:
    COUNT_TABLE.parent.mkdir(parents=True, exist_ok=True)
    substantive = [
        (theme, count)
        for theme, count in counts.most_common()
        if theme not in NON_ADDITIONAL_THEMES
    ]
    with COUNT_TABLE.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["cluster", "participant_count", "share_of_nonempty_answers", "description"],
        )
        writer.writeheader()
        for theme, count in substantive:
            writer.writerow(
                {
                    "cluster": theme,
                    "participant_count": count,
                    "share_of_nonempty_answers": count / len(rows),
                    "description": DESCRIPTIONS[theme],
                }
            )

def write_report(
    total_records: int,
    rows: list[dict[str, object]],
    question_counts: Counter[str],
) -> None:
    counts: Counter[str] = Counter(
        theme for row in rows for theme in set(row["themes"])
    )
    no_additional = counts["No additional attribute suggested"]
    additional_answers = sum(
        any(theme not in NON_ADDITIONAL_THEMES for theme in row["themes"])
        for row in rows
    )
    blank = total_records - len(rows)
    multi_label = sum(len(row["themes"]) > 1 for row in rows)
    no_additional_with_theme = sum(
        "No additional attribute suggested" in row["themes"]
        and any(theme not in NON_ADDITIONAL_THEMES for theme in row["themes"])
        for row in rows
    )
    substantive_counts = [
        (theme, count)
        for theme, count in counts.most_common()
        if theme not in NON_ADDITIONAL_THEMES
    ]

    write_count_table(rows, counts)

    lines = [
        "# Open-Ended Elicitation",
        "",
        "## Question and Coverage",
        "",
    ]
    for wave, (question, count) in enumerate(question_counts.items(), start=1):
        lines.extend([f"**Wave {wave} wording ($N={count}$):**", "", f"> {question}", ""])
    lines.extend(
        [
        "| Response status | Count | Share of all participants |",
        "|---|---:|---:|",
        f"| Survey 2 participants | {total_records} | 100.0% |",
        f"| Non-empty answers | {len(rows)} | {len(rows) / total_records:.1%} |",
        f"| Blank answers | {blank} | {blank / total_records:.1%} |",
        f"| Non-empty but no additional attribute suggested | {no_additional} | {no_additional / total_records:.1%} |",
        f"| Answers mentioning at least one additional theme | {additional_answers} | {additional_answers / total_records:.1%} |",
        "",
        f"The final two categories overlap: {no_additional_with_theme} respondents said that no additional attribute was needed but still emphasized one or more attributes in their answer.",
        "",
        "## Coding Method",
        "",
        "Responses were extracted from the cleaned two-wave Survey 2 source. Each non-empty answer was assigned one or more descriptive clusters; therefore cluster counts are participant-level mention counts and do not sum to the number of answers. Multi-label coding was necessary for "
        f"{multi_label} answers that mentioned more than one theme. Political alignment and climate concern were already displayed in Survey 2, so repetitions of those cues are omitted from the additional-item ranking and count table. Their verbatim answers remain below, but the response-level cluster column displays only genuinely additional themes. Blank answers were counted for coverage but are not reproduced below. Browser identifiers and timestamps were removed.",
        "",
        "The coding began from the existing manual and deterministic keyword coding, was validated against every source answer, and was manually corrected where negation or context made a keyword assignment misleading. These counts are descriptive qualitative summaries rather than model-based estimates.",
        "",
        "## Commonly Mentioned Items",
        "",
        f"After omitting repetitions of political alignment and climate concern, {additional_answers} respondents mentioned at least one additional theme. The most frequent were deliberative qualities ({counts['Deliberative qualities']}), socioeconomic position ({counts['Socioeconomic position']}), occupation or work experience ({counts['Occupation or work experience']}), general capability or education ({counts['General capability or education']}), local or community connection ({counts['Local or community connection']}), family or household status ({counts['Family or household status']}), and climate knowledge or evidence orientation ({counts['Climate knowledge or evidence orientation']}). The answers therefore extend beyond demographic resemblance: respondents frequently mentioned willingness and ability to deliberate, material circumstances, community connection, and relevant experience.",
        "",
        "| Cluster | Participants | Share of non-empty answers | What the cluster includes |",
        "|---|---:|---:|---|",
        ]
    )
    for theme, count in substantive_counts:
        lines.append(
            f"| {theme} | {count} | {count / len(rows):.1%} | {DESCRIPTIONS[theme]} |"
        )

    lines.extend(
        [
            "",
            "## All Non-Empty Responses and Cluster Assignments",
            "",
            "Responses are reproduced verbatim apart from whitespace normalization and removal of identifying metadata.",
            "",
            "| Response | Cluster assignment(s) | Verbatim answer |",
            "|---|---|---|",
        ]
    )
    for row in rows:
        additional_themes = [
            theme
            for theme in row["themes"]
            if theme not in DISPLAYED_ATTITUDINAL_THEMES
        ]
        if not additional_themes:
            additional_themes = ["Displayed attitudinal cue only; excluded from additional-item counts"]
        themes = "; ".join(additional_themes)
        lines.append(
            f"| {row['response_id']} | {escape_markdown(themes)} | {escape_markdown(str(row['answer']))} |"
        )

    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    total_records, rows, question_counts = reviewed_rows()
    if list(question_counts.values()) != [288, 288]:
        raise RuntimeError(f"Unexpected prompt-wave counts: {dict(question_counts)}")
    write_report(total_records, rows, question_counts)
    print(f"Wrote {REPORT.relative_to(ROOT)}")
    print(f"Wrote {COUNT_TABLE.relative_to(ROOT)}")
    print(f"Survey records: {total_records}; non-empty answers: {len(rows)}")


if __name__ == "__main__":
    main()
