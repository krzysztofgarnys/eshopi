param(
    [Parameter(Mandatory=$true)][string]$ImapHost,
    [Parameter(Mandatory=$true)][string]$MailboxUser,
    [switch]$ConfirmNewMail,
    [switch]$AiShadow,
    [ValidatePattern('^[1-9][0-9]{0,18}$')][string]$TelegramChatId
)
$ErrorActionPreference = 'Stop'
if (-not $ConfirmNewMail) { throw 'Explicitly confirm read-only processing of new INBOX messages with -ConfirmNewMail.' }
$file = Join-Path $PSScriptRoot 'compose.imap-pilot.yaml'
$prefix = @('compose','-p','eshopi-imap-pilot','-f',$file)
if ($AiShadow) { $prefix += @('-f', (Join-Path $PSScriptRoot 'compose.imap-ai-shadow.yaml')) }
if ($TelegramChatId) {
    $secret = Join-Path $PSScriptRoot 'secrets/telegram-token'
    if (-not (Test-Path -LiteralPath $secret -PathType Leaf)) { throw 'Create the local Telegram token file first.' }
    $prefix += @('-f', (Join-Path $PSScriptRoot 'compose.imap-telegram.yaml'))
}
$prefix += @('--profile','pilot')
$values = @{
    ESHOPI_IMAP_PILOT_ENABLED = '1'
    ESHOPI_IMAP_PILOT_HOST = $ImapHost
    ESHOPI_IMAP_PILOT_USER = $MailboxUser
    ESHOPI_IMAP_PILOT_MAILBOX = 'INBOX'
}
if ($TelegramChatId) { $values.ESHOPI_TELEGRAM_CHAT_ID = $TelegramChatId }
$saved = @{}
foreach ($key in $values.Keys) { $saved[$key] = [Environment]::GetEnvironmentVariable($key, 'Process') }

try {
    $old = & docker @prefix ps -q imap-pilot
    if ($LASTEXITCODE -ne 0) { throw 'Cannot query Docker Compose.' }
    if ($old) { throw 'The pilot is already running. Check its logs; do not start a second copy.' }
    foreach ($key in $values.Keys) { [Environment]::SetEnvironmentVariable($key, $values[$key], 'Process') }
    if ($AiShadow) {
        & docker @prefix up -d ollama
        if ($LASTEXITCODE -ne 0) { throw 'Could not start local Ollama. Prepare the model first.' }
        $modelReady = $false
        for ($n = 0; $n -lt 12; $n++) {
            $models = & docker @prefix exec -T ollama ollama list 2>$null
            if ($LASTEXITCODE -eq 0 -and $models -match '^qwen2\.5:1\.5b\s') { $modelReady = $true; break }
            Start-Sleep -Milliseconds 500
        }
        if (-not $modelReady) {
            & docker @prefix stop ollama
            throw 'Local qwen2.5:1.5b is not available. Prepare the model first.'
        }
    }
    & docker @prefix up -d imap-pilot
    if ($LASTEXITCODE -ne 0) { throw 'Could not start the pilot container.' }
    $id = & docker @prefix ps -q imap-pilot
    if ($LASTEXITCODE -ne 0 -or -not $id) { throw 'Pilot container is not running.' }
    $ready = $false
    for ($n = 0; $n -lt 12; $n++) {
        & docker exec $id python -B -c "import os,sys,termios; fd=os.open('/proc/1/fd/0',os.O_RDONLY); sys.exit(bool(termios.tcgetattr(fd)[3] & termios.ECHO))" 2>$null
        if ($LASTEXITCODE -eq 0) { $ready = $true; break }
        Start-Sleep -Milliseconds 500
    }
    if (-not $ready) {
        & docker @prefix stop imap-pilot
        throw 'Password input was not ready. The pilot has been stopped.'
    }
    Write-Host "Read-only pilot for $MailboxUser. Type the IMAP password now, even if the earlier prompt is not shown."
    Write-Host 'After pilot_poll appears, detach with Ctrl+P then Ctrl+Q to leave the pilot running.'
    Write-Host "Logs: docker logs $id"
    Write-Host 'Stop: docker stop eshopi-imap-pilot-imap-pilot-1'
    & docker attach --sig-proxy=false $id
    if ($LASTEXITCODE -ne 0) { throw 'Docker attach ended with an error; check the logs.' }
} finally {
    foreach ($key in $values.Keys) { [Environment]::SetEnvironmentVariable($key, $saved[$key], 'Process') }
}
