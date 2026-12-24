---
type: decision
summary: feature.version records the package version of the last material contract change to a feature manual
status: accepted
date: 2026-12-22
deciders:
  - xilax79
last_updated: 2026-12-22
---

# ADR-028 — Feature version semantics for living manuals

## Status

Accepted

## Context

Feature manuals declare a `version:` frontmatter field, but its meaning was undefined: values across the corpus ranged from 0.8.0 to 0.22.0 with no rule for when a manual body change should refresh the field, so readers could not tell whether a version bump signaled a contract change or routine upkeep.

## Decision

- **Definition**: `feature.version` is the package version of the last material contract change described by the manual, meaning a capability, public signature, or behavior change that a reader relying on the manual must know about.
- **Refresh rule**: a material body change refreshes `feature.version` to the current package version in the same commit as the body change; frontmatter-only maintenance such as formatting, link repair, or governance rewiring that adds no contract claim does not advance the version.
- **Enforcement boundary**: lint can enforce that the value is a valid semantic version and does not exceed the package version; lint cannot judge materiality, so the refresh decision stays with the author of the change.

## Consequences

- Readers can treat an unchanged `feature.version` as evidence that the described contract has not materially changed since that release.
- The corpus application sets every materially changed feature manual to the current package version, while manuals untouched since their last recorded version keep their older values.
- Version inflation is bounded by the not-exceeding-package-version rule, while under-claiming remains a review concern rather than a mechanical gate.

[← Back to Index](../INDEX.md)
