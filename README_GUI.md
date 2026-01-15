# ENTENDER - Interfaz Gráfica

Sistema de grabación y transcripción con interfaz gráfica moderna usando CustomTkinter.

## Características de la GUI

### Ventana Principal
- **Sidebar de Control**: Panel izquierdo con controles principales
- **Área Principal**: Pestañas para Grabación y Sesiones
- **Modo Oscuro**: Interfaz moderna y cómoda para la vista

### Componentes de la Sidebar

#### Status Indicator
- Indicador visual del estado actual (Inactivo/Grabando/Procesando/Listo)
- Colores semánticos para estados (gris=espera, rojo=grabando, naranja=procesando, verde=listo)

#### Audio Visualizer
- Visualización en tiempo real del nivel de audio del micrófono
- Barra de colores dinámicos según el nivel (verde/amarillo/rojo)
- Valor numérico del nivel actual

#### Device Selector
- Dropdown para seleccionar dispositivo de entrada (micrófono)
- Botón para actualizar lista de dispositivos
- Detección automática de dispositivos WASAPI

#### Recording Controls
- **Botón Grabar**: Inicia grabación dual (sistema + micrófono)
- **Botón Detener**: Termina grabación y procesa audio
- **Botón Capturar**: Toma screenshot de pantalla (P)
- **Botón Actualizar Dispositivos**: Recarga lista de dispositivos
- **Botón Analizar Última Sesión**: Abre análisis de última sesión

### Pestañas

#### Tab de Grabación
- Información de sesión activa
- Cronómetro de tiempo transcurrido
- Contador de capturas de pantalla
- Instrucciones de uso

#### Tab de Sesiones
- Lista de sesiones grabadas
- Información de fecha y hora
- Botón para seleccionar sesión
- Orden cronológico inverso (más reciente primero)

## Uso

### Iniciar la GUI

```bash
# Método 1: Usar el flag --gui
python main.py --gui

# Método 2: Ejecutar directamente el módulo
python -m src.ui.gui
```

### Controles de Grabación

1. **Seleccionar Micrófono**: Elige el dispositivo de entrada en el dropdown
2. **Iniciar Grabación**: Presiona "▶ Grabar" o usa Ctrl+Q (en modo CLI)
3. **Capturas de Pantalla**: Presiona "📸 Capturar Pantalla" o la tecla 'P'
4. **Extraer Avance**: Presiona Ctrl+E (extrae snapshot actual)
5. **Detener Grabación**: Presiona "⏹ Detener" o Ctrl+Q

### Atajos de Teclado (durante grabación)

- `P`: Capturar pantalla
- `Ctrl+E`: Extraer avance actual (guarda snapshot en subcarpeta)
- `Ctrl+Q`: Detener grabación

## Funcionalidades

### Grabación Dual
- **Canal Izquierdo**: Audio del sistema (loopback de WASAPI)
- **Canal Derecho**: Audio del micrófono (con ganancia aplicada)
- **Formato**: WAV estéreo, 16-bit PCM

### Visualización en Tiempo Real
- Nivel de audio del micrófono actualizado en tiempo real
- Escala de colores según intensidad:
  - Verde: < 30% de volumen
  - Amarillo: 30-70% de volumen
  - Rojo: > 70% de volumen

### Transcripción Automática
- Transcripción con AssemblyAI después de detener grabación
- Detección de múltiples hablantes
- Sincronización con capturas de pantalla
- Markdown generado con timestamps

### Historial de Sesiones
- Lista automática de sesiones en carpeta actual
- Muestra fecha y hora de última modificación
- Permite seleccionar sesiones previas

## Arquitectura

### Módulos de la GUI

```
src/ui/
├── widgets.py    # Componentes reutilizables
└── gui.py        # Ventana principal
```

### Widgets Reutilizables

#### AudioVisualizer
Visualización de nivel de audio con canvas de CustomTkinter

#### StatusIndicator
Indicador de estado con colores semánticos

#### DeviceSelector
Selector de dispositivos con dropdown

#### SessionList
Lista scrollable de sesiones con botones de selección

## Requisitos

- Python 3.8+
- CustomTkinter 5.2.2+
- PyAudioWPatch 0.2.12.7+
- Pillow 12.1.0+

## Comparación CLI vs GUI

| Característica | CLI | GUI |
|--------------|------|------|
| Interfaz | Terminal de texto | Ventana gráfica |
| Visualización de audio | ASCII bars | Canvas gráfico |
| Selección de dispositivos | Lista numérica | Dropdown interactivo |
| Controles de grabación | Teclado (Ctrl+Q) | Botones + Teclado |
| Historial de sesiones | Manual | Lista automática |
| Facilidad de uso | Media | Alta |

## Siguientes Pasos

- [ ] Integrar análisis de sesión en GUI (ventana de chat)
- [ ] Permitir seleccionar y reproducir sesiones anteriores
- [ ] Agregar configuración de ganancia de micrófono
- [ ] Permitir seleccionar carpeta de grabación
- [ ] Agregar exportación de sesiones a otros formatos
- [ ] Implementar notificaciones de progreso de transcripción
- [ ] Agregar soporte para temas (claro/oscuro)
