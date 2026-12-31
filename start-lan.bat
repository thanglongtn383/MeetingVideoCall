@echo off
setlocal

set LAN_IP=%~1
if "%LAN_IP%"=="" (
    echo Cach dung: start-lan.bat ^<IP_LAN_CUA_MAY^>
    echo Vi du:     start-lan.bat 192.168.1.10
    exit /b 1
)

cd /d "%~dp0"

start "LiveKit" cmd /k "livekit\livekit-server.exe --config livekit\livekit-local.yaml --node-ip %LAN_IP%"
start "Backend" cmd /k "cd /d "%~dp0backend" && python run.py"
start "Frontend" cmd /k "cd /d "%~dp0frontend" && npm run dev"

echo Da mo 3 cua so: LiveKit, Backend, Frontend.
echo Tren may khac trong mang, mo: http://%LAN_IP%:5173
endlocal
