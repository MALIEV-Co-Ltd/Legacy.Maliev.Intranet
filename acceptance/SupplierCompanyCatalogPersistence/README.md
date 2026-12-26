# Supplier company Catalog positive persistence proof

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

Reservation: Workflows98#6052028188, only this new standalone directory and `.github/workflows/supplier-company-catalog-persistence.yml`. Existing application, helper, workflow and accepted proof files remain unchanged. Baseline Intranet591ba5db48edff5c243c1bcf98722752307b0037 includes reviewed supplier CREATE/EDIT qualification. `SupplierBackends.cs`, `SupplierResourceScope.cs` and `SupplierResourceControls.cs` are linked unchanged. The normal authority/host/browser bootstrap is derived from accepted EDIT fixture with explicit synthetic RSA issuance and signed permission fallback; genuine IAM issuance is excluded.

Actual build dependency graph is the accepted supplier graph: Catalog3f426723743570a6c20d2c014499445abb0774e1, Procurement614a157ab5c8739c144554797a387c45990ba7fe, Defaults7b3099bf67d0f17e56cfdb3dcf36541304abaac2, Compatibility99529ad665503b227184c0baa946ad4e62db978a. This declares accepted Defaults7b, not Catalog's separate original7ed runtime or whole AppHost qualification. The actual Catalog controller, adapter singleton/cache/JWT remain installed. Fixture-only Creden enablement routes the adapter's exact logical HTTPS POST through a guarded primary handler to the owned synthetic loopback HTTP server. Transport provenance is reviewed Web PR506 head a16e5ed3fd809d31a368a7804e15d23b39df623a, `CatalogHost/Program.cs` same-handler validation and eleven-negative/one-positive controls copied into new source. No ICompanyLookup or browser/domain response replacement occurs.

Initial coverage is one English positive existing SupplierView company selection: browser BFF GET -> Catalog GET -> guarded Creden physical POST -> actual parsed company DTO -> normal supplier PUT204 -> independent Procurement GETs -> full page reload. Selected name/tax change; original supplier/address IDs, manual addresses, country and postcode tuple remain. Ordinary supplier CREATE/address selection is only a prerequisite. Before authorized mutation, separate employee/workload tokens missing only companies.read reject lookup403 with zero physical provider attempts. Missing CSRF400 and employee/workload tokens missing only supplier update403 preserve the original domain profile/address before normal save. This does not qualify other editors, Thai behavior,503/429, live Creden, genuine IAM or AppHost.

The added managed lifetime is explicit: original20 participants plus provider host phase4, startup lease phase0 and exact transport phase3. Actual application hosts stop in phase2 before guarded transport disposal, followed by provider stop/disposal and joined request completion. The unchanged scope journals all23 plus original two backend owners. Strict provider receipt joins the same owner/run/attempt and precedes clients-quiescent, original PG/Redis absence, and final owner release. A new native startup fault control verifies failure before transport birth can still release its smaller owned scope. It runs separately without the positive evidence environment; its counts cannot qualify the23-resource journey.

Hosted qualification requires19 actual native rows: one positive journey, all13 unchanged ownership controls, transport and startup-fault controls, and three browser-observer controls. Thirty-six pure verifier controls pass locally, including browser metadata, journal joins, task settlement and actual native cardinality rejection. All unchanged full coverage/security gates remain required. Only sanitized synthetic outcome/identity/public source/lifetime JSON is retained; raw TRX, credentials, logs and browser data stay private. No production schema/data/grant/credential changes, deployment or paid runners.

## Corrective proof provenance

Fresh-main7d72e24092204b2b711bb9373d9ccddb084c6409 run37734360155 failed after the real company lookup returned200: Chromium `Network.getResponseBody` could not retrieve the response at the proof's `JsonAsync` observation. Selection/save had not executed. All15 preceding native controls passed and the independent original failed artifact verified exact23-client/two-backend/provider cleanup. This identifies an observer failure; the prior artifact does not establish Chromium's internal cache/disposal cause.

The corrective fixture installs a passive browser fetch observer immediately before the exact company input. It calls the original function once with identical receiver/arguments and returns its same original promise and response. The first fulfillment callback synchronously clones the actual response, validates the exact owned GET URL/four query keys/status, and reads at most64KiB with a5-second absolute stream deadline. Parsed actual browser DTOs still join the unchanged real UI selection, one physical provider attempt, ordinary supplier save, independent domain readback and reload. No replacement response, separate API witness or retry is used.

The additional actual observer lease makes24 managed participants. Original fetch identity is restored before joining its retained evaluation/read/cancel work. Success requires all work/timers settled, and a shared-sequence journal receipt matches the actual body-observation metadata. WHATWG tee cancellation can remain pending while the application's original branch is open; it is never labeled joined merely because a deadline fired. The unchanged owner's serial phase0 cleanup still attempts context/browser termination after an observer timeout. Recovery retries the same owner only after its exact retained evaluation settled and its owned page actually closed; that distinct realm-destroyed receipt has no joined-reader claim and cannot qualify a successful business journey. Native controls cover17 passive clone contracts, real retained-reader/page-close/same-owner recovery, and a canceled installation held behind a controlled JavaScript gate before the actual installer executes. The original installation RPC is retained and joined before close dispatch; cancellation of its waiting wrapper cannot establish settlement or owner release. The gate belongs only to the negative native control. Their controlled fetch/response objects are negative unit controls; the business journey uses the original application fetch and real network. Corrective native qualification remains pending until its reviewed coherent head runs.

The composed b3eb0fe485665ba259c8d4f0c803bc9dd9605915 focus run37739296170 passed its native steps but failed strict retention: the actual observer receipt contained an unexpected `$id`. Playwright.NET1.58.0's pinned EvaluateArgumentValueConverter reserializes object results requested as JsonElement using ReferenceHandler.Preserve. The producer now returns JSON.stringify text from the same retained close RPC and native-controls RPC, then parses and clones that actual text in .NET. Exact native receipt keysets and the unchanged strict verifier reject extra reference metadata; no fields are removed from received artifacts. The original failed artifact remains historical evidence, not acceptance of the corrected source. Corrective native qualification remains pending.
