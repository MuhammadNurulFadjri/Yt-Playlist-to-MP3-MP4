@echo off
echo ========================================
echo   Building YT Downloader EXE
echo ========================================
echo.

pip show pyinstaller >nul 2>&1
if errorlevel 1 (
    echo Installing PyInstaller...
    pip install pyinstaller
)

echo Building executable...
echo.

if exist "assets\icon.ico" (
    pyinstaller --onefile --windowed --name "YT Downloader" --icon=assets\icon.ico app.py
) else (
    pyinstaller --onefile --windowed --name "YT Downloader" app.py
)

echo.
if exist "dist\YT Downloader.exe" (
    echo ========================================
    echo   BUILD BERHASIL!
    echo   File: dist\YT Downloader.exe
    echo ========================================
    echo.
    echo Tekan Enter untuk buka folder dist...
    pause >nul
    start "" "dist"
) else (
    echo ========================================
    echo   BUILD GAGAL! Cek error di atas.
    echo ========================================
    pause
)
