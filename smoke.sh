#!/usr/bin/env bash
set -uo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TMP_BASE="$(mktemp -d)"

cleanup() {
    rm -rf "$TMP_BASE"
}
trap cleanup EXIT

pass=0
fail=0

record_pass() {
    local tag="$1"
    local desc="$2"
    echo "PASS [$tag] $desc"
    pass=$((pass + 1))
}

record_fail() {
    local tag="$1"
    local desc="$2"
    echo "FAIL [$tag] $desc"
    fail=$((fail + 1))
}

run_b79() {
    local workdir="$1"
    shift
    (cd "$workdir" && uv run --project "$REPO_ROOT" brain79 "$@")
}

# [REG] Fresh init + lint --strict + orient
REG_DIR="$TMP_BASE/reg"
mkdir -p "$REG_DIR"
reg_desc="init, lint --strict, and orient succeed on fresh temp repo"
if run_b79 "$REG_DIR" init --no-git >/dev/null 2>&1 \
    && run_b79 "$REG_DIR" lint --strict >/dev/null 2>&1 \
    && run_b79 "$REG_DIR" orient >/dev/null 2>&1; then
    record_pass "REG" "$reg_desc"
else
    record_fail "REG" "$reg_desc"
fi

# [REG] Invalid SCHEMA.md fails closed with exit 1
INV_DIR="$TMP_BASE/invalid_schema"
mkdir -p "$INV_DIR"
run_b79 "$INV_DIR" init --no-git >/dev/null 2>&1
cat > "$INV_DIR/.brain-79/SCHEMA.md" <<'EOF'
---
type: schema
profile: software
index_layout: invalid
last_updated: 2026-12-01
---

# Wiki schema
EOF
run_b79 "$INV_DIR" lint --strict >/dev/null 2>&1
rc=$?
inv_desc="invalid SCHEMA.md (index_layout: invalid) fails closed with exit 1"
if [ "$rc" -eq 1 ]; then
    record_pass "REG" "$inv_desc"
else
    record_fail "REG" "$inv_desc"
fi

# [REG] Nested x_meta round-trip via brain79 write and lint --strict
XMETA_DIR="$TMP_BASE/xmeta"
mkdir -p "$XMETA_DIR"
run_b79 "$XMETA_DIR" init --no-git >/dev/null 2>&1
cat > "$XMETA_DIR/article.md" <<'EOF'
---
type: topic
summary: nested metadata round-trip test
last_updated: 2026-12-01
x_meta:
  owner: payments
  tier: 1
---

# Nested metadata

## Overview

Testing nested x_* persistence.
EOF
xmeta_desc="nested x_meta preserved on disk across write and lint --strict"
if run_b79 "$XMETA_DIR" write topics/nested.md --content-file "$XMETA_DIR/article.md" >/dev/null 2>&1 \
    && run_b79 "$XMETA_DIR" lint --strict >/dev/null 2>&1 \
    && grep -q "owner: payments" "$XMETA_DIR/.brain-79/topics/nested.md" \
    && grep -q "tier: 1" "$XMETA_DIR/.brain-79/topics/nested.md"; then
    record_pass "REG" "$xmeta_desc"
else
    record_fail "REG" "$xmeta_desc"
fi

# [REG] schema_version: 99 read-only succeeds (exit 0) and write fails closed (exit 1)
FWD_DIR="$TMP_BASE/fwd"
mkdir -p "$FWD_DIR"
run_b79 "$FWD_DIR" init --no-git >/dev/null 2>&1
cat > "$FWD_DIR/.brain-79/SCHEMA.md" <<'EOF'
---
type: schema
profile: software
schema_version: 99
last_updated: 2026-12-01
---

# Wiki schema
EOF
orient_out="$(run_b79 "$FWD_DIR" orient 2>&1)"
orient_rc=$?
stats_out="$(run_b79 "$FWD_DIR" stats --format json 2>/dev/null)"
stats_rc=$?
cat > "$FWD_DIR/new_topic.md" <<'EOF'
---
type: topic
summary: should fail closed
last_updated: 2026-12-01
---

# Blocked write

## Overview

Should not be written.
EOF
run_b79 "$FWD_DIR" write topics/blocked.md --content-file "$FWD_DIR/new_topic.md" >/dev/null 2>&1
write_rc=$?
fwd_desc="schema_version: 99 allows orient/stats (exit 0) and blocks write (exit 1)"
if [ "$orient_rc" -eq 0 ] \
    && echo "$orient_out" | grep -q "99" \
    && [ "$stats_rc" -eq 0 ] \
    && printf '%s' "$stats_out" | python3 -c 'import json, sys; d = json.load(sys.stdin); assert d["wiki"]["schema_version"] == 99' >/dev/null 2>&1 \
    && [ "$write_rc" -eq 1 ]; then
    record_pass "REG" "$fwd_desc"
else
    record_fail "REG" "$fwd_desc"
fi

# [REG] Hierarchical schema_version: 3 with index_max_lines: 50 shards >30 features and passes lint --strict
S2_HIER_DIR="$TMP_BASE/s2_hier"
mkdir -p "$S2_HIER_DIR"
run_b79 "$S2_HIER_DIR" init --no-git >/dev/null 2>&1
cat > "$S2_HIER_DIR/.brain-79/SCHEMA.md" <<'EOF'
---
type: schema
profile: software
schema_version: 3
index_layout: hierarchical
index_max_lines: 50
enforcement: balanced
last_updated: 2026-12-01
---

# Wiki schema
EOF
mkdir -p "$S2_HIER_DIR/.brain-79/features"
i=1
while [ "$i" -le 32 ]; do
    num=$(printf "%02d" "$i")
    cat > "$S2_HIER_DIR/.brain-79/features/feat_${num}.md" <<EOF
---
type: feature
summary: feature ${num} summary
status: planned
version: 0.1.0
last_updated: 2026-12-01
---

# Feature ${num}

## Overview

Details for feature ${num}.

[← Back to Index](../INDEX.md)
EOF
    i=$((i + 1))
done
s2_ac2_desc="hierarchical v3 wiki with index_max_lines: 50 shards >30 features and passes lint --strict"
if run_b79 "$S2_HIER_DIR" navigate --regenerate --rebuild >/dev/null 2>&1 \
    && grep -q "(32 articles)" "$S2_HIER_DIR/.brain-79/INDEX.md" \
    && grep -q "index_kind: section_hub" "$S2_HIER_DIR/.brain-79/features/INDEX.md" \
    && ls "$S2_HIER_DIR/.brain-79/features/INDEX-"[0-9a-f].md >/dev/null 2>&1 \
    && run_b79 "$S2_HIER_DIR" lint --strict >/dev/null 2>&1; then
    record_pass "REG" "$s2_ac2_desc"
else
    record_fail "REG" "$s2_ac2_desc"
fi

# [REG] Rogue unlinked section INDEX.md is orphan and missing leaf triggers index_desync
S2_DESYNC_DIR="$TMP_BASE/s2_desync"
cp -R "$S2_HIER_DIR" "$S2_DESYNC_DIR"
mkdir -p "$S2_DESYNC_DIR/.brain-79/topics"
cat > "$S2_DESYNC_DIR/.brain-79/topics/INDEX.md" <<'EOF'
---
type: navigation
index_kind: section
section: topics
last_updated: 2026-12-01
---

# Topics index

## Quick navigation

*No registered articles.*

[← Back to Index](../INDEX.md)
EOF
orphan_out="$(run_b79 "$S2_DESYNC_DIR" lint --strict --format json 2>/dev/null || true)"
rm -f "$S2_DESYNC_DIR/.brain-79/topics/INDEX.md"
cat > "$S2_DESYNC_DIR/.brain-79/features/unindexed.md" <<'EOF'
---
type: feature
summary: unindexed feature
status: planned
version: 0.1.0
last_updated: 2026-12-01
---

# Unindexed Feature

## Overview

Missing from features/INDEX.md.

[← Back to Index](../INDEX.md)
EOF
desync_out="$(run_b79 "$S2_DESYNC_DIR" lint --strict --format json 2>/dev/null)"
desync_rc=$?
s2_ac3_desc="rogue section INDEX.md flagged as orphan and missing leaf triggers index_desync"
if [ -f "$S2_DESYNC_DIR/.brain-79/features/INDEX.md" ] \
    && printf '%s' "$orphan_out" | python3 -c '
import json, re, sys
d = json.load(sys.stdin)
assert not any(i["path"] == "topics/INDEX.md" and i["severity"] == "error" for i in d["issues"])
m = re.search(r"## \[INFO\] Orphans.*?(?=\n## |\Z)", d["report"], re.DOTALL)
assert m and "topics/INDEX.md" in m.group(0)
' >/dev/null 2>&1 \
    && [ "$desync_rc" -eq 1 ] \
    && printf '%s' "$desync_out" | python3 -c 'import json, sys; d = json.load(sys.stdin); assert any(i["rule"] == "index_desync" for i in d["issues"])' >/dev/null 2>&1; then
    record_pass "REG" "$s2_ac3_desc"
else
    record_fail "REG" "$s2_ac3_desc"
fi

# [REG] navigate --merge-driver reconciles root count deltas and fails closed on section vs section_hub
S2_MERGE_DIR="$TMP_BASE/s2_merge"
mkdir -p "$S2_MERGE_DIR"
cat > "$S2_MERGE_DIR/base_root.md" <<'EOF'
---
type: navigation
index_kind: root
last_updated: 2026-12-01
---

# Project index

## Quick navigation

- [Features](features/INDEX.md) (40 articles) — feature specifications and operational guides
EOF
cat > "$S2_MERGE_DIR/ours_root.md" <<'EOF'
---
type: navigation
index_kind: root
last_updated: 2026-12-01
---

# Project index

## Quick navigation

- [Features](features/INDEX.md) (41 articles) — feature specifications and operational guides
EOF
cat > "$S2_MERGE_DIR/theirs_root.md" <<'EOF'
---
type: navigation
index_kind: root
last_updated: 2026-12-02
---

# Project index

## Quick navigation

- [Features](features/INDEX.md) (41 articles) — feature specifications and operational guides
EOF
cat > "$S2_MERGE_DIR/m_base.md" <<'EOF'
---
type: navigation
index_kind: section
section: features
last_updated: 2026-12-01
---

# Features index

## Quick navigation

- [A](a.md) — A

[← Back to Index](../INDEX.md)
EOF
cat > "$S2_MERGE_DIR/m_ours.md" <<'EOF'
---
type: navigation
index_kind: section
section: features
last_updated: 2026-12-01
---

# Features index

## Quick navigation

- [A](a.md) — A
- [B](b.md) — B

[← Back to Index](../INDEX.md)
EOF
cat > "$S2_MERGE_DIR/m_theirs.md" <<'EOF'
---
type: navigation
index_kind: section_hub
section: features
last_updated: 2026-12-02
---

# Features index

## Quick navigation

- [Shard 0](INDEX-0.md) (10 articles)

[← Back to Index](../INDEX.md)
EOF
run_b79 "$S2_HIER_DIR" navigate --merge-driver "$S2_MERGE_DIR/base_root.md" "$S2_MERGE_DIR/ours_root.md" "$S2_MERGE_DIR/theirs_root.md" >/dev/null 2>&1
merge_root_rc=$?
run_b79 "$S2_HIER_DIR" navigate --merge-driver "$S2_MERGE_DIR/m_base.md" "$S2_MERGE_DIR/m_ours.md" "$S2_MERGE_DIR/m_theirs.md" >/dev/null 2>&1
merge_mis_rc=$?
s2_ac6_desc="navigate --merge-driver reconciles root count deltas (40+1+1=42) and fails closed on section vs section_hub"
if [ "$merge_root_rc" -eq 0 ] \
    && grep -q "(42 articles)" "$S2_MERGE_DIR/ours_root.md" \
    && [ "$merge_mis_rc" -eq 1 ] \
    && grep -q "<<<<<<< ours" "$S2_MERGE_DIR/m_ours.md"; then
    record_pass "REG" "$s2_ac6_desc"
else
    record_fail "REG" "$s2_ac6_desc"
fi

# [REG] stats --format json reports hierarchical telemetry and preserves full_wiki_chars
s2_stats_out="$(run_b79 "$S2_HIER_DIR" stats --format json 2>/dev/null)"
s2_stats_rc=$?
s2_ac7_desc="stats --format json reports hierarchical layout, section_index_count, max_index_file_lines, and full_wiki_chars"
if [ "$s2_stats_rc" -eq 0 ] \
    && printf '%s' "$s2_stats_out" | python3 -c '
import json, sys
d = json.load(sys.stdin)
w = d["wiki"]
cb = d["context_budget"]
assert w["index_layout"] == "hierarchical"
assert w["section_index_count"] >= 1
assert w["max_index_file_lines"] <= 150
assert cb["full_wiki_chars"] == w["total_chars"] + w["index_chars"]
' >/dev/null 2>&1; then
    record_pass "REG" "$s2_ac7_desc"
else
    record_fail "REG" "$s2_ac7_desc"
fi

# [REG] handoff-write/read/purge are unknown commands exiting 2 (converted SPEC-202612 S1/C-3; was scoped sanitize/resolve/purge)
S3_H_DIR="$TMP_BASE/s3_handoff"
mkdir -p "$S3_H_DIR"
run_b79 "$S3_H_DIR" init --no-git >/dev/null 2>&1
run_b79 "$S3_H_DIR" handoff-write --session-type feature >/dev/null 2>&1
s3_hw_rc=$?
run_b79 "$S3_H_DIR" handoff-read >/dev/null 2>&1
s3_hr_rc=$?
run_b79 "$S3_H_DIR" handoff-purge --apply >/dev/null 2>&1
s3_hp_rc=$?
s3_ac9_desc="handoff-write, handoff-read, and handoff-purge exit 2 as unknown commands and create no handoff files"
if [ "$s3_hw_rc" -eq 2 ] \
    && [ "$s3_hr_rc" -eq 2 ] \
    && [ "$s3_hp_rc" -eq 2 ] \
    && [ ! -d "$S3_H_DIR/.brain-79/handoffs/agent-escape" ] \
    && [ -z "$(find "$S3_H_DIR/.brain-79/handoffs" -name 'handoff-*.md' -print -quit 2>/dev/null)" ]; then
    record_pass "REG" "$s3_ac9_desc"
else
    record_fail "REG" "$s3_ac9_desc"
fi

# [REG] migrate dry-run is zero-mutation, migrate --apply upgrades v2->v4 (SPEC-202612 S2), and second pass is byte-identical
S3_MIG_DIR="$TMP_BASE/s3_migrate"
mkdir -p "$S3_MIG_DIR"
run_b79 "$S3_MIG_DIR" init --no-git >/dev/null 2>&1
cat > "$S3_MIG_DIR/.brain-79/SCHEMA.md" <<'EOF'
---
profile: software
schema_version: 2
enforcement: balanced
last_updated: 2026-11-01
---

# Wiki schema
EOF
mkdir -p "$S3_MIG_DIR/src" "$S3_MIG_DIR/.brain-79/features"
printf '%s\n' "def ok(): return 1" > "$S3_MIG_DIR/src/app.py"
cat > "$S3_MIG_DIR/.brain-79/features/auth.md" <<'EOF'
---
type: feature
summary: auth feature
status: shipped
version: 1.0.0
applies_to:
  - src/app.py
last_updated: 2026-11-01
---

# Auth

## Overview

Auth overview.

[← Back to Index](../INDEX.md)
EOF
s3_dry_out="$(run_b79 "$S3_MIG_DIR" migrate 2>/dev/null)"
s3_dry_rc=$?
s3_pre_schema="$(cat "$S3_MIG_DIR/.brain-79/SCHEMA.md")"
[ ! -f "$S3_MIG_DIR/.brain-79/features/INDEX.md" ]
s3_pre_idx_absent=$?
s3_app1_out="$(run_b79 "$S3_MIG_DIR" migrate --apply 2>/dev/null)"
s3_app1_rc=$?
s3_post_schema1="$(cat "$S3_MIG_DIR/.brain-79/SCHEMA.md")"
s3_post_idx1="$(cat "$S3_MIG_DIR/.brain-79/features/INDEX.md" 2>/dev/null || true)"
s3_app2_out="$(run_b79 "$S3_MIG_DIR" migrate --apply 2>/dev/null)"
s3_app2_rc=$?
s3_post_schema2="$(cat "$S3_MIG_DIR/.brain-79/SCHEMA.md")"
s3_post_idx2="$(cat "$S3_MIG_DIR/.brain-79/features/INDEX.md" 2>/dev/null || true)"
s3_ac10_desc="migrate dry-run makes zero mutations, migrate --apply upgrades v2->v4 with no handoff_layout, passes lint --strict, and second pass is byte-identical"
if [ "$s3_dry_rc" -eq 0 ] \
    && echo "$s3_dry_out" | grep -q "DRY RUN" \
    && echo "$s3_dry_out" | grep -q "SCHEMA.md" \
    && echo "$s3_pre_schema" | grep -q "schema_version: 2" \
    && [ "$s3_pre_idx_absent" -eq 0 ] \
    && [ "$s3_app1_rc" -eq 0 ] \
    && grep -q "schema_version: 4" "$S3_MIG_DIR/.brain-79/SCHEMA.md" \
    && ! grep -q "handoff_layout" "$S3_MIG_DIR/.brain-79/SCHEMA.md" \
    && grep -q "*/INDEX.md merge=brain79-index" "$S3_MIG_DIR/.brain-79/.gitattributes" \
    && [ -f "$S3_MIG_DIR/.brain-79/features/INDEX.md" ] \
    && run_b79 "$S3_MIG_DIR" lint --strict >/dev/null 2>&1 \
    && [ "$s3_app2_rc" -eq 0 ] \
    && echo "$s3_app2_out" | grep -q "Changes (0)" \
    && [ "$s3_post_schema1" = "$s3_post_schema2" ] \
    && [ "$s3_post_idx1" = "$s3_post_idx2" ]; then
    record_pass "REG" "$s3_ac10_desc"
else
    record_fail "REG" "$s3_ac10_desc"
fi

# [REG] version parity (dynamic), migrated repo v4 + lint/ci-check, and XS scale measure budget
S4_SCALE_DIR="$TMP_BASE/s4_scale"
mkdir -p "$S4_SCALE_DIR"
s4_ver_out="$(run_b79 "$REPO_ROOT" --version 2>/dev/null || true)"
expected_version="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$REPO_ROOT/src/brain79/__init__.py" | head -n 1)"
s4_ac11_desc="version parity ($expected_version), repo schema_version 4 lint/ci-check, and XS scale measure index_share <= 0.25"
if echo "$s4_ver_out" | grep -q "$expected_version" \
    && grep -q "schema_version: 4" "$REPO_ROOT/.brain-79/SCHEMA.md" \
    && run_b79 "$REPO_ROOT" lint --strict >/dev/null 2>&1 \
    && run_b79 "$REPO_ROOT" ci-check --enforcement strict >/dev/null 2>&1 \
    && (cd "$REPO_ROOT" && uv run --project "$REPO_ROOT" python scripts/run_scale_benchmark.py --mode measure --tiers XS --repeat 1 --skip-soak --out "$S4_SCALE_DIR" >/dev/null 2>&1) \
    && python3 -c '
import json, sys
d = json.load(open(sys.argv[1]))
xs = d["tiers"]["XS"]
assert xs["footprint"]["index_share"] <= 0.25, xs["footprint"]
assert xs["footprint"]["zero_inlining_cliff"] is False, xs["footprint"]
' "$S4_SCALE_DIR/results.json" >/dev/null 2>&1; then
    record_pass "REG" "$s4_ac11_desc"
else
    record_fail "REG" "$s4_ac11_desc"
fi


# [REG] Bootstrap seeds exactly one canonical product/overview.md block
S21_AC1_DIR="$TMP_BASE/s21_ac1"
mkdir -p "$S21_AC1_DIR/src/engine"
printf '%s\n' "# Demo" "" "A demo application." > "$S21_AC1_DIR/README.md"
printf '%s\n' "export const hop = 1;" > "$S21_AC1_DIR/src/engine/frogger.js"
run_b79 "$S21_AC1_DIR" init --no-git >/dev/null 2>&1
s21_ac1_out="$(run_b79 "$S21_AC1_DIR" bootstrap 2>/dev/null)"
s21_ac1_rc=$?
s21_ac1_desc="bootstrap emits exactly one product block with .brain-79/features/*.md and none in ready-to-paste blocks"
if [ "$s21_ac1_rc" -eq 0 ] \
    && printf '%s' "$s21_ac1_out" | python3 -c '
import sys
out = sys.stdin.read()
assert out.count("type: product") == 1
assert "Example for `product/overview.md`" in out
assert ".brain-79/features/*.md" in out
tail = out.split("### Ready-to-paste frontmatter blocks", 1)[-1] if "### Ready-to-paste frontmatter blocks" in out else ""
assert "product/overview.md" not in tail
' >/dev/null 2>&1; then
    record_pass "REG" "$s21_ac1_desc"
else
    record_fail "REG" "$s21_ac1_desc"
fi

# [REG] Day-0 empty features wildcard writes and same-day first feature surfaces drift
S21_AC2_DIR="$TMP_BASE/s21_ac2"
mkdir -p "$S21_AC2_DIR/src"
printf '%s\n' "def login(user):" "    return bool(user)" > "$S21_AC2_DIR/src/auth.py"
run_b79 "$S21_AC2_DIR" init --no-git >/dev/null 2>&1
cat > "$S21_AC2_DIR/product.md" <<'EOF'
---
type: product
summary: product capability umbrella
last_updated: 2026-12-13
applies_to:
  - ".brain-79/features/*.md"
---

# Product

## Overview

Product vision.

[← Back to Index](../INDEX.md)
EOF
cat > "$S21_AC2_DIR/feature.md" <<'EOF'
---
type: feature
summary: auth feature
status: shipped
version: 0.1.0
last_updated: 2026-12-13
applies_to:
  - src/auth.py
---

# Auth

## Overview

Auth feature.

[← Back to Index](../INDEX.md)
EOF
s21_ac2_desc="day-0 empty wildcard product writes with sentinel lock entry and first feature surfaces drift in orient"
if run_b79 "$S21_AC2_DIR" write product/overview.md --content-file "$S21_AC2_DIR/product.md" >/dev/null 2>&1 \
    && grep -q "sha256:e3b0c44298fc1c14" "$S21_AC2_DIR/.brain-79/drift.lock" \
    && run_b79 "$S21_AC2_DIR" write features/auth.md --content-file "$S21_AC2_DIR/feature.md" >/dev/null 2>&1 \
    && run_b79 "$S21_AC2_DIR" orient 2>/dev/null | grep -q "product/overview.md"; then
    s21_ac2_out2="$(run_b79 "$S21_AC2_DIR" orient 2>/dev/null)"
    if echo "$s21_ac2_out2" | grep -q "Documentation Drift Suspected"; then
        record_pass "REG" "$s21_ac2_desc"
    else
        record_fail "REG" "$s21_ac2_desc"
    fi
else
    record_fail "REG" "$s21_ac2_desc"
fi

# [REG] Headless software wiki emits info missing_foundational_article and lint --strict exits 0
S21_AC3_DIR="$TMP_BASE/s21_ac3"
mkdir -p "$S21_AC3_DIR/src"
printf '%s\n' "def login(user):" "    return bool(user)" > "$S21_AC3_DIR/src/auth.py"
run_b79 "$S21_AC3_DIR" init --no-git >/dev/null 2>&1
# SPEC-202612: init seeds foundational articles; remove them to restore the headless precondition.
rm -f "$S21_AC3_DIR/.brain-79/product/overview.md" "$S21_AC3_DIR/.brain-79/architecture/overview.md"
run_b79 "$S21_AC3_DIR" navigate --regenerate --rebuild >/dev/null 2>&1
cat > "$S21_AC3_DIR/feature.md" <<'EOF'
---
type: feature
summary: auth feature
status: planned
version: 0.1.0
last_updated: 2026-12-13
applies_to:
  - src/auth.py
---

# Auth

## Overview

Auth feature.

[← Back to Index](../INDEX.md)
EOF
s21_ac3_out="$(run_b79 "$S21_AC3_DIR" write features/auth.md --content-file "$S21_AC3_DIR/feature.md" >/dev/null 2>&1; run_b79 "$S21_AC3_DIR" lint --strict --format json 2>/dev/null)"
s21_ac3_rc=$?
s21_ac3_desc="headless wiki lint --strict exits 0 with info missing_foundational_article for product and architecture"
if [ "$s21_ac3_rc" -eq 0 ] \
    && printf '%s' "$s21_ac3_out" | python3 -c '
import json, sys
d = json.load(sys.stdin)
issues = [i for i in d["issues"] if i["rule"] == "missing_foundational_article"]
assert {i["path"] for i in issues} == {"product", "architecture"}, issues
assert all(i["severity"] == "info" for i in issues), issues
' >/dev/null 2>&1; then
    record_pass "REG" "$s21_ac3_desc"
else
    record_fail "REG" "$s21_ac3_desc"
fi

