# Telemetry dictionary

Both versions require a lowercase 32-hex profile key, UTC time ending in Z and three finite core percentages. Future values, extra keys, impossible ranges and duplicate JSON keys are rejected on import. DH1 adds optional charge and legacy disk maxima. Those maxima have no component identity and stay outside per-drive trends. DH2 is defined by schemas.py and validation.py.

| Group | Values and interpretation |
| --- | --- |
| CPU | cpu_pct is mean reported processor load. logical_count and cores are totals. current_mhz is reported mean clock and max_mhz is the highest reported maximum. |
| RAM | installed_bytes sums modules. visible_bytes is OS-visible memory. available_bytes and used_bytes divide visible RAM. memory_pct uses visible RAM. pagefile_bytes is current usage and pages_sec is paging activity per second. |
| System volume | total_disk_bytes, free_disk_bytes, used_disk_bytes and system_free_pct refer to the OS volume. |
| Physical disk | diskN is a local ordinal. media, health and operational use numeric Windows storage codes, with the first operational status retained. temperature_c, wear_pct and power_hours come from reliability counters. read_errors and write_errors are totals, read_uncorrected and write_uncorrected are uncorrected counts. |
| Disk timing | max_read_ms, max_write_ms and max_flush_ms are provider maxima. activity_pct and avg_read_ms / avg_write_ms use two raw samples about one second apart. Idle intervals can have null latencies. Matching requires a unique size and matching disk number and bus. |
| Battery | charge_pct is charge now. ac and charging are binary. design_mwh and full_mwh require absolute units. health_pct is 100 times full divided by design for positive compatible values up to design. degradation_pct is its complement. cycles is separate. Ambiguous multiple packs are omitted. |
| System | version and build are numeric strings. boot_utc, uptime_sec and restart_pending describe boot and servicing state. The binary flag checks Windows Update and component servicing registry markers only. |
| Network | adapters holds numeric .NET operational states. received_bytes, sent_bytes and network_errors sum non-loopback interface counters. Virtual adapters can overlap. A link transition count is unavailable without a reliable provider. |
| Thermal | thermal_zone_c is the maximum valid ACPI zone in Celsius. It has no CPU attribution. |
| Quality | Unflagged supported values are valid. Missing, unsupported, permission_denied, invalid, stale and collection_error distinguish gaps. reported_zero preserves ambiguous counters. Missing rates use nulls over applicable schema and component rows. Zero-rate fields are omitted. |

## Events

The first query requests at most 30 days of System log levels 1, 2 and 3 (critical, error, warning). Later queries use the last successful event end for that device. The stored interval is open at event_start and closed at observed_utc. A failed event query leaves event_start null. A timestamp bucket stores category, ID, severity and count. For overlapping snapshots the maximum count per identical bucket is used once. Windows of 1, 24, 168 and 720 hours overlap and must never be added.

The provider map in scripts/probe.ps1 covers disk/storage, NTFS, Windows Update, EventLog 6008 unexpected shutdowns, Kernel Power, WHEA, ACPI, NDIS, Kernel PnP, Service Control Manager, TPM and BitLocker. Network errors cannot reliably establish a disconnect. Retention, late event writes, cleared logs and provider differences can reduce coverage. Counts describe available matching records only. They cannot diagnose hardware failure.
