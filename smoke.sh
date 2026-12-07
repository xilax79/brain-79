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

# [NEW S1 AC-8] Invalid SCHEMA.md fails closed with exit 1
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
    record_pass "NEW S1 AC-8" "$inv_desc"
else
    record_fail "NEW S1 AC-8" "$inv_desc"
fi

# [NEW S1 AC-8] Nested x_meta round-trip via brain79 write and lint --strict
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
    record_pass "NEW S1 AC-8" "$xmeta_desc"
else
    record_fail "NEW S1 AC-8" "$xmeta_desc"
fi

# [NEW S1 AC-8] schema_version: 99 read-only succeeds (exit 0) and write fails closed (exit 1)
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
    record_pass "NEW S1 AC-8" "$fwd_desc"
else
    record_fail "NEW S1 AC-8" "$fwd_desc"
fi

# [NEW S2 AC-2] Hierarchical schema_version: 3 with index_max_lines: 50 shards >30 features and passes lint --strict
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
    record_pass "NEW S2 AC-2" "$s2_ac2_desc"
else
    record_fail "NEW S2 AC-2" "$s2_ac2_desc"
fi

# [NEW S2 AC-3] Rogue unlinked section INDEX.md is orphan and missing leaf triggers index_desync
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
    record_pass "NEW S2 AC-3" "$s2_ac3_desc"
else
    record_fail "NEW S2 AC-3" "$s2_ac3_desc"
fi

# [NEW S2 AC-6] navigate --merge-driver reconciles root count deltas and fails closed on section vs section_hub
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
    record_pass "NEW S2 AC-6" "$s2_ac6_desc"
else
    record_fail "NEW S2 AC-6" "$s2_ac6_desc"
fi

# [NEW S2 AC-7] stats --format json reports hierarchical telemetry and preserves full_wiki_chars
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
    record_pass "NEW S2 AC-7" "$s2_ac7_desc"
else
    record_fail "NEW S2 AC-7" "$s2_ac7_desc"
fi

# [NEW S3 AC-9] Scoped handoff-write sanitizes traversal, handoff-read resolves, and handoff-purge cleans nested dirs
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
    record_pass "NEW S3 AC-9" "$s3_ac9_desc"
else
    record_fail "NEW S3 AC-9" "$s3_ac9_desc"
fi

# [NEW S3 AC-10] migrate dry-run is zero-mutation, migrate --apply upgrades v2->v3, and second pass is byte-identical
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
    record_pass "NEW S3 AC-10" "$s3_ac10_desc"
else
    record_fail "NEW S3 AC-10" "$s3_ac10_desc"
fi

# [NEW S4 AC-11] v0.20.0 version parity, migrated repo v3 + lint/ci-check, and XS scale measure budget
S4_SCALE_DIR="$TMP_BASE/s4_scale"
mkdir -p "$S4_SCALE_DIR"
s4_ver_out="$(run_b79 "$REPO_ROOT" --version 2>/dev/null || true)"
s4_ac11_desc="v0.20.0 version parity, repo schema_version 3 lint/ci-check, and XS scale measure index_share <= 0.25"
if echo "$s4_ver_out" | grep -q "0.20.0" \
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
    record_pass "NEW S4 AC-11" "$s4_ac11_desc"
else
    record_fail "NEW S4 AC-11" "$s4_ac11_desc"
fi

echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
