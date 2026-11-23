# Report 2 - System Architecture
# Biometrics 41788 - Project 5 - Group 1
#
#   make           build the PDF into build/
#   make clean     wipe build/ but keep the PDF

MAIN    := main
BUILD   := build
LATEXMK := latexmk
SOURCES := $(wildcard *.tex) $(wildcard *.bib) $(wildcard figures/*.tex) $(wildcard imgs/*)

# -pdf             pdflatex
# -halt-on-error   stop at the first error instead of burying it in the log
# -file-line-error report errors as file:line, so editors can jump to them
FLAGS := -pdf -interaction=nonstopmode -halt-on-error -file-line-error -outdir=$(BUILD)

.PHONY: all clean

all: $(BUILD)/$(MAIN).pdf

$(BUILD)/$(MAIN).pdf: $(SOURCES)
	@mkdir -p $(BUILD)
	$(LATEXMK) $(FLAGS) $(MAIN).tex
	@echo "==> $(BUILD)/$(MAIN).pdf"

# Everything inside build/ goes, except the PDF itself.
clean:
	@if [ -d "$(BUILD)" ]; then \
		find "$(BUILD)" -mindepth 1 ! -name '*.pdf' -delete; \
		echo "cleaned $(BUILD)/ - PDF kept"; \
	else \
		echo "nothing to clean: $(BUILD)/ does not exist"; \
	fi
