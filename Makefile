ANALYSIS_PYTHON := scripts/.venv/bin/python
ANALYSIS_ENV := PYTHONPATH=scripts PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MPLCONFIGDIR=generated/.matplotlib

.PHONY: setup reproduce resume-after-leximin smoke test clean

setup:
	python3 -m venv scripts/.venv
	$(ANALYSIS_PYTHON) -m pip install -r scripts/requirements-lock.txt

reproduce:
	$(ANALYSIS_ENV) $(ANALYSIS_PYTHON) scripts/run_all.py

resume-after-leximin:
	$(ANALYSIS_ENV) $(ANALYSIS_PYTHON) scripts/run_all.py --resume-after-leximin

smoke:
	$(ANALYSIS_ENV) $(ANALYSIS_PYTHON) scripts/run_all.py --smoke

test:
	$(ANALYSIS_ENV) $(ANALYSIS_PYTHON) -m unittest discover -s scripts/tests -v

clean:
	PYTHONPATH=scripts PYTHONDONTWRITEBYTECODE=1 $(ANALYSIS_PYTHON) scripts/clean_outputs.py
