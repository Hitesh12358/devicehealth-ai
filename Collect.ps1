# Local only. Run in an approved private folder once per collection interval.
[CmdletBinding()]
param([string]$OutputDirectory = (Join-Path $env:LOCALAPPDATA 'DeviceHealthAI\inbox'))
$ErrorActionPreference = 'Stop'
function Read-Optional([scriptblock]$Query) {
    try { & $Query } catch { return $null }
}
function Get-MaxValid($Values, [double]$Low, [double]$High) {
    $items = @($Values | Where-Object { $null -ne $_ -and $_ -ge $Low -and $_ -le $High })
    if ($items.Count -gt 0) { return ($items | Measure-Object -Maximum).Maximum }
    return $null
}
$identity = Join-Path $env:LOCALAPPDATA 'DeviceHealthAI'
[void][IO.Directory]::CreateDirectory($identity)
$idPath = Join-Path $identity 'device.id'
if (-not (Test-Path -LiteralPath $idPath)) {
    [IO.File]::WriteAllText($idPath, [guid]::NewGuid().ToString('N'))
}
$id = [IO.File]::ReadAllText($idPath).Trim()
if ($id -cnotmatch '^[0-9a-f]{32}$') { throw 'Invalid local pilot ID.' }
$os = Get-CimInstance -ClassName Win32_OperatingSystem -Property FreePhysicalMemory,TotalVisibleMemorySize,SystemDrive
$disk = Get-CimInstance -ClassName Win32_LogicalDisk -Filter "DeviceID='$($os.SystemDrive)'" -Property FreeSpace,Size
if ($os.TotalVisibleMemorySize -le 0 -or $disk.Size -le 0 -or $null -eq $os.FreePhysicalMemory -or $null -eq $disk.FreeSpace) { throw 'Incomplete memory or volume measurements.' }
$loads = @(Get-CimInstance -ClassName Win32_Processor -Property LoadPercentage | ForEach-Object { $_.LoadPercentage } | Where-Object { $null -ne $_ -and $_ -le 100 })
if (-not $loads.Count) { throw 'CPU measurement unavailable.' }
$battery = Read-Optional { Get-CimInstance -ClassName Win32_Battery -Property EstimatedChargeRemaining | Select-Object -First 1 }
$stats = @(Read-Optional { Get-PhysicalDisk | Get-StorageReliabilityCounter })
$now = [DateTime]::UtcNow
$sample = [ordered]@{
    schema = 'device.v1'
    device_id = $id
    observed_utc = $now.ToString('yyyy-MM-ddTHH:mm:ss.fffZ')
    cpu_pct = [math]::Round(($loads | Measure-Object -Average).Average,2)
    memory_pct = [math]::Round(100*(1-$os.FreePhysicalMemory/$os.TotalVisibleMemorySize),2)
    system_free_pct = [math]::Round(100*$disk.FreeSpace/$disk.Size,2)
    battery_charge_pct = Get-MaxValid $battery.EstimatedChargeRemaining 0 100
    disk_temp_c = Get-MaxValid ($stats | ForEach-Object { $_.Temperature }) 1 150
    disk_wear_pct = Get-MaxValid ($stats | ForEach-Object { $_.Wear }) 0 100
}
[void][IO.Directory]::CreateDirectory($OutputDirectory)
$file = Join-Path $OutputDirectory ($id + '-' + $now.ToString('yyyyMMddTHHmmssfff') + '.json')
[IO.File]::WriteAllText("$file.tmp", ($sample | ConvertTo-Json -Compress), [Text.UTF8Encoding]::new($false))
[IO.File]::Move("$file.tmp", $file)
Write-Output "Saved one local device.v1 observation to $file"
