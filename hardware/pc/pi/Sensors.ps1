[CmdletBinding()]
param([ValidateSet('USB','Dual','TCA','Stop','Check','Save')][string]$Mode='USB',
      [ValidateSet('observe','map')][string]$Profile='observe',
      [ipaddress]$Address)
$ErrorActionPreference='Stop'
$ssh=Join-Path $env:SystemRoot 'System32\OpenSSH\ssh.exe'
$options=@('-o','HostKeyAlias=autowheel.local','-o','StrictHostKeyChecking=yes','-o','BatchMode=yes','-o','IdentitiesOnly=yes','-o','ConnectTimeout=6','-o','ServerAliveInterval=10','-o','ServerAliveCountMax=3','-o','ExitOnForwardFailure=yes')
if (!$Address) {
    $Address = & (Join-Path $PSScriptRoot 'Resolve-AutoWheelPi.ps1')
    if (!$Address) { throw 'No verified Pi address. Use -Address with the Pi IPv4 address.' }
}
$options+=@('-o',"HostName=$Address")
if ($Mode -eq 'Stop') {
    $stop = @'
p=$(pgrep -u "$(id -u)" -f '^/usr/bin/python3 -u /work/live/start.py (map|observe) ')
if [ -z "$p" ]; then echo No-live-launcher; exit 0; fi
if [ "$(echo "$p"|wc -w)" != 1 ]; then echo Multiple-live-launchers; exit 2; fi
kill -INT "$p" || exit 1
for i in $(seq 1 20); do
  if ! kill -0 "$p" 2>/dev/null; then echo Live-launcher-stopped; exit 0; fi
  sleep 1
done
echo Still-stopping; exit 1
'@
    $stop.Replace("`r","") + "`n" | & $ssh @options -T aw-pi 'bash -s'
    exit $LASTEXITCODE
}
if ($Mode -in 'Check','Save') {
    $action=@{Check='check';Save='save'}[$Mode]
    & $ssh @options -T aw-pi "~/AutoWheel/live/aw-live $action"
    exit $LASTEXITCODE
}
$topology=@{USB='off';Dual='dual';TCA='tca'}[$Mode]
$command='if ss -lntH ''sport = :18084'' | grep -q .; then echo Reconnecting-to-existing-graph; while ss -lntH ''sport = :18084'' | grep -q .; do sleep 3; done; else exec ~/AutoWheel/live/aw-live paired '+$Profile+' '+$topology+' >/dev/null; fi'
Write-Host "AutoWheel Pi $Address   http://127.0.0.1:18084/"
& $ssh @options -tt -L '127.0.0.1:18084:127.0.0.1:18084' aw-pi $command
exit $LASTEXITCODE
