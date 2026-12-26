# Intranet browser evidence

These are screenshots from isolated Release builds of the Blazor WebAssembly client. All records, permissions, network responses and failure states were synthetic. No live customer, employee, authentication or financial system was used. The captures cover separate local candidates. Neither service integration nor production readiness can be inferred from a screenshot.

The [manifest](manifest.json) binds each group to its local source tree, published file inventory, browser report and JPEG hashes. The original uncompressed test reports remain in the private workspace.

| Scope | Browser coverage |
| --- | --- |
| Employee and customer directories | Keyboard and touch navigation, sorting and expansion across 251 synthetic records, paging, filtering, denied access and retry |
| Navigation and editors | Narrow diagnostic rows and validation in a supplier editor. The Thai form still shows an English required-field message in this capture. |
| Purchase orders | Responsive line-item details in Thai and English |
| Employee forms | Leap-day input, account permissions, profile readback and rejected identity mismatch |

## Employees

[directory-1280-default](employees/directory-1280-default.jpg)
[directory-768-expanded](employees/directory-768-expanded.jpg)
[directory-390-expanded](employees/directory-390-expanded.jpg)
[directory-320-default](employees/directory-320-default.jpg)

## Customers

[customer-1280-default](customers/customer-1280-default.jpg)
[customer-768-expanded](customers/customer-768-expanded.jpg)
[customer-390-expanded](customers/customer-390-expanded.jpg)
[customer-320-default](customers/customer-320-default.jpg)

## Navigation

[compact-320](navigation/compact-320.jpg)
[compact-375](navigation/compact-375.jpg)
[compact-390](navigation/compact-390.jpg)
[editor-1280](navigation/editor-1280.jpg)
[error-375](navigation/error-375.jpg)

## Purchase Orders

[lines-320](purchase-orders/lines-320.jpg)
[lines-768](purchase-orders/lines-768.jpg)
[lines-1440](purchase-orders/lines-1440.jpg)

## Employee Forms

[birthday-320](employee-forms/birthday-320.jpg)
[profile-card-320](employee-forms/profile-card-320.jpg)
[editor-validation-768](employee-forms/editor-validation-768.jpg)
[profile-1440](employee-forms/profile-1440.jpg)
[identity-mismatch-390](employee-forms/identity-mismatch-390.jpg)
