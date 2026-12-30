# Resolve only the Pi hostname. Never use a synthetic VPN DNS address for SSH.
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$ssh = Join-Path $env:SystemRoot 'System32\OpenSSH\ssh.exe'
$check = @('-T', '-o', 'BatchMode=yes', '-o', 'IdentitiesOnly=yes', '-o', 'StrictHostKeyChecking=yes',
           '-o', 'HostKeyAlias=autowheel.local', '-o', 'ConnectTimeout=5', '-o', 'ConnectionAttempts=1')
function Get-PiIPv4 {
    try {
        [System.Net.Dns]::GetHostAddresses('autowheel.local') |
            Where-Object { $_.AddressFamily -eq 'InterNetwork' -and
                           $_.IPAddressToString -match '^(10\.|172\.(1[6-9]|2\d|3[01])\.|192\.168\.|169\.254\.)' } |
            ForEach-Object { $_.IPAddressToString }
    } catch [System.Net.Sockets.SocketException] { }
}
$savedAddress = Join-Path $env:LOCALAPPDATA 'AutoWheel\verified-pi-v4.txt'
$setup = Get-NetConnectionProfile -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '^AutoWheel-Setup( \d+)?$' }
$candidates = if ($setup) { '192.168.76.1' } else { Get-PiIPv4 }
$candidates = @($candidates | Where-Object { $_ })
if (!$candidates.Count) {
    Start-Sleep -Seconds 2
    $candidates = @(Get-PiIPv4)
}
# Older phone tethering profile only, and only on the original local network.
if (Get-NetIPAddress -AddressFamily IPv4 -IPAddress '10.107.72.*' -ErrorAction SilentlyContinue) {
    $saved = & $ssh -G aw-pi 2>$null | Select-String '^hostname (10\.107\.72\.\d+)$'
    if ($saved) { $candidates += $saved.Matches[0].Groups[1].Value }
}
# Only retry our own previously verified endpoint on a directly attached subnet.
if (Test-Path -LiteralPath $savedAddress) {
    $last = (Get-Content -LiteralPath $savedAddress -TotalCount 1)
    if ($last -match '^(10\.|172\.(1[6-9]|2\d|3[01])\.|192\.168\.|169\.254\.)' -and
        $last -match '^\d{1,3}(\.\d{1,3}){3}$' -and [ipaddress]::TryParse($last,[ref]$null)) {
        $bytes = ([ipaddress]$last).GetAddressBytes()
        foreach ($nic in Get-NetIPAddress -AddressFamily IPv4 -AddressState Preferred) {
            $other = ([ipaddress]$nic.IPAddress).GetAddressBytes()
            $equal = $nic.PrefixLength -ge 8
            for ($bit=0; $equal -and $bit -lt $nic.PrefixLength; $bit++) {
                $i = $bit -shr 3
                $equal = (($bytes[$i] -bxor $other[$i]) -band (128 -shr ($bit % 8))) -eq 0
            }
            if ($equal) { $candidates += $last; break }
        }
    }
}
foreach ($address in ($candidates | Select-Object -Unique)) {
    $reply = & $ssh @check -o "HostName=$address" aw-pi 'hostname'
    if ($LASTEXITCODE -eq 0 -and $reply -contains 'autowheel') {
        [void][IO.Directory]::CreateDirectory((Split-Path $savedAddress))
        [IO.File]::WriteAllText($savedAddress, $address)
        Write-Output $address
        exit 0
    }
}
[Console]::Error.WriteLine('Could not verify autowheel.local. Check the Pi network and SSH host key.')
exit 1
