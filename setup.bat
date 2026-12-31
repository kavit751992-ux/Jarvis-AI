@echo off
cd /d "%~dp0"
taskkill /f /im Jarvis.exe >nul 2>&1
py -3.10 -m venv venv || goto fail
call venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install pyttsx3==2.91 SpeechRecognition pyaudio wikipedia psutil pywhatkit pyautogui pyperclip pyinstaller || goto fail
pyinstaller --noconfirm --onefile --noconsole --name Jarvis --icon logo.ico --add-data "logo.ico;." --hidden-import pyttsx3.drivers --hidden-import pyttsx3.drivers.sapi5 jarvis_gui.pyw || goto fail
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Jarvis.lnk'); $s.TargetPath=(Resolve-Path 'dist\Jarvis.exe').Path; $s.Save()" || goto fail
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Startup')+'\Jarvis.lnk'); $s.TargetPath=(Resolve-Path 'dist\Jarvis.exe').Path; $s.Arguments='--hidden'; $s.Save()" || goto fail
start "" "dist\Jarvis.exe"
echo.
echo DONE. Jarvis icon is on your Desktop.
pause
exit /b
:fail
echo.
echo FAILED. Take a photo of the error above.
pause
