# Troubleshooting and recovery

- **Policy blocked**. Use an organisation-approved signed copy. Keep the existing PowerShell execution policy and security settings.
- **No report**. Confirm Python 3.11, the project environment and pip check. Run dh.py summary and inspect the runs table for exception classes. A busy collector should be allowed to finish. A failed launch before Python reaches SQLite requires Windows task history.
- **No samples after sleep**. The optional task runs while the user is logged in. It catches up when available and retries failures twice. It does not wake the laptop or backfill missed intervals. Check Status and the task's last result.
- **Missing measurements**. Inspect quality flags. Permission denial, missing CIM classes, no disk operations or ambiguous component mapping can be normal. Do not infer good health from an empty event window.
- **Rejected import**. Check system UTC, schema and file provenance. Keep originals unchanged. Resolve conflicts by inspecting copies in a separate private directory. Replaying the same valid data is safe.
- **Low readiness**. Review eligible slots, gaps and holdout. More frequent manual runs cannot replace elapsed days.

## Recovery

Run from the checkout. Each destination must be new. Both operations verify integrity and foreign keys. Keep the original database and inbox.

```powershell
$py = '.\.venv\Scripts\python.exe'
$data = Join-Path $env:LOCALAPPDATA 'DeviceHealthAI'
& $py dh.py backup "$data\backups\snapshot.db"
& $py dh.py restore "$data\backups\snapshot.db" "$data\recovery\restored.db"
```

Restore creates an isolated verified copy. Before any separately approved cutover, pause scheduled writes, close database clients, preserve the entire original database directory including sidecars, and check the restored copy's observation count and dates. Use a fresh database directory for the recovered devicehealth.db. Never pair a restored database with old WAL or SHM files. Re-import the trusted inbox to recover observations since backup. Retain the same private profile ID.
