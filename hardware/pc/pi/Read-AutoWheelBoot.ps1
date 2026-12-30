# Read only the diagnostic and ordinary boot flags on the named Raspberry Pi USB.
# Never read WLAN credentials. Do not modify or mount any partition.
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$found = @(Get-Volume | Where-Object { $_.FileSystemLabel -eq 'bootfs' -and $_.DriveLetter })
if ($found.Count -ne 1) { throw 'A single mounted bootfs volume is required.' }
$root = "$($found[0].DriveLetter):\"
$commandLine = Get-Content -Raw -LiteralPath (Join-Path $root 'cmdline.txt')
if ($commandLine -notmatch 'root=PARTUUID=71ba5a4b-02\b') { throw 'Not the AutoWheel USB' }
Write-Output "AutoWheel bootfs $root"
Get-Content -LiteralPath (Join-Path $root 'config.txt') |
    Where-Object { $_ -match '^\s*(usb_max_current_enable|arm_64bit|os_prefix|kernel|boot_delay|dtparam=sd_poll_once)\s*=' }
$path = Join-Path $root 'AutoWheel\diagnostics\wifi-status.txt'
if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
    Write-Output 'No Wi-Fi report yet. Check firmware boot and power before changing network settings.'
    return
}
Write-Output ('Last update on bootfs: ' + (Get-Item -LiteralPath $path).LastWriteTime)
$history = (Get-Content -LiteralPath $path -Raw).Trim()
$rows = @(($history -split '(?m)^--- boot [^\n]*\n')[-1] -split '\r?\n' | Where-Object { $_.Trim() })
$last = $rows | Where-Object { $_ -match '^\+\d+s ' } | Select-Object -Last 1
$rows | Select-Object -Last 12
if (!$last) { return }
$usb = @($rows | Where-Object { $_ -match ' usb=\d+\.\d+\.\d+\.\d+' })
if ($last -match ' usb=([^ ]+)') {
    switch -Regex ($Matches[1]) {
        '^absent$' { 'No USB network interface found at the last sample.' }
        '^down$'   { 'USB network interface detected, but the link was down.' }
        '^no-ip$'  { 'USB link detected. No local IPv4 address yet.' }
        '^-$'      { 'Could not read USB network status.' }
        '^169\.254\.' { 'Link-local IPv4. A phone DHCP lease is not confirmed.' }
        '^\d+\.'  { "Last USB IPv4 sample: $_ (local to USB, may change after reconnect)." }
    }
    if ($usb.Count -gt 0 -and $usb[-1] -ne $last -and $usb[-1] -match '^(\+\d+s).* usb=([\d.,]+)') {
        Write-Output "Earlier USB IPv4 in this boot at $($Matches[1]): $($Matches[2])"
    }
} else {
    Write-Output 'This boot has no enhanced USB diagnostics yet.'
}
if ($last -match 'state=100 .*?ip=([\d.]+) .*? edu=1 ') {
    Write-Output "CityU eduroam connected at last sample. Pi IPv4: $($Matches[1]). SSH reachability is a separate check."
} elseif ($last -match 'state=100 .*?ip=192\.168\.76\.1 ') {
    Write-Output 'Pi reported the local setup IP 192.168.76.1. This does not prove the signal is visible.'
    if ($last -match 'mode=AP channel=(\d+) ') {
        Write-Output "Wi-Fi driver reported access point mode on channel $($Matches[1])."
    }
    if ($last -match 'dhcp=0') { Write-Output 'The local DHCP process was not confirmed at this sample.' }
} elseif ($last -match 'state=100 .*?ip=([\d.]+) ') {
    Write-Output "Last reported Pi address $($Matches[1])"
} elseif ($last -match 'radio=0 ') {
    Write-Output 'Wi-Fi radio off or unavailable.'
} elseif ($last -match 'state=(30|120) .*edu_seen=1') {
    Write-Output 'Eduroam visible but disconnected. Check recent hint and lost_s. No active IPv4 on Wi-Fi.'
} elseif ($last -match 'state=(30|120) .*visible=0 ') {
    Write-Output 'Saved hotspot not visible on last scan. Check SSID, distance and hotspot band.'
} elseif ($last -match 'state=(30|120) .*visible=1 ') {
    Write-Output 'Saved hotspot visible. Check reason, authentication and address allocation.'
} else {
    Write-Output 'No confirmed address. Check the last state and elapsed seconds.'
}
