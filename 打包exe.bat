@echo off
cd /d "%~dp0"
echo ==========================================
echo   Building VoiceOrb.exe (onefile, no console)
echo   This takes 2-5 minutes...
echo ==========================================
pyinstaller --noconfirm --clean --onefile --noconsole ^
  --name VoiceOrb ^
  --icon assets/orb.ico ^
  --add-data "model;model" ^
  --add-data "model_punct;model_punct" ^
  --add-data "assets;assets" ^
  --collect-all sherpa_onnx ^
  --collect-all sounddevice ^
  --exclude-module matplotlib ^
  --exclude-module PyQt5 ^
  --exclude-module PyQt6 ^
  app.py
if %errorlevel% neq 0 (
  echo BUILD FAILED
  pause
  exit /b 1
)
copy /y "dist\VoiceOrb.exe" "dist\语音挂件.exe" >nul
echo ==========================================
echo   DONE: dist\语音挂件.exe
echo ==========================================
pause
