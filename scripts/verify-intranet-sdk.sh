#!/usr/bin/env bash
# Keep setup-dotnet's additional LTS runtime out of the job's qualified graph.
# Only touch the private install directory allocated for this run and job.
set -euo pipefail
sdk=11.0.100
runtime=11.0.0
test ! -e global.json
[[ "$GITHUB_RUN_ID" =~ ^[1-9][0-9]*$ && "$GITHUB_RUN_ATTEMPT" =~ ^[1-9][0-9]*$ ]]
[[ "$GITHUB_JOB" =~ ^[A-Za-z_][A-Za-z0-9_-]*$ ]]
expected="${RUNNER_TEMP:?}/maliev-intranet-dotnet-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}-${GITHUB_JOB}"
test "$DOTNET_ROOT" = "$expected"
test "$(realpath "$DOTNET_ROOT")" = "$expected"
test "$(realpath "$(command -v dotnet)")" = "$expected/dotnet"
test "$(dotnet --version)" = "$sdk"
extras=()
for family in Microsoft.NETCore.App Microsoft.AspNetCore.App; do
    parent="$expected/shared/$family"
    test "$(realpath "$parent")" = "$parent"
    test -d "$parent/$runtime"
    for directory in "$parent"/*; do
        test -d "$directory"
        test ! -L "$directory"
        version="${directory##*/}"
        [[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
        if [[ "$version" != "$runtime" ]]; then
            extras+=("$directory")
            hold="$expected/.unselected/$family"
            test ! -L "$expected/.unselected"
            test ! -L "$hold"
            test ! -e "$hold/$version"
            test ! -L "$hold/$version"
        fi
    done
done
# Keep extra versions outside the host probing paths after checking both families.
for directory in "${extras[@]}"; do
    family="${directory%/*}"
    hold="$expected/.unselected/${family##*/}"
    mkdir -p -- "$hold"
    test "$(realpath "$hold")" = "$hold"
    mv -T -- "$directory" "$hold/${directory##*/}"
done
installed=$(dotnet --list-runtimes)
printf '%s\n' "$installed"
test "$installed" = "Microsoft.AspNetCore.App $runtime [$expected/shared/Microsoft.AspNetCore.App]
Microsoft.NETCore.App $runtime [$expected/shared/Microsoft.NETCore.App]"
