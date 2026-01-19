import os
import secrets
from flask import Flask, render_template, request, jsonify, send_file
from werkzeug.utils import secure_filename
from dotenv import load_dotenv

from src.transcription.transcriber import transcribe_audio
from src.config.settings import OPENROUTER_API_KEY
from openai import OpenAI
import httpx
import qrcode
from io import BytesIO
import time

# Configuración de Cliente OpenAI para OpenRouter (Reutilizada de analyzer.py)
http_client = httpx.Client(timeout=120.0, verify=False)
ai_client = OpenAI(
  base_url="https://openrouter.ai/api/v1",
  api_key=OPENROUTER_API_KEY,
  http_client=http_client,
)

load_dotenv()

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = os.path.join(os.getcwd(), 'uploads')
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

import socket

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

# --- RUTAS DE COMPANION MODE ---

@app.route('/api/session/start', methods=['POST'])
def start_session():
    # Crear ID y carpeta vacía al inicio
    session_id = f"session_{int(time.time())}_{secrets.token_hex(2)}"
    session_folder = os.path.join(app.config['UPLOAD_FOLDER'], session_id)
    os.makedirs(session_folder, exist_ok=True)
    
    # Generar URL correcta con IP LAN para el QR
    lan_ip = get_local_ip()
    port = 5000 # Asumiendo default, o podríamos leerlo de config
    companion_url = f"http://{lan_ip}:{port}/companion/{session_id}"
    
    return jsonify({
        'session_id': session_id,
        'companion_url': companion_url,
        'message': 'Sesión iniciada'
    })

@app.route('/companion/<session_id>')
def companion_ui(session_id):
    return render_template('companion.html', session_id=session_id)

@app.route('/qr/<path:url>')
def generate_qr(url):
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    
    img_io = BytesIO()
    img.save(img_io, 'PNG')
    img_io.seek(0)
    return send_file(img_io, mimetype='image/png')

@app.route('/api/session/<session_id>/image', methods=['POST'])
def upload_image(session_id):
    if 'image' not in request.files:
        return jsonify({'error': 'No image'}), 400
        
    file = request.files['image']
    timestamp = request.form.get('timestamp', str(int(time.time() * 1000)))
    
    if file:
        session_folder = os.path.join(app.config['UPLOAD_FOLDER'], session_id)
        if not os.path.exists(session_folder):
             return jsonify({'error': 'Session not found'}), 404
             
        filename = f"capture_{timestamp}.jpg"
        filepath = os.path.join(session_folder, filename)
        file.save(filepath)
        print(f"[Companion] Imagen guardada: {filename}")
        return jsonify({'message': 'OK', 'file': filename}), 200

# --- RUTAS PRINCIPALES ---


@app.route('/')
def index():
    return render_template('index.html')

@app.route('/sessions')
def list_sessions():
    sessions = []
    if os.path.exists(app.config['UPLOAD_FOLDER']):
        for name in os.listdir(app.config['UPLOAD_FOLDER']):
            path = os.path.join(app.config['UPLOAD_FOLDER'], name)
            if os.path.isdir(path):
                sessions.append(name)
    return render_template('sessions.html', sessions=sessions)

@app.route('/session/<session_id>')
def view_session(session_id):
    session_path = os.path.join(app.config['UPLOAD_FOLDER'], session_id)
    transcript_path = os.path.join(session_path, 'transcripcion.md')
    
    content = "No se encontró transcripción."
    if os.path.exists(transcript_path):
        with open(transcript_path, 'r', encoding='utf-8') as f:
            content = f.read()
            
    return render_template('view_session.html', session_id=session_id, content=content)

@app.route('/api/analyze', methods=['POST'])
def analyze_chat():
    data = request.json
    message = data.get('message')
    context = data.get('context') # El contenido del markdown
    
    # Prompt de sistema simplificado
    system_prompt = """Eres un asistente experto en análisis de reuniones. 
    Responde preguntas sobre la transcripción proporcionada. 
    Responde siempre en español."""

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Contexto:\n{context}\n\nPregunta: {message}"}
    ]

    try:
        response = ai_client.chat.completions.create(
            model="anthropic/claude-3.5-sonnet",
            messages=messages
        )
        return jsonify({'response': response.choices[0].message.content})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/upload', methods=['POST'])
def upload_audio():
    if 'audio' not in request.files:
        return jsonify({'error': 'No audio file part'}), 400
    
    file = request.files['audio']
    existing_session_id = request.form.get('session_id')

    if file:
        filename = secure_filename(f"recording_audio.webm")
        
        if existing_session_id:
            session_id = existing_session_id
            session_folder = os.path.join(app.config['UPLOAD_FOLDER'], session_id)
            if not os.path.exists(session_folder):
                 os.makedirs(session_folder, exist_ok=True) # Fallback
        else:
            # Fallback modo antiguo (sin QR)
            filename_rand = f"recording_{secrets.token_hex(4)}.webm"
            session_id = os.path.splitext(filename_rand)[0]
            session_folder = os.path.join(app.config['UPLOAD_FOLDER'], session_id)
            os.makedirs(session_folder, exist_ok=True)
        
        # Guardar audio
        filepath = os.path.join(session_folder, filename)
        file.save(filepath)
        
        # Recolectar capturas (screenshots/fotos) existentes en la carpeta
        # Formato esperado por transcriber: list of (timestamp_ms, absolute_path)
        # Mis fotos se llaman capture_{timestamp_ms}.jpg
        existing_images = []
        for f in os.listdir(session_folder):
            if f.startswith("capture_") and f.endswith(".jpg"):
                try:
                    ts = int(f.replace("capture_", "").replace(".jpg", ""))
                    # El transcriber necesita el path absoluto o relativo ok?
                    # Transcriber usa markdown links. Si ponemos path absoluto, funcionan local.
                    # Si ponemos relativo, debe ser relativo al MD. Están en la misma carpeta.
                    full_path = f # Solo nombre de archivo por estar en la misma carpeta
                    existing_images.append((ts, full_path))
                except:
                    pass
        
        # Llamar a la transcripción
        try:
            print(f"Iniciando transcripción para: {filepath}")
            print(f"Imágenes encontradas: {len(existing_images)}")
            
            # Normalizar timestamps? 
            # El audio empieza en T_start (que no sabemos exacto server-side, pero asumimos start=0 del audio file)
            # Las fotos tienen timestamp absoluto del sistema (epoch ms).
            # NECESITAMOS EL TIMESTAMP DE INICIO DE GRABACION para restar.
            start_time = request.form.get('start_time') # Epoch ms cuando empezó a grabar
            
            final_screenshots = []
            if start_time:
                start_ts = int(start_time)
                for img_ts, img_name in existing_images:
                    rel_time = img_ts - start_ts
                    if rel_time >= 0:
                        final_screenshots.append((rel_time, img_name))
            else:
                # Si no hay start_time, asumimos que son relativas o las ponemos todas al final
                # Por ahora sin ajuste si falla
                final_screenshots = existing_images

            transcribe_audio(filepath, screenshots=final_screenshots, output_folder=session_folder)
            
            return jsonify({
                'message': 'Procesamiento completado', 
                'session_id': session_id,
                'path': session_folder
            }), 200
            
        except Exception as e:
            print(f"Error en transcripción: {e}")
            return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)
