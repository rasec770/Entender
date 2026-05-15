import os
import socket
import threading
import time
from io import BytesIO

from flask import Flask, render_template, request, jsonify, send_file
from werkzeug.serving import make_server
import qrcode  # type: ignore


def _get_local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


class CompanionServer:
    """Minimal Flask server that only powers Companion Mode.

    The desktop app starts an instance per session: the phone scans the QR,
    opens /companion/<session_id> and uploads photos via
    POST /api/session/<session_id>/image. Photos land in `session_folder`
    so the desktop recorder can pick them up at stop-time.
    """

    def __init__(self, port: int = 5000):
        self.port = port
        self.session_id: str | None = None
        self.session_folder: str | None = None
        self._server = None
        self._thread: threading.Thread | None = None

        templates_dir = os.path.join(os.path.dirname(__file__), "templates")
        self.app = Flask(__name__, template_folder=templates_dir)
        self._register_routes()

    def _register_routes(self):
        app = self.app

        @app.route("/companion/<session_id>")
        def companion_ui(session_id):
            return render_template("companion.html", session_id=session_id)

        @app.route("/qr/<path:url>")
        def generate_qr(url):
            qr = qrcode.QRCode(version=1, box_size=10, border=4)
            qr.add_data(url)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            buf = BytesIO()
            img.save(buf, "PNG")
            buf.seek(0)
            return send_file(buf, mimetype="image/png")

        @app.route("/api/session/<session_id>/image", methods=["POST"])
        def upload_image(session_id):
            if session_id != self.session_id:
                print(f"[Companion] POST con session_id INVALIDO. "
                      f"Recibido='{session_id}' Esperado='{self.session_id}'")
                return jsonify({"error": "invalid session"}), 404
            if not self.session_folder:
                print("[Companion] POST sin session_folder bindeada")
                return jsonify({"error": "no folder"}), 400
            if "image" not in request.files:
                return jsonify({"error": "no image"}), 400

            file = request.files["image"]
            timestamp = request.form.get("timestamp", str(int(time.time() * 1000)))
            os.makedirs(self.session_folder, exist_ok=True)
            filename = f"capture_{timestamp}.jpg"
            file.save(os.path.join(self.session_folder, filename))
            print(f"[Companion] Imagen recibida -> {self.session_folder}/{filename}")
            return jsonify({"message": "OK", "file": filename}), 200

    def bind_session(self, session_id: str, session_folder: str) -> str:
        """Associate the running server with a recording session.

        Returns the URL the phone should open (suitable for QR encoding).
        """
        self.session_id = session_id
        self.session_folder = session_folder
        os.makedirs(session_folder, exist_ok=True)
        return f"http://{_get_local_ip()}:{self.port}/companion/{session_id}"

    def qr_image_bytes(self, url: str) -> bytes:
        qr = qrcode.QRCode(version=1, box_size=10, border=4)
        qr.add_data(url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buf = BytesIO()
        img.save(buf, "PNG")
        return buf.getvalue()

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._server = make_server("0.0.0.0", self.port, self.app, threaded=True)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        print(f"[Companion] Servidor iniciado en http://{_get_local_ip()}:{self.port}")

    def stop(self):
        if self._server:
            self._server.shutdown()
            self._server = None
        self._thread = None
