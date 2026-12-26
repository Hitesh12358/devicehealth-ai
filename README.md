# DeviceHealth AI

A local Windows device-health pilot and a separate, offline client demonstration. The pilot helps IT triage resource pressure. It does not predict failure probability or remaining life.

## Present the client demo

Extract the entire project to its own folder outside existing Git repositories. On Windows double-click **Demo.cmd** or open **dist/index.html** in a browser. Keep the three dist files together. No server or installation is necessary for this mode.

1. Start with 24 simulated Windows endpoints. Select LT-1042.
2. Click **Replay incident**. The clock advances in 15-minute steps. Watch when the anomaly threshold is crossed, then when three readings above the memory threshold give a specific reason to review.
3. Open diagnostic evidence, draft an inspection and download the JSON. Drafts stay in the tab until refresh.
4. Open Business impact. Compare the hypothetical £76.50 saving with £21 additional cost at 20% effectiveness. Neither risk nor savings has been measured in the field.
5. Reload the page to reset the demo. Do not present the sample data as client measurements.

The browser uses synthetic readings and precomputed Isolation Forest scores from generate.py. Each device has 1,344 synthetic training samples covering 14 days. The model uses CPU load, memory usage and system drive free space, with 100 trees and a 2% contamination parameter. Larger scores indicate more unusual behaviour. Three successive anomalies, three CPU or memory readings at or above 90%, or less than 10% free trigger a review. These are illustrative triage rules. No external tickets or repairs occur.

## DH2 Windows pilot

Run these commands from the checkout in Windows PowerShell as an authorised ordinary user. Use Python 3.11 and the project environment. For a fresh checkout, prepare the environment once.

```powershell
py -3.11 -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -r requirements.txt
& $py -m pip check
```

### Manual operation

Double-click **Laptop.cmd** for one collection and the local report. The commands below show the individual operations. Import reads the trusted inbox without modifying it. The report command uses SQLite directly. Running health.py also updates the original CSV and JSON exports. Only the collect command below samples hardware.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py dh.py import
& $py dh.py collect
& $py dh.py summary
& $py dh.py features
& $py dh.py report
Start-Process "$env:LOCALAPPDATA\DeviceHealthAI\health-output\report.html"
& $py dh.py retention-preview
```

Collect.ps1 and scripts/run_collection.cmd are alternative single-run entry points. The database is %LOCALAPPDATA%\DeviceHealthAI\database\devicehealth.db. Raw observations, reports and policy settings belong outside Git. Keep the profile directory private. Retention defaults are 30 days for JSON and operational logs and 180 days for SQLite observations. Preview only counts eligible records.

### Optional scheduling

Cloning this repository does not install a task. Preview the definition and check for an existing task first. See the [DH2.1 operational checks](docs/troubleshooting.md) for verification, session behaviour and recovery.

```powershell
.\scripts\scheduler.ps1 Preview
.\scripts\scheduler.ps1 Status
```

On an authorised machine, use the relevant command individually. Keep the checkout and virtual environment at their installed paths. The task runs every 15 minutes under the current interactive user with limited privileges, requires no password and opens no dashboard. It tolerates sleep gaps. Removal prompts for confirmation and leaves history intact.

| Operation | PowerShell |
| --- | --- |
| Install | `.\scripts\scheduler.ps1 Install -Minutes 15` |
| Pause | `.\scripts\scheduler.ps1 Pause` |
| Resume | `.\scripts\scheduler.ps1 Resume` |
| Remove | `.\scripts\scheduler.ps1 Remove` |

### Engineering guide

- [Architecture, schema, rules and baseline eligibility](docs/architecture.md)
- [Measurements and event windows](docs/data_dictionary.md)
- [Privacy and permissions](docs/privacy.md)
- [Troubleshooting, backup and recovery](docs/troubleshooting.md)
- [Verification scope and DH3 plan](docs/dh2_completion_report.md)

### Regression checks

```powershell
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe health.py --demo
node test.cjs
```

The Windows suite builds a task preview using the local scheduler provider. It never installs a task. Node is optional for the browser regression. The three-device diagnostic demo writes only to demo-output. Run generate.py only when intentionally rebuilding the seeded 24-device fixture. Publish.cmd is a legacy initial-release launcher and is unnecessary in an existing checkout.
