# Anchor corpus provenance

## Overview

This directory holds a frozen vendored regression corpus for scale retrieval
evaluation. It is a snapshot of this repository's wiki at an older commit,
kept unchanged so retrieval measurements stay comparable across changes.

## Contents and use

- **Corpus (`repo/`)**: the frozen wiki snapshot under evaluation.
- **Query corpus (`queries.json`)**: 30 natural-language queries with expected
  classifications, run against the corpus by `benchmarks/scale/retrieval.py`.
- **Evaluation**: `retrieval.py` copies the corpus to a temporary directory
  at evaluation time, so the vendored tree is never modified in place.
- **Regression coverage**: `tests/test_scale_retrieval.py` class
  `TestVendoredAnchorCorpus` lints the temporary copy and evaluates retrieval
  quality against the query corpus.

## Maintenance rule

Do not edit the corpus casually: any change would silently shift the
retrieval baseline. Replace or regenerate the snapshot only deliberately,
as a recorded re-baseline with updated measurements.