# [REG] session-commit CLI renders Advisories for a headless decision write
S21_AC4_DIR="$TMP_BASE/s21_ac4"
mkdir -p "$S21_AC4_DIR/src"
printf '%s\n' "def run_app():" "    return True" > "$S21_AC4_DIR/src/app.py"
run_b79 "$S21_AC4_DIR" init --no-git >/dev/null 2>&1
# SPEC-202612: init seeds foundational articles; remove them to restore the headless precondition.
rm -f "$S21_AC4_DIR/.brain-79/product/overview.md" "$S21_AC4_DIR/.brain-79/architecture/overview.md"
run_b79 "$S21_AC4_DIR" navigate --regenerate --rebuild >/dev/null 2>&1
python3 - "$S21_AC4_DIR" <<'PYEOF'
import json, sys
from pathlib import Path
d = Path(sys.argv[1])
content = """---
type: decision
summary: sample decision
status: accepted
date: 2026-12-13
deciders: [tester]
last_updated: 2026-12-13
---

# Decision

## Status

Accepted.

## Context

Context.

## Decision

Decision.

## Consequences

Consequences.

[← Back to Index](../INDEX.md)
"""
(d / "payload.json").write_text(json.dumps({"writes": [{"path": "decisions/adr-001.md", "content": content}]}), encoding="utf-8")
PYEOF
s21_ac4_out="$(run_b79 "$S21_AC4_DIR" session-commit --file "$S21_AC4_DIR/payload.json" 2>/dev/null)"
s21_ac4_rc=$?
s21_ac4_desc="session-commit on headless wiki succeeds and renders ### Advisories: with missing foundational product notice"
if [ "$s21_ac4_rc" -eq 0 ] \
    && echo "$s21_ac4_out" | grep -q "### Advisories:" \
    && echo "$s21_ac4_out" | grep -q "missing_foundational_article"; then
    record_pass "REG" "$s21_ac4_desc"
else
    record_fail "REG" "$s21_ac4_desc"
fi

# [REG] orient inlines the foundational product anchor on a clean cold start
S21_AC5_DIR="$TMP_BASE/s21_ac5"
mkdir -p "$S21_AC5_DIR/src"
printf '%s\n' "def login(user):" "    return bool(user)" > "$S21_AC5_DIR/src/auth.py"
run_b79 "$S21_AC5_DIR" init --no-git >/dev/null 2>&1
cat > "$S21_AC5_DIR/product.md" <<'EOF'
---
type: product
summary: arcade product vision catalog
last_updated: 2026-12-13
applies_to:
  - ".brain-79/features/*.md"
---

# Product

## Overview

Arcade product vision and game catalog.

[← Back to Index](../INDEX.md)
EOF
cat > "$S21_AC5_DIR/arch.md" <<'EOF'
---
type: architecture
summary: engine architecture
stability: stable
last_updated: 2026-12-13
applies_to:
  - src/auth.py
---

# Engine

## Overview

Engine structure.

[← Back to Index](../INDEX.md)
EOF
cat > "$S21_AC5_DIR/feature.md" <<'EOF'
---
type: feature
summary: auth feature
status: shipped
version: 0.1.0
last_updated: 2026-12-13
applies_to:
  - src/auth.py
---

# Auth

## Overview

Auth feature.

[← Back to Index](../INDEX.md)
EOF
s21_ac5_desc="orient on a complete software wiki inlines ### Product anchor: product/overview.md once"
if run_b79 "$S21_AC5_DIR" write product/overview.md --content-file "$S21_AC5_DIR/product.md" >/dev/null 2>&1 \
    && run_b79 "$S21_AC5_DIR" write architecture/engine.md --content-file "$S21_AC5_DIR/arch.md" >/dev/null 2>&1 \
    && run_b79 "$S21_AC5_DIR" write features/auth.md --content-file "$S21_AC5_DIR/feature.md" >/dev/null 2>&1; then
    s21_ac5_out="$(run_b79 "$S21_AC5_DIR" orient 2>/dev/null)"
    if echo "$s21_ac5_out" | grep -q "### Product anchor: product/overview.md" \
        && ! echo "$s21_ac5_out" | grep -q "### === Article: product/overview.md ==="; then
        record_pass "REG" "$s21_ac5_desc"
    else
        record_fail "REG" "$s21_ac5_desc"
    fi
else
    record_fail "REG" "$s21_ac5_desc"
fi

# [REG] migrate --apply anchors the primary product article and clears unanchored lint
s21_ac6_today="$(date +%F)"
S21_AC6_DIR="$TMP_BASE/s21_ac6"
mkdir -p "$S21_AC6_DIR/src"
printf '%s\n' "def login(user):" "    return bool(user)" > "$S21_AC6_DIR/src/auth.py"
run_b79 "$S21_AC6_DIR" init --no-git >/dev/null 2>&1
mkdir -p "$S21_AC6_DIR/.brain-79/product" "$S21_AC6_DIR/.brain-79/features" "$S21_AC6_DIR/.brain-79/architecture"
cat > "$S21_AC6_DIR/.brain-79/product/overview.md" <<EOF
---
type: product
summary: product capability umbrella
last_updated: $s21_ac6_today
---

# Product

## Overview

Product vision.

[← Back to Index](../INDEX.md)
EOF
cat > "$S21_AC6_DIR/.brain-79/features/auth.md" <<EOF
---
type: feature
summary: auth feature
status: shipped
version: 0.1.0
last_updated: $s21_ac6_today
applies_to:
  - src/auth.py
---

# Auth

## Overview

Auth feature.

[← Back to Index](../INDEX.md)
EOF
touch -t 202001010000.00 "$S21_AC6_DIR/.brain-79/features/auth.md"
s21_ac6_desc="migrate --apply anchors primary product with features wildcard and lint no longer reports unanchored_product_article"
if run_b79 "$S21_AC6_DIR" migrate --apply >/dev/null 2>&1 \
    && grep -q ".brain-79/features/\*.md" "$S21_AC6_DIR/.brain-79/product/overview.md"; then
    s21_ac6_lint="$(run_b79 "$S21_AC6_DIR" lint --strict 2>/dev/null)"
    if ! echo "$s21_ac6_lint" | grep -q "unanchored_product_article"; then
        record_pass "REG" "$s21_ac6_desc"
    else
        record_fail "REG" "$s21_ac6_desc"
    fi
else
    record_fail "REG" "$s21_ac6_desc"
fi

# [REG] dynamic release parity and doctor OK on the repository
# doctor tolerates only a linked-worktree git_hooks failure (deferred backlog
# BUG-013); any other failing check line, a crash, or no output still FAILs.
s21_ac7_ver_out="$(run_b79 "$REPO_ROOT" --version 2>/dev/null || true)"
s21_ac7_expected_version="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$REPO_ROOT/src/brain79/__init__.py" | head -n 1)"
s21_ac7_doctor_out="$(run_b79 "$REPO_ROOT" doctor 2>&1)"
s21_ac7_doctor_rc=$?
s21_ac7_doctor_bad="$(printf '%s\n' "$s21_ac7_doctor_out" | grep -E '^\[(!|✗)\]' | grep -v 'git_hooks' || true)"
s21_ac7_desc="brain79 --version reports the dynamic package version ($s21_ac7_expected_version) and doctor passes (linked-worktree git_hooks warning tolerated)"
if echo "$s21_ac7_ver_out" | grep -q "$s21_ac7_expected_version" \
    && { [ "$s21_ac7_doctor_rc" -eq 0 ] || [ "$s21_ac7_doctor_rc" -eq 2 ]; } \
    && printf '%s' "$s21_ac7_doctor_out" | grep -q '\[✓\]' \
    && [ -z "$s21_ac7_doctor_bad" ]; then
    record_pass "REG" "$s21_ac7_desc"
else
    record_fail "REG" "$s21_ac7_desc"
fi

# [REG] committed .gitignore covers agent run state
s1_ac1_desc="committed .gitignore covers .squad/, .swarm/, .swarm-worktrees/, and reports/"
if grep -qx '.squad/' "$REPO_ROOT/.gitignore" \
    && grep -qx '.swarm/' "$REPO_ROOT/.gitignore" \
    && grep -qx '.swarm-worktrees/' "$REPO_ROOT/.gitignore" \
    && grep -qx 'reports/' "$REPO_ROOT/.gitignore"; then
    record_pass "REG" "$s1_ac1_desc"
else
    record_fail "REG" "$s1_ac1_desc"
fi

# [REG] root LICENSE exists with MIT text
s1_ac2_desc="root LICENSE exists with MIT text"
if [ -f "$REPO_ROOT/LICENSE" ] && grep -q "MIT License" "$REPO_ROOT/LICENSE"; then
    record_pass "REG" "$s1_ac2_desc"
else
    record_fail "REG" "$s1_ac2_desc"
fi

# [REG] zero owner absolute paths in tracked files
s1_ac3_desc="zero tracked files contain the owner absolute home path"
s1_owner_home=$(printf '/%s/%s' "Users" "xilax")
if git -C "$REPO_ROOT" grep -q -F -- "$s1_owner_home"; then
    record_fail "REG" "$s1_ac3_desc"
else
    record_pass "REG" "$s1_ac3_desc"
fi

# [REG] legacy reports/ artifacts untracked
s1_ac4_desc="legacy reports/ artifacts are removed from tracking"
if [ -z "$(git -C "$REPO_ROOT" ls-files reports)" ]; then
    record_pass "REG" "$s1_ac4_desc"
else
    record_fail "REG" "$s1_ac4_desc"
fi

# [REG] anchor corpus and provenance README are present
s1_ac5_desc="anchor corpus and provenance README are present"
if [ -d "$REPO_ROOT/benchmarks/scale/anchor/repo/.brain-79" ] \
    && [ -f "$REPO_ROOT/benchmarks/scale/anchor/README.md" ] \
    && python3 -c 'import json, sys; d = json.load(open(sys.argv[1])); assert isinstance(d, list) and len(d) >= 30' "$REPO_ROOT/benchmarks/scale/anchor/queries.json" >/dev/null 2>&1; then
    record_pass "REG" "$s1_ac5_desc"
else
    record_fail "REG" "$s1_ac5_desc"
fi

# [REG] public-readiness hygiene tests pass
s1_ac6_desc="public-readiness hygiene tests pass"
(cd "$REPO_ROOT" && uv run pytest -q tests/test_public_readiness.py >/dev/null 2>&1)
s1_ac6_rc=$?
if [ "$s1_ac6_rc" -eq 0 ]; then
    record_pass "REG" "$s1_ac6_desc"
else
    record_fail "REG" "$s1_ac6_desc"
fi

# [REG] directory-prefix patterns resolve through the real CLI
S1P22_AC1_DIR="$TMP_BASE/s1p22_ac1"
mkdir -p "$S1P22_AC1_DIR/src/auth" "$S1P22_AC1_DIR/src/billing"
printf 'x = 1\n' > "$S1P22_AC1_DIR/src/auth/a.py"
printf 'y = 2\n' > "$S1P22_AC1_DIR/src/billing/b.py"
run_b79 "$S1P22_AC1_DIR" init --no-git >/dev/null 2>&1
python3 - "$S1P22_AC1_DIR/.brain-79/SCHEMA.md" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1])
t = p.read_text(encoding="utf-8")
t = t.replace("enforcement: strict", "enforcement: balanced", 1)
p.write_text(t, encoding="utf-8", newline="\n")
PY
cat > "$S1P22_AC1_DIR/article.md" <<'EOF'
---
type: feature
summary: auth module governance
status: shipped
version: 1.0.0
applies_to:
  - src/auth/**/*.py
  - src/billing
  - features/*.md
last_updated: 2026-12-16
---

# Auth

## Overview

Auth governance.
EOF
s1p22_ac1_desc="prefix patterns src/auth/**/*.py, src/billing, and features/*.md resolve and lint --strict passes"
if run_b79 "$S1P22_AC1_DIR" write features/auth.md --content-file "$S1P22_AC1_DIR/article.md" >/dev/null 2>&1 \
    && run_b79 "$S1P22_AC1_DIR" lint --strict >/dev/null 2>&1; then
    record_pass "REG" "$s1p22_ac1_desc"
else
    record_fail "REG" "$s1p22_ac1_desc"
fi

# [REG] .cache/ paths are invisible to workspace scans
S1P22_AC2_DIR="$TMP_BASE/s1p22_ac2"
mkdir -p "$S1P22_AC2_DIR/src" "$S1P22_AC2_DIR/.brain-79/.cache"
run_b79 "$S1P22_AC2_DIR" init --no-git >/dev/null 2>&1
mkdir -p "$S1P22_AC2_DIR/.brain-79/.cache"
printf '{}\n' > "$S1P22_AC2_DIR/.brain-79/.cache/content-hashes.json"
printf 'derived\n' > "$S1P22_AC2_DIR/.brain-79/.cache/fts5.sqlite3"
printf '{}\n' > "$S1P22_AC2_DIR/src/x.json"
cat > "$S1P22_AC2_DIR/cache_article.md" <<'EOF'
---
type: feature
summary: cache governance probe
status: shipped
version: 1.0.0
applies_to:
  - ".brain-79/.cache/*.json"
last_updated: 2026-12-16
---

# Cache probe

## Overview

Cache probe.
EOF
cat > "$S1P22_AC2_DIR/json_article.md" <<'EOF'
---
type: feature
summary: json governance
status: shipped
version: 1.0.0
applies_to:
  - "src/**/*.json"
last_updated: 2026-12-16
---

# JSON

## Overview

JSON governance.
EOF
run_b79 "$S1P22_AC2_DIR" write features/cacheprobe.md --content-file "$S1P22_AC2_DIR/cache_article.md" >/dev/null 2>&1
s1p22_cache_rc=$?
s1p22_ac2_desc=".cache/ files stay invisible (cache-pattern write rejected) while src/**/*.json resolves"
if [ "$s1p22_cache_rc" -ne 0 ] \
    && run_b79 "$S1P22_AC2_DIR" write features/json.md --content-file "$S1P22_AC2_DIR/json_article.md" >/dev/null 2>&1; then
    record_pass "REG" "$s1p22_ac2_desc"
else
    record_fail "REG" "$s1p22_ac2_desc"
fi

# [REG] diff-scoped ci-check ignores unrelated pre-existing drift
unset GITHUB_BASE_REF
S2P22_AC3_DIR="$TMP_BASE/s2p22_ac3"
mkdir -p "$S2P22_AC3_DIR/src"
printf 'def login() -> bool:\n    return True\n' > "$S2P22_AC3_DIR/src/auth.py"
printf 'def other() -> int:\n    return 1\n' > "$S2P22_AC3_DIR/src/other.py"
git -C "$S2P22_AC3_DIR" init -q -b main
git -C "$S2P22_AC3_DIR" config user.email "smoke@example.com"
git -C "$S2P22_AC3_DIR" config user.name "Smoke"
run_b79 "$S2P22_AC3_DIR" init --no-git >/dev/null 2>&1
cat > "$S2P22_AC3_DIR/a_article.md" <<'EOF'
---
type: feature
summary: auth module governance
status: shipped
version: 1.0.0
applies_to:
  - src/auth.py
last_updated: 2026-12-16
---

# Auth

## Overview

Auth governance.

[← Back to Index](../INDEX.md)
EOF
cat > "$S2P22_AC3_DIR/u_article.md" <<'EOF'
---
type: feature
summary: umbrella governing auth article
status: shipped
version: 1.0.0
applies_to:
  - ".brain-79/features/a.md"
last_updated: 2026-12-16
---

# Umbrella

## Overview

Umbrella governance.

[← Back to Index](../INDEX.md)
EOF
cat > "$S2P22_AC3_DIR/b_article.md" <<'EOF'
---
type: feature
summary: other module governance
status: shipped
version: 1.0.0
applies_to:
  - src/other.py
last_updated: 2026-12-16
---

# Other

## Overview

Other governance.

[← Back to Index](../INDEX.md)
EOF
run_b79 "$S2P22_AC3_DIR" write features/a.md --content-file "$S2P22_AC3_DIR/a_article.md" >/dev/null 2>&1
run_b79 "$S2P22_AC3_DIR" write features/umbrella.md --content-file "$S2P22_AC3_DIR/u_article.md" >/dev/null 2>&1
run_b79 "$S2P22_AC3_DIR" write features/b.md --content-file "$S2P22_AC3_DIR/b_article.md" >/dev/null 2>&1
printf 'def other() -> int:\n    return 2\n' > "$S2P22_AC3_DIR/src/other.py"
git -C "$S2P22_AC3_DIR" add -A >/dev/null 2>&1
git -C "$S2P22_AC3_DIR" commit -q -m "baseline with unrelated other drift" >/dev/null 2>&1
printf 'def login() -> bool:\n    return False\n' > "$S2P22_AC3_DIR/src/auth.py"
s2p22_ac3_out="$(run_b79 "$S2P22_AC3_DIR" ci-check --enforcement strict --format json 2>/dev/null)"
s2p22_ac3_desc="diff touching only src/auth.py scopes drift to auth article and ignores unrelated features/b.md drift"
if printf '%s' "$s2p22_ac3_out" | python3 -c '
import json, sys
d = json.load(sys.stdin)
paths = [item["article_path"] for item in d["drifted_articles"]]
assert "features/a.md" in paths, paths
assert "features/b.md" not in paths, paths
' >/dev/null 2>&1; then
    record_pass "REG" "$s2p22_ac3_desc"
else
    record_fail "REG" "$s2p22_ac3_desc"
fi

# [REG] clean tree without diff falls back to full-corpus drift (parity-class)
S2P22_AC4_DIR="$TMP_BASE/s2p22_ac4"
mkdir -p "$S2P22_AC4_DIR/src"
printf 'def login() -> bool:\n    return True\n' > "$S2P22_AC4_DIR/src/auth.py"
printf 'def other() -> int:\n    return 1\n' > "$S2P22_AC4_DIR/src/other.py"
git -C "$S2P22_AC4_DIR" init -q -b main
git -C "$S2P22_AC4_DIR" config user.email "smoke@example.com"
git -C "$S2P22_AC4_DIR" config user.name "Smoke"
run_b79 "$S2P22_AC4_DIR" init --no-git >/dev/null 2>&1
run_b79 "$S2P22_AC4_DIR" write features/a.md --content-file "$S2P22_AC3_DIR/a_article.md" >/dev/null 2>&1
run_b79 "$S2P22_AC4_DIR" write features/b.md --content-file "$S2P22_AC3_DIR/b_article.md" >/dev/null 2>&1
printf 'def other() -> int:\n    return 2\n' > "$S2P22_AC4_DIR/src/other.py"
git -C "$S2P22_AC4_DIR" add -A >/dev/null 2>&1
git -C "$S2P22_AC4_DIR" commit -q -m "baseline with other drift" >/dev/null 2>&1
s2p22_ac4_out="$(run_b79 "$S2P22_AC4_DIR" ci-check --enforcement strict --format json 2>/dev/null)"
s2p22_ac4_desc="clean tree with no diff falls back to full-corpus drift and reports features/b.md"
if printf '%s' "$s2p22_ac4_out" | python3 -c '
import json, sys
d = json.load(sys.stdin)
assert d["changed_files"] == [], d["changed_files"]
paths = [item["article_path"] for item in d["drifted_articles"]]
assert "features/b.md" in paths, paths
' >/dev/null 2>&1; then
    record_pass "REG" "$s2p22_ac4_desc"
else
    record_fail "REG" "$s2p22_ac4_desc"
fi

# [REG] lint over 20 articles reports the error fixture exactly (parity-class)
S2P22_AC5_DIR="$TMP_BASE/s2p22_ac5"
mkdir -p "$S2P22_AC5_DIR/src" "$S2P22_AC5_DIR/.brain-79/features"
printf 'def login() -> bool:\n    return True\n' > "$S2P22_AC5_DIR/src/auth.py"
run_b79 "$S2P22_AC5_DIR" init --no-git >/dev/null 2>&1
mkdir -p "$S2P22_AC5_DIR/.brain-79/features"
s2p22_i=1
while [ "$s2p22_i" -le 20 ]; do
    s2p22_num=$(printf "%02d" "$s2p22_i")
    cat > "$S2P22_AC5_DIR/.brain-79/features/f${s2p22_num}.md" <<EOF
---
type: feature
summary: snapshot smoke feature ${s2p22_i}
status: shipped
version: 1.0.0
applies_to:
  - src/auth.py
last_updated: 2026-12-16
---

# Feature ${s2p22_i}

## Overview

Snapshot smoke article ${s2p22_i}.

[← Back to Index](../INDEX.md)
EOF
    s2p22_i=$((s2p22_i + 1))
done
printf '# Bad article\n\nNo frontmatter here.\n' > "$S2P22_AC5_DIR/.brain-79/features/bad.md"
run_b79 "$S2P22_AC5_DIR" navigate --regenerate --rebuild >/dev/null 2>&1
s2p22_ac5_out="$(run_b79 "$S2P22_AC5_DIR" lint --strict --format json 2>/dev/null)"
s2p22_ac5_rc=$?
s2p22_ac5_desc="lint --strict over 20 articles exits 1 with frontmatter_missing error for features/bad.md"
if [ "$s2p22_ac5_rc" -eq 1 ] \
    && printf '%s' "$s2p22_ac5_out" | python3 -c '
import json, sys
d = json.load(sys.stdin)
assert any(i["rule"] == "frontmatter_missing" and i["path"] == "features/bad.md" and i["severity"] == "error" for i in d["issues"]), d["issues"]
' >/dev/null 2>&1; then
    record_pass "REG" "$s2p22_ac5_desc"
else
    record_fail "REG" "$s2p22_ac5_desc"
fi

# [REG] OID cache, timeouts, bounded caches (shared fixture)
s3p22_setup() {
    local dir="$1"
    mkdir -p "$dir/src"
    printf 'def login() -> bool:\n    return True\n' > "$dir/src/auth.py"
    git -C "$dir" init -q -b main
    git -C "$dir" config user.email "smoke@example.com"
    git -C "$dir" config user.name "Smoke"
    run_b79 "$dir" init --no-git >/dev/null 2>&1
    cat > "$dir/auth_article.md" <<'EOF'
---
type: feature
summary: auth module governance
status: shipped
version: 1.0.0
applies_to:
  - src/auth.py
last_updated: 2026-12-16
---

# Auth

## Overview

Auth governance.

[← Back to Index](../INDEX.md)
EOF
    run_b79 "$dir" write features/auth.md --content-file "$dir/auth_article.md" >/dev/null 2>&1
    rm -f "$dir/.brain-79/product/overview.md" "$dir/.brain-79/architecture/overview.md"
    run_b79 "$dir" navigate --regenerate --rebuild >/dev/null 2>&1
    git -C "$dir" add -A >/dev/null 2>&1
    git -C "$dir" commit -q -m "s3 fixture" >/dev/null 2>&1
}

s3p22_payload() {
    local dir="$1"
    local suffix="$2"
    python3 - "$dir" "$suffix" <<'PYEOF'
import json, sys
from pathlib import Path
d = Path(sys.argv[1])
content = (d / "auth_article.md").read_text(encoding="utf-8").replace(
    "Auth governance.", f"Auth governance {sys.argv[2]}."
)
(d / "payload.json").write_text(
    json.dumps({"writes": [{"path": "features/auth.md", "content": content}]}),
    encoding="utf-8",
)
PYEOF
}

# [REG] OID cache populated by commit; dirty edit bypasses it (REF-failing)
S3P22_AC6_DIR="$TMP_BASE/s3p22_ac6"
s3p22_setup "$S3P22_AC6_DIR"
s3p22_payload "$S3P22_AC6_DIR" "revised"
run_b79 "$S3P22_AC6_DIR" session-commit --file "$S3P22_AC6_DIR/payload.json" >/dev/null 2>&1
printf 'def login() -> bool:\n    return False\n' > "$S3P22_AC6_DIR/src/auth.py"
s3p22_ac6_out="$(run_b79 "$S3P22_AC6_DIR" ci-check --enforcement strict --format json 2>/dev/null)"
s3p22_ac6_desc="session-commit populates OID cache for src/auth.py and a later dirty edit still reports features/auth.md drift"
if [ -f "$S3P22_AC6_DIR/.brain-79/.cache/content-hashes.json" ] \
    && printf '%s' "$s3p22_ac6_out" | python3 -c '
import json, sys
d = json.load(sys.stdin)
paths = [item["article_path"] for item in d["drifted_articles"]]
assert "features/auth.md" in paths, paths
' >/dev/null 2>&1; then
    record_pass "REG" "$s3p22_ac6_desc"
else
    record_fail "REG" "$s3p22_ac6_desc"
fi

# [REG] pinned cache format; drift.lock digest equals independent hash (REF-failing)
S3P22_AC7_DIR="$TMP_BASE/s3p22_ac7"
s3p22_setup "$S3P22_AC7_DIR"
s3p22_payload "$S3P22_AC7_DIR" "revised"
run_b79 "$S3P22_AC7_DIR" session-commit --file "$S3P22_AC7_DIR/payload.json" >/dev/null 2>&1
s3p22_ac7_desc="content-hashes.json is pinned v1 (sorted keys, sha256 digests) and drift.lock carries the same auth digest"
if python3 - "$S3P22_AC7_DIR" <<'PYEOF' >/dev/null 2>&1
import hashlib, json, re, subprocess, sys
from pathlib import Path
d = Path(sys.argv[1])
raw = (d / ".brain-79" / ".cache" / "content-hashes.json").read_text(encoding="utf-8")
assert raw.endswith("\n") and not raw.endswith("\n\n") and "\r" not in raw
cache = json.loads(raw)
assert list(cache.keys()) == sorted(cache.keys())
assert cache["version"] == 1
oid = subprocess.run(["git", "ls-files", "-s", "--", "src/auth.py"], cwd=d, check=True, capture_output=True, text=True).stdout.split()[1]
assert oid in cache["entries"]
assert re.fullmatch(r"sha256:[0-9a-f]{16}", cache["entries"][oid])
data = (d / "src" / "auth.py").read_bytes()
if data.startswith(b"\xef\xbb\xbf"):
    data = data[3:]
