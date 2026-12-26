# Local architecture

```mermaid
flowchart LR
    Manual[Manual collection] --> CLI
    Task[Optional Windows task] --> CLI
    CLI --> Lock[Profile file lock]
    Lock --> Probe[PowerShell and System log]
    Probe --> Contract[Normalize and validate device.v2]
    Contract --> Inbox[Private immutable JSON]
    Contract --> SQL[(Local SQLite)]
    Inbox --> Replay[Validate v1 or v2 and import]
    Replay --> SQL
    SQL --> Rules[Rules and alert history]
    SQL --> Features[Time windows and readiness]
    Rules --> Report[Local HTML]
    Features --> Report
    Synthetic[Seeded simulation] --> Demo[Offline browser demo]
```

## Collection and storage

The Windows entry points use the project interpreter. The task runs pythonw with an absolute quoted script argument and never opens a browser. The profile file lock is released by Windows if Python exits. The 240-second probe timeout leaves room before the six-minute task timeout. A failed operation records an exception class when SQLite is available. A failure before connecting requires Task Scheduler history.

The schema lives in src/devicehealth/storage.py. Initial migration 1 uses an immediate transaction and SQLite user_version. Newer versions fail closed. Foreign keys are enabled per connection, WAL allows readers and the writer waits up to 15 seconds. Backup uses SQLite's online backup API. CLI summary checks integrity and foreign keys.

| Relation | Identity and purpose |
| --- | --- |
| devices | Random profile-scoped device key |
| snapshots | Integer ID, unique device and canonical UTC pair, validated JSON payload |
| disks | Snapshot and component key, per-drive JSON |
| batteries | One measurement object per snapshot, potentially all nulls |
| events | Snapshot, UTC instant, category, event ID and level with count and UTC index |
| issues | Snapshot and field, quality state |
| alerts | Snapshot and rule, first recorded evidence |
| runs | Attempt time, result, optional snapshot and diagnostic class |
| migrations | Applied schema version and time |

JSON columns keep schema-specific values with their original units. Use json_extract for scalar queries. New files are written through a temporary sibling before committing SQLite. A crash between rename and commit can leave a replayable inbox file. Import is atomic per folder and rejects a conflicting device/time pair. Trusted inbox names sort chronologically per device. Importing late records does not retrospectively reclassify every later alert.

## Analytics

Use per-device histories. The 1, 6, 24 and 168 hour windows end at the selected observation. Metric statistics use the newest continuous segment, break at boot changes or gaps above 20 minutes, and restart after missing values. Means and population deviations are sample-based. Rates divide endpoint changes by actual elapsed hours. Decreasing cumulative counters invalidate deltas. Two usable samples are required. A short segment does not imply full window coverage. Event changes compare error and critical counts in the second and first halves. Restart frequency uses observed boot changes and can miss intervening restarts.

Readiness takes the latest complete core vector in each UTC quarter-hour in the 28 days immediately before a 24-hour holdout anchored at the latest observation. Progress is the smaller of slot completion and time-span completion, capped at 100% and rounded down. Eligibility requires both 200 slots and seven days between eligible endpoints. Core completeness measures CPU, memory and system free space only. Optional availability appears separately. No fitting occurs during scheduled collection. The legacy health.py route retains its gated Isolation Forest and CSV/JSON outputs.

Engineering precedence is INSUFFICIENT_DATA without observations, STALE after 45 minutes, REVIEW for free space below 10% or three CPU or memory readings at least 90% spaced 10 to 20 minutes apart on the same known boot (legacy unknown boots may match), MONITOR for a high reading without persistence, otherwise NORMAL when eligible or LEARNING. Staleness is evaluated when reporting. Each alert retains time, values, threshold, minutes and a suggested check. A report can require review from the first sample.

## Configuration

Optional policy.json in the private data directory accepts integer overrides. Omitted fields retain defaults. Use the 15-minute schedule for the pilot persistence rule. Changing scheduler cadence does not change slot length or gap bounds. Legacy and synthetic logic retain DH1 defaults.

```json
{"cpu_pct":90,"memory_pct":90,"free_pct":10,"consecutive":3,"stale_minutes":45,"json_days":30,"database_days":180,"log_days":30}
```

Retention preview compares inbox and log file modification times, snapshot UTC and run UTC to their cutoffs. It never removes records. Size in summary is logical SQLite page bytes excluding WAL and SHM.
