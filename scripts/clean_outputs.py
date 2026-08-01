"""Remove the disposable output directory created by the analysis."""

from __future__ import annotations

import shutil

from ca_analysis.config import REPOSITORY_DIR, RESULTS_DIR


def main() -> None:
    expected = (REPOSITORY_DIR / "generated").resolve()
    target = RESULTS_DIR.resolve()
    if target != expected:
        raise RuntimeError(f"Refusing to remove unexpected path: {target}")
    if target.exists():
        shutil.rmtree(target)
        print(f"Removed {target}")
    else:
        print(f"No generated output directory exists: {target}")


if __name__ == "__main__":
    main()