digest = "sha256:" + hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()[:16]
assert cache["entries"][oid] == digest
assert digest in (d / ".brain-79" / "drift.lock").read_text(encoding="utf-8")
PYEOF
then
    record_pass "REG" "$s3p22_ac7_desc"
else
    record_fail "REG" "$s3p22_ac7_desc"
fi

# [REG] corrupt cache is repaired by the next session-commit (REF-failing)
S3P22_AC8_DIR="$TMP_BASE/s3p22_ac8"
s3p22_setup "$S3P22_AC8_DIR"
s3p22_payload "$S3P22_AC8_DIR" "revised"
run_b79 "$S3P22_AC8_DIR" session-commit --file "$S3P22_AC8_DIR/payload.json" >/dev/null 2>&1
printf '{corrupt json' > "$S3P22_AC8_DIR/.brain-79/.cache/content-hashes.json"
run_b79 "$S3P22_AC8_DIR" lint --strict >/dev/null 2>&1
s3p22_ac8_lint_rc=$?
s3p22_payload "$S3P22_AC8_DIR" "revised again"
run_b79 "$S3P22_AC8_DIR" session-commit --file "$S3P22_AC8_DIR/payload.json" >/dev/null 2>&1
s3p22_ac8_desc="corrupt content-hashes.json does not crash lint and is replaced with valid v1 by session-commit"
if [ "$s3p22_ac8_lint_rc" -le 1 ] \
    && python3 -c '
import json, sys
from pathlib import Path
d = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
assert d["version"] == 1 and d["entries"], d
' "$S3P22_AC8_DIR/.brain-79/.cache/content-hashes.json" >/dev/null 2>&1; then
    record_pass "REG" "$s3p22_ac8_desc"
else
    record_fail "REG" "$s3p22_ac8_desc"
fi

# [REG] read-only surfaces never write caches; unwritable cache warns (REF-failing half)
S3P22_AC9_DIR="$TMP_BASE/s3p22_ac9"
s3p22_setup "$S3P22_AC9_DIR"
run_b79 "$S3P22_AC9_DIR" lint --strict >/dev/null 2>&1
run_b79 "$S3P22_AC9_DIR" orient >/dev/null 2>&1
run_b79 "$S3P22_AC9_DIR" ci-check --enforcement strict >/dev/null 2>&1
S3P22_AC9_DIR2="$TMP_BASE/s3p22_ac9b"
s3p22_setup "$S3P22_AC9_DIR2"
printf 'not a directory' > "$S3P22_AC9_DIR2/.brain-79/.cache"
s3p22_payload "$S3P22_AC9_DIR2" "revised"
s3p22_ac9_out="$(run_b79 "$S3P22_AC9_DIR2" session-commit --file "$S3P22_AC9_DIR2/payload.json" 2>/dev/null)"
s3p22_ac9_rc=$?
s3p22_ac9_desc="lint/orient/ci-check create no .cache (parity half); commit with .cache as file warns content-hash cache not persisted and exits 0"
if [ ! -e "$S3P22_AC9_DIR/.brain-79/.cache" ] && [ "$s3p22_ac9_rc" -eq 0 ] \
    && printf '%s' "$s3p22_ac9_out" | grep -q "content-hash cache not persisted"; then
    record_pass "REG" "$s3p22_ac9_desc"
else
    record_fail "REG" "$s3p22_ac9_desc"
fi

# [REG] writes commit vehicle creates no handoff artifact (converted SPEC-202612 S1/C-2; was code_digest parity)
S3P22_AC10_DIR="$TMP_BASE/s3p22_ac10"
s3p22_setup "$S3P22_AC10_DIR"
python3 - "$S3P22_AC10_DIR" <<'PYEOF'
import json, sys
from pathlib import Path
d = Path(sys.argv[1])
content = (d / "auth_article.md").read_text(encoding="utf-8")
payload = {
    "writes": [{"path": "features/auth.md", "content": content.replace("Auth governance.", "Auth governance noted.")}],
    "session_summary": "smoke writes commit",
}
(d / "payload.json").write_text(json.dumps(payload), encoding="utf-8")
PYEOF
run_b79 "$S3P22_AC10_DIR" session-commit --file "$S3P22_AC10_DIR/payload.json" >/dev/null 2>&1
s3p22_ac10_desc="writes commit applies the article update and creates no handoff artifact (converted SPEC-202612 S1/C-2)"
if grep -q "Auth governance noted." "$S3P22_AC10_DIR/.brain-79/features/auth.md" 2>/dev/null \
    && [ -z "$(find "$S3P22_AC10_DIR/.brain-79/handoffs" -name '*.md' -print -quit 2>/dev/null)" ]; then
    record_pass "REG" "$s3p22_ac10_desc"
else
    record_fail "REG" "$s3p22_ac10_desc"
fi

# [REG] slow git ls-files surfaces the pinned 2.0s degraded reason in orient (REF-failing)
S3P22_AC11_DIR="$TMP_BASE/s3p22_ac11"
s3p22_setup "$S3P22_AC11_DIR"
S3P22_SHIM_DIR="$TMP_BASE/s3p22_shim"
mkdir -p "$S3P22_SHIM_DIR"
S3P22_REAL_GIT="$(command -v git)"
cat > "$S3P22_SHIM_DIR/git" <<EOF
#!/usr/bin/env bash
for a in "\$@"; do
    if [ "\$a" = "ls-files" ]; then sleep 3; break; fi
done
exec "$S3P22_REAL_GIT" "\$@"
EOF
chmod +x "$S3P22_SHIM_DIR/git"
s3p22_ac11_out="$(cd "$S3P22_AC11_DIR" && PATH="$S3P22_SHIM_DIR:$PATH" uv run --project "$REPO_ROOT" brain79 orient 2>/dev/null)"
s3p22_ac11_rc=$?
s3p22_ac11_desc="orient with ls-files slower than 2.0s prints the pinned degraded reason and exits 0"
if [ "$s3p22_ac11_rc" -eq 0 ] && printf '%s' "$s3p22_ac11_out" | grep -q "git ls-files timed out after 2.0s"; then
    record_pass "REG" "$s3p22_ac11_desc"
else
    record_fail "REG" "$s3p22_ac11_desc"
fi

# [REG] repeated orient runs are stable (parity-class; FIFO bounds are unit evidence)
S3P22_AC12_DIR="$TMP_BASE/s3p22_ac12"
s3p22_setup "$S3P22_AC12_DIR"
s3p22_ac12_out1="$(run_b79 "$S3P22_AC12_DIR" orient 2>/dev/null)"
s3p22_ac12_rc1=$?
s3p22_ac12_out2="$(run_b79 "$S3P22_AC12_DIR" orient 2>/dev/null)"
s3p22_ac12_rc2=$?
s3p22_ac12_desc="two consecutive orient runs exit 0 with identical output (in-process caches stay bounded and invisible across processes)"
if [ "$s3p22_ac12_rc1" -eq 0 ] && [ "$s3p22_ac12_rc2" -eq 0 ] && [ "$s3p22_ac12_out1" = "$s3p22_ac12_out2" ]; then
    record_pass "REG" "$s3p22_ac12_desc"
else
    record_fail "REG" "$s3p22_ac12_desc"
fi

# [REG] FTS5 BM25 Signal 2, fallback refresh, exclusions (shared fixture)
s4p22_setup() {
    local dir="$1"
    mkdir -p "$dir/src"
    printf 'def login() -> bool:\n    return True\n' > "$dir/src/auth.py"
    git -C "$dir" init -q -b main
    git -C "$dir" config user.email "smoke@example.com"
    git -C "$dir" config user.name "Smoke"
    run_b79 "$dir" init --no-git >/dev/null 2>&1
    cat > "$dir/auth_article.md" <<'EOF'
---
type: feature
summary: auth module governance
status: shipped
version: 1.0.0
applies_to:
  - src/auth.py
last_updated: 2026-12-16
---

# Auth

## Overview

Auth governance for the authentication module.

[← Back to Index](../INDEX.md)
EOF
    cat > "$dir/title_article.md" <<'EOF'
---
type: topic
summary: small marsupial notes
status: active
last_updated: 2026-12-16
---

# Quokka quokka quokka

## Overview

A short note about quokka behavior and habitat.

[← Back to Index](../INDEX.md)
EOF
    cat > "$dir/body_article.md" <<'EOF'
---
type: topic
summary: field observation log
status: active
last_updated: 2026-12-16
---

# Marsupial field notes

## Overview

quokka quokka quokka quokka quokka quokka quokka quokka quokka quokka quokka quokka marsupial observations.

[← Back to Index](../INDEX.md)
EOF
    run_b79 "$dir" write features/auth.md --content-file "$dir/auth_article.md" >/dev/null 2>&1
    run_b79 "$dir" write topics/quokka-title.md --content-file "$dir/title_article.md" >/dev/null 2>&1
    run_b79 "$dir" write topics/quokka-body.md --content-file "$dir/body_article.md" >/dev/null 2>&1
    rm -f "$dir/.brain-79/product/overview.md" "$dir/.brain-79/architecture/overview.md"
    run_b79 "$dir" navigate --regenerate --rebuild >/dev/null 2>&1
    git -C "$dir" add -A >/dev/null 2>&1
    git -C "$dir" commit -q -m "s4 fixture" >/dev/null 2>&1
}

s4p22_payload() {
    local dir="$1"
    local suffix="$2"
    python3 - "$dir" "$suffix" <<'PYEOF'
import json, sys
from pathlib import Path
d = Path(sys.argv[1])
content = (d / "auth_article.md").read_text(encoding="utf-8").replace(
    "Auth governance for the authentication module.", f"Auth governance {sys.argv[2]} for the authentication module."
)
(d / "payload.json").write_text(
    json.dumps({"writes": [{"path": "features/auth.md", "content": content}]}),
    encoding="utf-8",
)
PYEOF
}

# [REG] session-commit builds FTS5; context keeps Signal 1 first (REF-failing)
S4P22_AC13_DIR="$TMP_BASE/s4p22_ac13"
s4p22_setup "$S4P22_AC13_DIR"
s4p22_payload "$S4P22_AC13_DIR" "revised"
run_b79 "$S4P22_AC13_DIR" session-commit --file "$S4P22_AC13_DIR/payload.json" >/dev/null 2>&1
s4p22_ac13_out="$(run_b79 "$S4P22_AC13_DIR" context "quokka handling" --top-n 4 --paths src/auth.py 2>/dev/null)"
s4p22_ac13_rc=$?
s4p22_ac13_desc="session-commit builds .cache/fts5.sqlite3 and context ranks the applies_to path article first over keyword-only articles"
if [ -f "$S4P22_AC13_DIR/.brain-79/.cache/fts5.sqlite3" ] && [ "$s4p22_ac13_rc" -eq 0 ] \
    && printf '%s' "$s4p22_ac13_out" | grep -q "1\. \`features/auth.md\`"; then
    record_pass "REG" "$s4p22_ac13_desc"
else
    record_fail "REG" "$s4p22_ac13_desc"
fi

# [REG] corrupt index falls back read-only; session-commit repairs it (REF-failing)
S4P22_AC14_DIR="$TMP_BASE/s4p22_ac14"
s4p22_setup "$S4P22_AC14_DIR"
s4p22_payload "$S4P22_AC14_DIR" "revised"
run_b79 "$S4P22_AC14_DIR" session-commit --file "$S4P22_AC14_DIR/payload.json" >/dev/null 2>&1
printf 'garbage not sqlite' > "$S4P22_AC14_DIR/.brain-79/.cache/fts5.sqlite3"
s4p22_ac14_out="$(run_b79 "$S4P22_AC14_DIR" context "quokka handling" --top-n 4 2>/dev/null)"
s4p22_ac14_rc=$?
s4p22_payload "$S4P22_AC14_DIR" "refreshed"
run_b79 "$S4P22_AC14_DIR" session-commit --file "$S4P22_AC14_DIR/payload.json" >/dev/null 2>&1
s4p22_ac14_desc="context over a corrupt fts5 index still ranks via fallback and exits 0; the next session-commit rebuilds a valid v1 index"
if [ "$s4p22_ac14_rc" -eq 0 ] && printf '%s' "$s4p22_ac14_out" | grep -q "topics/quokka-" \
    && python3 - "$S4P22_AC14_DIR/.brain-79/.cache/fts5.sqlite3" <<'PYEOF' >/dev/null 2>&1
import sqlite3, sys
from pathlib import Path
db = Path(sys.argv[1])
conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
ver = conn.execute("SELECT value FROM meta WHERE key = 'index_version'").fetchone()
assert ver is not None and ver[0] == "1", ver
rows = conn.execute("SELECT path FROM articles WHERE articles MATCH '\"quokka\"'").fetchall()
assert rows, rows
PYEOF
then
    record_pass "REG" "$s4p22_ac14_desc"
else
    record_fail "REG" "$s4p22_ac14_desc"
fi

# [REG] inactive/SCHEMA/index articles excluded from the FTS5 index (REF-failing)
S4P22_AC15_DIR="$TMP_BASE/s4p22_ac15"
s4p22_setup "$S4P22_AC15_DIR"
cat > "$S4P22_AC15_DIR/.brain-79/features/old.md" <<'EOF'
---
type: feature
summary: retired governance
status: deprecated
version: 1.0.0
applies_to:
  - src/auth.py
last_updated: 2026-12-16
---

# Old

## Overview

Deprecated article mentioning zqxwvplugh repeatedly.

[← Back to Index](../INDEX.md)
EOF
printf '\nSchema body mentioning zqxwvplugh.\n' >> "$S4P22_AC15_DIR/.brain-79/SCHEMA.md"
cat > "$S4P22_AC15_DIR/.brain-79/topics/INDEX.md" <<'EOF'
# Topics index

Index mentioning zqxwvplugh.
EOF
cat >> "$S4P22_AC15_DIR/.brain-79/features/auth.md" <<'EOF'

Active body mentioning zqxwvplugh once.
EOF
git -C "$S4P22_AC15_DIR" add -A >/dev/null 2>&1
git -C "$S4P22_AC15_DIR" commit -q -m "s4 ac15 fixture" >/dev/null 2>&1
python3 - "$S4P22_AC15_DIR" <<'PYEOF'
import json, sys
from pathlib import Path
d = Path(sys.argv[1])
payload = {
    "session_summary": "smoke fts5 build",
}
(d / "payload.json").write_text(json.dumps(payload), encoding="utf-8")
PYEOF
run_b79 "$S4P22_AC15_DIR" session-commit --file "$S4P22_AC15_DIR/payload.json" >/dev/null 2>&1
s4p22_ac15_desc="fts5 index excludes the deprecated article, SCHEMA.md, and topics/INDEX.md while indexing the active article"
if python3 - "$S4P22_AC15_DIR/.brain-79/.cache/fts5.sqlite3" <<'PYEOF' >/dev/null 2>&1
import sqlite3, sys
from pathlib import Path
db = Path(sys.argv[1])
conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
paths = [r[0] for r in conn.execute("SELECT path FROM articles WHERE articles MATCH '\"zqxwvplugh\"'").fetchall()]
assert paths == ["features/auth.md"], paths
all_paths = [r[0] for r in conn.execute("SELECT path FROM articles").fetchall()]
for excluded in ("features/old.md", "SCHEMA.md", "topics/INDEX.md"):
    assert excluded not in all_paths, all_paths
PYEOF
then
    record_pass "REG" "$s4p22_ac15_desc"
else
    record_fail "REG" "$s4p22_ac15_desc"
fi

# [REG] recorded phase22-scale gating block: latency budgets PASS (REF-failing)
s5p22_ac16_desc="phase22-scale evaluation phase22_gating records all R-6.1..R-6.4 latency budgets PASS"
if python3 - "$REPO_ROOT/phase22-scale/results.json" <<'PYEOF' >/dev/null 2>&1
import json, sys
from pathlib import Path
d = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
gating = d["evaluation"]["phase22_gating"]
budgets = gating["budgets"]
assert len(budgets) == 16, budgets
latency = [b for b in budgets if b["r_id"] in {"R-6.1", "R-6.2", "R-6.3", "R-6.4"}]
assert len(latency) == 6, latency
for b in latency:
    assert b["status"] == "PASS", b
    assert b["observed"] <= b["budget"], b
PYEOF
then
    record_pass "REG" "$s5p22_ac16_desc"
else
    record_fail "REG" "$s5p22_ac16_desc"
fi

# [REG] recorded gating block: RSS/soak budgets PASS, concurrency NON_GATING (REF-failing)
s5p22_ac17_desc="phase22-scale R-6.5..R-6.8 RSS/soak budgets PASS and M/L concurrency verdicts are NON_GATING"
if python3 - "$REPO_ROOT/phase22-scale/results.json" <<'PYEOF' >/dev/null 2>&1
import json, sys
from pathlib import Path
d = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
evaluation = d["evaluation"]
assert len(evaluation["phase22_gating"]["budgets"]) == 16, evaluation["phase22_gating"]
rss = [b for b in evaluation["phase22_gating"]["budgets"] if b["r_id"] in {"R-6.5", "R-6.6", "R-6.7", "R-6.8"}]
assert len(rss) == 4, rss
for b in rss:
    assert b["status"] == "PASS", b
    assert b["observed"] <= b["budget"], b
for tier in ("M", "L"):
    for metric in ("throughput_pr_per_h", "unresolved_index_or_lock_conflicts", "silent_drift_articles", "re_verified_share"):
        assert evaluation["verdicts"][tier][metric]["status"] == "NON_GATING", (tier, metric)
PYEOF
then
    record_pass "REG" "$s5p22_ac17_desc"
else
    record_fail "REG" "$s5p22_ac17_desc"
fi

# [REG] recorded gating block: silent degradations 0 and recall gates PASS (REF-failing)
s5p22_ac18_desc="phase22-scale R-6.9..R-6.11 silent_degradations=0 and recall budgets PASS"
if python3 - "$REPO_ROOT/phase22-scale/results.json" <<'PYEOF' >/dev/null 2>&1
import json, sys
from pathlib import Path
d = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
gating = d["evaluation"]["phase22_gating"]
assert gating["passed"] is True, gating
tail = [b for b in gating["budgets"] if b["r_id"] in {"R-6.9", "R-6.10", "R-6.11"}]
assert len(tail) == 6, tail
for b in tail:
    assert b["status"] == "PASS", b
silent = [b for b in tail if b["r_id"] == "R-6.9"]
assert all(b["observed"] == 0 for b in silent), silent
PYEOF
then
    record_pass "REG" "$s5p22_ac18_desc"
else
    record_fail "REG" "$s5p22_ac18_desc"
fi

# [REG] CLI cache ops leave tracked tree clean (parity-class: PASS at REF by construction, R-6.12 behavior landed in S3/S4; the S5 delta is gating/evidence, not AC-19 behavior)
S5P22_AC19_DIR="$TMP_BASE/s5p22_ac19"
s3p22_setup "$S5P22_AC19_DIR"
python3 - "$S5P22_AC19_DIR" <<'PYEOF'
import json, sys
from pathlib import Path
d = Path(sys.argv[1])
payload = {
    "session_summary": "smoke cache clean-tree check",
}
(d / "payload.json").write_text(json.dumps(payload), encoding="utf-8")
PYEOF
run_b79 "$S5P22_AC19_DIR" session-commit --file "$S5P22_AC19_DIR/payload.json" >/dev/null 2>&1
s5p22_ac19_tracked="$(git -C "$S5P22_AC19_DIR" status --porcelain --untracked-files=no)"
s5p22_ac19_desc="session-commit populates both caches and git status --porcelain --untracked-files=no stays empty"
if [ -f "$S5P22_AC19_DIR/.brain-79/.cache/content-hashes.json" ] \
    && [ -f "$S5P22_AC19_DIR/.brain-79/.cache/fts5.sqlite3" ] \
    && [ -z "$s5p22_ac19_tracked" ]; then
    record_pass "REG" "$s5p22_ac19_desc"
else
    record_fail "REG" "$s5p22_ac19_desc"
fi


# [REG] orient surfaces no handoff section on a legacy wiki
S1_AC1_DIR="$TMP_BASE/s1_ac1"
mkdir -p "$S1_AC1_DIR"
run_b79 "$S1_AC1_DIR" init --no-git >/dev/null 2>&1
# fix-s2-c1/F-3: build a true legacy v3 fixture (fresh v4 init creates no
# handoffs/ dir; the stale file and the v3 schema row must both be planted).
mkdir -p "$S1_AC1_DIR/.brain-79/handoffs"
python3 - "$S1_AC1_DIR" <<'PYEOF'
import sys
from pathlib import Path
s = Path(sys.argv[1]) / ".brain-79" / "SCHEMA.md"
t = s.read_text(encoding="utf-8")
t = t.replace("schema_version: 4", "schema_version: 3\nhandoff_layout: scoped", 1)
s.write_text(t, encoding="utf-8")
PYEOF
printf '%s\n' '---' 'type: handoff' 'summary: Foreign stale handoff' 'session_type: feature' 'previous_ref: none' 'last_updated: 2026-01-01' '---' '' '# Stale' '' 'FOREIGN-STALE-HANDOFF-TOKEN-9f3 boot instruction.' > "$S1_AC1_DIR/.brain-79/handoffs/stale-foreign.md"
s1_ac1_out="$(run_b79 "$S1_AC1_DIR" orient 2>/dev/null)"
s1_ac1_rc=$?
s1_ac1_desc="orient output contains no handoff section, body, or pointer on a legacy wiki and keeps the legacy handoffs schema row"
if [ "$s1_ac1_rc" -eq 0 ] \
    && ! printf '%s' "$s1_ac1_out" | grep -q "FOREIGN-STALE-HANDOFF-TOKEN-9f3" \
    && ! printf '%s' "$s1_ac1_out" | grep -q "Active handoff state" \
    && ! printf '%s' "$s1_ac1_out" | grep -q "stale-foreign" \
    && printf '%s' "$s1_ac1_out" | grep -q '`handoffs/`'; then
    record_pass "REG" "$s1_ac1_desc"
else
    record_fail "REG" "$s1_ac1_desc"
fi

# [REG] session-commit rejects a top-level handoff key before writing
S1_AC2_DIR="$TMP_BASE/s1_ac2"
mkdir -p "$S1_AC2_DIR"
run_b79 "$S1_AC2_DIR" init --no-git >/dev/null 2>&1
printf '%s' '{"session_summary":"ac2 check","handoff":{"session_type":"feature","summary":"x","completed_work":["a"],"pending_work":[],"boot_instruction":"b"}}' > "$S1_AC2_DIR/payload.json"
run_b79 "$S1_AC2_DIR" session-commit --file "$S1_AC2_DIR/payload.json" >/dev/null 2>"$S1_AC2_DIR/err.txt"
s1_ac2_rc=$?
s1_ac2_desc="session-commit with a top-level handoff key exits 2 naming handoff and writes no raw session"
if [ "$s1_ac2_rc" -eq 2 ] \
    && grep -qi "handoff" "$S1_AC2_DIR/err.txt" \
    && [ -z "$(find "$S1_AC2_DIR/.brain-79/_raw/sessions" -name '*.md' -print -quit 2>/dev/null)" ]; then
    record_pass "REG" "$s1_ac2_desc"
else
    record_fail "REG" "$s1_ac2_desc"
fi

# [REG] handoff CLI subcommands are unknown and absent from help
S1_AC3_DIR="$TMP_BASE/s1_ac3"
mkdir -p "$S1_AC3_DIR"
run_b79 "$S1_AC3_DIR" --help >"$S1_AC3_DIR/help.txt" 2>/dev/null
s1_ac3_help_rc=$?
run_b79 "$S1_AC3_DIR" handoff-write >/dev/null 2>&1
s1_ac3_rc=$?
run_b79 "$S1_AC3_DIR" handoff-read >/dev/null 2>&1
s1_ac3_rc2=$?
run_b79 "$S1_AC3_DIR" handoff-purge >/dev/null 2>&1
s1_ac3_rc3=$?
s1_ac3_desc="handoff-write, handoff-read, and handoff-purge exit 2 as unknown commands and appear nowhere in --help"
if [ "$s1_ac3_help_rc" -eq 0 ] \
    && ! grep -q "handoff-write" "$S1_AC3_DIR/help.txt" \
    && ! grep -q "handoff-read" "$S1_AC3_DIR/help.txt" \
    && ! grep -q "handoff-purge" "$S1_AC3_DIR/help.txt" \
    && [ "$s1_ac3_rc" -eq 2 ] && [ "$s1_ac3_rc2" -eq 2 ] && [ "$s1_ac3_rc3" -eq 2 ]; then
    record_pass "REG" "$s1_ac3_desc"
