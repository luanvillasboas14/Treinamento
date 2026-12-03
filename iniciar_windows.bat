@echo off
cd /d "%~dp0"
set "PY=python"
if exist "%~dp0python\python.exe" set "PY=%~dp0python\python.exe"
"%PY%" -c "import sys; sys.exit(0 if sys.version_info>=(3,10) else 1)" >nul 2>nul
if errorlevel 1 (
  echo.
  echo Python 3.10 ou superior nao encontrado.
  echo Instale em https://www.python.org/downloads/ e marque "Add python.exe to PATH".
  pause
  exit /b 1
)
echo.
echo ===== Plataforma Bwipo V24 =====
set /p SUPERVISOR_PASSWORD=Senha do supervisor (minimo 12 caracteres): 
set /p OPENAI_API_KEY=Chave da OpenAI (Enter vazio = modo offline): 
if "%OPENAI_API_KEY%"=="" (
  set /p USAR_TESTE=Usar o simulador de IA de teste, sem valor oficial? [s/N]: 
)
if /i "%USAR_TESTE%"=="s" set AI_PROVIDER=mock
set /p AI_ACCESS_CODE=Codigo de acesso a IA para os consultores (Enter = sem codigo): 
set "CF=%~dp0tools\cloudflared.exe"
set "PUBLICO="
if exist "%CF%" set /p PUBLICO=Liberar acesso por outras redes (link publico)? [S/n]: 
if exist "%CF%" if "%PUBLICO%"=="" set "PUBLICO=s"
if "%OPENAI_MODEL%"=="" set OPENAI_MODEL=gpt-4.1-mini
if "%PORT%"=="" set PORT=8080
set HOST=0.0.0.0
set "LINK=%~dp0LINK_PUBLICO.txt"
if exist "%LINK%" del "%LINK%"
if /i "%PUBLICO%"=="s" (
  set TRUST_PROXY=1
  if exist "%~dp0tools\tunel.log" del "%~dp0tools\tunel.log"
  echo.
  echo Criando o link publico, aguarde...
  start "" /b "%CF%" tunnel --no-autoupdate --url http://localhost:%PORT% --logfile "%~dp0tools\tunel.log" --loglevel info >nul 2>nul
  powershell -NoProfile -Command "$f='%~dp0tools\tunel.log'; for($i=0;$i -lt 60;$i++){ if(Test-Path $f){ $m=Select-String -Path $f -Pattern 'https://[a-z0-9-]+\.trycloudflare\.com' | Select-Object -First 1; if($m){ $u=$m.Matches[0].Value; Set-Content -Path '%LINK%' -Value $u; exit 0 } }; Start-Sleep -Milliseconds 500 }; exit 1"
)
echo.
echo ============================================================
echo  Neste computador:   http://localhost:%PORT%
echo  Na mesma rede Wi-Fi:
powershell -NoProfile -Command "Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notmatch '^(127|169\.254)' } | ForEach-Object { '     http://' + $_.IPAddress + ':%PORT%' }"
if exist "%LINK%" (
  echo  De qualquer rede / internet:
  for /f "usebackq delims=" %%u in ("%LINK%") do echo      %%u
  echo  ^(este link muda sempre que o servidor e reiniciado; copia em LINK_PUBLICO.txt^)
) else if /i "%PUBLICO%"=="s" (
  echo  Nao foi possivel criar o link publico agora. Verifique a internet; a rede local continua funcionando.
)
echo  Mantenha esta janela aberta. Feche-a para desligar.
echo ============================================================
if "%BWIPO_NO_BROWSER%"=="" start "" cmd /c "timeout /t 2 >nul & start http://localhost:%PORT%"
"%PY%" server.py
taskkill /im cloudflared.exe /f >nul 2>nul
pause