# DH2 engineering handoff

The Windows pilot now records validated, versioned observations, imports existing inbox data, and supports local historical analysis. The synthetic client application remains separate. The original DH2 handoff stopped before activation and publication. DH2.1 records the subsequent operational checks.

## Verification scope

- Confirmed the clean DH1 branch baseline, Python 3.11 environment, eight original tests, package consistency and browser-demo regression before work.
- Exercised the JSON to SQLite round trip and incremental System log checkpoint. Identical replays added no rows. Genuine values and device identifiers are intentionally excluded from this document.
- The combined 39-test suite covers the original scenarios and isolated schema, quality, replay, rollback, rules, event, feature, recovery, lock, task preview and report cases.
- Verified the limited interactive task definition, 15-minute repetition, catch-up and overlap settings without registering it. Sleep, wake, retries, removal and prolonged execution remain unverified on a live schedule.
- Checked synthetic HTML with all detail sections expanded in Chrome at 1366 by 768 and 1920 by 1080. Neither viewport had page-level horizontal overflow.
- The operator guide covers manual operation, retention preview, backup and isolated restoration. Automatic deletion is absent.

## DH2.1 activation

The authorised pilot registered the limited interactive task and verified its single collection action, 15-minute interval, battery settings and overlap prevention. Both an on-demand Task Scheduler launch and the first automatic trigger completed successfully. The private inbox and SQLite observations agreed, device identity remained consistent and integrity checks passed. The pilot retains missing and permission-limited fields. Successful collection establishes neither device health nor model eligibility.

The [operator guide](troubleshooting.md) provides repeatable local checks. The [architecture guide](architecture.md) explains the 200-slot, seven-day baseline and 24-hour holdout. Keep measurements and task diagnostics private under the [privacy controls](privacy.md).

## Limits and next milestone

A successful probe does not imply every hardware counter was accessible. Reliability counters can require additional rights. ACPI data can be invalid. No definitive adapter disconnection count is derived. System event coverage depends on log availability. A single-device pilot cannot establish fleet performance or model accuracy.

For DH3, build a read-only Streamlit view over SQLite, show sample coverage and gaps beside trends, provide per-component quality and alert drill-downs, and keep synthetic mode explicit. Continue verifying task history across battery use, sleep, wake and sign-in. Evaluate the baseline gate on elapsed history before any time-ordered model validation. Keep forecasts and financial estimates out of production until evidence supports them.
