# Gera um .zip ATUALIZADO só com o código desta pasta (para enviar ao GPT ou a outra pessoa).
# Uso: botão direito > "Executar com o PowerShell" (ou: powershell -ExecutionPolicy Bypass -File gerar_pacote.ps1)
# Nunca inclui: .env, senhas, dados de consultores (dados\), backups, Python portátil, túnel e histórico do Git.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$saida = Join-Path (Split-Path -Parent $root) 'pacotes'
New-Item -ItemType Directory -Force $saida | Out-Null

# Versão: data/hora, último commit e versão da base de conhecimento
$git = Join-Path (Split-Path -Parent $root) 'ferramentas\git\cmd\git.exe'
$commit = 'desconhecido'; $pendentes = ''
if (Test-Path $git) {
    $commit = (& $git -C $root log -1 --format='%h - %s (%ad)' --date=short) -join ''
    $st = & $git -C $root status --porcelain
    if ($st) { $pendentes = "ATENÇÃO: há alterações ainda não enviadas ao GitHub (o pacote inclui essas alterações):`r`n" + ($st -join "`r`n") }
}
$kb = (Get-Content (Join-Path $root 'conhecimento\base_conhecimento.json') -Raw -Encoding UTF8 | ConvertFrom-Json).versao
$agora = Get-Date -Format 'yyyy-MM-dd_HHmm'

$tmp = Join-Path $env:TEMP ('pacote_' + [guid]::NewGuid().ToString('N').Substring(0, 8))
$stage = Join-Path $tmp 'Treinamento Comercial'
New-Item -ItemType Directory -Force $stage | Out-Null
robocopy $root $stage /E /XD .git __pycache__ dados backups python tools /XF .env SENHA*.txt LINK_PUBLICO.txt *.log *.sqlite3* *.pyc *.zip /NFL /NDL /NJH /NJS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Falha ao copiar os arquivos (robocopy $LASTEXITCODE)" }

@"
PACOTE DO SIMULADOR COMERCIAL (Avaliação 03 · Bwipo)
Gerado em: $(Get-Date -Format 'dd/MM/yyyy HH:mm')
Último commit: $commit
Base de conhecimento: $kb
Conteúdo: código, páginas, base de conhecimento, prompts, testes e documentação.
Fora do pacote (de propósito): .env, senhas, dados de consultores, backups, Python portátil e túnel.
$pendentes
"@ | Set-Content (Join-Path $stage 'VERSAO.txt') -Encoding UTF8

$zip = Join-Path $saida "Treinamento_Comercial_codigo_$agora.zip"
Add-Type -AssemblyName System.IO.Compression.FileSystem
[IO.Compression.ZipFile]::CreateFromDirectory($tmp, $zip, [IO.Compression.CompressionLevel]::Optimal, $false)
Remove-Item $tmp -Recurse -Force

# Conferência de segurança
$z = [IO.Compression.ZipFile]::OpenRead($zip); $nomes = $z.Entries.FullName; $z.Dispose()
$ruins = $nomes | Where-Object { $_ -match '\.env$|SENHA|\.sqlite3|LINK_PUBLICO|\\backups\\|\\dados\\.+' -and $_ -notmatch '\.gitkeep$' }
if ($ruins) { Remove-Item $zip; throw "Pacote cancelado: arquivo sensível encontrado ($($ruins -join ', '))" }

Write-Host "Pacote gerado: $zip"
Write-Host "Versão: $commit · $kb · $($nomes.Count) arquivos"
