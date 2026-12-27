# Supplier Catalog EDIT persistence acceptance

## .NET 11 application join

The four supplier proofs use Catalog `f083e26ccaf74816041b298bd0e260ccc3c253f1`
and Procurement `4ec8614b540b14de3e898cb52439585940a15a8b`.
Each producer changes its historical API's direct Microsoft.AspNetCore.OpenApi
reference from 10.0.12 to 10.0.14 to match the reviewed .NET 10 shared defaults.
Each producer also updates its test-only YamlDotNet dependency from 16.3.0 to
18.1.2. Application code is unchanged. The producer APIs target .NET 10. The
Intranet and the acceptance host target .NET 11.
They run in one process, so the joined build uses both targets of ServiceDefaults
`abfd1a32cd6b4e96cd7657eb662d90f0d3dd9de0` and CompatibilityContracts
`fe17b8cea8ace3eef5434f8b29c9038f5c975613`. Each retention script checks the
actual revisions against these pins. Use the matching hosted workflow for a
qualifying run. Its offline rejection controls must pass before the joined build.
Before any backend is allocated, the host checks both target frameworks, exact
source revisions and SHA-256 digests of the loaded assemblies against the
corresponding Release build outputs. The graph tests reject mixed targets and
historical pins. The workflow retains `supplier-join-graph.json` for seven days.
It records names, targets, revisions, informational versions and SHA-256 digests
for all seven artifacts, with a relative path for each of the five actual loads.

The history below describes earlier qualification runs and their original source
pins. Those receipts remain valid only for their recorded inputs. A build or an
offline retention test cannot establish persistence, cleanup or browser parity.

## Historical context

This additive proof initially reserves this directory and `.github/workflows/supplier-catalog-edit-persistence.yml`. The accepted CREATE application, workflow and retainer, save routes, grants, scope and backend implementation remain unchanged. Provenance: Intranet CREATE qualification commit `643beeb54cccbef6b88dcfb24dad5d60c8b14fb1`, reused on base `d92736ce01131c1b49b57d55d53e9ac680b2ac5c`. The three lifecycle/helper/control files are compiled through explicit links, retaining their original namespace and thirteen native ownership controls, with the narrow observed test correction described below.

The initial EDIT native run exposed a scheduling race in the linked `TerminalBeforeDispatchAsync` test helper: a 250 ms acquisition wait could time out before the test continuation initiated terminal cancellation. Narrow reservation Workflows98#6050408820 permits only that helper correction. Its held dispatcher now initiates and retains cleanup before signaling/returning, preserving the 250 ms window, exact cancellation/aggregate assertions, no callback invocation and successful later release in its two allocation/startup cases. The eleven other controls, scope/backend implementation and original handoff files remain unchanged. Because this shared test input changed for a concrete observed failure, both current-head CREATE and EDIT workflows must qualify; historical main643 acceptance is preserved independently.

The synthetic browser creates one supplier through the ordinary CREATE form as its prerequisite. On the existing `/Suppliers/View` editor it selects a different real Catalog postcode tuple, then submits the existing form's ordinary PUT. Independent Procurement API reads and a full reload assert the original supplier/address IDs, one supplier and one address, the new city/state/postcode, and unchanged manual address, country and tax. Catalog and domain responses are real HTTP responses; there are no browser routing interceptions. The independently issued update-denied employee and workload tokens carry all journey permissions except `legacy-procurement.suppliers.update`. Missing CSRF and both update-denial controls execute before the successful edit.

The issuer is disposable synthetic RSA authority. Existing cookie/session/JWT and signed permission fallback execute; real AuthService issuance, genuine live IAM and whole AppHost orchestration remain separate work. Company/Creden, shipping, PO, quotation and CRM selection are not qualified by this test.

Hosted qualification requires the single exact EDIT native result, all thirteen exact native ownership results, exact pinned dependency graph and candidate head, and the actual healthy twenty-client/two-backend scope receipts. Cleanup preserves captured original PG/Redis IDs, init/watchdog signatures and owner/run/daemon/generation, requires client quiescence before exact backend absence, and settled owner release afterwards. Dormant 900-second expiry is not inferred. A sanitized business receipt joins the same owner and GitHub run/attempt and refuses changed IDs, missing reselection, failed denials or incomplete reload. Twenty pure Python retainer test methods cover rejection controls; native tests run only on standard GitHub Ubuntu runners.

Only sanitized JSON outcome, synthetic IDs/public postcode/dataset and lifecycle receipts are uploaded. Raw TRX, assertions, browser storage, credentials, tokens, connection strings and screenshots are excluded from public artifacts. Existing full required coverage/security validation remains unchanged; no migration, production data, deployment or infrastructure change is performed.
