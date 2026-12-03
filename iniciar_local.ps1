# Inicia a Central Bwipo lendo o arquivo .env desta pasta e reinicia automaticamente se o servidor parar.
# Executado em segundo plano pela tarefa agendada "Treinamento Bwipo (local)" ao entrar no Windows.
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$envFile = Join-Path $root '.env'
if (Test-Path $envFile) {
    foreach ($line in Get-Content $envFile -Encoding UTF8) {
        $t = $line.Trim()
        if ($t -eq '' -or $t.StartsWith('#') -or -not $t.Contains('=')) { continue }
        $i = $t.IndexOf('=')
        [Environment]::SetEnvironmentVariable($t.Substring(0, $i).Trim(), $t.Substring($i + 1).Trim(), 'Process')
    }
}

$py = Join-Path $root 'python\python.exe'
if (-not (Test-Path $py)) { $py = 'python' }
$log = Join-Path $root 'dados\servidor.log'
New-Item -ItemType Directory -Force (Join-Path $root 'dados') | Out-Null

while ($true) {
    Add-Content -Path $log -Value "[$(Get-Date -Format s)] iniciando servidor" -Encoding UTF8
    & $py (Join-Path $root 'server.py') *>> $log
    Add-Content -Path $log -Value "[$(Get-Date -Format s)] servidor parou (código $LASTEXITCODE); reiniciando em 5 s" -Encoding UTF8
    Start-Sleep -Seconds 5
}
