@echo off
setlocal
cd /d "%~dp0"

if not exist "env\Scripts\activate.bat" (
    echo [ERROR] No se encontro el entorno virtual en env\
    echo Ejecuta: python -m venv env ^&^& env\Scripts\activate ^&^& pip install -r requirements.txt
    exit /b 1
)

call env\Scripts\activate.bat

echo [1/3] Verificando PyInstaller...
python -m pip show pyinstaller >nul 2>&1
if errorlevel 1 (
    echo PyInstaller no instalado. Instalando...
    python -m pip install pyinstaller
)

echo [2/3] Limpiando builds anteriores...
if exist "build" rmdir /s /q build
if exist "dist" rmdir /s /q dist

echo [3/3] Construyendo ejecutable (one-folder)...
python -m PyInstaller entender.spec --noconfirm
if errorlevel 1 (
    echo [ERROR] Fallo la construccion.
    exit /b 1
)

echo.
echo [OK] Build completado.
echo Resultado: dist\Entender\Entender.exe
echo.
echo IMPORTANTE: copia tu archivo .env junto a Entender.exe antes de ejecutarlo.
endlocal
