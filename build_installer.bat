@echo off
REM ═══════════════════════════════════════════════════════════════════════════
REM  Cherry SPC — Full Build & Package Script
REM  Run this script to:
REM    1. Build the EXE with PyInstaller
REM    2. Compile the installer with Inno Setup
REM ═══════════════════════════════════════════════════════════════════════════

SETLOCAL

SET SCRIPT_DIR=%~dp0
REM Try both common install locations
SET INNO_SETUP="%LOCALAPPDATA%\Programs\Inno Setup 6\iscc.exe"
IF NOT EXIST %INNO_SETUP% SET INNO_SETUP="C:\Program Files (x86)\Inno Setup 6\iscc.exe"
IF NOT EXIST %INNO_SETUP% SET INNO_SETUP="C:\Program Files\Inno Setup 6\iscc.exe"
IF NOT EXIST %INNO_SETUP% SET INNO_SETUP="%LOCALAPPDATA%\Programs\Antigravity IDE\resources\app\node_modules\innosetup\bin\ISCC.exe"

echo.
echo  =========================================
echo   Cherry SPC — Build ^& Package
echo  =========================================
echo.

REM ── Step 1: PyInstaller ───────────────────────────────────────────────────
echo [1/2] Building executable with PyInstaller...
pyinstaller CHERRY_SPC.spec --clean -y
IF ERRORLEVEL 1 (
    echo.
    echo  ERROR: PyInstaller build failed! Check the output above.
    pause
    exit /b 1
)
echo  ✓ PyInstaller build complete.
echo.

REM ── Step 2: Inno Setup ────────────────────────────────────────────────────
echo [2/2] Compiling installer with Inno Setup...

IF NOT EXIST %INNO_SETUP% (
    echo.
    echo  ERROR: Inno Setup 6 not found at:
    echo         %INNO_SETUP%
    echo.
    echo  Please download and install Inno Setup 6 from:
    echo    https://jrsoftware.org/isdl.php
    echo.
    pause
    exit /b 1
)

%INNO_SETUP% installer.iss
IF ERRORLEVEL 1 (
    echo.
    echo  ERROR: Inno Setup compilation failed! Check the output above.
    pause
    exit /b 1
)

echo.
echo  =========================================
echo   SUCCESS!
echo  =========================================
echo.
echo  Installer created at:
echo    Output\CherrySPC_Setup_Beta.exe
echo.
echo  You can now distribute this file to your users.
echo.
pause
