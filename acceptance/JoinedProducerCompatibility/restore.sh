#!/usr/bin/env bash
# Source this file only from an isolated historical acceptance build step.
set -euo pipefail
suite=${1:?missing suite}
test "$(dotnet --version)" = 11.0.100
python3 -B -m unittest discover -s acceptance/JoinedProducerCompatibility -p 'test_*.py'
python3 -B acceptance/JoinedProducerCompatibility/verify.py prepare "$suite"
join_properties=(
    -p:UseLocalMalievDependencies=true
    "-p:IntranetHistoricalJoin=$suite"
    "-p:CustomAfterMicrosoftCommonTargets=$RUNNER_TEMP/$suite.targets"
    -p:NuGetAudit=true -p:NuGetAuditMode=all -p:NuGetAuditLevel=low
)
dotnet restore "acceptance/$suite/$suite.AcceptanceTests.csproj" \
    --force --no-http-cache --nologo -warnaserror -p:Configuration=Release "${join_properties[@]}"
