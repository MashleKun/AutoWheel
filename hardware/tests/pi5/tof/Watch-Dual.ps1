# Observe only. Record counters, never camera images, scans or commands.
[CmdletBinding()]
param([ValidateRange(5,3600)][int]$Seconds=600)
$ErrorActionPreference = 'Stop'
$socket = [Net.WebSockets.ClientWebSocket]::new()
$socket.Options.SetRequestHeader('Origin','http://127.0.0.1:18084')
$socket.Options.Proxy = $null
$buffer = [ArraySegment[byte]]::new([byte[]]::new(65536))
$file = Join-Path $PSScriptRoot ("live-" + (Get-Date -Format yyyyMMdd-HHmmss) + ".jsonl")
$timer = [Diagnostics.Stopwatch]::new()
$next = 0
$samples = 0
$totals = @{}
foreach ($name in 'left','right','scan','raw') {
    $totals[$name] = @{stale=0;invalid=0;maxAge=0;first=$null;last=$null}
}
try {
    $cancel = [Threading.CancellationTokenSource]::new(10000)
    [void]$socket.ConnectAsync([Uri]'ws://127.0.0.1:18084/ws',$cancel.Token).GetAwaiter().GetResult()
    $timer.Start()
    while ($timer.Elapsed.TotalSeconds -lt $Seconds) {
        $cancel.CancelAfter(10000)
        $stream = [IO.MemoryStream]::new()
        try {
            do {
                $part = $socket.ReceiveAsync($buffer,$cancel.Token).GetAwaiter().GetResult()
                if ($part.MessageType -ne 'Text') { throw 'Monitor disconnected' }
                $stream.Write($buffer.Array,0,$part.Count)
                if ($stream.Length -gt 1048576) { throw 'Frame too large' }
            } until ($part.EndOfMessage)
            $state = [Text.Encoding]::UTF8.GetString($stream.ToArray()) | ConvertFrom-Json
        } finally { $stream.Dispose() }
        if ($state.tof -ne 'dual' -or $state.mode -ne 'observe') { throw 'Expected dual observe mode' }
        $samples++
        foreach ($name in $totals.Keys) {
            $item = $totals[$name]
            if ($null -eq $state.hz.$name) { $item.stale++ }
            elseif ($null -eq $state.$name) { $item.invalid++ }
            if ($state.ages.$name -gt $item.maxAge) { $item.maxAge = $state.ages.$name }
            if ($null -eq $item.first) { $item.first = $state.count.$name }
            $item.last = $state.count.$name
        }
        $elapsed = $timer.Elapsed.TotalSeconds
        if ($elapsed -ge $next -or $elapsed -ge $Seconds) {
            $line = @{seconds=[math]::Round($elapsed,2);samples=$samples;stats=$totals} | ConvertTo-Json -Depth 4 -Compress
            $line | Add-Content -Encoding Ascii -LiteralPath $file
            $line
            $next += 30
        }
    }
} finally {
    $socket.Dispose()
    $cancel.Dispose()
}
