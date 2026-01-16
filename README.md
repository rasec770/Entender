# ENTENDER - Sistema de Grabación y Transcripción

**ENTENDER** es un sistema avanzado para la grabación dual de audio (sonido del sistema + micrófono), diseñado para capturar reuniones y sesiones de trabajo. Incluye transcripción automática, sincronización con capturas de pantalla y análisis de contenido mediante IA.

Ahora cuenta con una **Interfaz Gráfica (GUI) Moderna** y un modo de línea de comandos (CLI) robusto.

---

## 🚀 Características Principales

*   **🎙️ Grabación Dual Estéreo**:
    *   **Canal Izquierdo**: Audio del sistema (lo que escuchas).
    *   **Canal Derecho**: Tu micrófono.
*   **🖥️ Interfaz Gráfica Moderna**:
    *   Dashboard estilo profesional con modo oscuro.
    *   Visualizador de audio LED multicolor.
    *   Control visual de estado y sesiones.
*   **📝 Transcripción Automática**:
    *   Uso de **AssemblyAI** para transcripción precisa.
    *   Detección de múltiples hablantes.
*   **📸 Capturas Inteligentes**:
    *   Sincronización de screenshots con el momento exacto de la transcripción.
    *   Atajo rápido `P` para capturar momentos clave.
*   **🧠 Análisis con IA**:
    *   Integración con **OpenRouter (Claude 3.5 Sonnet)** para resumir y analizar sesiones.
    *   Chat interactivo para hacer preguntas sobre la grabación.

---

## 📂 Estructura del Proyecto

El proyecto sigue una arquitectura modular para facilitar el mantenimiento y la escalabilidad:

```
3_Entender/
├── src/
│   ├── ui/             # Interfaz Gráfica (CustomTkinter)
│   │   ├── gui.py      # Ventana principal y lógica UI
│   │   └── widgets.py  # Componentes visuales (Visualizer, Cards)
│   ├── audio/          # Módulos de Audio
│   │   ├── recorder.py # Lógica de grabación y threads
│   │   ├── devices.py  # Detección de WASAPI y micrófonos
│   │   └── processor.py# Combinación de canales
│   ├── transcription/  # Integración con AssemblyAI
│   └── analysis/       # Integración con OpenRouter (LLM)
├── main.py             # Punto de entrada unificado
├── requirements.txt    # Dependencias del proyecto
└── .env                # Variables de configuración (API Keys)
```

---

## 🛠️ Instalación

1.  **Clonar o descargar el proyecto**.
2.  **Crear un entorno virtual** (recomendado):
    ```bash
    python -m venv env
    .\env\Scripts\activate
    ```
3.  **Instalar dependencias**:
    ```bash
    pip install -r requirements.txt
    ```
4.  **Configurar Variables de Entorno**:
    Crea un archivo `.env` en la raíz con tus claves:
    ```env
    ASSEMBLYAI_API_KEY=tu_clave_de_assemblyai
    OPENROUTER_API_KEY=tu_clave_de_openrouter
    ```

---

## 💻 Uso

Puedes usar el sistema de dos formas:

### 1. Modo Gráfico (GUI) - **Recomendado**

Lanza la nueva interfaz moderna:
```bash
python main.py --gui
```
O ejecutando el módulo directamente:
```bash
python -m src.ui.gui
```

**Funciones de la GUI:**
*   **Dashboard**: Cronómetro gigante y contador de capturas.
*   **Visualizador**: Barra LED que muestra el nivel de tu micrófono en tiempo real.
*   **Lista de Sesiones**: Tarjetas interactivas con tus grabaciones pasadas.
*   **Pruebas**: Pestaña dedicada para probar micrófono y audio del sistema antes de grabar.

**Atajos en GUI:**
*   `P` o Botón Capturar: Toma una screenshot.
*   `Ctrl + E`: Extraer lo grabado hasta el momento en una carpeta aparte.
*   `Ctrl + Q`: Detener grabación inmediatamente.

### 2. Modo Línea de Comandos (CLI)

Ideal para servidores o uso rápido sin ventanas.

```bash
# Menú interactivo principal
python main.py

# Visualizar nivel de micrófono
python main.py --visualize

# Listar dispositivos de audio disponibles
python main.py --devices

# Analizar la última sesión grabada
python main.py --analyze
```

---

## 📋 Requisitos del Sistema

*   **Sistema Operativo**: Windows (requerido para soporte WASAPI Loopback).
*   **Python**: 3.8 o superior.
*   **Librerías Clave**:
    *   `CustomTkinter` (UI)
    *   `PyAudioWPatch` (Audio Loopback)
    *   `Pillow` (Imágenes)
    *   `assemblyai` & `openai` (IA)

---

## 🔄 Flujo de Trabajo Típico

1.  **Iniciar**: Abre la GUI (`python main.py --gui`).
2.  **Verificar**: Habla y mira si la barra LED se mueve (color verde/amarillo).
3.  **Grabar**: Pulsa "▶ INICIAR GRABACIÓN".
4.  **Capturar**: Pulsa `P` cuando veas algo importante en tu pantalla.
5.  **Finalizar**: Pulsa "⏹ DETENER". El sistema guardará el audio y comenzará la transcripción automáticamente.
6.  **Analizar**: Usa la función de análisis para obtener un resumen de la reunión.
