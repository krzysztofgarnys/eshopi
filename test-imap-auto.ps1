param(
    [Parameter(Mandatory=$true)][string]$ImapHost,
    [Parameter(Mandatory=$true)][string]$MailboxUser
)
$ErrorActionPreference = 'Stop'
$code = Join-Path $PSScriptRoot 'mail-api'
$subject = 'ESHOPI-TEST-' + [guid]::NewGuid().ToString('N').Substring(0,12).ToUpperInvariant()
$db = Join-Path $env:TEMP $subject
New-Item -ItemType Directory -Path $db | Out-Null
Write-Host "Send one synthetic email to $MailboxUser"
Write-Host "Subject: $subject"
Write-Host "Leave this window open. The test stops after processing or timeout."
docker run --rm -it --mount "type=bind,source=$code,target=/test,readonly" --mount "type=bind,source=$db,target=/data" -w /test eshopi-mail-api python -B -m imap_auto_demo --data-dir /data --host $ImapHost --user $MailboxUser --subject $subject
if ($LASTEXITCODE -ne 0) { throw "IMAP demo exited with code $LASTEXITCODE" }

