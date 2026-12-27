.PHONY: test validate image harness-check verify sync

test:
	python3 -m unittest discover -s tests -v

validate: test
	python3 -m allieos.cli list

image:
	sudo bash ./scripts/build-image.sh

harness-check:
	python3 harness/harness.py check
	python3 -m unittest discover -s harness/tests -v

verify:
	python3 harness/harness.py verify

sync:
	python3 harness/harness.py sync
