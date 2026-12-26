param([string]$Since)
$ErrorActionPreference='Stop'
$WarningPreference='SilentlyContinue'
$ProgressPreference='SilentlyContinue'
$q=@{}
function Read-Optional($MetricNames,[scriptblock]$Query) {
    try {
        $items=@(& $Query)
        if ($items.Count) { return $items }
        $reason='unsupported'
    } catch {
        $reason='collection_error'
        if ($_.Exception -is [UnauthorizedAccessException] -or $_.Exception.Message -match 'denied|0x80070005|privilege|access to a CIM resource') { $reason='permission_denied' }
        elseif ($_.Exception.Message -match 'Invalid class|not supported|not found') { $reason='unsupported' }
    }
    foreach ($field in $MetricNames.Split(' ')) { $q[$field]=$reason }
}
function Format-Utc($Date) { $Date.ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ss.ffffffZ') }
function Get-Sum($Items,$Field) {
    if ($Items.Count -and @($Items | Where-Object { $null -eq $_.$Field }).Count -eq 0) {
        return ($Items | Measure-Object -Property $Field -Sum).Sum
    }
}
$os=Get-CimInstance Win32_OperatingSystem -Property FreePhysicalMemory,TotalVisibleMemorySize,SystemDrive,Version,BuildNumber,LastBootUpTime
$vol=Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='$($os.SystemDrive)'" -Property Size,FreeSpace
$cpu=@(Get-CimInstance Win32_Processor -Property LoadPercentage,NumberOfLogicalProcessors,NumberOfCores,CurrentClockSpeed,MaxClockSpeed)
$load=($cpu | Measure-Object LoadPercentage -Average).Average
if ($null -eq $load -or !$vol.Size -or $null -eq $vol.FreeSpace -or !$os.TotalVisibleMemorySize -or $null -eq $os.FreePhysicalMemory) { throw 'Core metrics unavailable' }
$ram=@(Read-Optional installed_bytes { Get-CimInstance Win32_PhysicalMemory -Property Capacity })
$page=@(Read-Optional pagefile_bytes { Get-CimInstance Win32_PageFileUsage -Property CurrentUsage })
$perf=Read-Optional pages_sec { Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory -Property PagesPersec }
$pending=Read-Optional restart_pending {
    [int]((Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending') -or
          (Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired'))
}
$zone=Read-Optional thermal_zone_c {
    Get-CimInstance -Namespace root/wmi MSAcpi_ThermalZoneTemperature -Property CurrentTemperature |
        Where-Object { $_.CurrentTemperature -gt 1731 -and $_.CurrentTemperature -lt 4731 } |
        Measure-Object CurrentTemperature -Maximum | ForEach-Object { if ($_.Count) {[math]::Round($_.Maximum/10-273.15,1)} }
}
$net=@(Read-Optional 'network adapters received_bytes sent_bytes network_errors' {
    [Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() | Where-Object { $_.NetworkInterfaceType -ne 'Loopback' }
})
$stats=@(Read-Optional 'received_bytes sent_bytes network_errors' { foreach ($nic in $net) { $nic.GetIPStatistics() } })
$b=@(Read-Optional charge_pct { Get-CimInstance Win32_Battery -Property EstimatedChargeRemaining })
$power=@(Read-Optional 'ac charging' { Get-CimInstance -Namespace root/wmi BatteryStatus -Property PowerOnline,Charging })
$design=@(Read-Optional design_mwh { Get-CimInstance -Namespace root/wmi BatteryStaticData -Property DesignedCapacity,Capabilities })
$full=@(Read-Optional full_mwh { Get-CimInstance -Namespace root/wmi BatteryFullChargedCapacity -Property FullChargedCapacity })
$cycle=@(Read-Optional cycles { Get-CimInstance -Namespace root/wmi BatteryCycleCount -Property CycleCount })
$bat=@{charge_pct=$null;ac=$null;charging=$null;design_mwh=$null;full_mwh=$null;cycles=$null}
if ($b.Count -eq 1) { $bat.charge_pct=$b[0].EstimatedChargeRemaining }
if ($power.Count -eq 1) {
    if ($null -ne $power[0].PowerOnline) { $bat.ac=[int]$power[0].PowerOnline }
    if ($null -ne $power[0].Charging) { $bat.charging=[int]$power[0].Charging }
}
if ($cycle.Count -eq 1) { $bat.cycles=$cycle[0].CycleCount }
if ($design.Count -eq 1 -and $null -ne $design[0].Capabilities -and !($design[0].Capabilities -band 0x40000000)) {
    $bat.design_mwh=$design[0].DesignedCapacity
    if ($full.Count -eq 1) { $bat.full_mwh=$full[0].FullChargedCapacity }
} else { $q.full_mwh='unsupported' }
$physical=@(Read-Optional disks { Get-PhysicalDisk })
$rawClass='Win32_PerfRawData_PerfDisk_PhysicalDisk'
$perfFields='Name','AvgDisksecPerRead','AvgDisksecPerRead_Base','AvgDisksecPerWrite','AvgDisksecPerWrite_Base','Frequency_PerfTime','PercentIdleTime','Timestamp_Sys100NS'
$first=@(Read-Optional disks { Get-CimInstance -ClassName $rawClass -Property $perfFields })
if ($first.Count) { Start-Sleep -Milliseconds 1000 }
$second=@(Read-Optional disks { Get-CimInstance -ClassName $rawClass -Property $perfFields })
$perfIssue=$q.disks
if ($physical.Count) { $q.Remove("disks") }
$disks=@(foreach ($disk in $physical) {
    if ($disk.DeviceId -notmatch '^\d{1,5}$') {continue}
    $key='disk'+$disk.DeviceId
    $names='temperature_c wear_pct power_hours read_errors write_errors read_uncorrected write_uncorrected max_read_ms max_write_ms max_flush_ms'
    $s=Read-Optional (($names.Split(' ') | ForEach-Object {"$key.$_"}) -join ' ') { Get-StorageReliabilityCounter -PhysicalDisk $disk }
    if (@($s).Count -gt 1) { $s=$null }
    $d=@{
        component=$key;media=$disk.CimInstanceProperties["MediaType"].Value;health=$disk.CimInstanceProperties["HealthStatus"].Value;operational=@($disk.CimInstanceProperties["OperationalStatus"].Value)[0]
        temperature_c=$s.Temperature;wear_pct=$s.Wear;power_hours=$s.PowerOnHours
        read_errors=$s.ReadErrorsTotal;write_errors=$s.WriteErrorsTotal
        read_uncorrected=$s.ReadErrorsUncorrected;write_uncorrected=$s.WriteErrorsUncorrected
        max_read_ms=$s.ReadLatencyMax;max_write_ms=$s.WriteLatencyMax;max_flush_ms=$s.FlushLatencyMax
        activity_pct=$null;avg_read_ms=$null;avg_write_ms=$null
    }
    try {
    $mapped=Read-Optional "$key.activity_pct $key.avg_read_ms $key.avg_write_ms" { if (@($physical | Where-Object Size -EQ $disk.Size).Count -eq 1) { Get-Disk -Number ([int]$disk.DeviceId) | Where-Object { $_.Size -eq $disk.Size -and $_.BusType -eq $disk.BusType } } }
    if (!$first.Count -or !$second.Count) {
        foreach ($field in 'activity_pct','avg_read_ms','avg_write_ms') { $q["$key.$field"]=$perfIssue }
    }
    if (@($mapped).Count -eq 1 -and $null -ne $mapped.Number) {
        $pattern='^'+$mapped.Number+'( |$)'
        $a=$first | Where-Object Name -Match $pattern
        $z=$second | Where-Object Name -Match $pattern
        if ($a -and $z -and $a.Count -le 1 -and $z.Count -le 1) {
            $dt=[double]$z.Timestamp_Sys100NS-[double]$a.Timestamp_Sys100NS
            if ($dt -gt 0 -and $null -ne $a.PercentIdleTime -and $null -ne $z.PercentIdleTime) {
                $d.activity_pct=[math]::Round(100*(1-($z.PercentIdleTime-$a.PercentIdleTime)/$dt),2)
            }
            foreach ($op in 'Read','Write') {
                $counter='AvgDisksecPer'+$op
                $base=$counter+'_Base'
                $n=$z.$base-$a.$base
                if ($n -gt 0 -and $z.Frequency_PerfTime -gt 0 -and $null -ne $a.$counter -and $null -ne $z.$counter) {
                    $d['avg_'+$op.ToLower()+'_ms']=1000*($z.$counter-$a.$counter)/$z.Frequency_PerfTime/$n
                }
            }
        }
    }
    } catch {
        foreach ($field in 'activity_pct','avg_read_ms','avg_write_ms') {
            $d[$field]=$null
            $q["$key.$field"]='collection_error'
        }
    }
    foreach ($k in 'media','health','operational') { if ($null -ne $d[$k]) { try { $d[$k]=[int]$d[$k] } catch { $d[$k]=$null; $q["$key.$k"]="invalid" } } }
    $d
})
if ($null -ne $zone) {
    try { $zone=[double]$zone } catch { $zone=$null; $q.thermal_zone_c='invalid' }
}
$now=[datetime]::UtcNow
$start=$now.AddDays(-30)
if ($Since) {
    $previous=[datetimeoffset]::Parse($Since).UtcDateTime
    if ($previous -gt $start) { $start=$previous }
}
$providers=@{
    'disk'='disk';'storahci'='disk';'stornvme'='disk';'Microsoft-Windows-StorPort'='disk'
    'Ntfs'='ntfs';'Microsoft-Windows-Ntfs'='ntfs';'Microsoft-Windows-WindowsUpdateClient'='update'
    'EventLog'='shutdown';'Microsoft-Windows-Kernel-Power'='power';'Microsoft-Windows-WHEA-Logger'='hardware'
    'ACPI'='acpi';'Microsoft-Windows-NDIS'='network';'Microsoft-Windows-Kernel-PnP'='driver'
    'Service Control Manager'='service';'TPM'='tpm';'Microsoft-Windows-TPM-WMI'='tpm';'Microsoft-Windows-BitLocker-Driver'='bitlocker'
}
$buckets=@{}
try {
    Get-WinEvent -FilterHashtable @{LogName='System';StartTime=$start;EndTime=$now;Level=1,2,3} | ForEach-Object {
        $cat=$providers[$_.ProviderName]
        $when=$_.TimeCreated.ToUniversalTime()
        if ($cat -and ($cat -ne 'shutdown' -or $_.Id -eq 6008) -and $when.AddTicks(-($when.Ticks % 10)) -gt $start -and $when -le $now) {
            $utc=Format-Utc $when
            $index="$utc-$cat-$($_.Id)-$($_.Level)"
            if (!$buckets.ContainsKey($index)) { $buckets[$index]=@{utc=$utc;category=$cat;id=$_.Id;level=$_.Level;count=0} }
            $buckets[$index].count++
        }
    }
} catch {
    if ($_.FullyQualifiedErrorId -notlike 'NoMatchingEventsFound*') {
        $start=$null
        $buckets.Clear()
        $q.events=$(if ($_.Exception.Message -match 'denied') {'permission_denied'} else {'collection_error'})
    }
}
@{
    observed_utc=Format-Utc $now
    cpu_pct=$load;logical_count=Get-Sum $cpu NumberOfLogicalProcessors;cores=Get-Sum $cpu NumberOfCores
    current_mhz=($cpu | Measure-Object CurrentClockSpeed -Average).Average;max_mhz=($cpu | Measure-Object MaxClockSpeed -Maximum).Maximum
    installed_bytes=Get-Sum $ram Capacity
    visible_bytes=$os.TotalVisibleMemorySize*1024;available_bytes=$os.FreePhysicalMemory*1024
    used_bytes=($os.TotalVisibleMemorySize-$os.FreePhysicalMemory)*1024
    memory_pct=[math]::Round(100*(1-$os.FreePhysicalMemory/$os.TotalVisibleMemorySize),2)
    pagefile_bytes=$(if ($null -ne (Get-Sum $page CurrentUsage)) {(Get-Sum $page CurrentUsage)*1MB})
    pages_sec=$perf.PagesPersec
    total_disk_bytes=$vol.Size;free_disk_bytes=$vol.FreeSpace;used_disk_bytes=$vol.Size-$vol.FreeSpace
    system_free_pct=[math]::Round(100*$vol.FreeSpace/$vol.Size,2)
    disks=$disks;battery=$bat;thermal_zone_c=$zone
    boot_utc=$(if ($os.LastBootUpTime) {Format-Utc $os.LastBootUpTime})
    uptime_sec=$(if ($os.LastBootUpTime) {[math]::Floor(($now-$os.LastBootUpTime.ToUniversalTime()).TotalSeconds)})
    version=$os.Version;build=$os.BuildNumber;restart_pending=$pending
    adapters=@($net | ForEach-Object {[int]$_.OperationalStatus})
    received_bytes=Get-Sum $stats BytesReceived;sent_bytes=Get-Sum $stats BytesSent
    network_errors=$(if ($stats.Count -and $null -ne (Get-Sum $stats IncomingPacketsWithErrors) -and $null -ne (Get-Sum $stats OutgoingPacketsWithErrors)) {(Get-Sum $stats IncomingPacketsWithErrors)+(Get-Sum $stats OutgoingPacketsWithErrors)})
    quality=$q;events=@($buckets.Values);event_start=$(if ($start) { Format-Utc $start })
} | ConvertTo-Json -Depth 6 -Compress
