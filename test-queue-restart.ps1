$ErrorActionPreference = 'Stop'
$project = 'eshopi-queue-demo-' + [guid]::NewGuid().ToString('N').Substring(0,8)
$file = Join-Path $PSScriptRoot 'compose.queue-demo.yaml'
$prefix = @('compose','-p',$project,'-f',$file)

function Invoke-DemoDocker {
    $result = & docker @prefix @args
    if ($LASTEXITCODE -ne 0) { throw "Docker Compose command failed (exit $LASTEXITCODE)." }
    return $result
}

function Invoke-Fixture([string]$action) {
    return Invoke-DemoDocker run --rm --no-deps -T queue-worker python -B -m queue_demo $action
}

try {
    Invoke-DemoDocker up -d | Out-Null
    $first = (Invoke-DemoDocker ps -q queue-worker | Out-String).Trim()
    if (-not $first) { throw 'Worker container did not start.' }
    Invoke-DemoDocker stop queue-worker | Out-Null

    $seed = (Invoke-Fixture seed | Out-String).Trim()
    if ($seed -ne 'queued=1') { throw "Expected one new job, got: $seed" }
    $before = (Invoke-Fixture status | Out-String).Trim()
    if ($before -ne 'pending=1, result_count=0, category=-, intent=-') { throw "Unexpected DB state: $before" }
    Write-Host "While worker was stopped: $before"

    Invoke-DemoDocker up -d --force-recreate queue-worker | Out-Null
    $second = (Invoke-DemoDocker ps -q queue-worker | Out-String).Trim()
    if (-not $second -or $second -eq $first) { throw 'Worker container was not recreated.' }
    $expected = 'pending=0, result_count=1, category=needs_reply, intent=shipment_status'
    $deadline = (Get-Date).AddSeconds(30)
    do {
        $after = (Invoke-Fixture status | Out-String).Trim()
        if ($after -eq $expected) { break }
        Start-Sleep -Seconds 1
    } while ((Get-Date) -lt $deadline)
    if ($after -ne $expected) { throw "Worker did not finish: $after" }
    Write-Host "After container recreation: $after"

    $duplicate = (Invoke-Fixture seed | Out-String).Trim()
    if ($duplicate -ne 'queued=0') { throw "Expected duplicate to be rejected, got: $duplicate" }
    $final = (Invoke-Fixture status | Out-String).Trim()
    if ($final -ne $expected) { throw "Unexpected final DB state: $final" }
    Write-Host 'PASS: one result, no duplicate.'
} finally {
    # Only the unique demo project is stopped. Keep its volume for inspection.
    & docker @prefix down
    Write-Host "Synthetic database volume: $($project)_queue_demo_data"
}
