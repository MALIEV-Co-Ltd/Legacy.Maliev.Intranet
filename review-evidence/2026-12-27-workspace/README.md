# Employee dashboard and sign-in

These Chromium captures show the .NET 11 WebAssembly client using isolated synthetic records. The totals, names and dates are examples. No live service, employee session, payment or deployment was used.

## Dashboard

[Thai production orders at 390 px](dashboard/th-TH-dark-390-initial.jpg) · [Customer card at 390 px](dashboard/th-TH-dark-390-customers.jpg) · [Decisions at 320 px](dashboard/th-TH-dark-320-decisions.jpg)

[English tablet at 820 px](dashboard/en-TH-dark-820-initial.jpg) · [Thai cards at 1024 px](dashboard/th-TH-dark-1024-initial.jpg) · [English table at 1025 px](dashboard/en-TH-dark-1025-initial.jpg)

The original phone layout overflowed in all four tables. The revised client passed 12 scenarios in English and Thai, covering 320–1440 CSS pixels. Orders, quotations, payments and customers retain all 21 fields, localized labels and focusable record links. The checks cover a single main landmark, width containment, 44 px link targets, distinct metric icons, status text and chart values. The same build passed 62 focused tests and two browser tests. The Docker lifecycle test remains part of separate hosted qualification.

## Sign-in

[Email at 390 px](signin/th-TH-dark-390-email.jpg)

The public image stops at the email prompt. The example intentionally returns an unavailable sign-in nonce to demonstrate the localized fallback. No credentials were submitted. Six published scenarios cover both steps, including keyboard focus and the Thai layout at 320 px. Nine browser cases and 159 focused cases passed separately.

The [manifest](manifest.json) records both local source trees, publication identities, test counts and the hashes of these unedited JPEGs. The sign-in capture tree differs from its local commit only in the shell browser test. This evidence branch contains review materials for #353, #371 and #373. The dashboard and sign-in work is separate from #365 and still needs combined, hosted and protected-main verification.