else
    record_fail "REG" "$s1_ac3_desc"
fi

# [REG] commit validation rejections unchanged minus the handoff pass
S1_AC12_DIR="$TMP_BASE/s1_ac12"
mkdir -p "$S1_AC12_DIR"
run_b79 "$S1_AC12_DIR" init --no-git >/dev/null 2>&1
python3 - "$S1_AC12_DIR" <<'PYEOF'
import json, sys
from pathlib import Path
d = Path(sys.argv[1])
bad = "---\ntype: feature\nstatus: invalid_status_value\nversion: 1.0.0\n---\n\n# Broken Feature\n"
(d / "bad.json").write_text(json.dumps({"session_summary": "ac12 check", "writes": [{"path": "features/broken.md", "content": bad}]}), encoding="utf-8")
(d / "bad_handoff.json").write_text(json.dumps({"session_summary": "ac12 check", "writes": [{"path": "features/broken.md", "content": bad}], "handoff": {"session_type": "feature", "summary": "x", "completed_work": ["a"], "pending_work": [], "boot_instruction": "b"}}), encoding="utf-8")
PYEOF
run_b79 "$S1_AC12_DIR" session-commit --file "$S1_AC12_DIR/bad.json" >/dev/null 2>&1
s1_ac12_rc=$?
run_b79 "$S1_AC12_DIR" session-commit --file "$S1_AC12_DIR/bad_handoff.json" >/dev/null 2>&1
s1_ac12_rc2=$?
s1_ac12_desc="invalid write still rejects nonzero with no file written, and the same payload with a handoff key exits 2 first"
if [ "$s1_ac12_rc" -ne 0 ] && [ "$s1_ac12_rc2" -eq 2 ] \
    && [ ! -f "$S1_AC12_DIR/.brain-79/features/broken.md" ]; then
    record_pass "REG" "$s1_ac12_desc"
else
    record_fail "REG" "$s1_ac12_desc"
fi

# [REG] orient inline budget stays 64000 chars via stats surface
S1_AC15_DIR="$TMP_BASE/s1_ac15"
mkdir -p "$S1_AC15_DIR"
run_b79 "$S1_AC15_DIR" init --no-git >/dev/null 2>&1
s1_ac15_desc="stats reports orient_budget_chars 64000 on a fresh wiki"
if run_b79 "$S1_AC15_DIR" stats --format json >"$S1_AC15_DIR/stats.json" 2>/dev/null \
    && python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["context_budget"]["orient_budget_chars"] == 64000' "$S1_AC15_DIR/stats.json"; then
    record_pass "REG" "$s1_ac15_desc"
else
    record_fail "REG" "$s1_ac15_desc"
fi

# [REG] MCP session_commit schema declares no handoff parameter (stdio tools/list)
S1_AC16_DIR="$TMP_BASE/s1_ac16"
mkdir -p "$S1_AC16_DIR"
run_b79 "$S1_AC16_DIR" init --no-git >/dev/null 2>&1
s1_ac16_desc="MCP tools/list schema for brain79_session_commit declares no handoff property"
if python3 - "$REPO_ROOT" "$S1_AC16_DIR" <<'PYEOF' >/dev/null 2>&1
import json, subprocess, sys
repo, workdir = sys.argv[1], sys.argv[2]
proc = subprocess.Popen(["uv", "run", "--project", repo, "brain79"], cwd=workdir, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
def send(obj):
    proc.stdin.write(json.dumps(obj) + "\n")
    proc.stdin.flush()
try:
    send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "smoke", "version": "0"}}})
    send({"jsonrpc": "2.0", "method": "notifications/initialized"})
    send({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    props = None
    while True:
        line = proc.stdout.readline()
        if not line:
            break
        try:
            msg = json.loads(line)
        except Exception:
            continue
        if msg.get("id") == 2:
            tool = next(x for x in msg["result"]["tools"] if x["name"] == "brain79_session_commit")
            props = tool["inputSchema"]["properties"]
            break
    assert props is not None and "handoff" not in props, props
finally:
    proc.terminate()
PYEOF
then
    record_pass "REG" "$s1_ac16_desc"
else
    record_fail "REG" "$s1_ac16_desc"
fi

# [REG] empty-session error text omits handoff
S1_AC17_DIR="$TMP_BASE/s1_ac17"
mkdir -p "$S1_AC17_DIR"
run_b79 "$S1_AC17_DIR" init --no-git >/dev/null 2>&1
printf '%s' '{}' > "$S1_AC17_DIR/payload.json"
run_b79 "$S1_AC17_DIR" session-commit --file "$S1_AC17_DIR/payload.json" >"$S1_AC17_DIR/out.txt" 2>&1
s1_ac17_rc=$?
s1_ac17_desc="empty session-commit payload fails nonzero with an error that does not mention handoff"
if [ "$s1_ac17_rc" -ne 0 ] && ! grep -qi "handoff" "$S1_AC17_DIR/out.txt"; then
    record_pass "REG" "$s1_ac17_desc"
else
    record_fail "REG" "$s1_ac17_desc"
fi

# [REG] fresh init/bootstrap wikis born at schema v4 without handoffs/
S2_AC4_DIR="$TMP_BASE/s2_ac4"
mkdir -p "$S2_AC4_DIR"
run_b79 "$S2_AC4_DIR" init --no-git >/dev/null 2>&1
s2_ac4_ok=1
[ ! -d "$S2_AC4_DIR/.brain-79/handoffs" ] || s2_ac4_ok=0
grep -q "^schema_version: 4$" "$S2_AC4_DIR/.brain-79/SCHEMA.md" || s2_ac4_ok=0
! grep -q "handoff_layout" "$S2_AC4_DIR/.brain-79/SCHEMA.md" || s2_ac4_ok=0
run_b79 "$S2_AC4_DIR" bootstrap --force >/dev/null 2>&1 || s2_ac4_ok=0
[ ! -d "$S2_AC4_DIR/.brain-79/handoffs" ] || s2_ac4_ok=0
mkdir -p "$S2_AC4_DIR/general"
run_b79 "$S2_AC4_DIR/general" init --no-git --profile general >/dev/null 2>&1 || s2_ac4_ok=0
[ ! -d "$S2_AC4_DIR/general/.brain-79/handoffs" ] || s2_ac4_ok=0
grep -q "^schema_version: 4$" "$S2_AC4_DIR/general/.brain-79/SCHEMA.md" || s2_ac4_ok=0
s2_ac4_desc="fresh software and general init (plus bootstrap) create no handoffs/ directory and declare schema_version 4 without handoff_layout"
if [ "$s2_ac4_ok" -eq 1 ]; then
    record_pass "REG" "$s2_ac4_desc"
else
    record_fail "REG" "$s2_ac4_desc"
fi

# [REG] templates, version constant, and gitattributes carry no handoff element
s2_ac13_desc="SCHEMA templates declare v4 with no handoff text, CURRENT_SCHEMA_VERSION is 4, and fresh .gitattributes has no handoffs rule"
if grep -q "^schema_version: 4$" "$REPO_ROOT/src/brain79/templates/SCHEMA.md" \
    && grep -q "^schema_version: 4$" "$REPO_ROOT/src/brain79/templates/SCHEMA_GENERAL.md" \
    && ! grep -qi "handoff" "$REPO_ROOT/src/brain79/templates/SCHEMA.md" \
    && ! grep -qi "handoff" "$REPO_ROOT/src/brain79/templates/SCHEMA_GENERAL.md" \
    && grep -q "^CURRENT_SCHEMA_VERSION = 4$" "$REPO_ROOT/src/brain79/core/frontmatter.py" \
    && ! grep -q "handoffs" "$S2_AC4_DIR/.brain-79/.gitattributes"; then
    record_pass "REG" "$s2_ac13_desc"
else
    record_fail "REG" "$s2_ac13_desc"
fi

# [REG] SCHEMA writers never re-add handoff_layout (update-project on a v3 wiki)
S2_AC20_DIR="$TMP_BASE/s2_ac20"
mkdir -p "$S2_AC20_DIR"
run_b79 "$S2_AC20_DIR" init --no-git >/dev/null 2>&1
python3 - "$S2_AC20_DIR" <<'PYEOF'
import sys
from pathlib import Path
w = Path(sys.argv[1]) / ".brain-79"
s = w / "SCHEMA.md"
t = s.read_text(encoding="utf-8")
t = t.replace("schema_version: 4", "schema_version: 3\nhandoff_layout: scoped\nx_custom_probe: keep-me", 1)
t += "\n## Project-specific schema extensions\n\nCustom extension prose keep-me.\n"
s.write_text(t, encoding="utf-8")
PYEOF
run_b79 "$S2_AC20_DIR" update-project >/dev/null 2>&1
s2_ac20_rc=$?
s2_ac20_desc="update-project rewrites a v3 SCHEMA to v4 with no handoff_layout key, no handoffs row, and x_* plus custom extensions preserved"
if [ "$s2_ac20_rc" -eq 0 ] \
    && grep -q "^schema_version: 4$" "$S2_AC20_DIR/.brain-79/SCHEMA.md" \
    && ! grep -q "handoff_layout" "$S2_AC20_DIR/.brain-79/SCHEMA.md" \
    && ! grep -q '`handoffs/`' "$S2_AC20_DIR/.brain-79/SCHEMA.md" \
    && grep -q "x_custom_probe: keep-me" "$S2_AC20_DIR/.brain-79/SCHEMA.md" \
    && grep -q "Custom extension prose keep-me." "$S2_AC20_DIR/.brain-79/SCHEMA.md"; then
    record_pass "REG" "$s2_ac20_desc"
else
    record_fail "REG" "$s2_ac20_desc"
fi

# [REG] legacy v3 wiki dual-read: orient and lint tolerate handoffs/ files
S2_AC5_DIR="$TMP_BASE/s2_ac5"
mkdir -p "$S2_AC5_DIR"
run_b79 "$S2_AC5_DIR" init --no-git >/dev/null 2>&1
python3 - "$S2_AC5_DIR" <<'PYEOF'
import sys
from pathlib import Path
w = Path(sys.argv[1]) / ".brain-79"
s = w / "SCHEMA.md"
t = s.read_text(encoding="utf-8")
t = t.replace("schema_version: 4", "schema_version: 3\nhandoff_layout: scoped", 1)
s.write_text(t, encoding="utf-8")
(w / "handoffs").mkdir(exist_ok=True)
(w / "handoffs" / "legacy.md").write_text("---\ntype: handoff\nsummary: Legacy fixture\nsession_type: feature\nprevious_ref: none\nlast_updated: 2026-01-01\n---\n\n# Legacy\n\n## Overview\n\nLEGACY-SMOKE-TOKEN\n", encoding="utf-8")
(w / "handoffs" / "mistyped.md").write_text("---\ntype: topic\nsummary: Mistyped fixture\nstatus: active\nlast_updated: 2026-01-01\n---\n\n# Mistyped\n\n## Overview\n\nMistyped body.\n", encoding="utf-8")
PYEOF
run_b79 "$S2_AC5_DIR" orient >"$S2_AC5_DIR/orient.txt" 2>/dev/null
s2_ac5_orient_rc=$?
run_b79 "$S2_AC5_DIR" lint --strict >"$S2_AC5_DIR/lint.txt" 2>/dev/null
s2_ac5_lint_rc=$?
s2_ac5_desc="on a v3 wiki with legacy handoffs files, orient exits 0 with no legacy body (v3 row kept) and lint --strict exits 0 with no type-location errors"
if [ "$s2_ac5_orient_rc" -eq 0 ] && [ "$s2_ac5_lint_rc" -eq 0 ] \
    && ! grep -q "LEGACY-SMOKE-TOKEN" "$S2_AC5_DIR/orient.txt" \
    && grep -q '`handoffs/`' "$S2_AC5_DIR/orient.txt" \
    && [ -f "$S2_AC5_DIR/.brain-79/handoffs/legacy.md" ]; then
    record_pass "REG" "$s2_ac5_desc"
else
    record_fail "REG" "$s2_ac5_desc"
fi

# [REG] migrate dry-run lists v3-to-v4 changes and modifies nothing
S3_AC19_DIR="$TMP_BASE/s3_ac19"
mkdir -p "$S3_AC19_DIR"
run_b79 "$S3_AC19_DIR" init --no-git >/dev/null 2>&1
python3 - "$S3_AC19_DIR" <<'PYEOF'
import sys
from pathlib import Path
w = Path(sys.argv[1]) / ".brain-79"
s = w / "SCHEMA.md"
t = s.read_text(encoding="utf-8")
t = t.replace("schema_version: 4", "schema_version: 3\nhandoff_layout: scoped", 1)
s.write_text(t, encoding="utf-8")
(w / "handoffs" / "nested").mkdir(parents=True, exist_ok=True)
(w / "handoffs" / "one.md").write_bytes(b"ONE-BYTES\n")
(w / "handoffs" / "nested" / "one.md").write_bytes(b"ONE-DIFFERENT\n")
PYEOF
python3 - "$S3_AC19_DIR" <<'PYEOF' > "$S3_AC19_DIR/snap-before.txt"
import hashlib, sys
from pathlib import Path
w = Path(sys.argv[1]) / ".brain-79"
for p in sorted(w.rglob("*")):
    if p.is_file() and not p.is_symlink():
        print(p.relative_to(w).as_posix(), hashlib.sha256(p.read_bytes()).hexdigest())
PYEOF
s3_ac19_out="$(run_b79 "$S3_AC19_DIR" migrate 2>/dev/null)"
s3_ac19_rc=$?
python3 - "$S3_AC19_DIR" <<'PYEOF' > "$S3_AC19_DIR/snap-after.txt"
import hashlib, sys
from pathlib import Path
w = Path(sys.argv[1]) / ".brain-79"
for p in sorted(w.rglob("*")):
    if p.is_file() and not p.is_symlink():
        print(p.relative_to(w).as_posix(), hashlib.sha256(p.read_bytes()).hexdigest())
PYEOF
s3_ac19_desc="migrate dry-run on a v3 wiki lists the SCHEMA v4 change and planned preservation copies and modifies no file"
if [ "$s3_ac19_rc" -eq 0 ] && cmp -s "$S3_AC19_DIR/snap-before.txt" "$S3_AC19_DIR/snap-after.txt" \
    && echo "$s3_ac19_out" | grep -q "handoffs/one.md" \
    && echo "$s3_ac19_out" | grep -q "_raw/sessions/one.md" \
    && echo "$s3_ac19_out" | grep -q "_raw/sessions/one-2.md" \
    && [ -f "$S3_AC19_DIR/.brain-79/handoffs/one.md" ]; then
    record_pass "REG" "$s3_ac19_desc"
else
    record_fail "REG" "$s3_ac19_desc"
fi

# [REG] migrate --apply preserves legacy bytes under _raw/sessions with collision naming; second pass byte-identical
S3_AC6_DIR="$TMP_BASE/s3_ac6"
mkdir -p "$S3_AC6_DIR"
run_b79 "$S3_AC6_DIR" init --no-git >/dev/null 2>&1
python3 - "$S3_AC6_DIR" <<'PYEOF'
import sys
from pathlib import Path
w = Path(sys.argv[1]) / ".brain-79"
s = w / "SCHEMA.md"
t = s.read_text(encoding="utf-8")
t = t.replace("schema_version: 4", "schema_version: 3\nhandoff_layout: scoped\nx_custom_probe: keep-me", 1)
t += "\n## Project-specific schema extensions\n\nCustom extension prose keep-me.\n"
s.write_text(t, encoding="utf-8")
(w / "handoffs" / "nested" / "deep").mkdir(parents=True, exist_ok=True)
(w / "handoffs" / "sub").mkdir(parents=True, exist_ok=True)
(w / "handoffs" / ".gitkeep").write_bytes(b"")
(w / "handoffs" / "aaa.md").write_bytes(b"AAA-BYTES\n")
(w / "handoffs" / "nested" / "bbb.md").write_bytes(b"BBB-BYTES\n")
(w / "handoffs" / "nested" / "deep" / "bbb.md").write_bytes(b"BBB-DIFFERENT-BYTES\n")
(w / "handoffs" / "rawnote").write_bytes(b"RAWNOTE-BYTES\n")
(w / "handoffs" / "sub" / "rawnote").write_bytes(b"RAWNOTE-DIFFERENT-BYTES\n")
sessions = w / "_raw" / "sessions"
sessions.mkdir(parents=True, exist_ok=True)
seeded = sessions / ".gitkeep"
if seeded.exists():
    seeded.unlink()
PYEOF
run_b79 "$S3_AC6_DIR" migrate --apply >/dev/null 2>&1
s3_ac6_rc1=$?
python3 - "$S3_AC6_DIR" <<'PYEOF' > "$S3_AC6_DIR/snap1.txt"
import hashlib, sys
from pathlib import Path
w = Path(sys.argv[1]) / ".brain-79"
for p in sorted(w.rglob("*")):
    if p.is_file() and not p.is_symlink():
        print(p.relative_to(w).as_posix(), hashlib.sha256(p.read_bytes()).hexdigest())
PYEOF
run_b79 "$S3_AC6_DIR" migrate --apply >/dev/null 2>&1
s3_ac6_rc2=$?
python3 - "$S3_AC6_DIR" <<'PYEOF' > "$S3_AC6_DIR/snap2.txt"
import hashlib, sys
from pathlib import Path
w = Path(sys.argv[1]) / ".brain-79"
for p in sorted(w.rglob("*")):
    if p.is_file() and not p.is_symlink():
        print(p.relative_to(w).as_posix(), hashlib.sha256(p.read_bytes()).hexdigest())
PYEOF
s3_ac6_desc="migrate --apply rewrites SCHEMA to v4 (no handoff_layout, extensions kept), preserves handoffs bytes under _raw/sessions with -2 collision names, removes handoffs/, and a second apply is byte-identical"
if [ "$s3_ac6_rc1" -eq 0 ] && [ "$s3_ac6_rc2" -eq 0 ] && cmp -s "$S3_AC6_DIR/snap1.txt" "$S3_AC6_DIR/snap2.txt" \
    && [ ! -e "$S3_AC6_DIR/.brain-79/handoffs" ] \
    && grep -q "^schema_version: 4$" "$S3_AC6_DIR/.brain-79/SCHEMA.md" \
    && ! grep -q "handoff_layout" "$S3_AC6_DIR/.brain-79/SCHEMA.md" \
    && grep -q "x_custom_probe: keep-me" "$S3_AC6_DIR/.brain-79/SCHEMA.md" \
    && grep -q "Custom extension prose keep-me." "$S3_AC6_DIR/.brain-79/SCHEMA.md" \
    && [ "$(cat "$S3_AC6_DIR/.brain-79/_raw/sessions/aaa.md" 2>/dev/null)" = "AAA-BYTES" ] \
    && [ "$(cat "$S3_AC6_DIR/.brain-79/_raw/sessions/bbb-2.md" 2>/dev/null)" = "BBB-DIFFERENT-BYTES" ] \
    && [ "$(cat "$S3_AC6_DIR/.brain-79/_raw/sessions/rawnote-2" 2>/dev/null)" = "RAWNOTE-DIFFERENT-BYTES" ] \
    && [ ! -e "$S3_AC6_DIR/.brain-79/_raw/sessions/.gitkeep" ]; then
    record_pass "REG" "$s3_ac6_desc"
else
    record_fail "REG" "$s3_ac6_desc"
fi

# [REG] failed migrate copy aborts nonzero leaving SCHEMA and handoffs untouched; rerun completes
S3_AC18_DIR="$TMP_BASE/s3_ac18"
mkdir -p "$S3_AC18_DIR"
run_b79 "$S3_AC18_DIR" init --no-git >/dev/null 2>&1
python3 - "$S3_AC18_DIR" <<'PYEOF'
import sys
from pathlib import Path
w = Path(sys.argv[1]) / ".brain-79"
s = w / "SCHEMA.md"
t = s.read_text(encoding="utf-8")
t = t.replace("schema_version: 4", "schema_version: 3\nhandoff_layout: scoped", 1)
s.write_text(t, encoding="utf-8")
(w / "handoffs").mkdir(parents=True, exist_ok=True)
(w / "handoffs" / "01-first.md").write_bytes(b"FIRST-BYTES\n")
(w / "handoffs" / "02-second.md").write_bytes(b"SECOND-BYTES\n")
PYEOF
cp "$S3_AC18_DIR/.brain-79/SCHEMA.md" "$S3_AC18_DIR/schema-before.md"
rm -rf "$S3_AC18_DIR/.brain-79/_raw/sessions"
printf 'blocked\n' > "$S3_AC18_DIR/.brain-79/_raw/sessions"
run_b79 "$S3_AC18_DIR" migrate --apply >/dev/null 2>&1
s3_ac18_rc_fail=$?
s3_ac18_schema_intact=0
cmp -s "$S3_AC18_DIR/schema-before.md" "$S3_AC18_DIR/.brain-79/SCHEMA.md" && s3_ac18_schema_intact=1
s3_ac18_handoffs_intact=0
[ "$(cat "$S3_AC18_DIR/.brain-79/handoffs/01-first.md" 2>/dev/null)" = "FIRST-BYTES" ] && [ "$(cat "$S3_AC18_DIR/.brain-79/handoffs/02-second.md" 2>/dev/null)" = "SECOND-BYTES" ] && s3_ac18_handoffs_intact=1
rm -f "$S3_AC18_DIR/.brain-79/_raw/sessions"
mkdir -p "$S3_AC18_DIR/.brain-79/_raw/sessions"
run_b79 "$S3_AC18_DIR" migrate --apply >/dev/null 2>&1
s3_ac18_rc_ok=$?
s3_ac18_desc="migrate --apply with _raw/sessions blocked exits nonzero with SCHEMA byte-identical at v3 and handoffs/ untouched; after repair a rerun completes the migration"
if [ "$s3_ac18_rc_fail" -ne 0 ] && [ "$s3_ac18_schema_intact" -eq 1 ] && [ "$s3_ac18_handoffs_intact" -eq 1 ] \
    && [ "$s3_ac18_rc_ok" -eq 0 ] \
    && [ ! -e "$S3_AC18_DIR/.brain-79/handoffs" ] \
    && [ "$(cat "$S3_AC18_DIR/.brain-79/_raw/sessions/01-first.md" 2>/dev/null)" = "FIRST-BYTES" ] \
    && [ "$(cat "$S3_AC18_DIR/.brain-79/_raw/sessions/02-second.md" 2>/dev/null)" = "SECOND-BYTES" ] \
    && grep -q "^schema_version: 4$" "$S3_AC18_DIR/.brain-79/SCHEMA.md"; then
    record_pass "REG" "$s3_ac18_desc"
else
    record_fail "REG" "$s3_ac18_desc"
fi

# [REG] doctor warns once on a legacy wiki (none on clean v4); doctor --fix migrates
S3_AC7_DIR="$TMP_BASE/s3_ac7"
mkdir -p "$S3_AC7_DIR"
run_b79 "$S3_AC7_DIR" init --no-git >/dev/null 2>&1
run_b79 "$S3_AC7_DIR" doctor --format json > "$S3_AC7_DIR/clean.json" 2>/dev/null
python3 - "$S3_AC7_DIR" <<'PYEOF'
import sys
from pathlib import Path
w = Path(sys.argv[1]) / ".brain-79"
s = w / "SCHEMA.md"
t = s.read_text(encoding="utf-8")
t = t.replace("schema_version: 4", "schema_version: 3\nhandoff_layout: scoped", 1)
s.write_text(t, encoding="utf-8")
(w / "handoffs").mkdir(parents=True, exist_ok=True)
(w / "handoffs" / "legacy.md").write_bytes(b"LEGACY-DOCTOR-BYTES\n")
PYEOF
run_b79 "$S3_AC7_DIR" doctor --format json > "$S3_AC7_DIR/legacy.json" 2>/dev/null
run_b79 "$S3_AC7_DIR" doctor --fix --force >/dev/null 2>&1
s3_ac7_fix_rc=$?
s3_ac7_warn_ok=0
python3 - "$S3_AC7_DIR" <<'PYEOF' && s3_ac7_warn_ok=1
import json, sys
from pathlib import Path
base = Path(sys.argv[1])
clean = json.loads((base / "clean.json").read_text())
legacy = json.loads((base / "legacy.json").read_text())
clean_warnings = [c for c in clean["checks"] if c["category"] == "legacy_schema_migration" and c["status"] == "warning"]
legacy_warnings = [c for c in legacy["checks"] if c["category"] == "legacy_schema_migration" and c["status"] == "warning"]
assert clean_warnings == [], clean_warnings
assert len(legacy_warnings) == 1, legacy_warnings
combined = (legacy_warnings[0]["message"] + " " + (legacy_warnings[0].get("actionable") or "")).lower()
assert "migrat" in combined and "schema_version 4" in combined
PYEOF
s3_ac7_desc="doctor emits exactly one legacy_schema_migration warning naming the v3-to-v4 migration on a legacy wiki and none on clean v4; doctor --fix migrates and preserves the legacy file"
if [ "$s3_ac7_warn_ok" -eq 1 ] && [ "$s3_ac7_fix_rc" -eq 0 ] \
    && [ ! -e "$S3_AC7_DIR/.brain-79/handoffs" ] \
    && grep -q "^schema_version: 4$" "$S3_AC7_DIR/.brain-79/SCHEMA.md" \
    && ! grep -q "handoff_layout" "$S3_AC7_DIR/.brain-79/SCHEMA.md" \
    && [ "$(cat "$S3_AC7_DIR/.brain-79/_raw/sessions/legacy.md" 2>/dev/null)" = "LEGACY-DOCTOR-BYTES" ]; then
    record_pass "REG" "$s3_ac7_desc"
else
    record_fail "REG" "$s3_ac7_desc"
fi

# [REG] handoff modules deleted; handoff-write CLI unknown (exit 2)
S4_AC8_DIR="$TMP_BASE/s4_ac8"
mkdir -p "$S4_AC8_DIR"
run_b79 "$S4_AC8_DIR" init --no-git >/dev/null 2>&1
run_b79 "$S4_AC8_DIR" handoff-write >/dev/null 2>&1
s4_ac8_rc=$?
s4_ac8_desc="src/brain79/core/handoff.py and handoff_freshness.py are absent and brain79 handoff-write exits 2 as an unknown command"
if [ ! -e "$REPO_ROOT/src/brain79/core/handoff.py" ] \
    && [ ! -e "$REPO_ROOT/src/brain79/core/handoff_freshness.py" ] \
    && [ "$s4_ac8_rc" -eq 2 ]; then
    record_pass "REG" "$s4_ac8_desc"
else
    record_fail "REG" "$s4_ac8_desc"
fi

# [REG] summary-only commit succeeds writing only the raw session log
S4_AC9_DIR="$TMP_BASE/s4_ac9"
mkdir -p "$S4_AC9_DIR"
run_b79 "$S4_AC9_DIR" init --no-git >/dev/null 2>&1
printf '%s' '{"session_summary": "smoke summary-only close"}' > "$S4_AC9_DIR/payload.json"
run_b79 "$S4_AC9_DIR" session-commit --file "$S4_AC9_DIR/payload.json" >/dev/null 2>&1
s4_ac9_rc=$?
s4_ac9_desc="summary-only session-commit exits 0, writes a raw session log under _raw/sessions/, and creates no handoffs/ directory"
if [ "$s4_ac9_rc" -eq 0 ] \
    && ls "$S4_AC9_DIR/.brain-79/_raw/sessions/"*.md >/dev/null 2>&1 \
    && [ ! -e "$S4_AC9_DIR/.brain-79/handoffs" ]; then
    record_pass "REG" "$s4_ac9_desc"
else
    record_fail "REG" "$s4_ac9_desc"
fi

# [REG] lifecycle hooks touch no handoff artifact on a legacy wiki
S4_AC10_DIR="$TMP_BASE/s4_ac10"
mkdir -p "$S4_AC10_DIR"
run_b79 "$S4_AC10_DIR" init --no-git >/dev/null 2>&1
python3 - "$S4_AC10_DIR" <<'PYEOF'
import sys
from pathlib import Path
w = Path(sys.argv[1]) / ".brain-79"
s = w / "SCHEMA.md"
t = s.read_text(encoding="utf-8")
t = t.replace("schema_version: 4", "schema_version: 3\nhandoff_layout: scoped", 1)
s.write_text(t, encoding="utf-8")
(w / "handoffs").mkdir(parents=True, exist_ok=True)
(w / "handoffs" / "legacy.md").write_bytes(b"LEGACY-HOOK-SMOKE-BYTES\n")
PYEOF
printf '%s' '{"prompt": "smoke hook probe"}' | run_b79 "$S4_AC10_DIR" ci-check --lifecycle-hook session-start --client claude >/dev/null 2>&1
s4_ac10_start_rc=$?
printf '%s' '{"session_id": "smoke-s4"}' | run_b79 "$S4_AC10_DIR" ci-check --lifecycle-hook stop --client claude >/dev/null 2>&1
s4_ac10_stop_rc=$?
s4_ac10_desc="session-start and stop lifecycle hooks exit 0 on a legacy v3 wiki and leave the legacy handoff file byte-identical"
if [ "$s4_ac10_start_rc" -eq 0 ] && [ "$s4_ac10_stop_rc" -eq 0 ] \
    && [ "$(cat "$S4_AC10_DIR/.brain-79/handoffs/legacy.md" 2>/dev/null)" = "LEGACY-HOOK-SMOKE-BYTES" ]; then
    record_pass "REG" "$s4_ac10_desc"
else
    record_fail "REG" "$s4_ac10_desc"
fi

# [REG] C-11 zero-surface docs sweep
s5_ac11_desc="root docs and templates carry zero handoff occurrences outside the closed exception set (one USER_GUIDE upgrade paragraph, historical CHANGELOG entries)"
if python3 - "$REPO_ROOT" <<'PYEOF'
import pathlib, sys
root = pathlib.Path(sys.argv[1])
bad = []
for rel in ("README.md", "llms.txt", "ARCHITECTURE.md", "AGENTS.md", "CLAUDE.md"):
    if "handoff" in (root / rel).read_text(encoding="utf-8").lower():
        bad.append(rel)
for p in sorted((root / "src/brain79/templates").rglob("*")):
    if p.is_file() and "__pycache__" not in p.parts and p.suffix in (".md", ".txt", ""):
        if "handoff" in p.read_text(encoding="utf-8", errors="ignore").lower():
            bad.append(str(p.relative_to(root)))
guide = (root / "USER_GUIDE.md").read_text(encoding="utf-8")
paras = [x for x in guide.split("\n\n") if "handoff" in x.lower()]
if len(paras) != 1 or "migrat" not in paras[0].lower() or "v3" not in paras[0].lower() or "v4" not in paras[0].lower():
    bad.append("USER_GUIDE.md upgrade paragraph")
changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
head = changelog.split("## [0.23.0]", 1)[0]
if "handoff" in head.lower():
    bad.append("CHANGELOG.md Unreleased")
sys.exit(1 if bad else 0)
PYEOF
then
    record_pass "REG" "$s5_ac11_desc"
else
    record_fail "REG" "$s5_ac11_desc"
fi

# [REG] ADR-025 supersession, article retirement, dogfood wiki at schema v4
# doctor tolerates only a linked-worktree git_hooks failure (same tolerance
# as the REG doctor check above); any other failing check line still FAILs.
s5_ac14_desc="ADR-025 exists, features/handoff-continuity.md is retired from disk and INDEX, repo wiki SCHEMA is v4, and lint --strict + doctor pass on the repo wiki (linked-worktree git_hooks warning tolerated)"
s5_ac14_doctor_out="$(run_b79 "$REPO_ROOT" doctor 2>&1)"
s5_ac14_doctor_rc=$?
s5_ac14_doctor_bad="$(printf '%s\n' "$s5_ac14_doctor_out" | grep -E '^\[(!|✗)\]' | grep -v 'git_hooks' || true)"
if [ -f "$REPO_ROOT/.brain-79/decisions/adr-025-session-transition-feature-removal.md" ] \
    && [ ! -e "$REPO_ROOT/.brain-79/features/handoff-continuity.md" ] \
    && ! grep -q "handoff-continuity" "$REPO_ROOT/.brain-79/features/INDEX.md" \
    && grep -q "^schema_version: 4" "$REPO_ROOT/.brain-79/SCHEMA.md" \
    && run_b79 "$REPO_ROOT" lint --strict >/dev/null 2>&1 \
    && { [ "$s5_ac14_doctor_rc" -eq 0 ] || [ "$s5_ac14_doctor_rc" -eq 2 ]; } \
    && printf '%s' "$s5_ac14_doctor_out" | grep -q '\[✓\]' \
    && [ -z "$s5_ac14_doctor_bad" ]; then
    record_pass "REG" "$s5_ac14_desc"
else
    record_fail "REG" "$s5_ac14_desc"
fi

# [NEW S1@e1-spec-contract AC-1] ADR-026 adoption record carries the pinned frontmatter, sections, and closed schema-2 element list
s1_ac1_desc="ADR-026 exists with accepted 2026-12-21 frontmatter, Context/Decision/Consequences/Status sections, backlink, and the closed schema-2 elements"
if grep -q '^type: decision' "$REPO_ROOT/.brain-79/decisions/adr-026-spec79-schema-2-contract.md" \
    && grep -q '^status: accepted' "$REPO_ROOT/.brain-79/decisions/adr-026-spec79-schema-2-contract.md" \
    && grep -q '^date: 2026-12-21' "$REPO_ROOT/.brain-79/decisions/adr-026-spec79-schema-2-contract.md" \
    && grep -q '^last_updated: 2026-12-21' "$REPO_ROOT/.brain-79/decisions/adr-026-spec79-schema-2-contract.md" \
    && grep -q 'decisions/adr-019-external-specs-and-requirements-standard.md' "$REPO_ROOT/.brain-79/decisions/adr-026-spec79-schema-2-contract.md" \
    && grep -q '^## Context' "$REPO_ROOT/.brain-79/decisions/adr-026-spec79-schema-2-contract.md" \
    && grep -q '^## Decision' "$REPO_ROOT/.brain-79/decisions/adr-026-spec79-schema-2-contract.md" \
    && grep -q '^## Consequences' "$REPO_ROOT/.brain-79/decisions/adr-026-spec79-schema-2-contract.md" \
    && grep -q '^## Status' "$REPO_ROOT/.brain-79/decisions/adr-026-spec79-schema-2-contract.md" \
    && grep -q 'spec_schema: 2' "$REPO_ROOT/.brain-79/decisions/adr-026-spec79-schema-2-contract.md" \
    && grep -q 'specs/evidence/<spec-stem>/dossier.md' "$REPO_ROOT/.brain-79/decisions/adr-026-spec79-schema-2-contract.md" \
    && grep -q 'frozen_sha256' "$REPO_ROOT/.brain-79/decisions/adr-026-spec79-schema-2-contract.md" \
    && grep -q 'close_spec.sh' "$REPO_ROOT/.brain-79/decisions/adr-026-spec79-schema-2-contract.md" \
    && grep -qF '[← Back to Index](../INDEX.md)' "$REPO_ROOT/.brain-79/decisions/adr-026-spec79-schema-2-contract.md"; then
    record_pass "NEW S1@e1-spec-contract AC-1" "$s1_ac1_desc"
else
    record_fail "NEW S1@e1-spec-contract AC-1" "$s1_ac1_desc"
fi

# [NEW S1@e1-spec-contract AC-2] Nine-row supersession table under the exact heading, standing clauses, and transitional exception
s1_ac2_desc="ADR-026 maps exactly nine ADR-019 locators under '### Superseded clauses', enumerates the standing clauses, and records the transitional exception"
s1_ac2_rows="$(awk '/^### Superseded clauses/{f=1;next} f&&/^\| Line/{n++} END{print n+0}' "$REPO_ROOT/.brain-79/decisions/adr-026-spec79-schema-2-contract.md")"
if [ "$s1_ac2_rows" = "9" ] \
    && grep -q '^### Superseded clauses' "$REPO_ROOT/.brain-79/decisions/adr-026-spec79-schema-2-contract.md" \
    && grep -q 'Clauses that stand unchanged' "$REPO_ROOT/.brain-79/decisions/adr-026-spec79-schema-2-contract.md" \
    && grep -q 'Section 6 template-sections checks' "$REPO_ROOT/.brain-79/decisions/adr-026-spec79-schema-2-contract.md" \
    && grep -q 'remain legacy pointers until the later regeneration stage' "$REPO_ROOT/.brain-79/decisions/adr-026-spec79-schema-2-contract.md"; then
    record_pass "NEW S1@e1-spec-contract AC-2" "$s1_ac2_desc"
else
    record_fail "NEW S1@e1-spec-contract AC-2" "$s1_ac2_desc"
fi

# [NEW S1@e1-spec-contract AC-3] ADR-019 evolution note stays confined to Status, related, and last_updated
s1_ac3_desc="ADR-019 keeps status accepted, gains ADR-026 in related and last_updated 2026-12-21, and its Status section maps the superseded clauses"
if grep -q '^status: accepted' "$REPO_ROOT/.brain-79/decisions/adr-019-external-specs-and-requirements-standard.md" \
    && grep -q 'decisions/adr-026-spec79-schema-2-contract.md' "$REPO_ROOT/.brain-79/decisions/adr-019-external-specs-and-requirements-standard.md" \
    && grep -q '^last_updated: 2026-12-23' "$REPO_ROOT/.brain-79/decisions/adr-019-external-specs-and-requirements-standard.md" \
    && grep -q 'clauses enumerated in ADR-026 are superseded as mapped there, and every other clause stands' "$REPO_ROOT/.brain-79/decisions/adr-019-external-specs-and-requirements-standard.md"; then
    record_pass "NEW S1@e1-spec-contract AC-3" "$s1_ac3_desc"
else
    record_fail "NEW S1@e1-spec-contract AC-3" "$s1_ac3_desc"
fi

# [NEW S1@e1-spec-contract AC-10] Protected surfaces stay untouched relative to the E2 base
s1_ac10_desc="diff vs E2 base f4ab5f6 is empty for the protected surfaces (C-27 six plus AGENTS.md, CLAUDE.md, and specs/2026-12-phase-20-pypi-distribution.md)"
s1_ac10_base="8a52d494059c603ecac4e3c2392b494909cebcaf"
s1_ac10_candidate="9728aef3d2149ff6c56cf8b09350e051fe0a6da5"
if git -C "$REPO_ROOT" rev-parse "$s1_ac10_base^{commit}" "$s1_ac10_candidate^{commit}" >/dev/null 2>&1 \
    && [ -z "$(git -C "$REPO_ROOT" diff --name-only "$s1_ac10_base" "$s1_ac10_candidate" -- specs/2026-12-opencode-mcp-harness.md specs/TEMPLATE.md specs specs/archive pyproject.toml .brain-79/SCHEMA.md AGENTS.md CLAUDE.md specs/2026-12-phase-20-pypi-distribution.md src/brain79 ':(exclude)specs/2026-12-bounded-retrieval.md' ':(exclude)specs/evidence/2026-12-bounded-retrieval' ':(exclude)specs/2026-12-content-synchronization.md' ':(exclude)specs/evidence/2026-12-content-synchronization' ':(exclude)src/brain79/core/context.py' ':(exclude)src/brain79/core/orient.py' ':(exclude)src/brain79/cli/dispatch.py' ':(exclude)src/brain79/server.py')" ]; then
    record_pass "NEW S1@e1-spec-contract AC-10" "$s1_ac10_desc"
else
    record_fail "NEW S1@e1-spec-contract AC-10" "$s1_ac10_desc"
fi

# [NEW S2@e1-spec-contract AC-4] matched evidence directory accepted, orphan evidence rejected
s2_ac4_desc="governance allows an evidence dir matching an active schema-2 spec and rejects an orphan evidence dir"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_specs_governance.py::test_governance_allows_evidence_dir_for_active_schema2_spec tests/test_specs_governance.py::test_governance_rejects_orphan_evidence_dir >/dev/null 2>&1); then
    record_pass "NEW S2@e1-spec-contract AC-4" "$s2_ac4_desc"
else
    record_fail "NEW S2@e1-spec-contract AC-4" "$s2_ac4_desc"
fi

# [NEW S2@e1-spec-contract AC-5] stray evidence entries, non-directory paths, and foreign subdirectories rejected
s2_ac5_desc="governance rejects stray files under evidence, non-directory evidence/archive paths, and illegal top-level subdirs"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_specs_governance.py::test_governance_rejects_stray_file_under_evidence tests/test_specs_governance.py::test_governance_rejects_evidence_path_not_directory tests/test_specs_governance.py::test_validate_specs_directory_detects_duplicates_and_illegal_subdirs >/dev/null 2>&1); then
    record_pass "NEW S2@e1-spec-contract AC-5" "$s2_ac5_desc"
