# ENTENDER - Aplicación de Escritorio para PC

**ENTENDER** es una aplicación nativa de escritorio (Windows) para grabar audio dual (sistema + micrófono), capturar pantalla, transcribir con AssemblyAI y analizar con IA. Incluye un **Modo Compañero** opcional para usar tu smartphone como cámara auxiliar.

---

## 🚀 Características

- **🎙️ Grabación dual**: captura simultánea del audio del sistema y el micrófono (WASAPI loopback).
- **🖥️ GUI de escritorio**: interfaz moderna con CustomTkinter (sidebar, pestañas Grabación / Modo Compañero / Sesiones / Pruebas).
- **📸 Capturas locales**: tecla `P` durante la grabación; visibles en la pestaña principal.
- **📱 Modo Compañero**: el celular se conecta vía QR (red WiFi local) y manda fotos que se integran a la sesión activa.
- **📝 Transcripción IA**: AssemblyAI + análisis con OpenRouter (Claude).
- **⌨️ CLI alternativo**: `python main.py --cli` para usar el menú de consola legacy.

---

## 📂 Instalación

### 1. Entorno virtual
```bash
python -m venv env
.\env\Scripts\activate
```

### 2. Dependencias
```bash
pip install -r requirements.txt
```

### 3. Variables de entorno
Crea `.env` en la raíz:
```env
ASSEMBLYAI_API_KEY=tu_clave
OPENROUTER_API_KEY=tu_clave
```

### 4. Lanzar
- **GUI (default):** doble clic en `iniciar_app.bat` o `python main.py`.
- **CLI:** `python main.py --cli`.
- **Otros flags:** `--test`, `--devices`, `--select-mic`, `--visualize`, `--analyze`.

---

## 📱 Cómo usar el Modo Compañero

1. Abre la app y entra a la pestaña **"Modo Compañero"**.
2. Pulsa **"📱 Modo Compañero"** en el sidebar para iniciar el servidor local.
3. Escanea el QR con tu celular (mismo WiFi que el PC).
4. Vuelve a la pestaña **"Grabación"** y pulsa **"▶ INICIAR GRABACIÓN"**.
5. Las fotos que tomes desde el celular se copian automáticamente a la carpeta de la sesión y se incluyen en la transcripción.
6. Al detener, el contador de fotos del móvil se resetea para la siguiente sesión.

---

## 🏗️ Estructura

```
3_Entender/
├── main.py                 # Entry point (GUI por default, --cli para consola)
├── iniciar_app.bat         # Atajo Windows
├── requirements.txt
├── analizar.py             # Re-analizar sesión existente
├── uploads/                # Sesiones del Modo Compañero (antes de iniciar grabación)
├── sesion_YYYYMMDD_*/      # Carpetas de sesiones grabadas
└── src/
    ├── audio/              # Grabación, dispositivos, visualizador
    ├── transcription/      # AssemblyAI
    ├── analysis/           # Chat IA + resumen
    ├── companion/          # Servidor Flask local para Modo Compañero
    │   ├── server.py
    │   └── templates/companion.html
    ├── config/             # SSL, settings
    └── ui/                 # GUI (CustomTkinter), menús CLI, widgets
```
