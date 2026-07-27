"""Build and audit the anonymous AAAI paper, supplement, and code/data archives."""

from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
AAAI_DIR = ROOT / "aaai"
ANALYSIS_DIR = ROOT / "analysis"
OUTPUT_DIR = ROOT / "submission"

TEXT_SUFFIXES = {".py", ".md", ".txt", ".csv", ".json", ".tex", ".bib", ".sty", ".bst"}
FORBIDDEN_RELEASE_TEXT = (
    "browser" + "-",
    "@prolific" + ".com",
    "@auth.prolific" + ".com",
    "/" + "users" + "/",
    "yh" + "kalayci",
)

ANALYSIS_ROOT_FILES = (
    "Makefile", "README.md", "requirements.txt", "requirements-lock.txt",
)
ANALYSIS_DIRS = ("data", "docs", "results", "scripts", "src", "tests")
PAPER_ROOT_FILES = (
    "Makefile", "README.md", "REPRODUCIBILITY_EVIDENCE.md",
    "SUBMISSION_NOTES.md", "main.tex", "supplement.tex", "main.bib",
    "aaai2027.sty", "aaai2027.bst",
)
PAPER_DIRS = ("sections", "figures")
EXCLUDED_NAMES = {".DS_Store", "__pycache__"}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _collect(base: Path, root_files: tuple[str, ...], directories: tuple[str, ...]) -> list[Path]:
    paths = [base / name for name in root_files]
    for directory in directories:
        paths.extend(path for path in (base / directory).rglob("*") if path.is_file())
    return sorted(
        path for path in paths
        if path.exists() and not any(part in EXCLUDED_NAMES for part in path.parts)
    )


def _audit_text(paths: list[Path]) -> None:
    findings: list[str] = []
    for path in paths:
        # These two source files intentionally spell out synthetic patterns that
        # the release audit must detect; they contain no participant records.
        if path.resolve() in {Path(__file__).resolve(), ANALYSIS_DIR / "tests" / "test_pipeline.py"}:
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES and path.name != "Makefile":
            continue
        text = path.read_text(errors="replace").lower()
        for marker in FORBIDDEN_RELEASE_TEXT:
            if marker in text:
                findings.append(f"{path.relative_to(ROOT)} contains {marker!r}")
    if findings:
        raise RuntimeError("Release privacy/anonymity audit failed:\n" + "\n".join(findings))


def _write_zip(destination: Path, base: Path, paths: list[Path], prefix: str) -> None:
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in paths:
            relative = Path(prefix) / path.relative_to(base)
            info = zipfile.ZipInfo(str(relative), date_time=(2026, 7, 20, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, path.read_bytes())


def run() -> dict:
    for required in (AAAI_DIR / "main.pdf", AAAI_DIR / "supplement.pdf"):
        if not required.exists():
            raise FileNotFoundError(f"Build required before packaging: {required}")

    analysis_paths = _collect(ANALYSIS_DIR, ANALYSIS_ROOT_FILES, ANALYSIS_DIRS)
    paper_paths = _collect(AAAI_DIR, PAPER_ROOT_FILES, PAPER_DIRS)
    _audit_text(analysis_paths + paper_paths)

    OUTPUT_DIR.mkdir(exist_ok=True)
    shutil.copy2(AAAI_DIR / "main.pdf", OUTPUT_DIR / "main.pdf")
    shutil.copy2(AAAI_DIR / "supplement.pdf", OUTPUT_DIR / "supplement.pdf")
    _write_zip(OUTPUT_DIR / "code_and_data.zip", ROOT, analysis_paths, "")
    _write_zip(OUTPUT_DIR / "paper_source.zip", ROOT, paper_paths, "")

    artifact_names = ("main.pdf", "supplement.pdf", "code_and_data.zip", "paper_source.zip")
    artifacts = {
        name: {
            "bytes": (OUTPUT_DIR / name).stat().st_size,
            "sha256": _sha256(OUTPUT_DIR / name),
        }
        for name in artifact_names
    }
    manifest = {
        "anonymous_review_artifacts": artifacts,
        "privacy_audit_markers": list(FORBIDDEN_RELEASE_TEXT),
        "code_data_file_count": len(analysis_paths),
        "paper_source_file_count": len(paper_paths),
    }
    (OUTPUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (OUTPUT_DIR / "SHA256SUMS.txt").write_text(
        "".join(f"{details['sha256']}  {name}\n" for name, details in artifacts.items())
    )
    (OUTPUT_DIR / "README.md").write_text(
        "# AAAI-27 upload bundle\n\n"
        "- `main.pdf`: main paper upload.\n"
        "- `supplement.pdf`: Supplementary Document upload.\n"
        "- `code_and_data.zip`: Supplementary Code and Data Package upload, after confirming data-sharing consent and licenses.\n"
        "- `paper_source.zip`: retained for source handoff; AAAI requires only the PDF during review.\n"
        "- `manifest.json` and `SHA256SUMS.txt`: artifact integrity records.\n\n"
        "The official completed AAAI-27 reproducibility checklist must be uploaded separately in its designated field. "
        "Use `aaai/REPRODUCIBILITY_EVIDENCE.md` to complete the Author Kit form.\n"
    )
    return manifest


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