else
    record_fail "NEW S2@e1-spec-contract AC-5" "$s2_ac5_desc"
fi

# [NEW S2@e1-spec-contract AC-6] schema-2 dossier pointer required, pinned, and resolvable for active and archived specs
s2_ac6_desc="governance enforces the pinned active and archived schema-2 dossier paths and their existence"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_specs_governance.py::test_governance_requires_active_schema2_dossier_file tests/test_specs_governance.py::test_governance_rejects_missing_dossier_field tests/test_specs_governance.py::test_governance_rejects_wrong_active_dossier_path tests/test_specs_governance.py::test_governance_rejects_wrong_archived_dossier_path tests/test_specs_governance.py::test_governance_rejects_missing_archived_dossier_file >/dev/null 2>&1); then
    record_pass "NEW S2@e1-spec-contract AC-6" "$s2_ac6_desc"
else
    record_fail "NEW S2@e1-spec-contract AC-6" "$s2_ac6_desc"
fi

# [NEW S2@e1-spec-contract AC-7] legacy schema-1 assertions hold alongside the new dossier negatives
s2_ac7_desc="legacy validate_spec_file accepts/catches-negative tests pass unchanged with the new dossier negatives present"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_specs_governance.py::test_validate_spec_file_accepts_valid_active_and_implemented_specs tests/test_specs_governance.py::test_validate_spec_file_catches_negative_cases tests/test_specs_governance.py::test_governance_docstrings_name_amended_contract tests/test_specs_governance.py::test_governance_top_level_rejection_message_names_permitted_set >/dev/null 2>&1); then
    record_pass "NEW S2@e1-spec-contract AC-7" "$s2_ac7_desc"
else
    record_fail "NEW S2@e1-spec-contract AC-7" "$s2_ac7_desc"
fi

# [NEW S2@e1-spec-contract AC-8] governing references and the rejection message name the successor contract
s2_ac8_desc="docstrings name ADR-019 as amended by ADR-026, the rejection message names the permitted set, and ADR greps match"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_specs_governance.py::test_governance_docstrings_name_amended_contract tests/test_specs_governance.py::test_governance_top_level_rejection_message_names_permitted_set >/dev/null 2>&1) \
    && grep -q 'ADR-026' "$REPO_ROOT/.brain-79/decisions/adr-019-external-specs-and-requirements-standard.md" \
    && grep -q '^### Superseded clauses' "$REPO_ROOT/.brain-79/decisions/adr-026-spec79-schema-2-contract.md"; then
    record_pass "NEW S2@e1-spec-contract AC-8" "$s2_ac8_desc"
else
    record_fail "NEW S2@e1-spec-contract AC-8" "$s2_ac8_desc"
fi

# [NEW S2@e1-spec-contract AC-9] frozen and legacy specification surfaces stay byte-identical
s2_ac9_desc="diff vs stage base 26798d2 is empty for TEMPLATE, the two frozen specs, and specs/archive/"
s2_ac9_base="26798d297b95bc2fd8684fde879405cf36a067a6"
if git -C "$REPO_ROOT" rev-parse "$s2_ac9_base^{commit}" >/dev/null 2>&1 \
    && [ -z "$(git -C "$REPO_ROOT" diff --name-only "$s2_ac9_base" HEAD -- specs/TEMPLATE.md specs/2026-12-opencode-mcp-harness.md specs/2026-12-phase-20-pypi-distribution.md specs/archive/)" ]; then
    record_pass "NEW S2@e1-spec-contract AC-9" "$s2_ac9_desc"
else
    record_fail "NEW S2@e1-spec-contract AC-9" "$s2_ac9_desc"
fi

# [NEW S3@e1-spec-contract AC-12] totals script capture modes and the pinned failing fixture
s3_ac12_desc="check_test_totals.sh prints the pinned counts for the failing fixture (nonzero exit) and stays silent on /dev/null"
s3_ac12_fixture_out="$(bash "$REPO_ROOT/scripts/check_test_totals.sh" "$REPO_ROOT/tests/fixtures/failing_capture.log" 2>/dev/null)"
s3_ac12_fixture_rc=$?
s3_ac12_devnull_out="$(bash "$REPO_ROOT/scripts/check_test_totals.sh" /dev/null 2>/dev/null)"
s3_ac12_devnull_rc=$?
if [ "$s3_ac12_fixture_rc" -ne 0 ] \
    && [ "$s3_ac12_fixture_out" = 'total=1048 passed=1027 failed=0 skipped=20 xfailed=1 xpassed=0 errors=0' ] \
    && [ "$(cat "$REPO_ROOT/tests/fixtures/failing_capture.log")" = '1027 passed, 20 skipped, 1 xfailed in 999.9s' ] \
    && [ "$s3_ac12_devnull_rc" -ne 0 ] && [ -z "$s3_ac12_devnull_out" ] \
    && [ -x "$REPO_ROOT/scripts/check_test_totals.sh" ]; then
    record_pass "NEW S3@e1-spec-contract AC-12" "$s3_ac12_desc"
else
    record_fail "NEW S3@e1-spec-contract AC-12" "$s3_ac12_desc"
fi

# [NEW S1@e2--scars--roadmap AC-1] scar lint flags anchored scars and the pattern equals C-1
e2s1_ac1_desc="scar lint flags an anchored distillation scar as an error and the compiled pattern equals the canonical C-1 literal"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_distillation_scar_lint.py::test_scar_fixture_fails_lint_strict tests/test_distillation_scar_lint.py::test_canonical_scar_pattern_matches_contract >/dev/null 2>&1); then
    record_pass "NEW S1@e2--scars--roadmap AC-1" "$e2s1_ac1_desc"
else
    record_fail "NEW S1@e2--scars--roadmap AC-1" "$e2s1_ac1_desc"
fi

# [NEW S1@e2--scars--roadmap AC-2] clean synthesis, fences, and exclusions pass the scar rule
e2s1_ac2_desc="clean synthesis, code fences, and heading/index/inactive exclusions produce no scar issue while an anchored phase line still reports"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_distillation_scar_lint.py::test_scar_clean_synthesis_passes tests/test_distillation_scar_lint.py::test_scar_inside_code_fence_passes tests/test_distillation_scar_lint.py::test_scar_exclusions_skip_heading_index_and_inactive >/dev/null 2>&1); then
    record_pass "NEW S1@e2--scars--roadmap AC-2" "$e2s1_ac2_desc"
else
    record_fail "NEW S1@e2--scars--roadmap AC-2" "$e2s1_ac2_desc"
fi

# [NEW S1@e2--scars--roadmap AC-3] write-time anti-echo rejects diagnostic substrings
e2s1_ac3_desc="write-time anti-echo rejects each diagnostic substring and accepts the same article with evergreen replacement prose"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_distillation_scar_lint.py::test_echo_write_rejected_for_each_diagnostic_substring >/dev/null 2>&1); then
    record_pass "NEW S1@e2--scars--roadmap AC-3" "$e2s1_ac3_desc"
else
    record_fail "NEW S1@e2--scars--roadmap AC-3" "$e2s1_ac3_desc"
fi

# [NEW S2@e2--scars--roadmap AC-4] repository wiki has zero distillation scars
e2s2_ac4_desc="repository wiki counts zero distillation scars over product, architecture, features, decisions, and topics"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_distillation_scar_lint.py::test_repository_wiki_has_no_distillation_scars >/dev/null 2>&1); then
    record_pass "NEW S2@e2--scars--roadmap AC-4" "$e2s2_ac4_desc"
else
    record_fail "NEW S2@e2--scars--roadmap AC-4" "$e2s2_ac4_desc"
fi

# [NEW S2@e2--scars--roadmap AC-5] base tree measures 77 scars in the exact 19-article set
e2s2_ac5_desc="base commit tree measures 77 distillation scar lines in exactly the 19-article C-16/C-17 set"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_distillation_scar_lint.py::test_base_scar_count_is_77_lines_in_19_articles >/dev/null 2>&1); then
    record_pass "NEW S2@e2--scars--roadmap AC-5" "$e2s2_ac5_desc"
else
    record_fail "NEW S2@e2--scars--roadmap AC-5" "$e2s2_ac5_desc"
fi

# [NEW S2@e2--scars--roadmap AC-6] ADR-023 evolution heading is evergreen
e2s2_ac6_desc="ADR-023 evolution heading is evergreen and the normalized file hash matches the base-tree constant"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_distillation_scar_lint.py::test_adr023_evolution_heading_is_evergreen >/dev/null 2>&1); then
    record_pass "NEW S2@e2--scars--roadmap AC-6" "$e2s2_ac6_desc"
else
    record_fail "NEW S2@e2--scars--roadmap AC-6" "$e2s2_ac6_desc"
fi

# [NEW S2@e2--scars--roadmap AC-7] roadmap governance set and byte budget are compact
e2s2_ac7_desc="roadmap applies_to equals the single plan document and the roadmap measures under 17400 bytes"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_distillation_scar_lint.py::test_roadmap_applies_to_has_no_feature_wildcard tests/test_distillation_scar_lint.py::test_roadmap_below_byte_budget >/dev/null 2>&1); then
    record_pass "NEW S2@e2--scars--roadmap AC-7" "$e2s2_ac7_desc"
else
    record_fail "NEW S2@e2--scars--roadmap AC-7" "$e2s2_ac7_desc"
fi

# [NEW S2@e2--scars--roadmap AC-8] roadmap closed phases replaced by changelog pointers
e2s2_ac8_desc="roadmap closed-phase headings are absent, future sections remain, and completed-foundation rows link the v0.21.0 and v0.22.0 changelogs"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_distillation_scar_lint.py::test_roadmap_closed_phase_headings_absent_and_future_sections_present >/dev/null 2>&1); then
    record_pass "NEW S2@e2--scars--roadmap AC-8" "$e2s2_ac8_desc"
