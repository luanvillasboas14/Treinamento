# Atualiza a pasta em uso (V24) para a V25, preservando dados, .env, Python e túnel.
# Execute FORA do horário de avaliações, a partir desta pasta (Treinamento Comercial V25):
#   powershell -ExecutionPolicy Bypass -File .\ATUALIZAR_PARA_V25.ps1
param([string]$Destino = (Join-Path ([Environment]::GetFolderPath('Desktop')) 'Treinamento Comercial'), [switch]$SemConfirmacao)
$ErrorActionPreference = 'Stop'
$Origem = Split-Path -Parent $MyInvocation.MyCommand.Path
$Tarefa = 'Treinamento Bwipo (local)'
if (-not (Test-Path (Join-Path $Destino 'server.py'))) { throw "Pasta em uso não encontrada: $Destino" }
Write-Host "Origem (V25): $Origem"; Write-Host "Destino (em uso): $Destino"
if (-not $SemConfirmacao -and ((Read-Host 'Nenhum consultor está fazendo avaliação agora? Digite SIM para continuar') -ne 'SIM')) { Write-Host 'Cancelado.'; exit 1 }

$stamp = Get-Date -Format 'yyyyMMdd_HHmm'
$py = Join-Path $Destino 'python\python.exe'; if (-not (Test-Path $py)) { $py = 'python' }

# 1. Backup dos dados (método do SQLite, seguro com o servidor ligado)
$bkDados = Join-Path $Destino "backups\dados_antes_V25_$stamp"
& $py -I (Join-Path $Origem 'backup_dados.py') (Join-Path $Destino 'dados') $bkDados
if ($LASTEXITCODE -ne 0) { throw 'Falha no backup dos dados. Nada foi alterado.' }

# 2. Para o servidor (tarefa agendada + processo)
$t = Get-ScheduledTask -TaskName $Tarefa -ErrorAction SilentlyContinue
if ($t) { Stop-ScheduledTask -TaskName $Tarefa }
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and $_.CommandLine -like "*$Destino*server.py*" } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and $_.CommandLine -like "*$Destino*iniciar_local.ps1*" } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
Start-Sleep -Seconds 2

# 3. Guarda o código atual (para voltar atrás) e copia a V25
$arquivos = '03_simulacoes_completas.html','ai_service.py','server.py','supervisor.html','index.html','backup_dados.py','LEIA-ME.txt','COMO USAR.txt','.env.example','Dockerfile','.dockerignore','ATUALIZAR_PARA_V25.ps1'
$pastas = 'conhecimento','prompts','tests','documentacao'
$bkCodigo = Join-Path $Destino "backups\codigo_V24_$stamp"; New-Item -ItemType Directory -Force $bkCodigo | Out-Null
foreach ($a in $arquivos) { if (Test-Path (Join-Path $Destino $a)) { Copy-Item (Join-Path $Destino $a) $bkCodigo -Force } }
foreach ($p in $pastas) { if (Test-Path (Join-Path $Destino $p)) { Copy-Item (Join-Path $Destino $p) (Join-Path $bkCodigo $p) -Recurse -Force } }
foreach ($a in $arquivos) { Copy-Item (Join-Path $Origem $a) (Join-Path $Destino $a) -Force }
foreach ($p in $pastas) { Copy-Item (Join-Path $Origem "$p\*") (Join-Path $Destino $p) -Recurse -Force }

# 4. Reinicia e confere
if ($t) { Start-ScheduledTask -TaskName $Tarefa } else { Write-Host 'Tarefa agendada não encontrada: inicie pelo iniciar_windows.bat.' }
$ok = $false
for ($i = 0; $i -lt 20 -and -not $ok; $i++) { Start-Sleep -Seconds 1; try { $c = Invoke-RestMethod 'http://127.0.0.1:8080/api/config' -TimeoutSec 3; $ok = $true } catch {} }
if ($ok) { Write-Host "V25 no ar. Relógio: $($c.clockRatio) min simulados por minuto real · devolutiva: $($c.feedbackMode)" -ForegroundColor Green }
else { Write-Host 'O servidor não respondeu em 20 s. Veja dados\servidor.log. Para voltar à V24, copie os arquivos de' $bkCodigo 'de volta para a pasta e reinicie.' -ForegroundColor Yellow }
Write-Host "Backup dos dados: $bkDados"; Write-Host "Backup do código V24: $bkCodigo"
Write-Host 'Se o link público (Cloudflare) estiver em uso, ele continua igual enquanto o cloudflared não for fechado.'
