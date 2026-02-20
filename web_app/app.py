import os
import secrets
from flask import Flask, render_template, request, jsonify, send_file
from werkzeug.utils import secure_filename
from dotenv import load_dotenv

from src.transcription.transcriber import transcribe_audio
from src.config.settings import OPENROUTER_API_KEY
from src.analysis.service import generate_session_summary, chat_with_context  # NEW IMPORT
from openai import OpenAI
import httpx
import qrcode #type: ignore
from io import BytesIO
import time
import socket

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

@app.route('/api/session/<session_id>/image', methods=['POST']) #type: ignore
def upload_image(session_id):
    if 'image' not in request.files:
        return jsonify({'error': 'No image'}), 400
        
    file = request.files['image']
    timestamp = request.form.get('timestamp', str(int(time.time() * 1000)))
    
    if file:
        session_folder = os.path.join(app.config['UPLOAD_FOLDER'], session_id)
        # Si no existe la carpeta (ej. captura sin iniciar sesión formal), intentar crearla si es válida?
        # Por seguridad mejor requerir start_session, pero para debugging:
        if not os.path.exists(session_folder):
             # return jsonify({'error': 'Session not found'}), 404
             os.makedirs(session_folder, exist_ok=True)
             
        filename = f"capture_{timestamp}.jpg"
        filepath = os.path.join(session_folder, filename)
        file.save(filepath)
        print(f"[Companion] Imagen guardada: {filename}")
        return jsonify({'message': 'OK', 'file': filename}), 200

def get_session_images(session_folder, max_images=10):
    """
    Obtiene las rutas de imágenes más recientes de una sesión.
    Retorna una lista de rutas absolutas, limitada a max_images.
    """
    images = []
    if os.path.exists(session_folder):
        for f in os.listdir(session_folder):
            if f.startswith("capture_") and f.endswith(".jpg"):
                full_path = os.path.join(session_folder, f)
                try:
                    ts = int(f.replace("capture_", "").replace(".jpg", ""))
                    images.append((ts, full_path))
                except ValueError:
                    pass

    # Ordenar por timestamp y tomar las más recientes
    images.sort(key=lambda x: x[0], reverse=True)
    return [img[1] for img in images[:max_images]]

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
    history = data.get('history', []) 
    session_id = data.get('session_id')
    
    # Recolectar imágenes de la sesión para análisis multimodal
    images = []
    if session_id:
        session_folder = os.path.join(app.config['UPLOAD_FOLDER'], session_id)
        images = get_session_images(session_folder, max_images=5)
        if images:
            print(f"[Chat Multimodal] Analizando con {len(images)} imágenes")
    
    # Use the new service with images
    response_text = chat_with_context(context, history, message, images=images)
    
    # Guardar Chat si hay session_id
    if session_id:
        session_folder = os.path.join(app.config['UPLOAD_FOLDER'], session_id)
        if os.path.exists(session_folder):
            chat_file = os.path.join(session_folder, 'chat.md')
            timestamp = time.strftime("%H:%M:%S")
            try:
                with open(chat_file, 'a', encoding='utf-8') as f:
                    f.write(f"\n\n**Usuario ({timestamp}):** {message}\n")
                    f.write(f"**IA:** {response_text}\n")
            except Exception as e:
                print(f"Error saving chat: {e}")

    return jsonify({'response': response_text})

def process_audio_upload(request_obj, is_snapshot=False):
    if 'audio' not in request_obj.files:
        raise ValueError('No audio file part')
    
    file = request_obj.files['audio']
    existing_session_id = request_obj.form.get('session_id')
    start_time = request_obj.form.get('start_time')

    if not file:
        raise ValueError('No file selected')

    filename = secure_filename("recording_snapshot.webm" if is_snapshot else "recording_audio.webm")
    
    if existing_session_id:
        session_id = existing_session_id
        session_folder = os.path.join(app.config['UPLOAD_FOLDER'], session_id)
        if not os.path.exists(session_folder):
                os.makedirs(session_folder, exist_ok=True)
    else:
        # Fallback
        session_id = f"session_{int(time.time())}_{secrets.token_hex(2)}"
        session_folder = os.path.join(app.config['UPLOAD_FOLDER'], session_id)
        os.makedirs(session_folder, exist_ok=True)
    
    # Guardar audio
    filepath = os.path.join(session_folder, filename)
    file.save(filepath)
    
    # Recolectar capturas
    existing_images = []
    for f in os.listdir(session_folder):
        if f.startswith("capture_") and f.endswith(".jpg"):
            try:
                ts = int(f.replace("capture_", "").replace(".jpg", ""))
                full_path = f 
                existing_images.append((ts, full_path))
            except ValueError:
                pass

    # Calcular tiempos relativos
    final_screenshots = []
    if start_time:
        try:
            start_ts = int(start_time)
            for img_ts, img_name in existing_images:
                rel_time = img_ts - start_ts
                if rel_time >= 0:
                    final_screenshots.append((rel_time, img_name))
        except ValueError:
             final_screenshots = existing_images
    else:
        final_screenshots = existing_images

    # Transcribir
    print(f"Iniciando transcripción ({'SNAPSHOT' if is_snapshot else 'FINAL'}) para: {filepath}")
    
    # Output file name: transcripcion.md (default)
    # If using snapshot, we still update the main transcription because the input audio is "Start -> Now"
    transcribe_audio(filepath, screenshots=final_screenshots, output_folder=session_folder)
    
    return session_id, session_folder

@app.route('/api/snapshot_analyze', methods=['POST'])
def snapshot_analyze():
    try:
        session_id, session_folder = process_audio_upload(request, is_snapshot=True)
        
        # Leer la transcripción generada
        transcript_path = os.path.join(session_folder, 'transcripcion.md')
        if not os.path.exists(transcript_path):
            return jsonify({'error': 'Transcription failed to generate'}), 500
            
        with open(transcript_path, 'r', encoding='utf-8') as f:
            markdown_content = f.read()
            
        # Recolectar imágenes para análisis multimodal
        images = get_session_images(session_folder, max_images=8)
        if images:
            print(f"[Análisis Multimodal] Procesando {len(images)} imágenes")
        
        # Generar Resumen IA con imágenes
        summary = generate_session_summary(markdown_content, images=images)
        
        # Guardar Resumen
        timestamp_str = time.strftime("%H%M%S")
        summary_filename = f"analisis_avance_{timestamp_str}.md"
        summary_path = os.path.join(session_folder, summary_filename)
        
        try:
             with open(summary_path, 'w', encoding='utf-8') as f:
                 f.write(f"# Análisis de Avance ({timestamp_str})\n\n")
                 f.write(summary) #type: ignore
             print(f"Resumen guardado en: {summary_path}")
        except Exception as e:
            print(f"Error saving summary: {e}")

        return jsonify({
            'message': 'Analysis complete',
            'session_id': session_id,
            'summary': summary,
            'full_text': markdown_content
        })
        
    except Exception as e:
        print(f"Error in snapshot analysis: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/upload', methods=['POST'])
def upload_audio():
    try:
        session_id, session_folder = process_audio_upload(request, is_snapshot=False)
        return jsonify({
            'message': 'Procesamiento completado', 
            'session_id': session_id,
            'path': session_folder
        }), 200
    except Exception as e:
        print(f"Error en upload: {e}")
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)
