# Troubleshooting and recovery

- **Policy blocked**. Use an organisation-approved signed copy. Keep the existing PowerShell execution policy and security settings.
- **No report**. Confirm Python 3.11, the project environment and pip check. Run dh.py summary and inspect the runs table for exception classes. A busy collector should be allowed to finish. A failed launch before Python reaches SQLite requires Windows task history.
- **No samples after sleep**. The optional task runs while the user is logged in. It catches up when available and retries failures twice. It does not wake the laptop or backfill missed intervals. Check Status and the task's last result.
- **Missing measurements**. Inspect quality flags. Permission denial, missing CIM classes, no disk operations or ambiguous component mapping can be normal. Do not infer good health from an empty event window.
- **Rejected import**. Check system UTC, schema and file provenance. Keep originals unchanged. Resolve conflicts by inspecting copies in a separate private directory. Replaying the same valid data is safe.
- **Low readiness**. Review eligible slots, gaps and holdout. More frequent manual runs cannot replace elapsed days.

## DH2.1 operational checks

Use Windows PowerShell from the checkout. Follow the [installation procedure](../README.md) once on an authorised account. If the name is occupied, inspect the principal and action before making changes. Never replace an unrelated task.

### Verify the installed task

```powershell
$name = 'DeviceHealthAI-Telemetry'
$py = '.\.venv\Scripts\python.exe'
$task = Get-ScheduledTask -TaskPath '\' -TaskName $name
$task | Select-Object TaskName,State
$task.Actions | Select-Object Execute,Arguments,WorkingDirectory
$task.Principal | Select-Object LogonType,RunLevel
$task.Triggers | Select-Object StartBoundary,Enabled,@{Name='Interval';Expression={$_.Repetition.Interval}}
$task.Settings | Select-Object Enabled,MultipleInstances,StartWhenAvailable,WakeToRun,DisallowStartIfOnBatteries,StopIfGoingOnBatteries
$task | Get-ScheduledTaskInfo | Select-Object LastRunTime,LastTaskResult,NextRunTime
```

Expect a single action using the project pythonw.exe, the quoted absolute dh.py path and collect. Verify the interactive principal locally against the current account. Keep paths and account names private. The initial trigger is about one minute after registration. Subsequent triggers repeat every 15 minutes (PT15M). IgnoreNew prevents overlap. A file lock also protects the collector. The task retries errors twice at two-minute intervals and has a six-minute time limit.

### Verify an on-demand run

Use this only when another observation is wanted, the task is Ready and the next automatic trigger is several minutes away. A previous result can remain visible during launch.

```powershell
$before = & $py dh.py summary | ConvertFrom-Json
$previous = ($task | Get-ScheduledTaskInfo).LastRunTime
Start-ScheduledTask -InputObject $task
$deadline = (Get-Date).AddMinutes(7)
do {
    Start-Sleep -Seconds 3
    $task = Get-ScheduledTask -TaskPath '\' -TaskName $name
    $info = $task | Get-ScheduledTaskInfo
    if ((Get-Date) -gt $deadline) { throw 'Check task history' }
} until ($info.LastRunTime -gt $previous -and $task.State -eq 'Ready')
$info | Select-Object LastRunTime,LastTaskResult,NextRunTime
$after = & $py dh.py summary | ConvertFrom-Json
$before,$after | Select-Object observations,latest,last_success,integrity
$after.history | Select-Object eligible_slots,eligible_days,progress,eligible,remaining_slots,remaining_days
```

Expect result 0, a later observation, an increased count and a passing integrity check. Windows displays local times. Database timestamps use UTC. For recurring execution evidence, wait through the next scheduled time without manually starting the task and recheck both sources.

### Inspect SQLite without collecting

The summary command checks integrity, run statistics and observation coverage. To query duplicate keys locally, run this read-only check. Expect zero. An imported observation may have no associated run.

```powershell
.\.venv\Scripts\python.exe dh.py summary
.\.venv\Scripts\python.exe -c "from src.devicehealth.config import DB; import sqlite3; c=sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True); print(c.execute('select count(*) from (select 1 from snapshots group by device,utc having count(*)>1)').fetchone()[0]); c.close()"
```

### Session and power behaviour

| State | Expected behaviour from the task settings |
| --- | --- |
| Locked and awake | The signed-in interactive session remains available. |
| Sleeping | WakeToRun is off. A missed start can run after wake. No samples are invented. |
| Battery | Starting and continuing on battery are permitted. |
| Signed out | Interactive credentials are unavailable until sign-in. |
| Restarted | Registration persists. After sign-in, check the next trigger and any delayed start. There is no boot trigger. |

Pause before switching branches or replacing the environment. Confirm any running instance has finished. To relocate, remove the verified task from the old checkout first, then preview and install from the new location. Pausing leaves history intact. Rebuild the HTML report on demand using dh.py report.

## Recovery

Run from the checkout. Each destination must be new. Both operations verify integrity and foreign keys. Keep the original database and inbox.

```powershell
$py = '.\.venv\Scripts\python.exe'
$data = Join-Path $env:LOCALAPPDATA 'DeviceHealthAI'
& $py dh.py backup "$data\backups\snapshot.db"
& $py dh.py restore "$data\backups\snapshot.db" "$data\recovery\restored.db"
```

Restore creates an isolated verified copy. Before any separately approved cutover, pause scheduled writes, close database clients, preserve the entire original database directory including sidecars, and check the restored copy's observation count and dates. Use a fresh database directory for the recovered devicehealth.db. Never pair a restored database with old WAL or SHM files. Re-import the trusted inbox to recover observations since backup. Retain the same private profile ID.
