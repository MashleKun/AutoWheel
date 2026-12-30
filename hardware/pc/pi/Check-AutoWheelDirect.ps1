# Local diagnostic for the dedicated AutoWheel-Setup network. No changes to WLAN.
[CmdletBinding()]
param([switch]$CheckOnly, [switch]$WaitForPanel)
$ErrorActionPreference = 'Stop'
$dir = Join-Path $env:LOCALAPPDATA 'AutoWheel\Direct'
$report = Join-Path $dir 'last-test.txt'
$sshExe = Join-Path $env:SystemRoot 'System32\OpenSSH\ssh.exe'
$options = @('-o','HostName=192.168.76.1','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
             '-o','ConnectTimeout=6','-o','ConnectionAttempts=1','aw-pi')
$url = 'http://127.0.0.1:18083/'
function Write-DirectResult([string]$line) {
    Write-Output $line
    Add-Content -LiteralPath $report -Value $line -Encoding UTF8
}
if ($CheckOnly) {
    $config = & $sshExe -G @options
    if ($LASTEXITCODE -ne 0 -or $config -notcontains 'hostname 192.168.76.1' -or
        $config -notcontains 'hostkeyalias autowheel.local' -or $config -notcontains 'user autowheel' -or
        $config -notcontains 'stricthostkeychecking true') { throw 'Please verify the aw-pi SSH alias.' }
    Write-Output 'SSH configuration OK. No connection attempted.'
    exit 0
}
if ($WaitForPanel) {
    for ($i=0; $i -lt 35; $i++) {
        Start-Sleep -Seconds 1
        $response = & curl.exe --noproxy '*' -fs --max-time 2 $url
        if ($LASTEXITCODE -eq 0 -and $response -match 'AutoWheel') {
            Write-DirectResult 'Campus panel ready on 127.0.0.1:18083.'
            Start-Process -FilePath $url
            exit 0
        }
    }
    Write-DirectResult 'No panel response within the startup window. Check the SSH terminal.'
    exit 1
}
New-Item -ItemType Directory -Path $dir -Force | Out-Null
Set-Content -LiteralPath $report -Value (Get-Date -Format s) -Encoding UTF8
Write-Output "Local result: $report"
$addresses = @(Get-NetIPAddress -AddressFamily IPv4 -AddressState Preferred -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -match '^192\.168\.76\.(1[0-9]|2[0-9]|30)$' })
if (!$addresses.Count) {
    Write-DirectResult 'No AutoWheel DHCP address. Connect to AutoWheel-Setup, wait 15 seconds and retry.'
    exit 2
}
Write-DirectResult 'PC has a local address in the AutoWheel DHCP range.'
$inspect = @'
ip -br -4 addr show wlan0
systemctl is-active aw-setup.service
iw reg get | grep '^country ' | head -2
iw dev wlan0 info | grep -E '^[[:space:]]*(type |channel )'
nmcli -g NAME connection show | grep -Fx AuWhel
vcgencmd get_throttled
tail -n 7 /boot/firmware/AutoWheel/diagnostics/wifi-status.txt | grep '^+' | cut -c1-220
if test -x /usr/local/bin/aw-campus && test -r /opt/autowheel/ros/opt/ros/humble/setup.bash; then echo 'Campus launcher and ROS image available'; else echo 'Check ROS mount or campus launcher'; fi
'@
$lines = & $sshExe @options ($inspect -replace '\r','')
if ($LASTEXITCODE -ne 0) {
    Write-DirectResult 'SSH failed. Check the message above and keep host verification enabled.'
    exit 3
}
Write-DirectResult 'SSH login and host key verified.'
foreach ($line in $lines) { Write-DirectResult $line }
if (Get-NetTCPConnection -State Listen -LocalPort 18083 -ErrorAction SilentlyContinue) {
    Write-DirectResult 'Port 18083 is already in use. Check the existing demo window.'
    exit 4
}
exit 0
