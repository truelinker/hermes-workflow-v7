.PHONY: build test run
build:
	python3 -m compileall -q v7
test:
	PYTHONPATH=v7 python3 -B -m unittest discover -s tests
run:
	python3 -B v7/local.py
