SCRIPT_NAME = StageCtrl
USER_LIBRARY = $(HOME)/Music/Ableton/User Library/Remote Scripts
SRC          = src/$(SCRIPT_NAME)
DEST         = $(USER_LIBRARY)/$(SCRIPT_NAME)
LOG_PATH     = $(shell ls $(HOME)/Library/Preferences/Ableton/Live*/Log.txt 2>/dev/null | tail -1)

.PHONY: install uninstall watch test lint clean log

install:
	rsync -av --delete $(SRC)/ "$(DEST)/"
	@echo "→ deployed to $(DEST)"

uninstall:
	rm -rf "$(DEST)"
	@echo "→ removed $(SCRIPT_NAME)"

watch:
	@which fswatch > /dev/null || (echo "Install fswatch: brew install fswatch" && exit 1)
	fswatch -o $(SRC) | xargs -n1 -I{} make install

test:
	python -m pytest tests/ -v

lint:
	python -m flake8 $(SRC)/ --max-line-length=120

clean:
	find . -name "*.pyc" -delete
	find . -name "__pycache__" -type d -exec rm -rf {} +

log:
	@test -n "$(LOG_PATH)" || (echo "Ableton log not found" && exit 1)
	tail -f "$(LOG_PATH)"
