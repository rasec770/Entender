import sys
import os
import socket

# Asegurar que el directorio raíz está en el path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from web_app.app import app

def get_local_ip():
    try:
        # Truco para obtener la IP principal (LAN)
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

if __name__ == "__main__":
    local_ip = get_local_ip()
    port = 5000
    print("\n" + "="*50)
    print(f" 🚀 SERVIDOR INICIADO")
    print(f" 💻 Acceso Local:   http://127.0.0.1:{port}")
    print(f" 📱 Acceso Red:     http://{local_ip}:{port}")
    print("="*50 + "\n")
    
    # Host 0.0.0.0 permite conexiones externas
    app.run(host='0.0.0.0', debug=True, port=port)
