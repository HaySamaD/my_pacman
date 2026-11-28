# ==============================================================================
# Cross-Platform Pac-Man Makefile (Linux / Windows)
# ==============================================================================
.DEFAULT_GOAL := help

.PHONY: help install run debug lint typecheck test check build package clean fclean re

ifeq ($(OS),Windows_NT)
PLATFORM := windows
PYTHON   ?= python
EXE_EXT  := .exe
else
PLATFORM := linux
PYTHON   ?= python3
EXE_EXT  :=
endif

APP_NAME    := pac-man
SPEC_FILE   := pac-man.spec
CONFIG_FILE := config.json
RELEASE_DIR := release

help:
	@echo "Pac-Man Arcade - Available Targets ($(PLATFORM)):"
	@echo "  make install    - Install Python dependencies and local mazegenerator wheel"
	@echo "  make run        - Run the game from source with $(CONFIG_FILE)"
	@echo "  make debug      - Launch under pdb debugger"
	@echo "  make lint       - Run flake8 style checks"
	@echo "  make typecheck  - Run strict mypy static type checks"
	@echo "  make test       - Run headless Pygame verification tests"
	@echo "  make check      - Run lint, typecheck, and headless tests"
	@echo "  make build      - Build standalone executable via PyInstaller and stage $(RELEASE_DIR)/"
	@echo "  make package    - Alias for build"
	@echo "  make clean      - Remove Python cache, mypy cache, and PyInstaller build/"
	@echo "  make fclean     - Clean + remove dist/ and $(RELEASE_DIR)/"
	@echo "  make re         - Full clean rebuild (fclean + build)"

install:
	$(PYTHON) -m pip install -r dependensices/requirements.txt
	$(PYTHON) -m pip install dependensices/mazegenerator-2.1.0-py3-none-any.whl

run:
	$(PYTHON) $(APP_NAME).py $(CONFIG_FILE)

debug:
	$(PYTHON) -m pdb $(APP_NAME).py $(CONFIG_FILE)

lint:
	$(PYTHON) -m flake8 .

typecheck:
	$(PYTHON) -m mypy . --warn-return-any --warn-unused-ignores --ignore-missing-imports --disallow-untyped-defs --check-untyped-defs

test:
	$(PYTHON) -c "import os, subprocess, sys; env = dict(os.environ, SDL_VIDEODRIVER='dummy'); rc = subprocess.call([sys.executable, '-c', 'from pathlib import Path; import pygame; from src.d1_helpers import resolve_config_path; from src.d2_classes import GameState; from src.d3_parsing_config_file import Parser; from src.d5_display import Gameplay; pygame.init(); s = pygame.display.set_mode((1280, 720), pygame.RESIZABLE); cfg = Parser(str(resolve_config_path(None))).conf_obj; gs = GameState(status=\"PLAY\"); gp = Gameplay(s, cfg, gs); gp.update_and_render(1/60); pygame.quit(); print(\"Headless smoke check passed\")'], env=env); sys.exit(rc)"

check: lint typecheck test

build:
	$(PYTHON) -m PyInstaller --clean $(SPEC_FILE)
	$(PYTHON) -c "import shutil, pathlib; rel = pathlib.Path('$(RELEASE_DIR)'); rel.mkdir(parents=True, exist_ok=True); exe = pathlib.Path('dist') / '$(APP_NAME)$(EXE_EXT)'; shutil.copy2(exe, rel / exe.name); shutil.copy2('$(CONFIG_FILE)', rel / '$(CONFIG_FILE)'); print('Release ready in:', rel.resolve())"

package: build

clean:
	$(PYTHON) -c "import shutil, pathlib; [shutil.rmtree(p, ignore_errors=True) for p in list(pathlib.Path('.').rglob('__pycache__')) + [pathlib.Path('.mypy_cache'), pathlib.Path('.pytest_cache'), pathlib.Path('build')]]"

fclean: clean
	$(PYTHON) -c "import shutil, pathlib; [shutil.rmtree(p, ignore_errors=True) for p in (pathlib.Path('dist'), pathlib.Path('$(RELEASE_DIR)'))]"

re: fclean build
