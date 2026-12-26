#!/usr/bin/env bash
# Print offending doctor lines whose category is outside the closed set (C-10).
# Reads stdin, writes stdout. Allowed: handoff_hygiene, git_hooks, git_merge_driver.

while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in
        '[!]'* | '[✗]'*)
            rest="${line#* }"
            token="${rest%%:*}"
            case "$token" in
                handoff_hygiene | git_hooks | git_merge_driver)
                    ;;
                *)
                    printf '%s\n' "$line"
                    ;;
            esac
            ;;
    esac
done
