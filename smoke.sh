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

# [REG] Scoped handoff-write sanitizes traversal, handoff-read resolves, and handoff-purge cleans nested dirs
S3_H_DIR="$TMP_BASE/s3_handoff"
mkdir -p "$S3_H_DIR"
run_b79 "$S3_H_DIR" init --no-git >/dev/null 2>&1
printf '%s\n' "Scoped handoff smoke summary" > "$S3_H_DIR/sum.txt"
printf '%s\n' "Run pytest" > "$S3_H_DIR/boot.txt"
printf '%s\n' "Smoke test" > "$S3_H_DIR/just.txt"
s3_hw_out="$(run_b79 "$S3_H_DIR" handoff-write \
    --session-type feature \
    --summary-file "$S3_H_DIR/sum.txt" \
    --completed-work "Done" \
    --pending-work "Next" \
    --boot-instruction-file "$S3_H_DIR/boot.txt" \
    --wiki-deviation-justification-file "$S3_H_DIR/just.txt" \
    --agent-id "agent/../../escape" 2>/dev/null)"
s3_hw_rc=$?
s3_hr_out="$(run_b79 "$S3_H_DIR" handoff-read --agent-id "agent/../../escape" 2>/dev/null)"
s3_hr_rc=$?
ls "$S3_H_DIR/.brain-79/handoffs/agent-escape/handoff-"*.md >/dev/null 2>&1
s3_hw_file_rc=$?
run_b79 "$S3_H_DIR" handoff-purge --apply >/dev/null 2>&1
s3_hp_rc=$?
s3_ac9_desc="scoped handoff-write sanitizes traversal, handoff-read resolves, and handoff-purge cleans nested dirs while keeping .gitkeep"
if [ "$s3_hw_rc" -eq 0 ] \
    && echo "$s3_hw_out" | grep -q "handoffs/agent-escape/handoff-" \
    && [ "$s3_hw_file_rc" -eq 0 ] \
    && [ "$s3_hr_rc" -eq 0 ] \
    && echo "$s3_hr_out" | grep -q "Scoped handoff smoke summary" \
    && [ "$s3_hp_rc" -eq 0 ] \
    && [ ! -d "$S3_H_DIR/.brain-79/handoffs/agent-escape" ] \
    && [ -f "$S3_H_DIR/.brain-79/handoffs/.gitkeep" ]; then
    record_pass "REG" "$s3_ac9_desc"
else
    record_fail "REG" "$s3_ac9_desc"
fi

# [REG] migrate dry-run is zero-mutation, migrate --apply upgrades v2->v3, and second pass is byte-identical
S3_MIG_DIR="$TMP_BASE/s3_migrate"
mkdir -p "$S3_MIG_DIR"
run_b79 "$S3_MIG_DIR" init --no-git >/dev/null 2>&1
cat > "$S3_MIG_DIR/.brain-79/SCHEMA.md" <<'EOF'
---
profile: software
schema_version: 2
enforcement: strict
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
s3_ac10_desc="migrate dry-run makes zero mutations, migrate --apply upgrades v2->v3, passes lint --strict, and second pass is byte-identical"
if [ "$s3_dry_rc" -eq 0 ] \
    && echo "$s3_dry_out" | grep -q "DRY RUN" \
    && echo "$s3_dry_out" | grep -q "SCHEMA.md" \
    && echo "$s3_pre_schema" | grep -q "schema_version: 2" \
    && [ "$s3_pre_idx_absent" -eq 0 ] \
    && [ "$s3_app1_rc" -eq 0 ] \
    && grep -q "schema_version: 3" "$S3_MIG_DIR/.brain-79/SCHEMA.md" \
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

# [REG] version parity (dynamic), migrated repo v3 + lint/ci-check, and XS scale measure budget
S4_SCALE_DIR="$TMP_BASE/s4_scale"
mkdir -p "$S4_SCALE_DIR"
s4_ver_out="$(run_b79 "$REPO_ROOT" --version 2>/dev/null || true)"
expected_version="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$REPO_ROOT/src/brain79/__init__.py" | head -n 1)"
s4_ac11_desc="version parity ($expected_version), repo schema_version 3 lint/ci-check, and XS scale measure index_share <= 0.25"
if echo "$s4_ver_out" | grep -q "$expected_version" \
    && grep -q "schema_version: 3" "$REPO_ROOT/.brain-79/SCHEMA.md" \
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

# [REG] v0.21.0 release parity and doctor OK on the repository
# doctor tolerates only a linked-worktree git_hooks failure (deferred backlog
# BUG-013); any other failing check line, a crash, or no output still FAILs.
s21_ac7_ver_out="$(run_b79 "$REPO_ROOT" --version 2>/dev/null || true)"
s21_ac7_doctor_out="$(run_b79 "$REPO_ROOT" doctor 2>&1)"
s21_ac7_doctor_rc=$?
s21_ac7_doctor_bad="$(printf '%s\n' "$s21_ac7_doctor_out" | grep -E '^\[(!|✗)\]' | grep -v 'git_hooks' || true)"
s21_ac7_desc="brain79 --version reports 0.21.0 and doctor passes (linked-worktree git_hooks warning tolerated)"
if echo "$s21_ac7_ver_out" | grep -q "0.21.0" \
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

echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
