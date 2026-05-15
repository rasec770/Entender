# ENTENDER - Aplicación de Escritorio para PC

**ENTENDER** es una aplicación nativa de escritorio (Windows) para grabar audio dual (sistema + micrófono), capturar pantalla, transcribir en vivo y entender lo que sucede en una reunión mientras pasa, gracias al **Copiloto en vivo** con Claude. Incluye un **Modo Compañero** opcional para usar tu smartphone como cámara auxiliar.

---

## 🚀 Características

- **🤖 Copiloto en vivo (Claude + AssemblyAI streaming)**: panel lateral que durante la reunión muestra el **tema actual**, las **preguntas planteadas**, las **dudas detectadas**, **preguntas que TÚ podrías hacer para aclarar** (clic = copia al portapapeles) y **decisiones / action items**. Se refresca cada ~25 s o tras una pausa.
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
ASSEMBLYAI_API_KEY=tu_clave        # transcripción (batch + streaming)
OPENROUTER_API_KEY=tu_clave        # análisis final post-sesión
ANTHROPIC_API_KEY=tu_clave         # copiloto en vivo (Claude Haiku 4.5)
```

> Sin `ANTHROPIC_API_KEY` puedes usar la app igual, pero el botón **🤖 Activar Copiloto** mostrará un error.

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

## 🤖 Cómo usar el Copiloto en vivo

El Copiloto te ayuda a **entender la reunión mientras sucede** transcribiéndola en vivo y extrayendo el tema, las preguntas, las dudas y las decisiones cada ~25 segundos.

1. Inicia la app y pulsa **▶ INICIAR GRABACIÓN**.
2. En el sidebar abajo pulsa **🤖 Activar Copiloto** (puedes activarlo antes o durante la grabación).
3. El panel derecho mostrará 5 tarjetas que se actualizan en vivo:
   - 🎯 **Tema actual** — el subtema que se discute en este momento.
   - ❓ **Preguntas planteadas** — preguntas que los participantes hicieron.
   - 🤔 **Dudas detectadas** — ambigüedades o contradicciones (con cita literal).
   - 💡 **Te sugiero preguntar** — preguntas que TÚ podrías hacer para aclarar. **Clic en una y se copia al portapapeles**.
   - ✅ **Decisiones / Action items** — acuerdos y tareas asignadas.
4. En el header del panel se ve un badge **`💲 $0.012 · 1.5 min`** que se actualiza en vivo con el gasto acumulado de la sesión.
5. Abajo del panel hay una consola **📜 Logs** (colapsable) para ver qué está pasando (conexión, análisis, errores).
6. Al detener la grabación, en la carpeta de la sesión aparecen además de los archivos de siempre:
   - `copilot_state.json` — estado estructurado final
   - `copilot_transcripcion_vivo.txt` — transcripción del streaming
   - `copilot_resumen.md` — **acta final** generada con Claude Sonnet 4.6
   - `copilot_costos.json` — desglose de costos (streaming, Haiku, Sonnet) con tokens reales

### Stack del copiloto

| Componente | Servicio | Modelo |
|---|---|---|
| Transcripción en vivo | AssemblyAI Universal-Streaming v3 | `u3-rt-pro` (multilingüe, español nativo) |
| Análisis incremental | Anthropic Claude | `claude-haiku-4-5` con prompt caching |
| Acta final | Anthropic Claude | `claude-sonnet-4-6` |

### 💲 Tarifas y estimación de costo

Precios vigentes a mayo 2026 (USD):

| Servicio | Tarifa |
|---|---|
| AssemblyAI streaming (`u3-rt-pro`) | **$0.45/h** ($0.0075/min) |
| Claude Haiku 4.5 — input / output | $1.00 / $5.00 por 1M tokens |
| Claude Haiku 4.5 — cache write / read | $1.25 / **$0.10** por 1M tokens (−90% en lecturas) |
| Claude Sonnet 4.6 — input / output | $3.00 / $15.00 por 1M tokens |

**Estimación para 1 hora de reunión** (~144 análisis Haiku + 1 resumen Sonnet con prompt caching agresivo):

| Servicio | Costo aprox. |
|---|---|
| Streaming AssemblyAI | $0.45 |
| Análisis Haiku (incremental) | $0.63 |
| Resumen final Sonnet | $0.06 |
| **Total/hora** | **~$1.14** |

Los precios pueden cambiar — verifica las constantes en `src/copilot/cost_tracker.py` si necesitas ajustarlas.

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
    │   └── streaming_helper.py   # Downmix + resample sys+mic a 16k mono para streaming
    ├── transcription/      # AssemblyAI batch (post-grabación)
    ├── analysis/           # Chat IA + resumen (OpenRouter / Claude)
    ├── copilot/            # Copiloto en vivo
    │   ├── state.py              # MeetingState (tema, preguntas, dudas, decisiones)
    │   ├── analyzer.py           # Cliente Anthropic con prompt caching
    │   ├── streaming_transcriber.py  # Cliente WS Universal-Streaming v3
    │   ├── coordinator.py        # Orquestador: buffer + análisis cada 25s
    │   ├── cost_tracker.py       # Acumulador de costos por sesión
    │   └── logbus.py             # Bus de logs in-memory para la UI
    ├── companion/          # Servidor Flask local + página móvil (QR + uploads)
    │   ├── server.py
    │   └── templates/companion.html
    ├── config/             # SSL, settings (CHUNK_SIZE, MIC_GAIN, claves)
    └── ui/                 # GUI (CustomTkinter), widgets (waveform, copilot panel, sessions), menús CLI
```
