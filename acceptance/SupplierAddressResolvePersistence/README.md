# Real supplier pasted-address resolve persistence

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

This additive proof starts with ordinary synthetic supplier creation, then tests the existing SupplierView paste-address path against real pinned Catalog/BFF/Procurement/WASM. Exact resolver output is independently read from Catalog. Resolve cannot autoapply; choosing a candidate and editing its preview still preserve the form. Explicit Apply uses the reviewed detail only for Address1 and chosen Thai City/State/postcode11120. Ordinary PUT204, separate Procurement profile/address GET200 and full page reload preserve original supplier/address relationship IDs, Address2, Building, country66 and tax. Exactly one supplier/address remains.

Missing CSRF400 and an employee missing ONLY locations.read403 deny resolution without mutation. The same employee successfully performs an ordinary manual supplier save204. Normal validators, permissions and save handlers remain unchanged; no browser lookup/domain interception is used. Synthetic RSA authority/nonlive IAM signed-claim fallback is explicit and does not qualify genuine Auth issuance/live IAM or whole AppHost.

Source provenance: accepted main591ba5db48edff5c243c1bcf98722752307b0037 SupplierCatalogEditPersistence bootstrap/retainer/workflow reused into six NEW reserved files (Workflows98#6052525486). Explicit Compile links use unchanged SupplierBackends.cs, SupplierResourceScope.cs and SupplierResourceControls.cs; all thirteen controls and existing accepted CREATE/EDIT sources remain unchanged. Pinned Catalog3f426723743570a6c20d2c014499445abb0774e1, Procurement614a157ab5c8739c144554797a387c45990ba7fe, Defaults7b3099bf67d0f17e56cfdb3dcf36541304abaac2 and Contracts99529ad665503b227184c0baa946ad4e62db978a are real joined programs.

Standard GitHub Ubuntu synthetic disposable PostgreSQL/Redis only, immutable action pins/read-only contents, original bounded lifetimes/signed HTTPS Chromium setup/native cleanup retained. New strict retainer requires exact named business TRX and all thirteen original controls; sanitized owner/run-bound resolve receipt; all twenty named clients/two original backend participants settled; initialization/signatures/generation/envelope and ordered original SDK absence before release. Pure controls reject each absent/changed confirmation, permission, identity and cleanup field. Public artifacts contain synthetic sanitized JSON only. No local browser/backend, production data/migration, grants/credentials, deployment or paid runner. Existing fullcoverage/security gates remain unchanged.

This case qualifies one exact English pasted-address input and explicit confirmation on supplier edit only. Ambiguous/notfound/conflict parsing, company/Creden, other forms and broader AppHost/Auth/IAM obligations remain separate. Dormant900-second expiry is not claimed.