else
    record_fail "NEW S2@e2--scars--roadmap AC-8" "$e2s2_ac8_desc"
fi

# [NEW S2@e2--scars--roadmap AC-9] feature edits do not ripple the roadmap
e2s2_ac9_desc="editing a feature article in a fixture wiki with the post-compaction roadmap governance set leaves the roadmap untouched"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_distillation_scar_lint.py::test_roadmap_not_rippled_by_feature_edit >/dev/null 2>&1); then
    record_pass "NEW S2@e2--scars--roadmap AC-9" "$e2s2_ac9_desc"
else
    record_fail "NEW S2@e2--scars--roadmap AC-9" "$e2s2_ac9_desc"
fi

# [NEW S3@e2--scars--roadmap AC-10] protected surfaces untouched; provenance in the coordinator gate log
e2s3_ac10_desc="C-27 protected diff vs E2 base is empty and the scar-eradication spec exists in the tree (C-19/C-20 provenance recorded in the squad gate log)"
e2s3_ac10_base="8a52d494059c603ecac4e3c2392b494909cebcaf"
e2s3_ac10_candidate="9728aef3d2149ff6c56cf8b09350e051fe0a6da5"
if git -C "$REPO_ROOT" rev-parse "$e2s3_ac10_base^{commit}" "$e2s3_ac10_candidate^{commit}" >/dev/null 2>&1 \
    && [ -f "$REPO_ROOT/specs/2026-12-scar-eradication-roadmap-compaction.md" ] \
    && [ -z "$(git -C "$REPO_ROOT" diff --name-only "$e2s3_ac10_base" "$e2s3_ac10_candidate" -- specs/2026-12-opencode-mcp-harness.md specs/TEMPLATE.md specs ':(exclude)specs/2026-12-product-governance-mechanisms.md' ':(exclude)specs/evidence/2026-12-product-governance-mechanisms' ':(exclude)specs/2026-12-bounded-retrieval.md' ':(exclude)specs/evidence/2026-12-bounded-retrieval' ':(exclude)specs/2026-12-content-synchronization.md' ':(exclude)specs/evidence/2026-12-content-synchronization' specs/archive pyproject.toml src/brain79/templates/SCHEMA_GENERAL.md src/brain79 ':(exclude)src/brain79/core/context.py' ':(exclude)src/brain79/core/orient.py' ':(exclude)src/brain79/cli/dispatch.py' ':(exclude)src/brain79/server.py')" ]; then
    record_pass "NEW S3@e2--scars--roadmap AC-10" "$e2s3_ac10_desc"
else
    record_fail "NEW S3@e2--scars--roadmap AC-10" "$e2s3_ac10_desc"
fi

# [NEW S3@e2--scars--roadmap AC-11] candidate diff stays inside the C-26 confinement allowlist
e2s3_ac11_desc="candidate diff vs E2 base touches only allowlisted paths, includes the S1 lint_organizational mechanism file, and the C-27 protected diff is empty"
e2s3_ac11_base="8a52d494059c603ecac4e3c2392b494909cebcaf"
e2s3_ac11_candidate="9728aef3d2149ff6c56cf8b09350e051fe0a6da5"
e2s3_ac11_changed="$(git -C "$REPO_ROOT" diff --name-only "$e2s3_ac11_base" "$e2s3_ac11_candidate" 2>/dev/null)"
e2s3_ac11_disallowed="$(printf '%s\n' "$e2s3_ac11_changed" | grep -Ev '^src/brain79/core/(validation|frontmatter|lint|lint_organizational|doctor|init_project|migration|session_commit|stats)\.py$|^src/brain79/core/ast_guards/(python_inspector|orchestrator|treesitter_inspector)\.py$|^src/brain79/templates/SCHEMA\.md$|^src/brain79/cli/dispatch\.py$|^src/brain79/__main__\.py$|^tests/test_product_governance_mechanisms\.py$|^tests/(test_session_triage_and_handoff_ergonomics|test_phase15_stats|test_project_upgrade_and_doctor|test_phase2_orient_and_graph|test_phase21_product_umbrella|test_cli)\.py$|^tests/test_phase22_fts5_index\.py$|^tests/test_phase22_perf_budgets\.py$|^scripts/run_battle_gauntlet\.py$|^benchmarks/scale/anchor/repo/\.brain-79/.*$|^specs/2026-12-product-governance-mechanisms\.md$|^specs/evidence/2026-12-product-governance-mechanisms/.*$|^src/brain79/core/(context|orient)\.py$|^src/brain79/server\.py$|^tests/test_bounded_retrieval\.py$|^tests/(test_context|test_phase2_adversarial|test_transitive_drift_and_ripple|test_phase19_hierarchical_index)\.py$|^specs/2026-12-bounded-retrieval\.md$|^specs/evidence/2026-12-bounded-retrieval/.*$|^ARCHITECTURE\.md$|^USER_GUIDE\.md$|^llms\.txt$|^CHANGELOG\.md$|^tests/test_content_synchronization\.py$|^tests/test_version_governance\.py$|^tests/test_phase11_release_docs\.py$|^tests/test_handoff_removal\.py$|^tests/test_distillation_scar_lint\.py$|^specs/2026-12-content-synchronization\.md$|^specs/evidence/2026-12-content-synchronization/.*$|^smoke\.sh$|^\.brain-79/.*$' || true)"
if git -C "$REPO_ROOT" rev-parse "$e2s3_ac11_base^{commit}" "$e2s3_ac11_candidate^{commit}" >/dev/null 2>&1 \
    && [ -n "$e2s3_ac11_changed" ] \
    && git -C "$REPO_ROOT" diff --name-only 8c700afcce240ba613eb79d02b99f7c5b15b1255 9728aef3d2149ff6c56cf8b09350e051fe0a6da5 | grep -Fxq 'src/brain79/core/lint_organizational.py' \
    && [ -z "$e2s3_ac11_disallowed" ] \
    && [ -z "$(git -C "$REPO_ROOT" diff --name-only "$e2s3_ac11_base" "$e2s3_ac11_candidate" -- specs/2026-12-opencode-mcp-harness.md specs/TEMPLATE.md specs ':(exclude)specs/2026-12-product-governance-mechanisms.md' ':(exclude)specs/evidence/2026-12-product-governance-mechanisms' ':(exclude)specs/2026-12-bounded-retrieval.md' ':(exclude)specs/evidence/2026-12-bounded-retrieval' ':(exclude)specs/2026-12-content-synchronization.md' ':(exclude)specs/evidence/2026-12-content-synchronization' specs/archive pyproject.toml src/brain79/templates/SCHEMA_GENERAL.md src/brain79 ':(exclude)src/brain79/core/context.py' ':(exclude)src/brain79/core/orient.py' ':(exclude)src/brain79/cli/dispatch.py' ':(exclude)src/brain79/server.py')" ]; then
    record_pass "NEW S3@e2--scars--roadmap AC-11" "$e2s3_ac11_desc"
else
    record_fail "NEW S3@e2--scars--roadmap AC-11" "$e2s3_ac11_desc"
fi

# [NEW S3@e2--scars--roadmap AC-12] frozen battery subset and validators pass on the candidate tree
e2s3_ac12_desc="lint strict, ci-check strict, scar/governance/golden/release-docs/public-readiness tests, and three spec79 validators exit 0"
if run_b79 "$REPO_ROOT" lint --strict >/dev/null 2>&1 \
    && run_b79 "$REPO_ROOT" ci-check --enforcement strict >/dev/null 2>&1 \
    && (cd "$REPO_ROOT" && uv run pytest -q tests/test_distillation_scar_lint.py tests/test_specs_governance.py tests/test_transitive_drift_and_ripple.py::test_golden_wiki_blueprint_verification tests/test_phase11_release_docs.py tests/test_public_readiness.py >/dev/null 2>&1) \
    && (cd "$REPO_ROOT" && bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-scar-eradication-roadmap-compaction.md --specs-root specs >/dev/null 2>&1) \
    && (cd "$REPO_ROOT" && bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-phase-20-pypi-distribution.md --specs-root specs >/dev/null 2>&1) \
    && (cd "$REPO_ROOT" && bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-spec-contract-reconciliation.md --specs-root specs >/dev/null 2>&1); then
    record_pass "NEW S3@e2--scars--roadmap AC-12" "$e2s3_ac12_desc"
else
    record_fail "NEW S3@e2--scars--roadmap AC-12" "$e2s3_ac12_desc"
fi

# [NEW S1@e3-product-governance AC-1] prose-only writes fail Guard C, documented signatures pass
e3s1_ac1_desc="strict session_commit rejects a prose-only touch naming the rendering and accepts the documented signature"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_product_governance_mechanisms.py::test_guard_c_generic_prose_write_rejected tests/test_product_governance_mechanisms.py::test_guard_c_documented_signature_write_passes >/dev/null 2>&1); then
    record_pass "NEW S1@e3-product-governance AC-1" "$e3s1_ac1_desc"
else
    record_fail "NEW S1@e3-product-governance AC-1" "$e3s1_ac1_desc"
fi

# [NEW S1@e3-product-governance AC-2] verified Guard C honors documented articles across symbol kinds
e3s1_ac2_desc="verified articles already documenting pass, method rename/removal/class/var renderings hold, non-Python rendering is substring-checked, and writes take precedence over verified"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_product_governance_mechanisms.py::test_guard_c_verified_article_already_documenting_passes tests/test_product_governance_mechanisms.py::test_guard_c_method_rename_and_removal_rendering tests/test_product_governance_mechanisms.py::test_guard_c_non_python_rendering tests/test_product_governance_mechanisms.py::test_guard_c_writes_precedence_over_verified >/dev/null 2>&1); then
    record_pass "NEW S1@e3-product-governance AC-2" "$e3s1_ac2_desc"
else
    record_fail "NEW S1@e3-product-governance AC-2" "$e3s1_ac2_desc"
fi

