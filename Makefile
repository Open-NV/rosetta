.PHONY: tests check build inventory
tests:
	python -m pytest
check:
	ruff check opennv_rosetta tests/opennv tools
	ruff format --check opennv_rosetta tests/opennv tools
	pyang opennv_rosetta/yang/*.yang
	python tools/inventory.py --check
	python -m pytest
build:
	python -m build
inventory:
	python tools/inventory.py
	python -m tools.case_review
	python tools/explorer.py

.PHONY: explorer
explorer:
	python tools/explorer.py
