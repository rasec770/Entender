# ENTENDER - Sistema de Grabación y Transcripción

Sistema para grabación dual de audio (sistema + micrófono) con transcripción automática y análisis de contenido.

## Estructura del Proyecto

```
3_Entender/
├── src/
│   ├── __init__.py
│   ├── audio/
│   │   ├── __init__.py
│   │   ├── devices.py       # Gestión de dispositivos de audio
│   │   ├── processor.py     # Procesamiento de audio (combinación de canales)
│   │   ├── recorder.py      # Grabación dual (sistema + micrófono)
│   │   └── visualizer.py   # Visualización de amplitud en tiempo real
│   ├── transcription/
│   │   ├── __init__.py
│   │   └── transcriber.py  # Transcripción con AssemblyAI
│   ├── analysis/
│   │   ├── __init__.py
│   │   └── analyzer.py     # Análisis de contenido con OpenRouter
│   ├── ui/
│   │   ├── __init__.py
│   │   └── menus.py        # Menús de interfaz
│   └── config/
│       ├── __init__.py
│       ├── settings.py     # Configuración general
│       └── ssl.py          # Configuración SSL/certificados
├── main.py                 # Punto de entrada principal
├── analizar.py            # Script de análisis independiente
├── requirements.txt        # Dependencias
└── .env                   # Variables de entorno
```

## Instalación

```bash
# Crear entorno virtual
python -m venv env

# Activar entorno (Windows)
env\Scripts\activate

# Instalar dependencias
pip install -r requirements.txt
```

## Uso

### Menú Principal
```bash
python main.py
```

### Atajos de Línea de Comandos

```bash
# Listar dispositivos de audio
python main.py --devices

# Probar dispositivos de audio
python main.py --test

# Visualizar amplitud del micrófono
python main.py --visualize

# Seleccionar micrófono específico
python main.py --select-mic

# Analizar última sesión
python main.py --analyze
```

### Análisis Independiente

```bash
python analizar.py
```

## Funcionalidades

### Grabación
- Grabación dual simultánea (sistema + micrófono)
- Capturas de pantalla con hotkey 'P'
- Extracción de snapshots parciales con 'Ctrl + E'
- Exportación a WAV estéreo (izquierdo: sistema, derecho: micrófono)

### Transcripción
- Transcripción automática con AssemblyAI
- Detección de múltiples hablantes
- Sincronización con capturas de pantalla
- Exportación a Markdown

### Análisis
- Análisis de contenido con Claude 3.5 Sonnet (OpenRouter)
- Resumen ejecutivo
- Extracción de puntos clave (Action Items)
- Chat interactivo sobre el contenido

## Configuración

Crea un archivo `.env` con las siguientes variables:

```env
ASSEMBLYAI_API_KEY=tu_clave_de_assemblyai
OPENROUTER_API_KEY=tu_clave_de_openrouter
```

## Notas

- El proyecto usa una arquitectura modular para facilitar el mantenimiento
- La configuración SSL está parcheada para funcionar en redes corporativas
- Compatible con Windows (manejo de UTF-8 en terminal)
- Se recomienda usar el entorno virtual para evitar conflictos de dependencias

## Archivos Antiguos

Los archivos originales han sido renombrados:
- `main.py` → `main_old.py`
- `analizador.py` → `analizador_old.py`

Estos pueden eliminarse después de verificar que la nueva estructura funciona correctamente.
