# ENTENDER - Aplicación de Escritorio para PC

**ENTENDER** es una aplicación nativa de escritorio (Windows) para grabar audio dual (sistema + micrófono), capturar pantalla, transcribir con AssemblyAI y analizar con IA. Incluye un **Modo Compañero** opcional para usar tu smartphone como cámara auxiliar.

---

## 🚀 Características

- **🎙️ Grabación dual**: captura simultánea del audio del sistema y el micrófono (WASAPI loopback).
- **🖥️ GUI de escritorio**: interfaz moderna con CustomTkinter (sidebar + pestañas **Grabación / Modo Compañero / Sesiones / Pruebas**).
- **🌊 Onda en vivo**: visualizador tipo osciloscopio con ambos canales (sistema azul, mic verde) superpuestos en un solo canvas. Botón **Preview** para verla sin grabar.
- **📸 Capturas locales**: tecla `P` durante la grabación; contador visible en la pestaña principal.
- **📱 Modo Compañero**: el celular se conecta vía QR (red WiFi local) y manda fotos que se integran a la sesión activa.
- **📝 Transcripción IA**: AssemblyAI + análisis con OpenRouter (Claude).
- **📂 Gestor de sesiones**: lista de sesiones grabadas con botones **Abrir** (explorador) / **Eliminar** (con confirmación) / **Refrescar**.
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

## ⌨️ Atajos de teclado (durante grabación)

| Tecla       | Acción                                                    |
|-------------|-----------------------------------------------------------|
| `P`         | Captura de pantalla (todos los monitores)                 |
| `Ctrl + E`  | Extraer "avance" — snapshot de audio + capturas a subcarpeta |
| `Ctrl + Q`  | Detener grabación                                         |

---

## 📱 Cómo usar el Modo Compañero

1. Abre la app y pulsa **"📱 Modo Compañero"** en el sidebar para iniciar el servidor local.
2. Entra a la pestaña **"Modo Compañero"** para ver el QR generado.
3. Escanea el QR con tu celular (mismo WiFi que el PC).
4. Vuelve a la pestaña **"Grabación"** y pulsa **"▶ INICIAR GRABACIÓN"**.
5. Las fotos que tomes desde el celular se copian automáticamente a la carpeta de la sesión activa y se incluyen en la transcripción.
6. Al detener, el contador de fotos del móvil se resetea para la siguiente sesión.

---

## 📦 Construir ejecutable (.exe)

Genera un ejecutable de Windows autocontenido con PyInstaller:

```bash
.\construir_exe.bat
```

El script activa el venv, instala PyInstaller si falta, limpia builds previos y construye en modo **one-folder** usando `entender.spec`.

Resultado: `dist\Entender\Entender.exe`.

**Antes de ejecutar el .exe**, copia tu archivo `.env` (con las claves API) junto a `Entender.exe`. La app lo busca en el mismo directorio que el ejecutable. Las sesiones se guardarán en `dist\Entender\uploads\`.

Para distribuir, comprime la carpeta `dist\Entender\` completa en un ZIP.

---

## 🧪 Pestaña Pruebas

Diagnóstico rápido sin grabar:

- **Prueba de micrófono**: graba 3s del mic seleccionado y guarda `test_microfono.wav` con un reporte de volumen.
- **Prueba dual**: graba 5s combinando sistema + mic y guarda `test_dualestereo.wav` (izquierdo=sistema, derecho=mic).
- **Captura de prueba**: toma un screenshot y lo guarda como `prueba_screenshot_*.png`.
- **Listar dispositivos**: imprime en consola los dispositivos de audio detectados.

---

## 🏗️ Estructura

```
3_Entender/
├── main.py                 # Entry point (GUI por default, --cli para consola)
├── iniciar_app.bat         # Atajo Windows (lanza main.py con venv)
├── analizar.py             # Re-analizar sesión existente
├── requirements.txt
├── uploads/                # TODAS las sesiones grabadas + carpetas pre-sesión del Modo Compañero
│   ├── sesion_YYYYMMDD_HHMMSS/   # Sesiones de grabación
│   └── session_*/                # Carpetas creadas al activar Modo Compañero
└── src/
    ├── audio/              # Grabación, dispositivos, visualizador CLI, processor
    ├── transcription/      # AssemblyAI
    ├── analysis/           # Chat IA + resumen (OpenRouter / Claude)
    ├── companion/          # Servidor Flask local + página móvil (QR + uploads)
    │   ├── server.py
    │   └── templates/companion.html
    ├── config/             # SSL, settings (CHUNK_SIZE, MIC_GAIN, claves)
    └── ui/                 # GUI (CustomTkinter), widgets (waveform, sessions, etc.), menús CLI
```
