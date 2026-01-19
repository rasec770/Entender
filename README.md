# ENTENDER - Sistema de Grabación y Transcripción (Versión Web)

**ENTENDER** ha evolucionado a una aplicación web moderna que permite la grabación dual de audio (sistema + micrófono), ideal para reuniones y clases. Ahora incluye un **Modo Compañero** para usar tu smartphone como cámara auxiliar sincronizada.

---

## 🚀 Características Principales (Web App)

*   **🌐 Acceso Universal**: Úsalo desde cualquier navegador moderno en tu PC.
*   **🎙️ Grabación Dual (WebRTC)**:
    *   **Dual Mode**: Captura simultánea de tu micrófono y el audio del sistema (compartiendo pantalla).
    *   **Visualizador en Tiempo Real**: Confirma que el audio entra correctamente antes de grabar.
*   **📱 Modo Compañero (Móvil)**:
    *   Escanéa un **Código QR** en pantalla para conectar tu celular.
    *   Toma fotos de pizarras o notas con tu móvil; se subirán y sincronizarán automáticamente con la grabación.
*   **⌨️ Atajos de Escritorio**:
    *   `Ctrl + E`: Captura instantánea de tu pantalla (screenshot) mientras grabas.
    *   `Ctrl + Q`: Detener la grabación rápidamente.
*   **📝 Transcripción y Análisis IA**:
    *   Transcripción precisa con **AssemblyAI**.
    *   Chat interactivo con **OpenRouter (Claude 3.5)** para interrogar a tus grabaciones.

---

## 📂 Instalación y Ejecución

### 1. Preparación
Asegúrate de tener un entorno virtual activo:
```bash
python -m venv env
.\env\Scripts\activate
```

### 2. Instalar Dependencias
Instala las librerías necesarias para la versión web:
```bash
pip install -r web_app/requirements.txt
```

### 3. Configuración (.env)
Crea un archivo `.env` en la raíz con tus claves (si no existe):
```env
ASSEMBLYAI_API_KEY=tu_clave
OPENROUTER_API_KEY=tu_clave
```

### 4. Lanzar la Aplicación
Ejecuta el servidor web, que estará disponible en tu red local:
```bash
python run_web.py
```
Verás algo como:
```
 🚀 SERVIDOR INICIADO
 💻 Acceso Local:   http://127.0.0.1:5000
 📱 Acceso Red:     http://192.168.1.X:5000
```

---

## 📖 Guía de Uso del Modo Compañero

1.  **Abre la Web** en tu PC (`http://127.0.0.1:5000`).
2.  Haz clic en **"Activar Cámara Móvil"** para generar el QR.
3.  **Escanea el QR** con tu celular (asegúrate de estar en el mismo WiFi).
4.  En el PC, selecciona **"🎙️+🖥️ Dual"**, elige tu micrófono y comparte la pantalla (marcando "Compartir audio").
5.  Pulsa **GRABAR**.
6.  Durante la sesión:
    *   Usa el móvil para tomar fotos.
    *   Usa `Ctrl+E` en PC para capturar slides.
7.  Al finalizar, pulsa **DETENER**. Se procesarán el audio y las imágenes juntos.

---

## 🏗️ Estructura Web

```
3_Entender/
├── web_app/
│   ├── app.py          # Backend Flask (API, Uploads, QR)
│   ├── templates/      # HTML (index, companion, sessions)
│   ├── static/         # JS (WebAudio recorder, visualizer) y CSS
│   └── requirements.txt
├── run_web.py          # Script de inicio
├── uploads/            # Carpetas de sesión (Audio + Markdown + Imágenes)
└── src/                # Lógica core reutilizada (Transcription, Analysis)
```
