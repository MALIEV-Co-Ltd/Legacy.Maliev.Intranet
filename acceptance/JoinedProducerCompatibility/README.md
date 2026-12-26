# Historical producer compatibility in Intranet acceptance

Four isolated acceptance projects run on .NET 11 with earlier producer contracts compiled for .NET 10. Their approved Git revisions stay fixed. This fixture is confined to the acceptance build commands in the four workflows. It does not change a production project, producer checkout, ordinary solution restore, deployment or published package. A passing result establishes compatibility of this specific mixed build only. Each native service still requires independent evidence.

| Acceptance project | Historical inputs | Required alignment |
| --- | --- | --- |
| CustomerRevision | Auth and original Customer revision API | Auth only |
| CustomerAdministrationProducerJoin | Auth and Customer conditional writer | Auth and Customer OpenAPI |
| EmployeeAdministration | Auth and Employee | Auth only |
| QuotationRequestFinderPersistence | Quotation | Quotation OpenAPI and relational EF Core |

The original direct dependencies caused NU1605 when combined with the workflow's ServiceDefaults. Its net10.0 references determine the minimum versions in [contracts.json](contracts.json). Relational EF Core 10.0.14 comes from HealthChecks.EntityFrameworkCore 10.0.14. Auth Infrastructure previously resolved a transitive Microsoft.Bcl.Cryptography 10.0.2 with an advisory. It receives the same 10.0.16 already required by ServiceDefaults. The .NET 11 test host retains Intranet Server's Redis cache package 11.0.0 while Auth compiles against 10.0.14. No audit exclusion, rollback to an older shared library or warning suppression applies.

## Reproduce a build

Use a fresh checkout of the candidate and the workflow's exact dependency checkouts, an empty private temporary directory and the qualified SDK 11.0.100 with runtime 11.0.0. Run from the Intranet root in a disposable Linux workspace. Do not point these commands at existing service working copies. The historical Customer revisions differ and require separate checkouts.

```bash
export GITHUB_SHA="$(git rev-parse HEAD)" GITHUB_ACTIONS=false
export MalievWorkspaceRoot="$PWD/.dependencies"
export RUNNER_TEMP="$(mktemp -d)"
source acceptance/JoinedProducerCompatibility/restore.sh CustomerRevision
dotnet build acceptance/CustomerRevision/CustomerRevision.AcceptanceTests.csproj \
    --configuration Release --no-restore --warnaserror --nologo "${join_properties[@]}"
python3 -B acceptance/JoinedProducerCompatibility/verify.py verify CustomerRevision
```

The source check requires exact revisions and trees, unchanged tracked files, and no extra producer inputs. The generated MSBuild file in the private directory requires the named suite, full project path and net10.0. Restore treats warnings as errors and audits direct and transitive packages down to low severity. The build does not restore again. The post-build check rejects mismatched packages, compiled producer copies or shared assemblies before the existing test steps run. Test execution still requires the workflow's owned disposable runtime, synthetic fixtures and original authorization. Keep all browser installation, cleanup and result validation steps.

For each resolved package, verify.py checks the NuGet.org origin, hashes the archive with SHA-512 and compares NuGet's content identity with the restore and, for the host, runtime manifest. Signed archives and NuGet content can have different hashes. Each packagesSha256 is the SHA-256 of the compact, sorted JSON map of package ID/version to archiveSha512 and contentSha512 in the receipt. The initial archive set was independently checked with the pinned SDK's NuGet.Packaging PackageArchiveReader.GetContentHash. Review any changed graph and repeat that independent verification before changing the digest. Never generate new expected values during validation.

Each suite retains its own package receipt with exact input revisions and trees, target file hash, package records and binary digests. It contains no test output, machine paths or connection information. The existing execution receipts remain separate. A build receipt does not establish test execution, persistence, production equivalence or approval.
