# Intranet form checks

These captures show three local .NET 11 Release builds after WebAssembly trimming. The browser used synthetic responses on a local test host. No customer, financial, authentication or supplier service received a request. [The manifest](manifest.json) identifies each build, test record and image by digest.

| Form | What to check |
| --- | --- |
| [Supplier](suppliers/street-375.jpg) | The required address message appears in the selected language. The selected country remains in place after a validation error. |
| [Materials](materials/detail-density-320.jpg) | Decimal values survive keyboard entry. Catalog choices and permissions apply independently. |
| [Employee access](recovery/EmailConfirmation-320.jpg) | Invalid email and expired link messages remain local, keyboard accessible and legible on narrow screens. |

The earlier [supplier capture](../2026-12-26/README.md) retains the English message that appeared in a Thai form before this correction. Hosted integration, protected branch acceptance and deployment remain separate.
