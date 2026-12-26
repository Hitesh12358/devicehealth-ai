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

## Check your own Windows laptop

Use an authorised test laptop and a private, non-synchronised project directory. Requires Windows PowerShell, Python 3.11 with the py launcher and access to a trusted Python package index for setup. Read Collect.ps1 and Laptop.cmd first. Double-click **Laptop.cmd** for one observation and a local report. It builds its own .venv. Repeat manually for more readings. No background task is created. If policy blocks the collector, use an IT-approved signed script. Run as a normal user. Disk reliability readings are optional and may be unavailable.

Local data stays under %LOCALAPPDATA%\\DeviceHealthAI outside this checkout. The random ID is scoped to the user profile, and reimaging or changing accounts may change it. No usernames, hostnames, serial numbers, passwords, document contents, browsing history or network addresses are requested in the sample. Protect pseudonymous records. Deleting the data folder removes history and the ID. No retention job is installed.

A single snapshot shows CPU, RAM, free system drive space and optional battery charge, disk temperature and wear. Charge is not battery health. Temperature and wear are maxima across reporting drives. Zero wear can be unreliable. Collection and reporting stay on the device. Use the static demo to present to clients. Do not publish screenshots of real telemetry.

The pilot rules check low space and sustained pressure across three readings 10–20 minutes apart. Its separate model uses a rolling historical baseline, one record per 15-minute slot for up to 28 days, excluding the latest day, with 200 occupied slots over at least seven days. The pilot uses the automatic Isolation Forest threshold, unlike the fixed synthetic demo configuration. It scores only the latest sample. Reporting gaps over 45 minutes are stale. Results need human interpretation. Repeated 15-minute samples over at least eight days are needed before the model can score. Re-running the script once does not create a training history.

## Development and checks

From the extracted project root in PowerShell, with Python 3.11:

    py -3.11 -m venv .venv
    .\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt
    .\\.venv\\Scripts\\python.exe -m unittest -v
    .\\.venv\\Scripts\\python.exe health.py --demo

The last command writes a separate three-device diagnostic fixture to the demo-output folder under the local data directory. It never changes the 24-device browser demo. To regenerate the browser fixture deliberately, run the following from the root. Node is optional for scripted checks.

    .\\.venv\\Scripts\\python.exe generate.py
    node test.cjs

## First GitHub push

Publish.cmd is configured for Hitesh12358/devicehealth-ai only. Other developers should use their own remote. For first use, create an empty private repository with that name. Do not add a README, licence or gitignore on GitHub. Run Publish.cmd from a new clean extraction. Review the file list before confirming. Git for Windows handles GitHub sign-in. The script uses no forced push or saved token. Git commit metadata includes your configured author name and email.

For recovery after a partial run, inspect git status, git remote -v and git log -1. If the remote is correct and the initial commit exists, retry git push -u origin main. If the commit has not been made, review git diff --cached --stat and commit the staged source first. Never force-push into an existing repository.

The release .gitignore allows only reviewed source paths. Extend this list intentionally for future source files. Never put real observations, generated reports, secrets or submitted incident records in dist or version control. Keep the personal predictive maintenance and NALITS repositories separate.
