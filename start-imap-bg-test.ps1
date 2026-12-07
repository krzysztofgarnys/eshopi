param(
    [Parameter(Mandatory=$true)][string]$ImapHost,
    [Parameter(Mandatory=$true)][string]$MailboxUser
)
$ErrorActionPreference = 'Stop'
$file = Join-Path $PSScriptRoot 'compose.imap-bg-test.yaml'
$prefix = @('compose','-p','eshopi-imap-bg','-f',$file)
$names = @('ESHOPI_BG_IMAP_HOST','ESHOPI_BG_IMAP_USER','ESHOPI_BG_SUBJECT','ESHOPI_BG_DATA')
$saved = @{}
foreach ($key in $names) { $saved[$key] = [Environment]::GetEnvironmentVariable($key, 'Process') }

try {
    $old = & docker @prefix ps -q imap-bg-test
    if ($LASTEXITCODE -ne 0) { throw 'Cannot query Docker Compose.' }
    if ($old) { throw 'A background IMAP test is already running. Stop it before starting a new one.' }
    $subject = 'ESHOPI-TEST-' + [guid]::NewGuid().ToString('N').Substring(0,12).ToUpperInvariant()
    $db = Join-Path $env:TEMP $subject
    New-Item -ItemType Directory -Path $db | Out-Null
    $env:ESHOPI_BG_IMAP_HOST = $ImapHost
    $env:ESHOPI_BG_IMAP_USER = $MailboxUser
    $env:ESHOPI_BG_SUBJECT = $subject
    $env:ESHOPI_BG_DATA = $db
    & docker @prefix up -d imap-bg-test
    if ($LASTEXITCODE -ne 0) { throw 'Could not start background IMAP test.' }
    $id = & docker @prefix ps -q imap-bg-test
    if ($LASTEXITCODE -ne 0 -or -not $id) { throw 'Background container is not running.' }
$ready = $false
for ($n = 0; $n -lt 12; $n++) {
    & docker exec $id python -B -c "import os,sys,termios; fd=os.open('/proc/1/fd/0',os.O_RDONLY); sys.exit(bool(termios.tcgetattr(fd)[3] & termios.ECHO))" 2>$null
    if ($LASTEXITCODE -eq 0) { $ready = $true; break }
    Start-Sleep -Milliseconds 500
}
if (-not $ready) { throw 'Password input was not ready. No password was requested.' }
    Write-Host "Send one synthetic email to $MailboxUser"
    Write-Host "Subject: $subject"
    Write-Host "Database: $(Join-Path $db ($subject + '.db'))"
    Write-Host "Type the IMAP password now, even if the earlier prompt is not shown."
    Write-Host "After 'Waiting for', send the mail and wait for the result, or detach with Ctrl+P then Ctrl+Q."
    Write-Host "Logs after detach: docker logs $id"
    Write-Host "Stop test: docker stop $id"
    & docker attach --sig-proxy=false $id
    if ($LASTEXITCODE -ne 0) { throw 'Docker attach ended with an error; inspect the logs above.' }
} finally {
    foreach ($key in $names) { [Environment]::SetEnvironmentVariable($key, $saved[$key], 'Process') }
}
