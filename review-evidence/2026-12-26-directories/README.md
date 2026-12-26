# Employee directory checks

These are captures from the published .NET 11 WebAssembly client with synthetic responses in Chromium. Each workflow loaded a 250-row page, changed pages, searched, sorted, expanded a record and recovered after simulated 403, 429 and 503 responses. The [test and image manifest](manifest.json) identifies the local source and captures. No live employee, customer or supplier data was accessed.

| Workflow | English desktop, create allowed | Thai phone, create allowed | English tablet, read only | Thai phone, read only |
| --- | --- | --- | --- | --- |
| Materials | [1280](material/material-1280-default.jpg) | [320](material/material-320-default.jpg) | [768](material/material-768-expanded.jpg) | [390](material/material-390-expanded.jpg) |
| Suppliers | [1280](supplier/supplier-1280-default.jpg) | [320](supplier/supplier-320-default.jpg) | [768](supplier/supplier-768-expanded.jpg) | [390](supplier/supplier-390-expanded.jpg) |
| Purchase orders | [1280](purchase-order/purchase-order-1280-default.jpg) | [320](purchase-order/purchase-order-320-default.jpg) | [768](purchase-order/purchase-order-768-expanded.jpg) | [390](purchase-order/purchase-order-390-expanded.jpg) |

Read-only users can expand rows and inspect details without being offered a creation action. Both phone sizes preserve the table, horizontal navigation and an inline detail view. The [editor checks](../2026-12-26-editors/README.md) cover related forms.

These captures document local behavior. The shared library and host still consume the previous UI package. Protected-main verification, joined service acceptance and rollout are separate.
