#!/usr/bin/env bash
# Verify a gitleaks release tarball digest against the closed per-asset map (C-25).

asset="${1:-}"
digest="${2:-}"

case "$asset" in
    darwin_arm64)
        expected="b40ab0ae55c505963e365f271a8d3846efbc170aa17f2607f13df610a9aeb6a5"
        ;;
    darwin_x64)
        expected="dfe101a4db2255fc85120ac7f3d25e4342c3c20cf749f2c20a18081af1952709"
        ;;
    linux_x64)
        expected="551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb"
        ;;
    linux_arm64)
        expected="e4a487ee7ccd7d3a7f7ec08657610aa3606637dab924210b3aee62570fb4b080"
        ;;
    *)
        exit 1
        ;;
esac

[ -n "$digest" ] && [ "$digest" = "$expected" ]
