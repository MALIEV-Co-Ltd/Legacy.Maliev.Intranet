# Supplier Catalog persistence acceptance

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

Bounded joined HTTP acceptance for AppHost issue #144. This adds no production hooks, permissions, grants, migrations or save behavior. It reuses merged Intranet #266 lookup controls and real Catalog/Procurement programs pinned in the workflow.

One synthetic supplier is created through the rendered `/Suppliers/Create` page. The browser selects a postcode combination returned by the real Catalog controller and licensed local dataset. Normal BFF cookie, Redis ticket, certificate-protected key ring, CSRF and server workload token exchange execute over Kestrel HTTP. Real Procurement APIs save the supplier and attached address in a disposable Testcontainers PostgreSQL database. Independent domain API reads verify the relationship and copied values; a full page reload verifies the persisted editor values. No Playwright routing interception or fake Catalog/domain response is used.

The synthetic authority issues runtime RSA-signed employee and service tokens through real HTTP endpoints. Normal BFF token validation and normal domain JWT/RequirePermission handlers remain enabled; APIs run in Production to avoid Defaults Testing signature bypass. IAM is unavailable in this fixture and returns false, exercising existing exact signed permission fallback on these non-live routes. Rejection controls cover missing CSRF, read-only employee, anonymous Catalog access, forged domain signature and missing Catalog/domain workload permissions. They leave exactly one successful supplier and address.

This does not prove real AuthService issuance, full AppHost orchestration, Creden/provider company selection, supplier edit, customer, billing, shipping, PO, or quotation. Those require separate coverage. No existing data or credentials are used.

Standard GitHub Ubuntu runner only; test-scoped containers/factories/authority/browser are disposed. Public artifact is a sanitized actual test outcome plus exact source graph; raw TRX, browser state, tokens, connection strings, assertions and screenshots are not uploaded. Normal PR coverage/security gates remain unchanged.
# Supplier resource-bound successor (source-only)

The fixture owns allocations before startup, retains unsettled startups/releases in an exact-ID registry, and permits explicit disposal retry. Shutdown phases fence browser/HTTP release before driver and host disposal, authority shutdown, key disposal, and finally backend removal. A failed phase preserves later dependencies; no global process or pool cleanup is used.

PG/Redis creation applies memory/CPU limits, loopback ports, tmpfs-only data and a 900-second server-stop watchdog. Docker init owns PID1, and Alpine timeout targets the server below PID1 with TERM then a five-second forced-KILL grace. The created signature must bind Init=true, original ID/name and the exact role-specific command; old PID1-targeting scripts refuse qualification. Healthy startup/cleanup does not establish dormant 900-second expiry behavior. The six-minute owner cancellation, bounded startup/release windows and hosted eight-minute caller/25-minute job limits are separate safeguards. Cancellation is not asserted to force an uncooperative host to exit. Such a host keeps its owner and backends unresolved; hosted teardown remains the outer finite boundary.

Native qualification must run all thirteen exact ownership controls and the unchanged real supplier journey. Allocation, startup and release completion is registered before dispatch outside the owner lock; synchronous acquisition remains bounded and retains a late resource. Preregistered startup is checked again at dispatch and cannot run after expiry, even if its callback ignores cancellation. Successful allocation also rechecks admission before resource handoff. Both named TRX files are required: step outcome alone is insufficient, and missing, duplicate, foreign, skipped, malformed or incomplete results refuse qualification. Only fixed names and bounded outcome categories are retained, not raw TRX contents.

Backend receipts carry the actual scope owner and a shared serialized sequence. Scope receipts bind the backend run and captured IDs; qualification requires that same binding and actual event order: the exact twenty-client and two-backend inventory fenced, clients quiescent, both exact backend absences, then settled owner release. Names/phases must be unique and unchanged across fenced/released receipts; omitted, duplicate or foreign participants refuse acceptance. A foreign released scope cannot supply another run's cleanup proof. The thirteen C# controls and eighteen Python test methods must execute on the exact candidate. The current `4e64ba3` successful diagnostic predates this successor and does not qualify it.

Integration provenance: the original eight-file proposal is preserved under the supplier-resource-correction-source-v2 manifest, former writer `/root/publisher_consumer_review`, and the thirteen-file frozen handoff manifest SHA256 `81997e754c240e56898d676f759b856d8aa67d7be2c431de2f1b40ed24685641`. The dispatch delta SHA256 `a10101cc00147087d4d65102a4382287e6f35524449af7c196beef9a8aad2198` and inventory delta SHA256 `a70d8f02d1b2440a31c08aa45b82a4015465063887b864311d8f082570acab10` were independently reviewed before isolated integration. Original checkouts remain untouched. No whole-owner cancellation-callback or full AppHost qualification is inferred from these bounded controls.
