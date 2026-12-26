# Employee UI migration

[Issue #353](https://github.com/MALIEV-Co-Ltd/Legacy.Maliev.Intranet/issues/353)
tracks retirement of the component packages. Preserve the Razor Pages compatibility host,
the browser-safe DTOs and the opaque cookie boundary while replacing one workflow at a time.

## Find the remaining uses

Run the inventory at the repository root. It reads tracked and unignored source.
Generated build directories stay outside the source counts. To check runtime assets too,
pass the **fresh** published client's `wwwroot`.

```sh
python3 scripts/inventory-ui-dependencies.py > /tmp/intranet-ui.json
python3 scripts/inventory-ui-dependencies.py --published "$publish/wwwroot" > /tmp/intranet-ui-published.json
```

The JSON summary groups render sites by project, component and icon. The file maps retain
line numbers for opening Razor tags, explicit render-tree calls, symbols, imports, style
selectors, custom properties, theme attributes and package asset URLs. They also record
NuGet declarations and the resolved packages and their dependencies in each lock.
Tests and verification scripts have a separate map. Review the source for indirect
composition and dynamic loading. The lexical counts alone cannot establish parity.

The initial .NET 11 inventory at `5e9caad247` had 1,121 opening tags and render-tree
calls. Of those, 111 call the app-owned `ShadcnFormField` and `ShadcnFormActions`
wrappers. Their implementations still depend on package controls. The recovery screens
remove 21 direct uses, leaving 989 direct uses and 111 wrapper calls at that step.

| Area | Coupling to retire |
| --- | --- |
| Client, Shared and eight feature projects | Ten direct `Maliev.ShadcnBlazor` 2.2.1 references, imports and eleven lockfiles |
| Client, Shared, Orders, Procurement and Quotations | Five direct `Maliev.ShadcnBlazor.Icons.Lucide` 2.2.1 references. Its resolved dependency on the base package prevents independent retention. Replace rendered icons and the navigation catalog before dropping this reference. |
| Shell and startup | Client service registration, both layout theme providers, theme attributes, ten package stylesheets and two font preloads in `index.html` |
| Forms, data tables, navigation and feedback | Feature components, local wrappers and render-tree builders. Preserve validation, permissions, sorting, paging, focus and failure behavior. |
| Styles and JavaScript | Global aliases and isolated selectors, including the customer workspace tab selector. Check the published assets and browser requests after migration. |

Historical component ledgers describe an earlier direction. Keep those receipts intact.
Use the current tree, package locks and live browser tests to choose and verify the next
workflow.

## Add app-owned controls

Place reusable Razor components and their isolated CSS in
`Legacy.Maliev.Intranet.Client.Shared/Components`. Keep feature-specific layouts and
domain choices beside the relevant page. Read colors, focus and target sizes from
`--workspace-*` in `Legacy.Maliev.Intranet.Client/wwwroot/css/design-tokens.css`.
Use the existing `data-maliev-theme` preference. Supply localized visible labels, preserve
keyboard focus and expose the same operations to touch users. Keep all authorization,
session, credential and domain decisions on the server.

[Issue #354](https://github.com/MALIEV-Co-Ltd/Legacy.Maliev.Intranet/issues/354)
covers the first controls. `WorkspacePending` announces session checks and redirects.
`WorkspaceRecovery` renders a localized heading and alert. `WorkspaceActionLink` keeps
navigation outside the alert and accepts only local destinations. The anonymous shell
provides a main landmark. The authorized error page accepts a bounded status and uses
only the BFF response for its optional page reference. Invalid or unavailable responses
leave recovery actions available.

## Reproduce the recovery checks

Use the reviewed .NET 11 source candidate with SDK 11.0.100, its existing locked build
context and the Playwright Chromium revision pinned by BrowserTests. Materialize only
the exact producer revisions recorded in the Dockerfiles and verified by
`scripts/verify-intranet-build-context.py`. The local dependency switch below selects
the existing locked build contract. It does not authorize replacing a NuGet dependency.

```sh
dotnet restore Legacy.Maliev.Intranet.slnx --locked-mode -p:RestorePackagesWithLockFile=true -p:UseLocalMalievDependencies=true -p:NuGetAudit=true
dotnet build Legacy.Maliev.Intranet.BrowserTests -c Release --no-restore -warnaserror -p:UseLocalMalievDependencies=true
dotnet test Legacy.Maliev.Intranet.Tests -c Release --no-build --filter 'FullyQualifiedName~WorkspaceRecoveryTests|FullyQualifiedName~NativeShadcnComponentConformanceTests|FullyQualifiedName~LegacyLinkSystemContractTests'
dotnet test Legacy.Maliev.Intranet.BrowserTests -c Release --no-build --filter 'FullyQualifiedName~WorkspaceRecoveryBrowserTests|FullyQualifiedName~ErrorRouteBrowserTests'
publish="$(mktemp -d)"
dotnet publish Legacy.Maliev.Intranet.Client -c Release --no-restore -warnaserror -o "$publish"
python3 scripts/inventory-ui-dependencies.py --published "$publish/wwwroot" > /tmp/intranet-ui-published.json
```

The focused browser tests use a local client and synthetic session and error responses.
Check English and Thai, light and dark, keyboard navigation, minimum touch size and
horizontal overflow from 320 to 1440 CSS pixels. Verify server authorization separately
before accepting any route. Preserve the previous release and route until review,
all required tests and the rollback checks pass.

At retirement, repeat the inventory with `--require-none --published "$publish/wwwroot"`.
This fails while any app reference or matching delivered asset remains. Confirm a clean
restore, inspect transitive dependency graphs and observe runtime requests on every
lazy feature before accepting retirement. Keep the old package repository and releases
available for rollback.
