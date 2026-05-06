@echo off
cd /d "%~dp0"
echo ===================================================
echo   INICIANDO APLICACION ANTIGRAVITY - ENTENDER
echo ===================================================

if exist "env\Scripts\activate.bat" (
    echo Activando entorno virtual...
    call "env\Scripts\activate.bat"
) else (
    echo ---------------------------------------------------
    echo ERROR FATAL: No se encontro el entorno virtual 'env'.
    echo Por favor asegurese de que la carpeta 'env' existe.
    echo ---------------------------------------------------
    pause
    exit /b 1
)

echo Ejecutando aplicacion de escritorio...
echo ---------------------------------------------------
python main.py
echo ---------------------------------------------------

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Ocurrio un error al ejecutar la aplicacion.
    echo Verifique los mensajes anteriores.
)

pause
