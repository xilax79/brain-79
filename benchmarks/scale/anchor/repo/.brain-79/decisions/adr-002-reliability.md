---
type: decision
summary: Enforce idempotent retries and cache TTL bounds
status: accepted
date: 2026-01-15
deciders: [anchor]
last_updated: 2026-01-15
---

# ADR-002 — Reliability standard

## Status

Accepted.

## Context

Queues and caches need bounded retries.

## Decision

Require exponential backoff and explicit TTLs.

## Consequences

Bounded tail latency under load.

---

[← Back to Index](../INDEX.md)
