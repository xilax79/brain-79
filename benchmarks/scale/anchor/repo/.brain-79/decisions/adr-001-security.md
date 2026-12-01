---
type: decision
summary: Standardize token signing and storage encryption
status: accepted
date: 2026-01-15
deciders: [anchor]
last_updated: 2026-01-15
---

# ADR-001 — Security standard

## Status

Accepted.

## Context

Auth and storage require unified keys.

## Decision

Use KMS-backed signing and encryption.

## Consequences

All services rotate keys quarterly.

---

[← Back to Index](../INDEX.md)
