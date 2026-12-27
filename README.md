# Legacy.Maliev.Intranet

The employee Intranet uses standalone Blazor WebAssembly and a same-origin ASP.NET Core BFF.
This source candidate targets .NET 11. Issue [#332](https://github.com/MALIEV-Co-Ltd/Legacy.Maliev.Intranet/issues/332) tracks qualification of
the build, dependency graph and delivery images. Check the protected branch and release
record separately before using a candidate for deployment.

The two applications coexist while employee routes move independently.

- `Legacy.Maliev.Intranet.Client` hosts the employee UI and loads feature assemblies on demand.
- `Legacy.Maliev.Intranet.Bff` is the same-origin cookie, CSRF, authorization, proxy, upload, and SignalR boundary.
- `Legacy.Maliev.Intranet.Contracts` contains browser-safe BFF DTOs only.
- `Legacy.Maliev.Intranet` remains the Razor Pages compatibility host until every route passes parity gates.

Build new UI in native Razor with app-owned styles. The released `Maliev.ShadcnBlazor`
packages remain pinned for existing screens while equivalent controls are verified.
See the [component inventory and verification guide](docs/app-owned-components.md).

Service credentials, access/refresh tokens, and session tickets must never enter the WASM
client. The BFF must remain free of domain business logic and must authorize every server
endpoint. Razor routes are removed only after route, authorization, DTO, and browser parity
are proven for the replacement feature assembly.

The standalone BFF Materials rollout requires `Legacy.Maliev.AuthService` commit `647c21c6`
or later, which issues `legacy-catalog.materials.read` on validated employee login and refresh
tokens. `LegacyEmployeeCompatibility:GrantCatalogMaterialsRead` defaults to `false`; set it to
`true` only as an emergency rollback to the prior employee-wide read boundary. JWT validation
remains claim-faithful, and sign-in/refresh rebuild server-side cookie permissions from the
validated token plus only that explicitly configured rollback grant. Catalog calls still use
the separate least-privilege `legacy-intranet` service token and never forward employee tokens.

The lazy `/Customers/Index` rollout requires `Legacy.Maliev.AuthService` commit `aa75fd55`
or later, which issues the canonical `legacy-customer.customers.list` permission on employee
login and refresh JWTs. The BFF requires that exact claim on the opaque employee cookie and
replaces the employee token with the separate `legacy-intranet` service token before calling
CustomerService. AppHost grants the same exact list permission to that service identity; neither
the employee access token nor the machine credential is exposed to WebAssembly.

The lazy `/Customers/Create` rollout requires `Legacy.Maliev.AuthService` commit
`b4a51aa19a712fcc10c87ef8ba36fb63ae1d32df` or later, which issues the employee cookie's
exact `legacy-customer.customers.create` permission and accepts the identity-creation POST only
from a service identity with `legacy-auth.customer-identities.create`. It also requires
`Legacy.Maliev.AppHost` commit `8ffded2e1470af47cca9de25fa6680e11cc7abda` or later, which grants
that Auth permission only to `legacy-intranet`. The BFF sends passwords only in the AuthService
JSON body, never the customer profile, URL, response, or browser-visible service credential.

The lazy `/Customers/View` rollout requires `Legacy.Maliev.AuthService` commit
`dd4eff994116bb41ca0a0a1947aeb81241a8e196` or later, which issues the employee cookie's
exact `legacy-customer.customers.read` permission on login and refresh. `Legacy.Maliev.AppHost`
grants the same read permission to the separate `legacy-intranet` service identity. The BFF
validates the complete CustomerService detail projection and never exposes either token to
WebAssembly.

Migration rules:

- preserve all 43 historical staff routes and validated workflows (40 active and 3 intentionally retired);
- use `Legacy.Maliev.AuthService` for employee authentication and keep access/refresh tokens server-side;
- call independently deployed legacy services through typed HTTP clients only;
- never reference employee or domain DbContexts;
- remove LoggerService, PredictionService, PayPal and certificate-validation bypasses;
- expose useful downstream failure UX and correlation IDs;
- deploy only to the existing GKE cluster in `maliev-legacy`, after the complete migration and staging gates pass.

Delivery produces separate immutable images for the Razor Pages compatibility host and the
same-origin BFF. Both workloads are namespace-confined, non-root, project the shared runtime
secret only at runtime, and remain behind the explicit publish and GitOps gates.

The customer, employee, material, supplier, purchase-order, and order-list domains are completed typed workflow slices:

- `/Customers/Index` preserves search, sorting, bounded pagination, and profile links;
- `/Customers/View` reads the profile projection from CustomerService;
- `/Customers/Create` creates the profile in CustomerService and the identity in AuthService, sends the password only in JSON, and compensates by deleting the profile if identity creation fails.
- `/Employees/Index` preserves employee search, sorting, bounded pagination, and profile links;
- `/Employees/View` reads profile, role, and address projections from EmployeeService;
- `/Employees/Create` creates the profile in EmployeeService and an unconfirmed identity in AuthService, sends the password only in JSON, compensates by deleting the profile if identity creation fails, then requests and emails a single-use confirmation challenge. A notification failure after commit is reported as a created account requiring resend, never as a retryable creation failure.
- `/Employees/ResendConfirmation` accepts an enumeration-safe resend request; the challenge stays server-side and only the confirmation email contains its one-time link.

Set `EmployeeConfirmation:PublicOrigin` to the externally reachable HTTPS origin of the Intranet (for example via `EmployeeConfirmation__PublicOrigin`). It must contain only the origin with a trailing `/`, with no path, credentials, query, or fragment. Both BFF and legacy Razor hosts need this value if both are deployed. Missing or unsafe origin rejects employee creation before either downstream write and disables password-reset delivery; callback links never use the request `Host` header. Grant each host's service identity `legacy-auth.employee-self-service` and `legacy.notifications.send` permissions before enabling onboarding. The configured origin must serve `/Employees/EmailConfirmation` and `/Employees/ResendConfirmation`; verify this with the actual deployment hostname.
- `/Materials/Index` preserves material search, sorting, and bounded pagination through CatalogService;
- `/Materials/Create` preserves the complete material property payload and Catalog reference lookups;
- `/Materials/View` edits the complete material and differentially synchronizes color and surface-finish associations.
- `/Suppliers/Index` preserves supplier search, sorting, and bounded pagination through ProcurementService;
- `/Suppliers/Create` idempotently creates a supplier and its owned address with compensating rollback;
- `/Suppliers/View` updates supplier/address data and performs deletion through a CSRF-protected POST.
- `/PurchaseOrders/Index` preserves search, sorting, pagination, and employee display names;
- `/PurchaseOrders/Create` idempotently creates the order and line items, renders the bilingual document through the QuestPDF DocumentService, passes the PDF through FileService quarantine and malware scanning before GCS promotion, then records ProcurementService file metadata;
- `/PurchaseOrders/View` reads the complete order, line items, employee/supplier projections, and clean-object signed URLs, while deletion uses a CSRF-protected POST and removes dependants before the parent;
- `/Orders/Index` preserves search, supported sorting, bounded pagination, the pending working set, employee/process labels, and the signed-in employee's assignment view through OrderService;
- `/Orders/Create` validates the customer and complete order payload, creates the initial status idempotently, streams attachments through FileService quarantine/malware scanning, compensates partial writes, and optionally sends the modern NotificationService confirmation;
- `/Orders/View` preserves complete edits with ModifiedDate concurrency, permitted status transitions, Accepted cancellation locking, signed clean-file downloads/removal, and QuestPDF order-label rendering;
- failed create workflows compensate in reverse order so metadata, cloud objects, line items, and the parent order are not orphaned.

Remaining active route workflows render an explicit migration state until their domain
workflow is fully wired and tested. The effective source routes `/Travelers` and
`/Travelers/Create`, plus the historical `/Travelers/Index` target path, return
`410 Gone` after employee authentication: the legacy PageModels were inert
stubs, and no Traveler entity, repository, controller, DTO, persistence, or wire contract
exists to migrate. Any future manufacturing-traveler capability requires a separately
designed bounded context; it is intentionally not fabricated in this legacy migration.

# Customer identity retry rollout

The BFF's customer-create workflow uses the existing AuthService identity-create route by default. After AuthService's service-only `reconcile-create` endpoint and its PostgreSQL receipt migration are available, set `CustomerIdentityReconciliation:Enabled=true` and project a dedicated, protected 32-byte base64 `CustomerIdentityReconciliation:BootstrapKeyBase64` into every BFF replica. Grant the BFF service identity `legacy-auth.customer-identities.reconcile-create` separately from the existing identity-create permission. Do not put this key in Git, logs, browser configuration, or a URL. An enabled workflow without a valid key fails before creating a customer profile.

For one employee-scoped create operation and customer ID, the BFF derives a stable high-entropy bootstrap password using a domain-separated HMAC. AuthService receives the same payload and operation key on retry and can distinguish a replay from a conflicting create. The bootstrap password is never sent to the employee or stored in the BFF; customers use the separate single-use password-setup challenge. Keep the dedicated key stable across replicas and deployments for at least the full profile/identity retry and receipt retention window. Rotating it while an operation is unresolved changes the derived password and makes that operation conflict; reconcile outstanding operations before rotation. This feature gate does not authorize application deployment or database migration.

# Invoice-create employee delegation rollout

`InvoiceDelegation:Enabled` defaults to `false`. With it disabled, the BFF keeps the existing
service-only invoice-create call, without claiming employee attribution. Before enabling it,
deploy AuthService's invoice-create exchange (merged PR #99) and AccountingService's signed
delegation verifier plus additive admission migration (merged PR #31), then separately authorize
`service:legacy-intranet` for `legacy-auth.invoice-delegation.issue`. This repository does not
grant that permission or change traffic.

When enabled, the CSRF- and employee-permission-protected BFF POST reads the employee access token
only from its server-side session. It calls AuthService POST `/auth/v1/exchange/invoice-create`
using its separate service Bearer and JSON `{employeeAccessToken,quotationId,operationId}`. Only
a bounded Bearer delegation with a positive lifetime of at most 120 seconds is forwarded to
Accounting as `X-Maliev-Employee-Delegation: Bearer <JWT>` along with the same canonical
`Idempotency-Key`. The browser never receives either token and cannot supply the delegation.
Missing session credentials or a failed/malformed exchange stops before Accounting; the enabled
path never falls back to an unattributed service-only create. Accounting remains responsible for
cryptographic claim validation and durable actor/intent admission. This switch does not implement
invoice status/resume or lost-response recovery; issue #203 remains open until those separate
Accounting and NotificationService contracts are proven.

# Employee aggregate outcome readback

The source browser receipt/session changes from
`53db8bef32a63da73661092e3846d9a0d6d80433` and
`d23065d499333ece5ef73013b085a8aaa062b163` are adapted to the existing BFF,
not a new authentication or analytics system.

After ordinary employee BFF sign-in, use the authenticated, read-only
`/Operations/Check` route with `source=quotation`, `invoice`, or
`qualification`, and explicit `fromUtc`/`toUtc` parameters. The increasing
half-open UTC window must be at most 31 days and cannot end in the future.
Current source-specific employee permissions still apply. The existing
server-side cookie/ticket/token flow acquires or refreshes the employee token
without a Dashboard visit; unavailable credentials produce an unavailable
receipt, not an anonymous producer call. Tokens and employee identity keys
remain server-side.

For example (synthetic reporting window, not production evidence):

```text
/Operations/Check?source=qualification&fromUtc=2026-08-25T17:00:00Z&toUtc=2026-09-01T17:00:00Z
```

The browser response is no-store HTML with an HTML-encoded JSON receipt in a
`<pre>` element, no scripts, nosniff, and a receipt-only strict Content Security
Policy. Its outer HTTP 200 means a receipt was returned, **not** that the source
is available: inspect `httpStatus` and nullable `payload`. Failed/denied producer
responses expose status only, never raw error bodies. Invalid source/window
requests are rejected before producer access.

Quotation/invoice payloads keep their existing validated daily aggregates and
PascalCase producer properties. Qualification is validated first and then
reduced to four request/identity-completeness/employee-qualified counts and six
disjoint state counters. It exposes no request, transaction, journey or employee
identifiers. Its basis is `current_employee_projection`;
`historicalAsOfUtc` and `qualifiedCustomerCount` are null. Ad attribution,
staff/test exclusion and maturity remain `unavailable`. An explicitly empty
validated request array means available zero request/state counts, not known
zero qualified customers or revenue. Qualification is a current employee-owned
projection, not a historical as-of result, Ads attribution or a qualified
customer classification.

The existing `/Operations/OutcomeReadback` and
`/Analytics/OutcomeReadback` JSON routes retain their contracts. In particular,
their allowed qualification payload is request-level and is **not** an
aggregate-only browser receipt: do not publish its raw rows to reporting Pages.
The browser summary is not interchangeable with that machine/offline contract.
Only the three fixed producer destinations are allowed.

The new `OutcomeBrowser_*` cases in `SessionGenerationFenceTests` exercise
the actual BFF cookie/CSRF/JWT/Redis ticket services with synthetic external
Auth/producer HTTP transports; these are not live employee or deployed producer
acceptance. Exact-head hosted build, focused/full suites, static/security,
formatting, coverage, fresh protected-main checks, and later owner Aspire
verification remain required. This change does not deploy applications, change
traffic or reporting tags, or modify production data.
