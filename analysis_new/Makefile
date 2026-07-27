PYTHON := .venv/bin/python

.PHONY: setup all reproduce smoke test report alternative intersectional filter-second-survey

setup:
	python3 -m venv .venv
	$(PYTHON) -m pip install -r requirements.txt

all: filter-second-survey
	$(PYTHON) scripts/run_all.py

filter-second-survey:
	$(PYTHON) scripts/filter_second_survey.py

# Reviewer-facing reproduction from the bundled deidentified clean tables.
# Reuse the bundled, source-audited LEXIMIN outputs in the lightweight command.
reproduce:
	$(PYTHON) scripts/run_all.py --skip-cleaning --skip-leximin

smoke:
	$(PYTHON) scripts/run_all.py --skip-cleaning --sampling-repetitions 5 --model-splits 2 --political-splits 10 --robustness-exact-repetitions 1 --robustness-relaxed-repetitions 1 --skip-leximin

test:
	PYTHONPATH=src $(PYTHON) -m unittest discover -s tests -v

report:
	$(PYTHON) scripts/render_report.py

alternative:
	$(PYTHON) alternative/run_pooled_amce.py

intersectional:
	$(PYTHON) alternative/run_intersectional_panel_comparison.py --reuse-quota-panels