# [NEW S1@e3-product-governance AC-3] decisions reject applies_to at write and lint, migration strips it
e3s1_ac3_desc="decision applies_to is rejected by validation, session_commit, and lint, and no repository decision declares applies_to"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_product_governance_mechanisms.py::test_decision_applies_to_rejected_at_write_and_lint tests/test_product_governance_mechanisms.py::test_repository_decisions_have_no_applies_to >/dev/null 2>&1) \
    && ! grep -q '^applies_to:' "$REPO_ROOT"/.brain-79/decisions/*.md; then
    record_pass "NEW S1@e3-product-governance AC-3" "$e3s1_ac3_desc"
else
    record_fail "NEW S1@e3-product-governance AC-3" "$e3s1_ac3_desc"
fi

# [NEW S1@e3-product-governance AC-4] roadmap wildcards across sections fail lint
e3s1_ac4_desc="roadmap_inter_section_wildcard errors only for cross-section wildcards, not own-section, explicit-path, or non-roadmap articles"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_product_governance_mechanisms.py::test_roadmap_inter_section_wildcard_lint >/dev/null 2>&1); then
    record_pass "NEW S1@e3-product-governance AC-4" "$e3s1_ac4_desc"
else
    record_fail "NEW S1@e3-product-governance AC-4" "$e3s1_ac4_desc"
fi

# [NEW S1@e3-product-governance AC-5] one size predicate, near-ceiling info at the boundary
e3s1_ac5_desc="decisions are exempt from the size ceiling at write and lint, and near_byte_ceiling fires at 17408 bytes but not 17407"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_product_governance_mechanisms.py::test_unified_size_rule_exempts_decisions_everywhere tests/test_product_governance_mechanisms.py::test_near_byte_ceiling_boundary >/dev/null 2>&1); then
    record_pass "NEW S1@e3-product-governance AC-5" "$e3s1_ac5_desc"
else
    record_fail "NEW S1@e3-product-governance AC-5" "$e3s1_ac5_desc"
fi

# [NEW S2@e3-product-governance AC-6] doctor SCHEMA parity warns on divergence and passes when synced
e3s2_ac6_desc="protocol_sync warns naming a missing canonical key and a changed product/ enum cell, passes when synced, and run_doctor states 9-point"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_product_governance_mechanisms.py::test_doctor_schema_parity_warns_on_divergence_and_passes_when_synced tests/test_product_governance_mechanisms.py::test_doctor_docstring_states_nine_point >/dev/null 2>&1); then
    record_pass "NEW S2@e3-product-governance AC-6" "$e3s2_ac6_desc"
else
    record_fail "NEW S2@e3-product-governance AC-6" "$e3s2_ac6_desc"
fi

# [NEW S2@e3-product-governance AC-7] lint text report shows the hidden remainder count
e3s2_ac7_desc="lint text report appends +7 more after entry 50 of 57 infos and shows no more line at exactly 50"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_product_governance_mechanisms.py::test_lint_report_plus_n_more_line >/dev/null 2>&1); then
    record_pass "NEW S2@e3-product-governance AC-7" "$e3s2_ac7_desc"
else
    record_fail "NEW S2@e3-product-governance AC-7" "$e3s2_ac7_desc"
fi

# [NEW S3@e3-product-governance AC-8] coverage excludes collapse false positives and lint equals stats
e3s3_ac8_desc="coverage_exclude parsing and exclusion fixtures hold, absent key behaves as today, and candidate lint uncovered equals stats ungoverned at 4"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_product_governance_mechanisms.py::test_coverage_exclude_absent_key_behaves_as_today tests/test_product_governance_mechanisms.py::test_coverage_exclude_present_excludes_fixture_and_nested tests/test_product_governance_mechanisms.py::test_coverage_exclude_invalid_shape_rejected tests/test_product_governance_mechanisms.py::test_coverage_parity_lint_and_stats_on_repository >/dev/null 2>&1); then
    record_pass "NEW S3@e3-product-governance AC-8" "$e3s3_ac8_desc"
else
    record_fail "NEW S3@e3-product-governance AC-8" "$e3s3_ac8_desc"
fi

# [NEW S3@e3-product-governance AC-9] cache gitignore entry repairs installs and doctor covers it
e3s3_ac9_desc=".cache/ joins derived gitignore entries, sync repairs existing files, fresh inits include it, and doctor warns naming .cache/ when the entry is missing"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_product_governance_mechanisms.py::test_cache_gitignore_entry_and_doctor_coverage >/dev/null 2>&1); then
    record_pass "NEW S3@e3-product-governance AC-9" "$e3s3_ac9_desc"
else
    record_fail "NEW S3@e3-product-governance AC-9" "$e3s3_ac9_desc"
fi

# [NEW S3@e3-product-governance AC-10] colon normalization lands corpus-wide without rewriting synthesis
e3s3_ac10_desc="candidate wiki has zero capital-after-bullet-colon lines (base 98 in 23), colon migration preserves synthesis, and repository protocol_sync is ok"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_product_governance_mechanisms.py::test_repository_wiki_has_no_capital_after_bullet_colon tests/test_product_governance_mechanisms.py::test_colon_migration_is_synthesis_preserving tests/test_product_governance_mechanisms.py::test_doctor_protocol_sync_ok_on_repository >/dev/null 2>&1); then
    record_pass "NEW S3@e3-product-governance AC-10" "$e3s3_ac10_desc"
else
    record_fail "NEW S3@e3-product-governance AC-10" "$e3s3_ac10_desc"
fi

# [NEW S4@e3-product-governance AC-11] battery, confinement, and validator scope stay green
e3s4_ac11_desc="candidate diff confinement holds against base and the frozen battery subset (lint, ci-check, specs governance, golden, release-docs, public-readiness) exits 0"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_product_governance_mechanisms.py::test_candidate_diff_confinement >/dev/null 2>&1) \
    && run_b79 "$REPO_ROOT" lint --strict >/dev/null 2>&1 \
    && run_b79 "$REPO_ROOT" ci-check --enforcement strict >/dev/null 2>&1 \
    && (cd "$REPO_ROOT" && uv run pytest -q tests/test_specs_governance.py tests/test_transitive_drift_and_ripple.py::test_golden_wiki_blueprint_verification tests/test_phase11_release_docs.py tests/test_public_readiness.py >/dev/null 2>&1); then
    record_pass "NEW S4@e3-product-governance AC-11" "$e3s4_ac11_desc"
else
    record_fail "NEW S4@e3-product-governance AC-11" "$e3s4_ac11_desc"
fi

# [NEW S1@bounded--retrieval-d33ae338 AC-1] caps bound total rank output at 1/2/4/8
brs1_ac1_desc="rank counts at caps 1,2,4,8 stay at most the cap (exactly 1 at cap 1) with non-increasing scores on the 14-case regression set"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_bounded_retrieval.py::test_retrieval_caps_bound_total_at_1_2_4_8 >/dev/null 2>&1); then
    record_pass "NEW S1@bounded--retrieval-d33ae338 AC-1" "$brs1_ac1_desc"
else
    record_fail "NEW S1@bounded--retrieval-d33ae338 AC-1" "$brs1_ac1_desc"
fi

# [NEW S1@bounded--retrieval-d33ae338 AC-2] expansion weighted, ceilinged, deduplicated, never above signal 1
brs1_ac2_desc="expansion scores exactly min(25.0, 0.25*source), a primary decision appears once, and a 100.0 path source ranks above its expansion"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_bounded_retrieval.py::test_expansion_weighting_formula_and_ceiling tests/test_bounded_retrieval.py::test_expansion_deduplicates_against_primaries tests/test_bounded_retrieval.py::test_expansion_never_outranks_signal1_primary >/dev/null 2>&1); then
    record_pass "NEW S1@bounded--retrieval-d33ae338 AC-2" "$brs1_ac2_desc"
else
    record_fail "NEW S1@bounded--retrieval-d33ae338 AC-2" "$brs1_ac2_desc"
fi

# [NEW S1@bounded--retrieval-d33ae338 AC-3] context text English, monotonic, count-consistent
brs1_ac3_desc="ranked and fallback context lines are the pinned English strings with non-increasing scores, matching rank counts, and exact empty-wiki return"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_bounded_retrieval.py::test_context_text_english_monotonic_and_count_matches_rank tests/test_bounded_retrieval.py::test_context_fallback_and_empty_wiki_english >/dev/null 2>&1); then
    record_pass "NEW S1@bounded--retrieval-d33ae338 AC-3" "$brs1_ac3_desc"
else
    record_fail "NEW S1@bounded--retrieval-d33ae338 AC-3" "$brs1_ac3_desc"
fi

# [NEW S2@bounded--retrieval-d33ae338 AC-4] orient never exceeds 64000 with exact tail accounting
brs2_ac4_desc="orient at defaults stays at most 64000 chars with at most 4 surfaced on the regression set, and the large fixture sheds manifest entries in ranked order with the overflow line"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_bounded_retrieval.py::test_orient_regression_budget_never_exceeds_64000 tests/test_bounded_retrieval.py::test_orient_budget_manifest_and_surfaced_counts_on_large_fixture >/dev/null 2>&1); then
    record_pass "NEW S2@bounded--retrieval-d33ae338 AC-4" "$brs2_ac4_desc"
else
    record_fail "NEW S2@bounded--retrieval-d33ae338 AC-4" "$brs2_ac4_desc"
fi

# [NEW S3@bounded--retrieval-d33ae338 AC-5] path governors stay in the first two results
brs3_ac5_desc="pinned path governors rank within the first two results at top_n=4 for S0b and S1-S7"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_bounded_retrieval.py::test_retrieval_regression_governors_in_first_two_on_path_queries >/dev/null 2>&1); then
    record_pass "NEW S3@bounded--retrieval-d33ae338 AC-5" "$brs3_ac5_desc"
else
    record_fail "NEW S3@bounded--retrieval-d33ae338 AC-5" "$brs3_ac5_desc"
fi

# [NEW S3@bounded--retrieval-d33ae338 AC-6] keyword governors survive and unscoped orient stays lean
brs3_ac6_desc="D2 feature ranks in the first two, D2/D4/D5 decisions appear within top_n=8, and unscoped orient on the repository wiki stays at most 8192 chars"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_bounded_retrieval.py::test_retrieval_regression_keyword_governors_present tests/test_bounded_retrieval.py::test_orient_without_task_stays_lean_on_repository_wiki >/dev/null 2>&1); then
    record_pass "NEW S3@bounded--retrieval-d33ae338 AC-6" "$brs3_ac6_desc"
else
    record_fail "NEW S3@bounded--retrieval-d33ae338 AC-6" "$brs3_ac6_desc"
fi

# [NEW S3@bounded--retrieval-d33ae338 AC-7] help text, superseded assertions, wiki manuals, and ADR-027 land confined
brs3_ac7_desc="hard-cap help strings render in CLI help and MCP docstrings, superseded tests assert bounded behavior, manuals state bounded context, and ADR-027 declares no applies_to"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_bounded_retrieval.py::test_retrieval_help_text_states_hard_cap tests/test_context.py::test_4_empty_extraction_fallback tests/test_context.py::test_5_empty_wiki tests/test_phase2_adversarial.py::test_defect_1_adr_expansion_counts_inside_effective_max tests/test_transitive_drift_and_ripple.py::test_ac_b3_orient_returns_bounded_signal1_articles tests/test_phase19_hierarchical_index.py::test_orient_total_chars_respects_budget_with_manifest_overflow >/dev/null 2>&1) \
    && grep -q 'bounded governing context' "$REPO_ROOT/.brain-79/features/transitive-drift-and-ripple-guards.md" \
    && test -f "$REPO_ROOT/.brain-79/decisions/adr-027-bounded-retrieval-hard-caps.md" \
    && ! grep -q '^applies_to:' "$REPO_ROOT/.brain-79/decisions/adr-027-bounded-retrieval-hard-caps.md"; then
    record_pass "NEW S3@bounded--retrieval-d33ae338 AC-7" "$brs3_ac7_desc"
else
    record_fail "NEW S3@bounded--retrieval-d33ae338 AC-7" "$brs3_ac7_desc"
fi

# [NEW S4@bounded--retrieval-d33ae338 AC-8] battery, confinement, and validator scope stay green
brs4_ac8_desc="candidate diff confinement holds against base and the frozen battery subset (lint, ci-check, specs governance, golden, release-docs, public-readiness) exits 0"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_bounded_retrieval.py::test_candidate_diff_confinement >/dev/null 2>&1) \
    && run_b79 "$REPO_ROOT" lint --strict >/dev/null 2>&1 \
    && run_b79 "$REPO_ROOT" ci-check --enforcement strict >/dev/null 2>&1 \
    && (cd "$REPO_ROOT" && uv run pytest -q tests/test_specs_governance.py tests/test_transitive_drift_and_ripple.py::test_golden_wiki_blueprint_verification tests/test_phase11_release_docs.py tests/test_public_readiness.py >/dev/null 2>&1); then
    record_pass "NEW S4@bounded--retrieval-d33ae338 AC-8" "$brs4_ac8_desc"
else
    record_fail "NEW S4@bounded--retrieval-d33ae338 AC-8" "$brs4_ac8_desc"
fi

# [NEW S1@e5-content-sync AC-1] root docs state measured counts, drift store, and hierarchical indexes
e5s1_ac1_desc="root docs match live CLI/MCP/doctor counts with drift.lock as primary store and hierarchical indexes, and ARCHITECTURE.md names all 51 live modules by full path exactly once"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_content_synchronization.py::test_root_docs_match_live_counts_and_module_map >/dev/null 2>&1); then
    record_pass "NEW S1@e5-content-sync AC-1" "$e5s1_ac1_desc"
else
    record_fail "NEW S1@e5-content-sync AC-1" "$e5s1_ac1_desc"
fi

# [NEW S2@e5-content-sync AC-7] signature sample coverage reaches the 63/125 floor
e5s2_ac7_desc="sampled public functions render real signatures in owning manuals at or above the 63 of 125 floor, and named constants satisfy the proximity rule"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_content_synchronization.py::test_signature_sample_coverage_floor tests/test_content_synchronization.py::test_named_constants_documented_in_owning_manuals >/dev/null 2>&1); then
    record_pass "NEW S2@e5-content-sync AC-7" "$e5s2_ac7_desc"
else
    record_fail "NEW S2@e5-content-sync AC-7" "$e5s2_ac7_desc"
fi

# [NEW S3@e5-content-sync AC-9] feature.version semantics are decided and applied corpus-wide
e5s3_ac9_desc="ADR-028 defines feature.version semantics and materially changed feature manuals carry the package version with git-date last_updated"
if (cd "$REPO_ROOT" && uv run pytest -q tests/test_content_synchronization.py::test_feature_version_semantics_applied >/dev/null 2>&1); then
    record_pass "NEW S3@e5-content-sync AC-9" "$e5s3_ac9_desc"
else
    record_fail "NEW S3@e5-content-sync AC-9" "$e5s3_ac9_desc"
fi

# [NEW S2@e6-generator-process-rules AC-4] templates and generated copies carry all seven distillation rule tokens as literal substrings within a confined non-empty candidate diff
e6_allowlist_pattern='^tests/test_(product_governance_mechanisms|bounded_retrieval|content_synchronization|generator_process_rules)\.py$|^smoke\.sh$|^src/brain79/templates/(AGENTS|HARNESS_COMPACT|SCHEMA|SCHEMA_GENERAL|SKILL)\.md$|^AGENTS\.md$|^CLAUDE\.md$|^\.cursor/rules/brain79\.mdc$|^\.github/copilot-instructions\.md$|^\.agents/plugins/brain79/skills/brain79-wiki/SKILL\.md$|^USER_GUIDE\.md$|^docs/wiki-quality-reaudit-2026-12\.md$|^specs/2026-12-generator-process-rules\.md$|^specs/evidence/2026-12-generator-process-rules/.*$|^\.brain-79/.*$'
e6s2_ac4_desc="templates and generated copies carry all seven distillation rule tokens as literal substrings within a confined non-empty candidate diff"
e6s2_ac4_base="7ed9ec2dc5b16257c955fac804337e18401e0c66"
e6s2_ac4_changed="$(git -C "$REPO_ROOT" diff --name-only "$e6s2_ac4_base" 2>/dev/null)"
e6s2_ac4_disallowed="$(printf '%s\n' "$e6s2_ac4_changed" | grep -Ev "$e6_allowlist_pattern" || true)"
if git -C "$REPO_ROOT" rev-parse "$e6s2_ac4_base^{commit}" >/dev/null 2>&1 && [ -n "$e6s2_ac4_changed" ] && [ -z "$e6s2_ac4_disallowed" ] && (
    for e6_file in src/brain79/templates/SCHEMA.md src/brain79/templates/SCHEMA_GENERAL.md src/brain79/templates/AGENTS.md src/brain79/templates/HARNESS_COMPACT.md src/brain79/templates/SKILL.md AGENTS.md CLAUDE.md .cursor/rules/brain79.mdc .github/copilot-instructions.md .agents/plugins/brain79/skills/brain79-wiki/SKILL.md; do
        for e6_tok in 'synthesize in place or reject' 'never paste raw tool output' 'decision articles never declare applies_to' 'roadmap*.md articles never govern other sections' 'signature with its parameters' 'green-close or no close' 'last_updated in the same commit'; do
            grep -Fq -- "$e6_tok" "$REPO_ROOT/$e6_file" || exit 1
        done
    done
); then
    record_pass "NEW S2@e6-generator-process-rules AC-4" "$e6s2_ac4_desc"
else
    record_fail "NEW S2@e6-generator-process-rules AC-4" "$e6s2_ac4_desc"
fi

# [NEW S2@e6-generator-process-rules AC-5] long surfaces carry the distillation tokens, mechanism pointers, and green-close commands within a confined non-empty candidate diff
e6s2_ac5_desc="long surfaces carry the distillation tokens, mechanism pointers, and green-close commands within a confined non-empty candidate diff"
e6s2_ac5_base="7ed9ec2dc5b16257c955fac804337e18401e0c66"
e6s2_ac5_changed="$(git -C "$REPO_ROOT" diff --name-only "$e6s2_ac5_base" 2>/dev/null)"
e6s2_ac5_disallowed="$(printf '%s\n' "$e6s2_ac5_changed" | grep -Ev "$e6_allowlist_pattern" || true)"
if git -C "$REPO_ROOT" rev-parse "$e6s2_ac5_base^{commit}" >/dev/null 2>&1 && [ -n "$e6s2_ac5_changed" ] && [ -z "$e6s2_ac5_disallowed" ] && (
    for e6_file in src/brain79/templates/SCHEMA.md src/brain79/templates/SCHEMA_GENERAL.md src/brain79/templates/SKILL.md USER_GUIDE.md .brain-79/SCHEMA.md; do
        for e6_tok in 'synthesize in place or reject' 'never paste raw tool output' 'decision articles never declare applies_to' 'roadmap*.md articles never govern other sections' 'signature with its parameters' 'green-close or no close' 'last_updated in the same commit' 'append_only_distillation_scar' 'distillation_scar_echo' 'guard_c_signature_missing' 'uv run brain79 lint --strict' 'uv run brain79 ci-check --enforcement strict'; do
            grep -Fq -- "$e6_tok" "$REPO_ROOT/$e6_file" || exit 1
        done
    done
); then
    record_pass "NEW S2@e6-generator-process-rules AC-5" "$e6s2_ac5_desc"
else
    record_fail "NEW S2@e6-generator-process-rules AC-5" "$e6s2_ac5_desc"
fi

# [NEW S3@e6-generator-process-rules AC-7] re-audit doc carries H-01 to H-11 sections with verdict lines within a confined non-empty candidate diff
e6s3_ac7_desc="re-audit doc carries H-01 to H-11 sections with verdict lines within a confined non-empty candidate diff"
e6s3_ac7_base="7ed9ec2dc5b16257c955fac804337e18401e0c66"
e6s3_ac7_changed="$(git -C "$REPO_ROOT" diff --name-only "$e6s3_ac7_base" 2>/dev/null)"
e6s3_ac7_disallowed="$(printf '%s\n' "$e6s3_ac7_changed" | grep -Ev "$e6_allowlist_pattern" || true)"
if git -C "$REPO_ROOT" rev-parse "$e6s3_ac7_base^{commit}" >/dev/null 2>&1 && [ -n "$e6s3_ac7_changed" ] && [ -z "$e6s3_ac7_disallowed" ] && [ -f "$REPO_ROOT/docs/wiki-quality-reaudit-2026-12.md" ] && (
    for e6_h in 01 02 03 04 05 06 07 08 09 10 11; do
        grep -Eq "^## H-$e6_h:" "$REPO_ROOT/docs/wiki-quality-reaudit-2026-12.md" || exit 1
    done
    [ "$(grep -Ec '^Verdict: (closed|open)$' "$REPO_ROOT/docs/wiki-quality-reaudit-2026-12.md")" -ge 11 ]
); then
    record_pass "NEW S3@e6-generator-process-rules AC-7" "$e6s3_ac7_desc"
else
    record_fail "NEW S3@e6-generator-process-rules AC-7" "$e6s3_ac7_desc"
fi

# [NEW S3@e6-generator-process-rules AC-8] candidate diff vs E6 stage base is non-empty and confined to the C-21 allowlist
e6s3_ac8_desc="candidate diff vs E6 stage base is non-empty and confined to the C-21 allowlist"
e6s3_ac8_base="7ed9ec2dc5b16257c955fac804337e18401e0c66"
e6s3_ac8_changed="$(git -C "$REPO_ROOT" diff --name-only "$e6s3_ac8_base" 2>/dev/null)"
e6s3_ac8_disallowed="$(printf '%s\n' "$e6s3_ac8_changed" | grep -Ev "$e6_allowlist_pattern" || true)"
if git -C "$REPO_ROOT" rev-parse "$e6s3_ac8_base^{commit}" >/dev/null 2>&1 && [ -n "$e6s3_ac8_changed" ] && [ -z "$e6s3_ac8_disallowed" ]; then
    record_pass "NEW S3@e6-generator-process-rules AC-8" "$e6s3_ac8_desc"
else
    record_fail "NEW S3@e6-generator-process-rules AC-8" "$e6s3_ac8_desc"
fi

# [NEW S1@wiki--commit--sync-030eb3f9 AC-14] init installs hook v2 with shebang, v2 marker, set -e, PATH, lint --strict, and wiki regex anchors
s1_hook_desc="brain79 init installs pre-commit hook v2 with C-14 literal anchors"
S1_HOOK_DIR="$TMP_BASE/wiki_commit_sync_hook"
mkdir -p "$S1_HOOK_DIR/src"
printf 'x = 1\n' > "$S1_HOOK_DIR/src/auth.py"
git -C "$S1_HOOK_DIR" init -q -b main
git -C "$S1_HOOK_DIR" config user.email "smoke@example.com"
git -C "$S1_HOOK_DIR" config user.name "Smoke"
run_b79 "$S1_HOOK_DIR" init >/dev/null 2>&1
cat > "$S1_HOOK_DIR/auth_article.md" <<'EOF'
---
type: feature
summary: auth module governance
status: shipped
version: 1.0.0
applies_to:
  - src/auth.py
last_updated: 2026-12-16
---

# Auth

## Overview

Auth governance.

[← Back to Index](../INDEX.md)
EOF
run_b79 "$S1_HOOK_DIR" write features/auth.md --content-file "$S1_HOOK_DIR/auth_article.md" >/dev/null 2>&1
git -C "$S1_HOOK_DIR" add -A >/dev/null 2>&1
git -C "$S1_HOOK_DIR" commit -q --no-verify -m "s1 fixture" >/dev/null 2>&1
s1_hook_path="$S1_HOOK_DIR/.git/hooks/pre-commit"
if [ "$(sed -n '1p' "$s1_hook_path" 2>/dev/null)" = '#!/usr/bin/env bash' ] \
    && [ "$(sed -n '2p' "$s1_hook_path" 2>/dev/null)" = '# brain-79 pre-commit hook v2' ] \
    && grep -qx 'set -e' "$s1_hook_path" \
    && grep -qF 'lint --strict' "$s1_hook_path" \
    && grep -qF '^\.brain-79/(.*\.md|drift\.lock)$' "$s1_hook_path"; then
    record_pass "NEW S1@wiki--commit--sync-030eb3f9 AC-14" "$s1_hook_desc"
else
    record_fail "NEW S1@wiki--commit--sync-030eb3f9 AC-14" "$s1_hook_desc"
fi

# [NEW S1@wiki--commit--sync-030eb3f9 AC-3] strict blocks governed drift with block message; balanced warns without --no-verify
s1_ac3_desc="staged governed drift blocks in strict mode with checklist and warns in balanced mode"
printf 'x = 2\n' > "$S1_HOOK_DIR/src/auth.py"
git -C "$S1_HOOK_DIR" add src/auth.py >/dev/null 2>&1
s1_strict_err="$TMP_BASE/s1_strict.err"
(cd "$S1_HOOK_DIR" && "$s1_hook_path") >/dev/null 2>"$s1_strict_err"
s1_strict_rc=$?
python3 - "$S1_HOOK_DIR/.brain-79/SCHEMA.md" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1])
p.write_text(p.read_text(encoding="utf-8").replace("enforcement: strict", "enforcement: balanced", 1), encoding="utf-8", newline="\n")
PY
s1_warn_err="$TMP_BASE/s1_warn.err"
(cd "$S1_HOOK_DIR" && "$s1_hook_path") >/dev/null 2>"$s1_warn_err"
s1_warn_rc=$?
if [ "$s1_strict_rc" -eq 1 ] \
    && [ "$(head -n 1 "$s1_strict_err")" = 'brain79 wiki sync check: block' ] \
    && grep -qx 'stale article: features/auth.md triggered by: src/auth.py' "$s1_strict_err" \
    && grep -qx -- '- Features added, modified, or removed?' "$s1_strict_err" \
    && grep -qxF 'Skip only this check: BRAIN79_SKIP_WIKI_CHECK=1 git commit' "$s1_strict_err" \
    && grep -qxF 'Bypass all hooks: git commit --no-verify' "$s1_strict_err" \
    && [ "$s1_warn_rc" -eq 0 ] \
    && [ "$(head -n 1 "$s1_warn_err")" = 'brain79 wiki sync check: warn' ] \
    && ! grep -q -- '--no-verify' "$s1_warn_err"; then
    record_pass "NEW S1@wiki--commit--sync-030eb3f9 AC-3" "$s1_ac3_desc"
else
    record_fail "NEW S1@wiki--commit--sync-030eb3f9 AC-3" "$s1_ac3_desc"
fi

# [NEW S1@wiki--commit--sync-030eb3f9 AC-5] BRAIN79_SKIP_WIKI_CHECK=1 skips only the new stale-set check
s1_ac5_desc="BRAIN79_SKIP_WIKI_CHECK=1 skips the stale check silently with exit 0"
s1_skip_err="$TMP_BASE/s1_skip.err"
(cd "$S1_HOOK_DIR" && BRAIN79_SKIP_WIKI_CHECK=1 "$s1_hook_path") >/dev/null 2>"$s1_skip_err"
s1_skip_rc=$?
if [ "$s1_skip_rc" -eq 0 ] && [ ! -s "$s1_skip_err" ]; then
    record_pass "NEW S1@wiki--commit--sync-030eb3f9 AC-5" "$s1_ac5_desc"
else
    record_fail "NEW S1@wiki--commit--sync-030eb3f9 AC-5" "$s1_ac5_desc"
fi

# [NEW S1@wiki--commit--sync-030eb3f9 AC-16] malformed index drift.lock fails closed with lock-error in strict mode
s1_ac16_desc="malformed index drift.lock emits only the lock-error line and blocks in strict mode"
S1_LOCK_DIR="$TMP_BASE/wiki_commit_sync_lock"
mkdir -p "$S1_LOCK_DIR/src"
printf 'x = 1\n' > "$S1_LOCK_DIR/src/auth.py"
git -C "$S1_LOCK_DIR" init -q -b main
git -C "$S1_LOCK_DIR" config user.email "smoke@example.com"
git -C "$S1_LOCK_DIR" config user.name "Smoke"
run_b79 "$S1_LOCK_DIR" init >/dev/null 2>&1
run_b79 "$S1_LOCK_DIR" write features/auth.md --content-file "$S1_HOOK_DIR/auth_article.md" >/dev/null 2>&1
git -C "$S1_LOCK_DIR" add -A >/dev/null 2>&1
git -C "$S1_LOCK_DIR" commit -q --no-verify -m "s1 lock fixture" >/dev/null 2>&1
s1_bad_oid="$(printf '{not json\n' | git -C "$S1_LOCK_DIR" hash-object -w --stdin)"
git -C "$S1_LOCK_DIR" update-index --cacheinfo "100644,$s1_bad_oid,.brain-79/drift.lock" >/dev/null 2>&1
git -C "$S1_LOCK_DIR" commit -q --no-verify -m "malformed lock" >/dev/null 2>&1
printf 'x = 2\n' > "$S1_LOCK_DIR/src/auth.py"
git -C "$S1_LOCK_DIR" add src/auth.py >/dev/null 2>&1
s1_lock_err="$TMP_BASE/s1_lock.err"
(cd "$S1_LOCK_DIR" && "$S1_LOCK_DIR/.git/hooks/pre-commit") >/dev/null 2>"$s1_lock_err"
s1_lock_rc=$?
if [ "$s1_lock_rc" -eq 1 ] && [ "$(cat "$s1_lock_err")" = 'brain79 wiki sync check: lock-error' ]; then
    record_pass "NEW S1@wiki--commit--sync-030eb3f9 AC-16" "$s1_ac16_desc"
else
    record_fail "NEW S1@wiki--commit--sync-030eb3f9 AC-16" "$s1_ac16_desc"
fi

# [NEW S2@wiki--commit--sync-030eb3f9 AC-9] doctor reports exactly one hook status token per C-9 precedence
wiki_s2_ac9_desc="doctor git_hooks message carries hook status: current, missing, and third-party tokens across hook states"
WIKI_S2_DIR="$TMP_BASE/wiki_commit_sync_s2"
mkdir -p "$WIKI_S2_DIR/src"
printf 'x = 1\n' > "$WIKI_S2_DIR/src/auth.py"
git -C "$WIKI_S2_DIR" init -q -b main
git -C "$WIKI_S2_DIR" config user.email "smoke@example.com"
git -C "$WIKI_S2_DIR" config user.name "Smoke"
run_b79 "$WIKI_S2_DIR" init >/dev/null 2>&1
WIKI_S2_HOOK="$WIKI_S2_DIR/.git/hooks/pre-commit"
cat > "$TMP_BASE/wiki_s2_v1_hook" <<'EOF'
#!/usr/bin/env bash
# brain-79 pre-commit hook: validate wiki changes via lint --strict
set -e

# Augment PATH so non-interactive shells and GUI clients locate brain79
export PATH="$PATH:$HOME/.local/bin:$HOME/.cargo/bin:$XDG_BIN_HOME:$USERPROFILE/.local/bin"

# Find staged wiki files
STAGED=$(git diff --cached --name-only --diff-filter=ACM | grep -E "^\.brain-79/(.*\.md|drift\.lock)$" || true)
if [ -z "$STAGED" ]; then
    exit 0
fi

# Run lint --strict (fails on issues, blocks commit)
brain79 --project-root . lint --strict
EOF
wiki_s2_doctor_out="$(run_b79 "$WIKI_S2_DIR" doctor 2>&1)"
wiki_s2_ac9_ok=1
printf '%s' "$wiki_s2_doctor_out" | grep -qF 'hook status: current' || wiki_s2_ac9_ok=0
if [ "$(printf '%s' "$wiki_s2_doctor_out" | grep -oF 'hook status:' | wc -l | tr -d ' ')" != "1" ]; then wiki_s2_ac9_ok=0; fi
rm -f "$WIKI_S2_HOOK"
wiki_s2_doctor_out="$(run_b79 "$WIKI_S2_DIR" doctor 2>&1)"
printf '%s' "$wiki_s2_doctor_out" | grep -qF 'hook status: missing' || wiki_s2_ac9_ok=0
printf '#!/bin/sh\nnpx lint-staged\n' > "$WIKI_S2_HOOK"
chmod +x "$WIKI_S2_HOOK"
wiki_s2_doctor_out="$(run_b79 "$WIKI_S2_DIR" doctor 2>&1)"
printf '%s' "$wiki_s2_doctor_out" | grep -qF 'hook status: third-party' || wiki_s2_ac9_ok=0
if [ "$wiki_s2_ac9_ok" -eq 1 ]; then
    record_pass "NEW S2@wiki--commit--sync-030eb3f9 AC-9" "$wiki_s2_ac9_desc"
else
    record_fail "NEW S2@wiki--commit--sync-030eb3f9 AC-9" "$wiki_s2_ac9_desc"
fi

# [NEW S2@wiki--commit--sync-030eb3f9 AC-10] sync upgrades outdated v1 hook, preserves local/third-party, honors --no-git-hooks --upgrade
wiki_s2_ac10_desc="update-project upgrades outdated hook to v2 with exec bits, preserves third-party and locally-modified hooks, and init --upgrade --no-git-hooks leaves hooks untouched"
wiki_s2_ac10_ok=1
cp "$TMP_BASE/wiki_s2_v1_hook" "$WIKI_S2_HOOK"
chmod 640 "$WIKI_S2_HOOK"
run_b79 "$WIKI_S2_DIR" update-project >/dev/null 2>&1
[ "$(sed -n '2p' "$WIKI_S2_HOOK" 2>/dev/null)" = '# brain-79 pre-commit hook v2' ] || wiki_s2_ac10_ok=0
python3 - "$WIKI_S2_HOOK" <<'PY' || wiki_s2_ac10_ok=0
import os, stat, sys
mode = stat.S_IMODE(os.lstat(sys.argv[1]).st_mode)
sys.exit(0 if mode == (0o640 | 0o111) else 1)
PY
printf '#!/bin/sh\n# brain-79 pre-commit hook custom\necho local\n' > "$WIKI_S2_HOOK"
chmod 755 "$WIKI_S2_HOOK"
cp "$WIKI_S2_HOOK" "$TMP_BASE/wiki_s2_local_hook"
run_b79 "$WIKI_S2_DIR" update-project >/dev/null 2>&1
cmp -s "$WIKI_S2_HOOK" "$TMP_BASE/wiki_s2_local_hook" || wiki_s2_ac10_ok=0
printf '#!/bin/sh\nnpx lint-staged\n' > "$WIKI_S2_HOOK"
chmod 755 "$WIKI_S2_HOOK"
cp "$WIKI_S2_HOOK" "$TMP_BASE/wiki_s2_third_party_hook"
run_b79 "$WIKI_S2_DIR" update-project >/dev/null 2>&1
cmp -s "$WIKI_S2_HOOK" "$TMP_BASE/wiki_s2_third_party_hook" || wiki_s2_ac10_ok=0
python3 - "$WIKI_S2_HOOK" <<'PY' || wiki_s2_ac10_ok=0
import os, stat, sys
mode = stat.S_IMODE(os.lstat(sys.argv[1]).st_mode)
sys.exit(0 if mode == 0o755 else 1)
PY
cp "$TMP_BASE/wiki_s2_v1_hook" "$WIKI_S2_HOOK"
chmod 644 "$WIKI_S2_HOOK"
run_b79 "$WIKI_S2_DIR" init --upgrade --no-git-hooks >/dev/null 2>&1
cmp -s "$WIKI_S2_HOOK" "$TMP_BASE/wiki_s2_v1_hook" || wiki_s2_ac10_ok=0
if [ "$wiki_s2_ac10_ok" -eq 1 ]; then
    record_pass "NEW S2@wiki--commit--sync-030eb3f9 AC-10" "$wiki_s2_ac10_desc"
else
    record_fail "NEW S2@wiki--commit--sync-030eb3f9 AC-10" "$wiki_s2_ac10_desc"
fi

# [NEW S3@wiki--commit--sync-030eb3f9 AC-11] on-demand sentence in 3 template sources + 5 generated copies, AGENTS template <= 6800 bytes
wiki_s3_ac11_desc="all three template sources and five generated copies state the on-demand recording scope sentence and the AGENTS template stays at or under 6800 bytes"
wiki_s3_ac11_ok=1
wiki_s3_s1='On-demand recording applies only to session summaries and session-closing records.'
for wiki_s3_f in src/brain79/templates/AGENTS.md src/brain79/templates/HARNESS_COMPACT.md src/brain79/templates/SKILL.md AGENTS.md CLAUDE.md .cursor/rules/brain79.mdc .github/copilot-instructions.md .agents/plugins/brain79/skills/brain79-wiki/SKILL.md; do
    grep -qF "$wiki_s3_s1" "$wiki_s3_f" || wiki_s3_ac11_ok=0
done
[ "$(wc -c < src/brain79/templates/AGENTS.md | tr -d ' ')" -le 6800 ] || wiki_s3_ac11_ok=0
if [ "$wiki_s3_ac11_ok" -eq 1 ]; then
    record_pass "NEW S3@wiki--commit--sync-030eb3f9 AC-11" "$wiki_s3_ac11_desc"
else
    record_fail "NEW S3@wiki--commit--sync-030eb3f9 AC-11" "$wiki_s3_ac11_desc"
fi

# [NEW S3@wiki--commit--sync-030eb3f9 AC-12] Type C completion sentence in 3 template sources + 5 generated copies
wiki_s3_ac12_desc="all three template sources and five generated copies state the Type C same-commit completion criterion sentence"
wiki_s3_ac12_ok=1
wiki_s3_s2='Updating governing articles in the same commit as the code that changes governed behavior is a completion criterion under Type C triage.'
for wiki_s3_f in src/brain79/templates/AGENTS.md src/brain79/templates/HARNESS_COMPACT.md src/brain79/templates/SKILL.md AGENTS.md CLAUDE.md .cursor/rules/brain79.mdc .github/copilot-instructions.md .agents/plugins/brain79/skills/brain79-wiki/SKILL.md; do
    grep -qF "$wiki_s3_s2" "$wiki_s3_f" || wiki_s3_ac12_ok=0
done
if [ "$wiki_s3_ac12_ok" -eq 1 ]; then
    record_pass "NEW S3@wiki--commit--sync-030eb3f9 AC-12" "$wiki_s3_ac12_desc"
else
    record_fail "NEW S3@wiki--commit--sync-030eb3f9 AC-12" "$wiki_s3_ac12_desc"
fi

# [NEW S3@wiki--commit--sync-030eb3f9 AC-13] matrix behavioral exercise: oversized staged blob blocks (strict), symlink loop warns (balanced), plus inventory of the mapped behavioral tests
wiki_s3_ac13_desc="real hook blocks an oversized staged governed blob in strict mode and warns on a symlink-loop governed path in balanced mode; test_wiki_commit_sync_hook.py defines the mapped fix-s3-c2 behavioral tests"
wiki_s3_ac13_ok=1
for wiki_s3_t in test_lock_missing_version_or_entry_fields_fails_closed test_lock_control_character_in_target_key_fails_closed test_non_regular_index_modes_for_governed_paths_are_stale test_oversized_or_unreadable_governed_blob_is_stale test_symlink_resolution_failures_are_stale_and_match_is_not test_wiki_staged_non_ascii_path_runs_lint_direction_first test_wiki_typechange_and_removal_settle_hook_branches test_no_wiki_project_hook_exits_silently test_hook_matrix_covers_required_cases; do
    grep -qF "def ${wiki_s3_t}(" tests/test_wiki_commit_sync_hook.py || wiki_s3_ac13_ok=0
done
S3_HOOK_DIR="$TMP_BASE/wiki_commit_sync_s3_hook"
mkdir -p "$S3_HOOK_DIR/src"
printf 'x = 1\n' > "$S3_HOOK_DIR/src/auth.py"
git -C "$S3_HOOK_DIR" init -q -b main
git -C "$S3_HOOK_DIR" config user.email "smoke@example.com"
git -C "$S3_HOOK_DIR" config user.name "Smoke"
run_b79 "$S3_HOOK_DIR" init >/dev/null 2>&1
run_b79 "$S3_HOOK_DIR" write features/auth.md --content-file "$S1_HOOK_DIR/auth_article.md" >/dev/null 2>&1
git -C "$S3_HOOK_DIR" add -A >/dev/null 2>&1
git -C "$S3_HOOK_DIR" commit -q --no-verify -m "s3 hook fixture" >/dev/null 2>&1
python3 - "$S3_HOOK_DIR/src/auth.py" <<'PY' || wiki_s3_ac13_ok=0
import pathlib, sys
pathlib.Path(sys.argv[1]).write_bytes(b"x" * (10485760 + 1))
PY
git -C "$S3_HOOK_DIR" add src/auth.py >/dev/null 2>&1
s3_over_err="$TMP_BASE/s3_oversized.err"
(cd "$S3_HOOK_DIR" && "$S3_HOOK_DIR/.git/hooks/pre-commit") >/dev/null 2>"$s3_over_err"
s3_over_rc=$?
[ "$s3_over_rc" -eq 1 ] || wiki_s3_ac13_ok=0
[ "$(head -n 1 "$s3_over_err")" = 'brain79 wiki sync check: block' ] || wiki_s3_ac13_ok=0
grep -qx 'stale article: features/auth.md triggered by: src/auth.py' "$s3_over_err" || wiki_s3_ac13_ok=0
if grep -q 'Traceback' "$s3_over_err"; then wiki_s3_ac13_ok=0; fi
git -C "$S3_HOOK_DIR" restore --staged src/auth.py >/dev/null 2>&1
git -C "$S3_HOOK_DIR" checkout -- src/auth.py >/dev/null 2>&1
python3 - "$S3_HOOK_DIR/.brain-79/SCHEMA.md" <<'PY' || wiki_s3_ac13_ok=0
import pathlib, sys
p = pathlib.Path(sys.argv[1])
p.write_text(p.read_text(encoding="utf-8").replace("enforcement: strict", "enforcement: balanced", 1), encoding="utf-8", newline="\n")
PY
rm -f "$S3_HOOK_DIR/src/auth.py"
ln -s loop.py "$S3_HOOK_DIR/src/auth.py"
ln -s auth.py "$S3_HOOK_DIR/src/loop.py"
git -C "$S3_HOOK_DIR" add src/auth.py >/dev/null 2>&1
s3_loop_err="$TMP_BASE/s3_loop.err"
(cd "$S3_HOOK_DIR" && "$S3_HOOK_DIR/.git/hooks/pre-commit") >/dev/null 2>"$s3_loop_err"
s3_loop_rc=$?
[ "$s3_loop_rc" -eq 0 ] || wiki_s3_ac13_ok=0
[ "$(head -n 1 "$s3_loop_err")" = 'brain79 wiki sync check: warn' ] || wiki_s3_ac13_ok=0
grep -qx 'stale article: features/auth.md triggered by: src/auth.py' "$s3_loop_err" || wiki_s3_ac13_ok=0
if grep -q 'Traceback' "$s3_loop_err"; then wiki_s3_ac13_ok=0; fi
if [ "$wiki_s3_ac13_ok" -eq 1 ]; then
    record_pass "NEW S3@wiki--commit--sync-030eb3f9 AC-13" "$wiki_s3_ac13_desc"
else
    record_fail "NEW S3@wiki--commit--sync-030eb3f9 AC-13" "$wiki_s3_ac13_desc"
fi

# [NEW S3@wiki--commit--sync-030eb3f9 AC-15] force commit flag absent from hook template and policy surfaces
wiki_s3_ac15_desc="the literal force commit flag appears in neither the hook template nor any template source or generated copy"
wiki_s3_ac15_ok=1
if grep -qF 'git commit --force' src/brain79/core/init_project.py; then wiki_s3_ac15_ok=0; fi
for wiki_s3_f in src/brain79/templates/AGENTS.md src/brain79/templates/HARNESS_COMPACT.md src/brain79/templates/SKILL.md AGENTS.md CLAUDE.md .cursor/rules/brain79.mdc .github/copilot-instructions.md .agents/plugins/brain79/skills/brain79-wiki/SKILL.md; do
    if grep -qF 'git commit --force' "$wiki_s3_f"; then wiki_s3_ac15_ok=0; fi
done
if [ "$wiki_s3_ac15_ok" -eq 1 ]; then
    record_pass "NEW S3@wiki--commit--sync-030eb3f9 AC-15" "$wiki_s3_ac15_desc"
else
    record_fail "NEW S3@wiki--commit--sync-030eb3f9 AC-15" "$wiki_s3_ac15_desc"
fi

# [NEW S1@pypi--distribution-0dbe8809 AC-1] publish workflow permission scoping and environment binding
pypi_s1_ac1_desc="pypi.yml parses and test_publish_workflow_permissions_and_environment passes"
pypi_s1_ac1_ok=1
(cd "$REPO_ROOT" && uv run python -c "import yaml; yaml.safe_load(open('.github/workflows/pypi.yml', encoding='utf-8'))") >/dev/null 2>&1 || pypi_s1_ac1_ok=0
(cd "$REPO_ROOT" && uv run pytest -q tests/test_pypi_workflow.py::test_publish_workflow_permissions_and_environment) >/dev/null 2>&1 || pypi_s1_ac1_ok=0
if [ "$pypi_s1_ac1_ok" -eq 1 ]; then
    record_pass "NEW S1@pypi--distribution-0dbe8809 AC-1" "$pypi_s1_ac1_desc"
else
    record_fail "NEW S1@pypi--distribution-0dbe8809 AC-1" "$pypi_s1_ac1_desc"
fi

# [NEW S1@pypi--distribution-0dbe8809 AC-2] tag and artifact guards precede upload
pypi_s1_ac2_desc="test_publish_workflow_guards_precede_upload passes"
pypi_s1_ac2_ok=1
(cd "$REPO_ROOT" && uv run pytest -q tests/test_pypi_workflow.py::test_publish_workflow_guards_precede_upload) >/dev/null 2>&1 || pypi_s1_ac2_ok=0
if [ "$pypi_s1_ac2_ok" -eq 1 ]; then
    record_pass "NEW S1@pypi--distribution-0dbe8809 AC-2" "$pypi_s1_ac2_desc"
else
    record_fail "NEW S1@pypi--distribution-0dbe8809 AC-2" "$pypi_s1_ac2_desc"
fi

# [NEW S1@pypi--distribution-0dbe8809 AC-12] widened top-level id-token permission is rejected
pypi_s1_ac12_desc="test_publish_workflow_rejects_widened_permissions passes"
pypi_s1_ac12_ok=1
(cd "$REPO_ROOT" && uv run pytest -q tests/test_pypi_workflow.py::test_publish_workflow_rejects_widened_permissions) >/dev/null 2>&1 || pypi_s1_ac12_ok=0
if [ "$pypi_s1_ac12_ok" -eq 1 ]; then
    record_pass "NEW S1@pypi--distribution-0dbe8809 AC-12" "$pypi_s1_ac12_desc"
else
    record_fail "NEW S1@pypi--distribution-0dbe8809 AC-12" "$pypi_s1_ac12_desc"
fi

# [NEW S2@pypi--distribution-0dbe8809 AC-3] local build produces exactly one sdist and one wheel named with the package version
PYPI_S2_AC3_DIST="$TMP_BASE/pypi_s2_ac3_dist"
mkdir -p "$PYPI_S2_AC3_DIST"
pypi_s2_expected_version="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$REPO_ROOT/src/brain79/__init__.py" | head -n 1)"
pypi_s2_ac3_desc="uv build into a tmp dir produces exactly one brain79-$pypi_s2_expected_version.tar.gz and one wheel"
(cd "$REPO_ROOT" && uv build --out-dir "$PYPI_S2_AC3_DIST" >/dev/null 2>&1)
pypi_s2_ac3_rc=$?
pypi_s2_ac3_sdist_count="$(find "$PYPI_S2_AC3_DIST" -maxdepth 1 -name 'brain79-*.tar.gz' | wc -l | tr -d ' ')"
pypi_s2_ac3_wheel_count="$(find "$PYPI_S2_AC3_DIST" -maxdepth 1 -name 'brain79-*-py3-none-any.whl' | wc -l | tr -d ' ')"
if [ "$pypi_s2_ac3_rc" -eq 0 ] \
    && [ "$pypi_s2_ac3_sdist_count" -eq 1 ] \
    && [ "$pypi_s2_ac3_wheel_count" -eq 1 ] \
    && [ -f "$PYPI_S2_AC3_DIST/brain79-$pypi_s2_expected_version.tar.gz" ] \
    && [ -f "$PYPI_S2_AC3_DIST/brain79-$pypi_s2_expected_version-py3-none-any.whl" ]; then
    record_pass "NEW S2@pypi--distribution-0dbe8809 AC-3" "$pypi_s2_ac3_desc"
else
    record_fail "NEW S2@pypi--distribution-0dbe8809 AC-3" "$pypi_s2_ac3_desc"
fi

# [NEW S2@pypi--distribution-0dbe8809 AC-4] wheel metadata exposes the polyglot extra and console script
pypi_s2_ac4_desc="test_wheel_metadata_exposes_polyglot_extra_and_script passes"
pypi_s2_ac4_ok=1
(cd "$REPO_ROOT" && uv run pytest -q tests/test_pypi_workflow.py::test_wheel_metadata_exposes_polyglot_extra_and_script) >/dev/null 2>&1 || pypi_s2_ac4_ok=0
if [ "$pypi_s2_ac4_ok" -eq 1 ]; then
    record_pass "NEW S2@pypi--distribution-0dbe8809 AC-4" "$pypi_s2_ac4_desc"
else
    record_fail "NEW S2@pypi--distribution-0dbe8809 AC-4" "$pypi_s2_ac4_desc"
fi

# [NEW S2@pypi--distribution-0dbe8809 AC-13] sdist allowlist holds and wheel-from-sdist carries the full package
pypi_s2_ac13_desc="test_distribution_archives_allowlist_and_templates passes"
pypi_s2_ac13_ok=1
(cd "$REPO_ROOT" && uv run pytest -q tests/test_pypi_workflow.py::test_distribution_archives_allowlist_and_templates) >/dev/null 2>&1 || pypi_s2_ac13_ok=0
if [ "$pypi_s2_ac13_ok" -eq 1 ]; then
    record_pass "NEW S2@pypi--distribution-0dbe8809 AC-13" "$pypi_s2_ac13_desc"
else
    record_fail "NEW S2@pypi--distribution-0dbe8809 AC-13" "$pypi_s2_ac13_desc"
fi

# [NEW S2@pypi--distribution-0dbe8809 AC-14] wheel carries each template exactly once and resources read from the unpacked wheel
pypi_s2_ac14_desc="test_wheel_template_resources_single_copy passes"
pypi_s2_ac14_ok=1
(cd "$REPO_ROOT" && uv run pytest -q tests/test_pypi_workflow.py::test_wheel_template_resources_single_copy) >/dev/null 2>&1 || pypi_s2_ac14_ok=0
if [ "$pypi_s2_ac14_ok" -eq 1 ]; then
    record_pass "NEW S2@pypi--distribution-0dbe8809 AC-14" "$pypi_s2_ac14_desc"
else
    record_fail "NEW S2@pypi--distribution-0dbe8809 AC-14" "$pypi_s2_ac14_desc"
fi

# [NEW S3@pypi--distribution-0dbe8809 AC-5] Phase 22 archived spec is implemented and its add-commit is an ancestor of HEAD
pypi_s3_ac5_desc="archived Phase 22 spec has status implemented and its add-commit is an ancestor of HEAD"
pypi_s3_ac5_ok=1
pypi_s3_ac5_file="$REPO_ROOT/specs/archive/2026-12-phase-22-hot-path-performance-engine.md"
[ -f "$pypi_s3_ac5_file" ] || pypi_s3_ac5_ok=0
grep -q '^status: implemented' "$pypi_s3_ac5_file" 2>/dev/null || pypi_s3_ac5_ok=0
pypi_s3_ac5_add="$(cd "$REPO_ROOT" && git log --diff-filter=A --format=%H -- specs/archive/2026-12-phase-22-hot-path-performance-engine.md | tail -n 1)"
[ -n "$pypi_s3_ac5_add" ] || pypi_s3_ac5_ok=0
if [ "$pypi_s3_ac5_ok" -eq 1 ]; then
    (cd "$REPO_ROOT" && git merge-base --is-ancestor "$pypi_s3_ac5_add" HEAD) >/dev/null 2>&1 || pypi_s3_ac5_ok=0
fi
if [ "$pypi_s3_ac5_ok" -eq 1 ]; then
    record_pass "NEW S3@pypi--distribution-0dbe8809 AC-5" "$pypi_s3_ac5_desc"
else
    record_fail "NEW S3@pypi--distribution-0dbe8809 AC-5" "$pypi_s3_ac5_desc"
fi

# [NEW S3@pypi--distribution-0dbe8809 AC-6] pinned gitleaks v8.30.1 full-history scan exits 0 with zero findings
pypi_s3_ac6_desc="pinned gitleaks v8.30.1 detect --log-opts=--all exits 0 with zero findings (tarball sha256 pinned in this check)"
pypi_s3_ac6_ok=1
pypi_s3_ac6_dir="$TMP_BASE/pypi_s3_ac6"
mkdir -p "$pypi_s3_ac6_dir"
pypi_s3_ac6_asset=""
case "$(uname -s)_$(uname -m)" in
    Darwin_arm64) pypi_s3_ac6_asset="darwin_arm64" ;;
    Darwin_x86_64) pypi_s3_ac6_asset="darwin_x64" ;;
    Linux_x86_64) pypi_s3_ac6_asset="linux_x64" ;;
    Linux_aarch64|Linux_arm64) pypi_s3_ac6_asset="linux_arm64" ;;
esac
[ -n "$pypi_s3_ac6_asset" ] || pypi_s3_ac6_ok=0
pypi_s3_ac6_expected="b40ab0ae55c505963e365f271a8d3846efbc170aa17f2607f13df610a9aeb6a5"
pypi_s3_ac6_tar="$pypi_s3_ac6_dir/gitleaks_8.30.1_$pypi_s3_ac6_asset.tar.gz"
if [ "$pypi_s3_ac6_ok" -eq 1 ]; then
    curl -fsSL -o "$pypi_s3_ac6_tar" "https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_$pypi_s3_ac6_asset.tar.gz" >/dev/null 2>&1 || pypi_s3_ac6_ok=0
fi
if [ "$pypi_s3_ac6_ok" -eq 1 ]; then
    pypi_s3_ac6_actual="$(shasum -a 256 "$pypi_s3_ac6_tar" | awk '{print $1}')"
    [ "$pypi_s3_ac6_actual" = "$pypi_s3_ac6_expected" ] || pypi_s3_ac6_ok=0
fi
if [ "$pypi_s3_ac6_ok" -eq 1 ]; then
    tar -xzf "$pypi_s3_ac6_tar" -C "$pypi_s3_ac6_dir" gitleaks >/dev/null 2>&1 || pypi_s3_ac6_ok=0
fi
if [ "$pypi_s3_ac6_ok" -eq 1 ] && [ -x "$pypi_s3_ac6_dir/gitleaks" ]; then
    (cd "$REPO_ROOT" && "$pypi_s3_ac6_dir/gitleaks" detect --log-opts="--all") >"$pypi_s3_ac6_dir/scan.log" 2>&1
    [ "$?" -eq 0 ] || pypi_s3_ac6_ok=0
else
    pypi_s3_ac6_ok=0
fi
if [ "$pypi_s3_ac6_ok" -eq 1 ]; then
    record_pass "NEW S3@pypi--distribution-0dbe8809 AC-6" "$pypi_s3_ac6_desc"
else
    record_fail "NEW S3@pypi--distribution-0dbe8809 AC-6" "$pypi_s3_ac6_desc"
fi

# [NEW S3@pypi--distribution-0dbe8809 AC-7] no stale remote feat/* heads remain (owner action)
pypi_s3_ac7_desc="git ls-remote --heads origin feat/* returns no rows"
pypi_s3_ac7_rows="$(cd "$REPO_ROOT" && git ls-remote --heads origin 'feat/*' 2>/dev/null)"
pypi_s3_ac7_rc=$?
if [ "$pypi_s3_ac7_rc" -eq 0 ] && [ -z "$pypi_s3_ac7_rows" ]; then
    record_pass "NEW S3@pypi--distribution-0dbe8809 AC-7" "$pypi_s3_ac7_desc"
else
    record_fail "NEW S3@pypi--distribution-0dbe8809 AC-7" "$pypi_s3_ac7_desc"
fi

# [NEW S4@pypi--distribution-0dbe8809 AC-8] README Install presents PyPI commands before the Git URL fallback
pypi_s4_ac8_desc="README Install section shows uvx/tool/polyglot/pipx primary commands before the Git URL fallback note"
pypi_s4_ac8_ok=1
pypi_s4_ac8_section="$(awk '/^## Install/{f=1;next} /^## /{if(f) exit} f' "$REPO_ROOT/README.md")"
[ -n "$pypi_s4_ac8_section" ] || pypi_s4_ac8_ok=0
pypi_s4_ac8_line() { printf '%s\n' "$pypi_s4_ac8_section" | grep -n -F -- "$1" | head -n 1 | cut -d: -f1; }
pypi_s4_ac8_uvx="$(pypi_s4_ac8_line 'uvx brain79')"
pypi_s4_ac8_tool="$(pypi_s4_ac8_line 'uv tool install brain79')"
pypi_s4_ac8_poly="$(pypi_s4_ac8_line 'uv tool install "brain79[polyglot]"')"
pypi_s4_ac8_pipx="$(pypi_s4_ac8_line 'pipx install brain79')"
pypi_s4_ac8_git="$(pypi_s4_ac8_line 'git+https://github.com/xilax79/brain-79.git')"
for pypi_s4_ac8_n in "$pypi_s4_ac8_uvx" "$pypi_s4_ac8_tool" "$pypi_s4_ac8_poly" "$pypi_s4_ac8_pipx" "$pypi_s4_ac8_git"; do
    [ -n "$pypi_s4_ac8_n" ] || pypi_s4_ac8_ok=0
done
if [ "$pypi_s4_ac8_ok" -eq 1 ]; then
    [ "$pypi_s4_ac8_uvx" -lt "$pypi_s4_ac8_git" ] || pypi_s4_ac8_ok=0
    [ "$pypi_s4_ac8_tool" -lt "$pypi_s4_ac8_git" ] || pypi_s4_ac8_ok=0
    [ "$pypi_s4_ac8_poly" -lt "$pypi_s4_ac8_git" ] || pypi_s4_ac8_ok=0
    [ "$pypi_s4_ac8_pipx" -lt "$pypi_s4_ac8_git" ] || pypi_s4_ac8_ok=0
    printf '%s\n' "$pypi_s4_ac8_section" | grep -qi 'fallback' || pypi_s4_ac8_ok=0
    printf '%s\n' "$pypi_s4_ac8_section" | grep -q 'Python >= 3.11' || pypi_s4_ac8_ok=0
    printf '%s\n' "$pypi_s4_ac8_section" | grep -qi 'uvx' || pypi_s4_ac8_ok=0
fi
if [ "$pypi_s4_ac8_ok" -eq 1 ]; then
    record_pass "NEW S4@pypi--distribution-0dbe8809 AC-8" "$pypi_s4_ac8_desc"
else
    record_fail "NEW S4@pypi--distribution-0dbe8809 AC-8" "$pypi_s4_ac8_desc"
fi

# [NEW S4@pypi--distribution-0dbe8809 AC-9] README Limitations publishes S/M/L envelope and H-3/H-4/H-5/H-8 statuses with citations
pypi_s4_ac9_desc="README Limitations section publishes S/M/L figures and H-3/H-4/H-5/H-8 fixed-or-accepted statuses with article citations"
pypi_s4_ac9_ok=1
pypi_s4_ac9_section="$(awk '/^## Limitations and trade-offs/{f=1;next} /^## /{if(f) exit} f' "$REPO_ROOT/README.md")"
[ -n "$pypi_s4_ac9_section" ] || pypi_s4_ac9_ok=0
for pypi_s4_ac9_needle in '0.37' '3.37' '58.60' '55.24' '103.81' '3.059839' '3.194874' '1.885659' '0.591886' '0.890274' '0.48597' 'phase-18-scale-benchmark-results' 'architecture/benchmark-harnesses.md' 'phase22-scale/results.json' 'changelog/v0-22-0.md' 'H-3' 'H-4' 'H-5' 'H-8' 'INCONCLUSIVE'; do
    printf '%s\n' "$pypi_s4_ac9_section" | grep -q -F -- "$pypi_s4_ac9_needle" || pypi_s4_ac9_ok=0
done
printf '%s\n' "$pypi_s4_ac9_section" | grep -E 'H-3[^.]*fixed' >/dev/null 2>&1 || pypi_s4_ac9_ok=0
printf '%s\n' "$pypi_s4_ac9_section" | grep -E 'H-4[^.]*fixed' >/dev/null 2>&1 || pypi_s4_ac9_ok=0
printf '%s\n' "$pypi_s4_ac9_section" | grep -E 'H-5[^.]*accepted' >/dev/null 2>&1 || pypi_s4_ac9_ok=0
printf '%s\n' "$pypi_s4_ac9_section" | grep -E 'H-5[^.]*fixed' >/dev/null 2>&1 || pypi_s4_ac9_ok=0
printf '%s\n' "$pypi_s4_ac9_section" | grep -E 'H-8[^.]*fixed' >/dev/null 2>&1 || pypi_s4_ac9_ok=0
if [ "$pypi_s4_ac9_ok" -eq 1 ]; then
    record_pass "NEW S4@pypi--distribution-0dbe8809 AC-9" "$pypi_s4_ac9_desc"
else
    record_fail "NEW S4@pypi--distribution-0dbe8809 AC-9" "$pypi_s4_ac9_desc"
fi

# [NEW S5@pypi--distribution-0dbe8809 AC-10] README Limitations documents the yank and fix-forward rollback procedure
pypi_s5_ac10_desc="README Limitations section documents yank containment, immutable versions, no re-upload of the same version, and a greater fix-forward version"
pypi_s5_ac10_ok=1
pypi_s5_ac10_section="$(awk '/^## Limitations and trade-offs/{f=1;next} /^## /{if(f) exit} f' "$REPO_ROOT/README.md")"
[ -n "$pypi_s5_ac10_section" ] || pypi_s5_ac10_ok=0
for pypi_s5_ac10_needle in 'yank' 'immutable' 'cannot be re-uploaded' 'fix-forward' 'greater' 'installable' 'readable'; do
    printf '%s\n' "$pypi_s5_ac10_section" | grep -qi -F -- "$pypi_s5_ac10_needle" || pypi_s5_ac10_ok=0
done
if [ "$pypi_s5_ac10_ok" -eq 1 ]; then
    record_pass "NEW S5@pypi--distribution-0dbe8809 AC-10" "$pypi_s5_ac10_desc"
else
    record_fail "NEW S5@pypi--distribution-0dbe8809 AC-10" "$pypi_s5_ac10_desc"
fi

# [NEW S5@pypi--distribution-0dbe8809 AC-11] local wheel rehearsal: isolated uv tool install from the locally built wheel reports the target version
pypi_s5_ac11_desc="local wheel rehearsal: isolated uv tool install from the locally built wheel reports brain79 0.25.0 matching src __version__ (not a PyPI install)"
pypi_s5_ac11_ok=1
pypi_s5_expected_version="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$REPO_ROOT/src/brain79/__init__.py" | head -n 1)"
[ "$pypi_s5_expected_version" = "0.25.0" ] || pypi_s5_ac11_ok=0
pypi_s5_dist="$TMP_BASE/pypi_s5_ac11_dist"
mkdir -p "$pypi_s5_dist"
(cd "$REPO_ROOT" && uv build --out-dir "$pypi_s5_dist" >/dev/null 2>&1)
pypi_s5_build_rc=$?
[ "$pypi_s5_build_rc" -eq 0 ] || pypi_s5_ac11_ok=0
pypi_s5_wheel="$(find "$pypi_s5_dist" -maxdepth 1 -name 'brain79-*-py3-none-any.whl' | head -n 1)"
[ -n "$pypi_s5_wheel" ] || pypi_s5_ac11_ok=0
pypi_s5_tool_dir="$TMP_BASE/pypi_s5_ac11_tool"
pypi_s5_tool_bin="$TMP_BASE/pypi_s5_ac11_tool_bin"
mkdir -p "$pypi_s5_tool_dir" "$pypi_s5_tool_bin"
pypi_s5_version_out=""
if [ "$pypi_s5_ac11_ok" -eq 1 ]; then
    UV_TOOL_DIR="$pypi_s5_tool_dir" UV_TOOL_BIN_DIR="$pypi_s5_tool_bin" uv tool install --force "$pypi_s5_wheel" >/dev/null 2>&1 || pypi_s5_ac11_ok=0
fi
if [ "$pypi_s5_ac11_ok" -eq 1 ] && [ -x "$pypi_s5_tool_bin/brain79" ]; then
    pypi_s5_version_out="$("$pypi_s5_tool_bin/brain79" --version 2>/dev/null)"
    [ "$pypi_s5_version_out" = "brain79 0.25.0" ] || pypi_s5_ac11_ok=0
    [ "$pypi_s5_version_out" = "brain79 $pypi_s5_expected_version" ] || pypi_s5_ac11_ok=0
else
    pypi_s5_ac11_ok=0
fi
if [ "$pypi_s5_ac11_ok" -eq 1 ]; then
    record_pass "NEW S5@pypi--distribution-0dbe8809 AC-11" "$pypi_s5_ac11_desc"
else
    record_fail "NEW S5@pypi--distribution-0dbe8809 AC-11" "$pypi_s5_ac11_desc"
fi

echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
