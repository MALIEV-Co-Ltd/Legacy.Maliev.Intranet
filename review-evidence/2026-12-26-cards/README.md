# Materials cards and theme switching

Actual Chromium captures of the trimmed .NET 11 Blazor WebAssembly client. This isolated build reads synthetic materials. All five viewports exercised the employee preferences menu, switched themes twice, and checked keyboard focus, record links, role-specific creation access and page containment. At compact widths the checks also opened the record details by touch.

| Size | Layout | Dark | Light |
| --- | --- | --- | --- |
| 320 × 800 | Thai phone, create access | [Dark](material/material-320-default.jpg) | [Light](material/material-320-toggle.jpg) |
| 390 × 844 | Thai phone, read only | [Dark](material/material-390-default.jpg) | [Light](material/material-390-toggle.jpg) |
| 768 × 1024 | English tablet | [Dark](material/material-768-default.jpg) | [Light](material/material-768-toggle.jpg) |
| 1024 × 768 | Thai tablet | [Dark](material/material-1024-toggle.jpg) | [Light](material/material-1024-default.jpg) |
| 1280 × 880 | English desktop, create access | [Dark](material/material-1280-default.jpg) | [Light](material/material-1280-toggle.jpg) |

The phone view also shows [keyboard focus](material/material-390-focus.jpg) and [expanded details](material/material-390-expanded.jpg). Primary text contrast on dark cards measured 16.29 to 1 and secondary text measured 8.37 to 1. The desktop table scrolls within its own container.

The native Materials and Diagnostics checks went from 7 of 8 to 8 of 8. The employee preference test also passed. All 184 focused source and component tests passed. The [manifest](manifest.json) records source, test result, client and image identities. Its source commit is a local candidate. This evidence branch does not contain the implementation, change protected main, qualify live data, or deploy a release.
