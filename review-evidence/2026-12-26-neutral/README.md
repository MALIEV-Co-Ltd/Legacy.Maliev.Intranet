# Neutral dark theme across the employee workspace

The .NET 11 Blazor WebAssembly client ran in Chromium against synthetic endpoints. The examples show Thai phone layouts, English tablets with two cards per row and English desktop tables. The selected images are unedited browser captures.

| Workflow | 390 px | 768 px | 1280 px |
|---|---|---|---|
| Customers | [Phone](customer/customer-390-default.jpg) | [Tablet](customer/customer-768-default.jpg) | [Desktop](customer/customer-1280-default.jpg) |
| Employees | [Phone](employee/employee-390-default.jpg) | [Tablet](employee/employee-768-default.jpg) | [Desktop](employee/employee-1280-default.jpg) |
| Materials | [Phone](material/material-390-default.jpg) | [Tablet](material/material-768-default.jpg) | [Desktop](material/material-1280-default.jpg) |
| Orders | [Phone](orders/orders-390-default.jpg) | [Tablet](orders/orders-768-default.jpg) | [Desktop](orders/orders-1280-default.jpg) |
| Purchase orders | [Phone](purchase-order/purchase-order-390-default.jpg) | [Tablet](purchase-order/purchase-order-768-default.jpg) | [Desktop](purchase-order/purchase-order-1280-default.jpg) |
| Suppliers | [Phone](supplier/supplier-390-default.jpg) | [Tablet](supplier/supplier-768-default.jpg) | [Desktop](supplier/supplier-1280-default.jpg) |

Each of the six workflows exercised 320, 390, 768, 1024 and 1280 CSS pixels, with 250 records followed by a second page, a search, a sort, a change of page size, empty results, denied access, rate limiting and recovery from unavailable service. Orders also covered a bad gateway response.

All 24 compact cases retained labeled fields, 44 px row actions and full-width containment before and after expansion. All six desktop cases kept their table headers. Wide desktop tables scroll inside their own region. Main text on cards measured 16.29 to 1 and secondary text 8.37 to 1. The delivery and production controls remain unchanged.

The [manifest](manifest.json) identifies the local source, published assets, fixture scripts, test records and 95 retained captures. This gallery includes 18 representative captures. The source is still a candidate. Live data, service integration, final performance and protected-main delivery are separate gates.
