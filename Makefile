VENV := .venv
PY   := $(VENV)/bin/python
export PYTHONPATH := src

.PHONY: run test bench docker clean

$(PY): requirements.txt
	python3 -m venv $(VENV)
	$(PY) -m pip install -q --no-cache-dir -r requirements.txt
	@touch $(PY)

# ONE COMMAND: venv + pinned deps + invariant tests + price sample book + benchmark (< 1 min)
run: $(PY)
	$(PY) -m pytest
	$(PY) -m bondengine --input data/sample_bonds.csv --curve data/sample_curve.csv --output-dir outputs --bench 200000

test: $(PY)
	$(PY) -m pytest

bench: $(PY)
	$(PY) -m bondengine --input data/sample_bonds.csv --output-dir outputs --bench 1000000

docker:
	docker build -t yubi-bond-engine .
	docker run --rm yubi-bond-engine

clean:
	rm -rf .venv .pytest_cache outputs/results.csv outputs/benchmark.json
