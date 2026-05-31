import io
import os
import secrets
import threading
import time
import datetime
import array

import customtkinter as ctk #type: ignore
import pyaudiowpatch as pyaudio #type: ignore
from PIL import ImageGrab, Image, ImageTk

from .widgets import AudioVisualizer, StatusIndicator, DeviceSelector, SessionList, WaveformVisualizer, CopilotPanel, BottomPanel
from ..audio.devices import list_audio_devices
from ..audio.recorder import record_dual_audio, get_folder_name, test_microphone, test_dual_channels
from ..audio.processor import combine_frames
from ..audio.streaming_helper import SingleStreamConverter
from ..transcription.transcriber import transcribe_audio
from ..config.settings import CHUNK_SIZE, MIC_GAIN
from ..companion.server import CompanionServer
from ..copilot import CopilotAnalyzer, CopilotCoordinator, StreamingTranscriber, MeetingState, CostTracker, CopilotChat, logbus


class EntenderGUI(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.setup_window()
        self.setup_theme()
        self.recording = False
        self.recording_thread = None
        self.frames = []
        self.screenshots_log = []
        self.screenshot_counter = 1
        self.start_time = None
        self.streams = []
        self.current_mic_level = 0
        self.companion_server: CompanionServer | None = None
        self.companion_url: str | None = None
        self.companion_session_id: str | None = None
        self.companion_known_files: set[str] = set()
        self._companion_qr_image = None
        self._companion_poll_scheduled = False
        # Folder temporal donde aterrizan fotos del movil cuando el companion
        # se activa SIN grabacion. Al iniciar grabacion se rescatan de ahi y
        # se limpia. Si el companion se activa CON grabacion ya en curso,
        # queda en None (no hay nada pre-sesion que rescatar).
        self.companion_tmp_folder: str | None = None
        self.preview_active = False
        self.preview_streams = []
        self.preview_thread = None
        # Copiloto
        self.copilot_enabled = False
        self.copilot_coordinator: CopilotCoordinator | None = None
        # Dos pistas paralelas: mic = "Yo", loopback de sistema = "Otros".
        # Asi cada transcriber recibe una sola voz y el etiquetado es 100%
        # confiable sin pagar diarizacion server-side.
        self.copilot_mic_transcriber: StreamingTranscriber | None = None
        self.copilot_sys_transcriber: StreamingTranscriber | None = None
        self.copilot_analyzer: CopilotAnalyzer | None = None
        self.copilot_chat: CopilotChat | None = None
        self.mic_converter: SingleStreamConverter | None = None
        self.sys_converter: SingleStreamConverter | None = None
        self.cost_tracker: CostTracker | None = None
        self.recent_images_for_chat: list[str] = []
        self.create_widgets()
        self.load_sessions()
        self.bind_keyboard_shortcuts()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
    
    def setup_window(self):
        self.title("ENTENDER - Sistema de Grabación")
        self.geometry("1500x850")
        self.minsize(1200, 750)
    
    def setup_theme(self):
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")
    
    def create_widgets(self):
        self.create_sidebar()
        self.create_main_content()
    
    def create_sidebar(self):
        self.sidebar = ctk.CTkFrame(self, width=260, fg_color="#111315", corner_radius=0)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        title_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        title_frame.pack(pady=(22, 10), padx=18, fill="x")

        brand_row = ctk.CTkFrame(title_frame, fg_color="transparent")
        brand_row.pack(fill="x")

        ctk.CTkLabel(
            brand_row,
            text="ENTENDER",
            font=("Roboto", 22, "bold"),
            text_color="#f7f7f7",
        ).pack(side="left", anchor="w")
        ctk.CTkLabel(
            title_frame,
            text="Sistema de Grabación",
            font=("Arial", 10),
            text_color="#7a828a",
        ).pack(anchor="w", pady=(2, 0))

        self.status_indicator = StatusIndicator(self.sidebar)
        self.status_indicator.pack(pady=(0, 18), fill="x", padx=18)

        self._sidebar_section_label("ENTRADA DE AUDIO")

        mic_box = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        mic_box.pack(fill="x", padx=18, pady=(0, 8))
        self.mic_selector = DeviceSelector(
            mic_box, device_type="input", on_change=self.on_device_change
        )
        self.mic_selector.pack(fill="x")

        self.audio_visualizer = AudioVisualizer(self.sidebar, width=224, height=50)
        self.audio_visualizer.pack(padx=18, pady=(0, 18), fill="x")

        self._sidebar_section_label("GRABACIÓN")

        controls = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        controls.pack(fill="x", padx=18, pady=(0, 8))

        self.start_btn = ctk.CTkButton(
            controls,
            text="▶ Iniciar grabación",
            font=("Arial", 13, "bold"),
            fg_color="#1fa858",
            hover_color="#27b967",
            text_color="#f8fafc",
            height=40,
            corner_radius=7,
            command=self.start_recording,
        )
        self.start_btn.pack(pady=(0, 8), fill="x")

        secondary_controls = ctk.CTkFrame(controls, fg_color="transparent")
        secondary_controls.pack(fill="x")
        secondary_controls.grid_columnconfigure(0, weight=1, uniform="recording_controls")
        secondary_controls.grid_columnconfigure(1, weight=1, uniform="recording_controls")

        self.stop_btn = ctk.CTkButton(
            secondary_controls,
            text="■ Detener",
            font=("Arial", 11, "bold"),
            fg_color="#1a1d20",
            hover_color="#2a1f20",
            border_width=1,
            border_color="#30363d",
            text_color="#9aa4ad",
            text_color_disabled="#5f6670",
            height=32,
            corner_radius=7,
            command=self.stop_recording,
            state="disabled",
        )
        self.stop_btn.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self.screenshot_btn = ctk.CTkButton(
            secondary_controls,
            text="Captura (P)",
            font=("Arial", 11),
            fg_color="#1a1d20",
            hover_color="#252b31",
            border_width=1,
            border_color="#30363d",
            text_color="#9aa4ad",
            text_color_disabled="#5f6670",
            height=32,
            corner_radius=7,
            command=self.take_screenshot,
            state="disabled",
        )
        self.screenshot_btn.grid(row=0, column=1, sticky="ew")

        self._sidebar_section_label("MODOS")

        modes = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        modes.pack(fill="x", padx=18, pady=(0, 6))

        self.copilot_btn = ctk.CTkButton(
            modes,
            text="○ Copiloto",
            font=("Arial", 12, "bold"),
            fg_color="#181b1e",
            hover_color="#20262b",
            border_width=1,
            border_color="#2b3137",
            text_color="#d7dde4",
            height=36,
            corner_radius=7,
            anchor="w",
            command=self.toggle_copilot,
        )
        self.copilot_btn.pack(fill="x", pady=(0, 6))

        self.companion_btn = ctk.CTkButton(
            modes,
            text="○ Modo compañero",
            font=("Arial", 12, "bold"),
            fg_color="#181b1e",
            hover_color="#20262b",
            border_width=1,
            border_color="#2b3137",
            text_color="#d7dde4",
            height=36,
            corner_radius=7,
            anchor="w",
            command=self.toggle_companion_mode,
        )
        self.companion_btn.pack(fill="x")

        footer = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        footer.pack(side="bottom", fill="x", padx=18, pady=16)

        ctk.CTkLabel(
            footer,
            text="HERRAMIENTAS",
            font=("Arial", 10, "bold"),
            text_color="#5f6872",
            anchor="w",
        ).pack(fill="x", pady=(0, 6))

        self.refresh_btn = ctk.CTkButton(
            footer,
            text="Actualizar dispositivos",
            fg_color="transparent",
            border_width=1,
            border_color="#2b3137",
            text_color="#8b949e",
            hover_color="#1b1f23",
            height=30,
            corner_radius=7,
            font=("Arial", 10),
            command=self.refresh_devices,
        )
        self.refresh_btn.pack(pady=(0, 4), fill="x")

        self.analyze_btn = ctk.CTkButton(
            footer,
            text="Re-analizar Sesión",
            fg_color="transparent",
            border_width=1,
            border_color="#2b3137",
            text_color="#8b949e",
            hover_color="#1b1f23",
            height=30,
            corner_radius=7,
            font=("Arial", 10),
            command=self.analyze_session,
        )
        self.analyze_btn.pack(fill="x")

        self._set_recording_controls("idle")
        self._refresh_mode_buttons()

    def _sidebar_section_label(self, text: str):
        ctk.CTkLabel(
            self.sidebar,
            text=text,
            font=("Arial", 10, "bold"),
            text_color="#5f6872",
            anchor="w",
        ).pack(fill="x", padx=18, pady=(0, 7))

    def _set_recording_controls(self, state: str):
        if state == "recording":
            self.start_btn.configure(
                text="Grabando...",
                state="disabled",
                fg_color="#1c2a23",
                text_color_disabled="#8fd4ad",
            )
            self.stop_btn.configure(
                state="normal",
                fg_color="#221b1d",
                hover_color="#352124",
                border_color="#6b3036",
                text_color="#fca5a5",
            )
            self.screenshot_btn.configure(
                state="normal",
                fg_color="#1a1d20",
                hover_color="#24303a",
                border_color="#3a4652",
                text_color="#d7dde4",
            )
        elif state == "processing":
            self.start_btn.configure(
                text="Procesando...",
                state="disabled",
                fg_color="#272216",
                text_color_disabled="#f3c96b",
            )
            self.stop_btn.configure(state="disabled", fg_color="#1a1d20", border_color="#30363d")
            self.screenshot_btn.configure(state="disabled", fg_color="#1a1d20", border_color="#30363d")
        else:
            self.start_btn.configure(
                text="▶ Iniciar grabación",
                state="normal",
                fg_color="#1fa858",
                hover_color="#27b967",
                text_color="#f8fafc",
            )
            self.stop_btn.configure(
                state="disabled",
                fg_color="#1a1d20",
                border_color="#30363d",
                text_color="#9aa4ad",
            )
            self.screenshot_btn.configure(
                state="disabled",
                fg_color="#1a1d20",
                border_color="#30363d",
                text_color="#9aa4ad",
            )

    def _refresh_mode_buttons(self):
        self._configure_mode_button(
            self.copilot_btn,
            active=self.copilot_enabled,
            active_text="● Copiloto activo",
            inactive_text="○ Copiloto",
            accent="#2dd4bf",
        )
        self._configure_mode_button(
            self.companion_btn,
            active=self.companion_server is not None,
            active_text="● Compañero activo",
            inactive_text="○ Modo compañero",
            accent="#a78bfa",
        )

    def _configure_mode_button(self, button, active: bool, active_text: str, inactive_text: str, accent: str):
        if active:
            button.configure(
                text=active_text,
                fg_color="#17211f",
                hover_color="#1c2b28",
                border_color=accent,
                text_color="#eefcf8",
            )
        else:
            button.configure(
                text=inactive_text,
                fg_color="#181b1e",
                hover_color="#20262b",
                border_color="#2b3137",
                text_color="#d7dde4",
            )
    
    def create_main_content(self):
        self.main_content = ctk.CTkFrame(self)
        self.main_content.pack(side="right", fill="both", expand=True, padx=10, pady=10)
        
        tabs = ctk.CTkTabview(self.main_content)
        tabs.pack(fill="both", expand=True)
        
        self.tab_recording = tabs.add("Grabación")
        self.tab_companion = tabs.add("Modo Compañero")
        self.tab_sessions = tabs.add("Sesiones")
        self.tab_tests = tabs.add("Pruebas")

        self.create_recording_tab()
        self.create_companion_tab()
        self.create_sessions_tab()
        self.create_tests_tab()
    
    def create_recording_tab(self):
        # Nuevo layout: header compacto (timer + sesion + onda) | copiloto central | logs colapsable abajo
        self.recording_content = ctk.CTkFrame(self.tab_recording, fg_color="transparent")
        self.recording_content.pack(expand=True, fill="both", padx=12, pady=10)

        # --- Header compacto (~95px de alto) ---
        header = ctk.CTkFrame(self.recording_content, fg_color="#1a1a1a", corner_radius=10, height=95)
        header.pack(fill="x", pady=(0, 8))
        header.pack_propagate(False)

        info_col = ctk.CTkFrame(header, fg_color="transparent", width=260)
        info_col.pack(side="left", fill="y", padx=(14, 10))
        info_col.pack_propagate(False)

        self.time_label = ctk.CTkLabel(
            info_col,
            text="00:00:00",
            font=("Consolas", 30, "bold"),
            text_color="#00aa00",
            anchor="w",
        )
        self.time_label.pack(anchor="w", pady=(10, 0))

        self.session_info_label = ctk.CTkLabel(
            info_col,
            text="Listo para grabar",
            font=("Arial", 11),
            text_color="#888888",
            anchor="w",
        )
        self.session_info_label.pack(anchor="w")

        # Contador de capturas (compacto)
        cap_row = ctk.CTkFrame(info_col, fg_color="transparent")
        cap_row.pack(anchor="w", pady=(2, 0))
        ctk.CTkLabel(
            cap_row, text="📸", font=("Arial", 11), text_color="#aaaaaa"
        ).pack(side="left")
        self.screenshot_label = ctk.CTkLabel(
            cap_row, text="0", font=("Arial", 11, "bold"), text_color="#ffffff"
        )
        self.screenshot_label.pack(side="left", padx=4)

        # Onda en vivo + botón preview a la derecha del header
        wave_col = ctk.CTkFrame(header, fg_color="transparent")
        wave_col.pack(side="left", fill="both", expand=True, padx=(0, 10), pady=8)

        wave_top = ctk.CTkFrame(wave_col, fg_color="transparent")
        wave_top.pack(fill="x")
        ctk.CTkLabel(
            wave_top,
            text="🌊 Onda en vivo",
            font=("Arial", 10, "bold"),
            text_color="#666666",
        ).pack(side="left")
        self.preview_btn = ctk.CTkButton(
            wave_top,
            text="▶ Preview",
            width=90,
            height=22,
            fg_color="#2c5282",
            hover_color="#3182ce",
            font=("Arial", 10),
            command=self.toggle_preview,
        )
        self.preview_btn.pack(side="right")

        self.waveform = WaveformVisualizer(wave_col, height=55)
        self.waveform.pack(fill="x", pady=(2, 0))

        # --- Copiloto: panel central, ocupa casi toda la altura restante ---
        self.copilot_panel = CopilotPanel(self.recording_content, on_copy=self._copy_to_clipboard)
        self.copilot_panel.pack(fill="both", expand=True, pady=(0, 6))

        # --- Panel inferior (Chat + Logs) ---
        self.bottom_panel = BottomPanel(
            self.recording_content,
            on_send_chat=self._on_chat_send,
        )
        self.bottom_panel.pack(fill="x")
        for line in logbus.snapshot():
            self.bottom_panel.append_log(line)
        logbus.subscribe(lambda line: self.after(0, self.bottom_panel.append_log, line)) #type: ignore
    
    def create_companion_tab(self):
        wrapper = ctk.CTkFrame(self.tab_companion, fg_color="transparent")
        wrapper.pack(expand=True, fill="both", padx=40, pady=20)

        ctk.CTkLabel(
            wrapper,
            text="📱 Modo Compañero",
            font=("Arial", 22, "bold"),
        ).pack(pady=(10, 5))

        ctk.CTkLabel(
            wrapper,
            text="Inicia el servidor, escanea el QR con tu celular en la misma red WiFi\n"
                 "y úsalo como cámara auxiliar durante la grabación.",
            font=("Arial", 12),
            text_color="#aaaaaa",
            justify="center"
        ).pack(pady=(0, 20))

        self.companion_status_label = ctk.CTkLabel(
            wrapper,
            text="🔴 Servidor inactivo",
            font=("Arial", 14, "bold"),
            text_color="#aa3333",
        )
        self.companion_status_label.pack(pady=10)

        self.companion_qr_frame = ctk.CTkFrame(wrapper, fg_color="#1a1a1a", corner_radius=12)
        self.companion_qr_frame.pack(pady=15)

        self.companion_qr_label = ctk.CTkLabel(
            self.companion_qr_frame,
            text="(QR aparecerá aquí al activar)",
            text_color="#666666",
            width=260,
            height=260,
        )
        self.companion_qr_label.pack(padx=20, pady=20)

        self.companion_url_label = ctk.CTkLabel(
            wrapper,
            text="",
            font=("Consolas", 11),
            text_color="#88aaff",
        )
        self.companion_url_label.pack(pady=5)

        self.companion_count_label = ctk.CTkLabel(
            wrapper,
            text="📸 Fotos recibidas del móvil: 0",
            font=("Arial", 12),
            text_color="#aaaaaa",
        )
        self.companion_count_label.pack(pady=5)

    def create_sessions_tab(self):
        header = ctk.CTkFrame(self.tab_sessions, fg_color="transparent")
        header.pack(fill="x", padx=10, pady=(10, 0))

        ctk.CTkLabel(
            header,
            text="📁 Sesiones grabadas",
            font=("Arial", 16, "bold")
        ).pack(side="left")

        ctk.CTkButton(
            header,
            text="🔄 Refrescar",
            width=100,
            height=28,
            fg_color="#444444",
            hover_color="#555555",
            command=self.load_sessions
        ).pack(side="right")

        self.session_list = SessionList(
            self.tab_sessions,
            on_select=self.on_session_select,
            on_delete=self.on_session_delete
        )
        self.session_list.pack(fill="both", expand=True, padx=10, pady=10)
    
    def create_tests_tab(self):
        tests_frame = ctk.CTkScrollableFrame(self.tab_tests, label_text="Pruebas de Dispositivos")
        tests_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        mic_test_frame = ctk.CTkFrame(tests_frame, fg_color="transparent")
        mic_test_frame.pack(fill="x", pady=10)
        
        mic_test_title = ctk.CTkLabel(
            mic_test_frame,
            text="🎤 Prueba de Micrófono",
            font=("Arial", 14, "bold"),
            anchor="w"
        )
        mic_test_title.pack(fill="x", pady=(0, 5))
        
        mic_test_desc = ctk.CTkLabel(
            mic_test_frame,
            text="Graba 3 segundos del micrófono seleccionado y muestra el nivel de audio",
            font=("Arial", 11),
            text_color="#888888",
            anchor="w"
        )
        mic_test_desc.pack(fill="x", pady=(0, 10))
        
        mic_test_btn = ctk.CTkButton(
            mic_test_frame,
            text="▶ Iniciar Prueba de Micrófono",
            fg_color="#0066aa",
            hover_color="#0088cc",
            height=40,
            command=self.test_microphone
        )
        mic_test_btn.pack(fill="x", pady=5)
        
        self.mic_test_result = ctk.CTkLabel(
            mic_test_frame,
            text="",
            font=("Arial", 11),
            text_color="#888888",
            anchor="w"
        )
        self.mic_test_result.pack(fill="x", pady=5)
        
        dual_test_frame = ctk.CTkFrame(tests_frame, fg_color="transparent")
        dual_test_frame.pack(fill="x", pady=10)
        
        dual_test_title = ctk.CTkLabel(
            dual_test_frame,
            text="🎧 Prueba de Audio Dual (Sistema + Micrófono)",
            font=("Arial", 14, "bold"),
            anchor="w"
        )
        dual_test_title.pack(fill="x", pady=(0, 5))
        
        dual_test_desc = ctk.CTkLabel(
            dual_test_frame,
            text="Graba 5 segundos de audio del sistema y del micrófono simultáneamente",
            font=("Arial", 11),
            text_color="#888888",
            anchor="w"
        )
        dual_test_desc.pack(fill="x", pady=(0, 10))
        
        dual_test_btn = ctk.CTkButton(
            dual_test_frame,
            text="▶ Iniciar Prueba Dual",
            fg_color="#aa6600",
            hover_color="#cc8822",
            height=40,
            command=self.test_dual_channels
        )
        dual_test_btn.pack(fill="x", pady=5)
        
        self.dual_test_result = ctk.CTkLabel(
            dual_test_frame,
            text="",
            font=("Arial", 11),
            text_color="#888888",
            anchor="w"
        )
        self.dual_test_result.pack(fill="x", pady=5)
        
        screenshot_test_frame = ctk.CTkFrame(tests_frame, fg_color="transparent")
        screenshot_test_frame.pack(fill="x", pady=10)
        
        screenshot_test_title = ctk.CTkLabel(
            screenshot_test_frame,
            text="📸 Prueba de Captura de Pantalla",
            font=("Arial", 14, "bold"),
            anchor="w"
        )
        screenshot_test_title.pack(fill="x", pady=(0, 5))
        
        screenshot_test_desc = ctk.CTkLabel(
            screenshot_test_frame,
            text="Realiza una captura de pantalla y la guarda como prueba_screenshot.png",
            font=("Arial", 11),
            text_color="#888888",
            anchor="w"
        )
        screenshot_test_desc.pack(fill="x", pady=(0, 10))
        
        screenshot_test_btn = ctk.CTkButton(
            screenshot_test_frame,
            text="📸 Realizar Captura de Prueba",
            fg_color="#00aa66",
            hover_color="#00cc88",
            height=40,
            command=self.test_screenshot
        )
        screenshot_test_btn.pack(fill="x", pady=5)
        
        self.screenshot_test_result = ctk.CTkLabel(
            screenshot_test_frame,
            text="",
            font=("Arial", 11),
            text_color="#888888",
            anchor="w"
        )
        self.screenshot_test_result.pack(fill="x", pady=5)
        
        devices_info_frame = ctk.CTkFrame(tests_frame, fg_color="transparent")
        devices_info_frame.pack(fill="x", pady=10)
        
        devices_info_title = ctk.CTkLabel(
            devices_info_frame,
            text="📋 Información de Dispositivos",
            font=("Arial", 14, "bold"),
            anchor="w"
        )
        devices_info_title.pack(fill="x", pady=(0, 5))
        
        devices_info_btn = ctk.CTkButton(
            devices_info_frame,
            text="🔄 Listar Dispositivos de Audio",
            fg_color="#666666",
            hover_color="#888888",
            height=40,
            command=self.show_audio_devices
        )
        devices_info_btn.pack(fill="x", pady=5)
    
    def load_devices(self):
        with pyaudio.PyAudio() as p:
            wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
            input_devices = []
            
            for i in range(p.get_device_count()):
                dev = p.get_device_info_by_index(i)
                if dev['maxInputChannels'] > 0:
                    input_devices.append(dev)
            
            self.mic_selector.set_devices(input_devices)
    
    def refresh_devices(self):
        self.load_devices()
    
    def on_device_change(self, device, refresh=False):
        if refresh:
            self.load_devices()
    
    def load_sessions(self):
        sessions = []
        uploads_dir = "uploads"
        if os.path.isdir(uploads_dir):
            for item in os.listdir(uploads_dir):
                full = os.path.join(uploads_dir, item)
                if not os.path.isdir(full):
                    continue
                mtime = os.path.getmtime(full)
                time_str = datetime.datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M:%S")
                sessions.append({
                    'name': item,
                    'path': os.path.abspath(full),
                    'time': time_str,
                    'mtime': mtime
                })

        sessions.sort(key=lambda x: x['mtime'], reverse=True)
        self.session_list.set_sessions(sessions)
    
    def start_recording(self):
        # Stop preview first so it releases the audio streams
        if self.preview_active:
            self._stop_preview()
            if self.preview_thread:
                self.preview_thread.join(timeout=2)

        self.recording = True
        self.frames = []
        self.screenshots_log = []
        self.screenshot_counter = 1
        self.start_time = time.time()
        self.waveform.clear()
        
        self.folder = get_folder_name()
        self.selected_mic = self.mic_selector.get_selected_device()
        
        self.status_indicator.set_status("recording")
        self._set_recording_controls("recording")
        
        self.session_info_label.configure(text=f"Sesión Activa: {os.path.basename(self.folder)}")
        self.screenshot_label.configure(text="0")
        self.update_time_label()
        
        # If Companion Mode is on, point its target folder at the recording's
        # folder WITHOUT changing the session_id (the phone already has the QR
        # cached and would otherwise hit 404 on POSTs).
        if self.companion_server and self.companion_session_id:
            self.companion_known_files.clear()
            try:
                self.companion_server.session_folder = self.folder
                os.makedirs(self.folder, exist_ok=True)
                logbus.log(
                    f"[Companion] Carpeta destino actualizada -> {self.folder} "
                    f"(session_id sin cambios: {self.companion_session_id})"
                )
                # Rescatar fotos que el movil haya subido al tmp_folder antes
                # de empezar a grabar; se importan al folder de la sesion
                # actual con elapsed_ms=0 (cerca del inicio). OJO: usamos
                # `companion_tmp_folder` (no el `session_folder` previo) para
                # no migrar accidentalmente fotos que pertenecen a la sesion
                # anterior cuando el usuario graba dos veces seguidas.
                tmp = self.companion_tmp_folder
                if (
                    tmp
                    and tmp != self.folder
                    and os.path.isdir(tmp)
                ):
                    self._import_pending_companion_photos(tmp)
                self.companion_tmp_folder = None
            except Exception as e:
                print(f"Error actualizando carpeta companion: {e}")
            self._schedule_companion_poll()

        if self.copilot_enabled:
            self._start_copilot_pipeline()

        self.recording_thread = threading.Thread(target=self.recording_loop, daemon=True)
        self.recording_thread.start()
        self.update_gui_visuals()

    def update_gui_visuals(self):
        if self.recording:
            self.audio_visualizer.update_level(self.current_mic_level)
            self.waveform.redraw()
            self.update_time_label_only()
            self.after(50, self.update_gui_visuals)

    def update_time_label_only(self):
        if self.start_time:
            elapsed = time.time() - self.start_time
            hours = int(elapsed // 3600)
            minutes = int((elapsed % 3600) // 60)
            seconds = int(elapsed % 60)
            self.time_label.configure(text=f"Tiempo: {hours:02d}:{minutes:02d}:{seconds:02d}")
    
    def recording_loop(self):
        with pyaudio.PyAudio() as p:
            wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
            
            system_dev = p.get_device_info_by_index(wasapi_info["defaultOutputDevice"])
            if not system_dev["isLoopbackDevice"]:
                for lb in p.get_loopback_device_info_generator():
                    if system_dev["name"] in lb["name"]: 
                        system_dev = lb
                        break
            
            if self.selected_mic:
                mic_dev = self.selected_mic
            else:
                mic_dev = p.get_device_info_by_index(wasapi_info["defaultInputDevice"])
            
            RATE = int(system_dev['defaultSampleRate'])
            system_channels = int(system_dev["maxInputChannels"])
            mic_channels = int(mic_dev["maxInputChannels"])
            
            self.RATE = RATE
            
            system_stream = p.open(format=pyaudio.paInt16, 
                                   channels=system_channels, 
                                   rate=RATE, 
                                   input=True, 
                                   input_device_index=system_dev["index"], 
                                   frames_per_buffer=CHUNK_SIZE)
            
            mic_stream = p.open(format=pyaudio.paInt16, 
                               channels=mic_channels, 
                               rate=RATE, 
                               input=True, 
                               input_device_index=mic_dev["index"], 
                               frames_per_buffer=CHUNK_SIZE)
            
            self.streams = [system_stream, mic_stream]
            # Guardar params para que el copiloto pueda crear su converter
            # incluso si se activa a mitad de grabación
            self._stream_system_channels = system_channels
            self._stream_mic_channels = mic_channels

            if self.copilot_enabled and (
                self.copilot_mic_transcriber or self.copilot_sys_transcriber
            ):
                self.mic_converter = SingleStreamConverter(RATE, mic_channels)
                self.sys_converter = SingleStreamConverter(RATE, system_channels)

            while self.recording:
                try:
                    system_data = system_stream.read(CHUNK_SIZE, exception_on_overflow=False)
                    mic_data = mic_stream.read(CHUNK_SIZE, exception_on_overflow=False)

                    combined_frame = combine_frames(system_data, mic_data, system_channels, mic_channels)
                    self.frames.append(combined_frame)

                    # Tap para el copiloto: crear converters on-demand si se
                    # activa en caliente, luego enviar cada pista por su propio
                    # WS (Yo = mic, Otros = loopback de sistema).
                    has_any_t = bool(
                        self.copilot_mic_transcriber or self.copilot_sys_transcriber
                    )
                    if has_any_t and not self.mic_converter:
                        self.mic_converter = SingleStreamConverter(RATE, mic_channels)
                        self.sys_converter = SingleStreamConverter(RATE, system_channels)
                        logbus.log("[Copilot] Converters mic+sys creados en caliente")
                    if self.mic_converter and self.copilot_mic_transcriber:
                        try:
                            mic16k = self.mic_converter.convert(mic_data)
                            if mic16k:
                                self.copilot_mic_transcriber.feed(mic16k)
                        except Exception as e:
                            logbus.log(f"[Copilot] tap mic fallo: {e}")
                    if self.sys_converter and self.copilot_sys_transcriber:
                        try:
                            sys16k = self.sys_converter.convert(system_data)
                            if sys16k:
                                self.copilot_sys_transcriber.feed(sys16k)
                        except Exception as e:
                            logbus.log(f"[Copilot] tap sys fallo: {e}")

                    # Calcular nivel y alimentar waveforms (sin tocar UI desde este hilo)
                    mic_samples = array.array('h', mic_data)
                    sys_samples = array.array('h', system_data)
                    if mic_samples:
                        self.current_mic_level = sum(abs(sample) for sample in mic_samples) / len(mic_samples)
                        # Take first channel only for waveform clarity
                        self.waveform.push_samples("mic", mic_samples[::max(1, mic_channels)])
                    if sys_samples:
                        self.waveform.push_samples("system", sys_samples[::max(1, system_channels)])

                except Exception as e:
                    print(f"Error leyendo streams: {e}")
                    break
            
            system_stream.stop_stream()
            system_stream.close()
            mic_stream.stop_stream()
            mic_stream.close()
    
    def stop_recording(self):
        self.recording = False
        
        if self.recording_thread:
            self.recording_thread.join(timeout=5)
        
        self.status_indicator.set_status("processing")
        self._set_recording_controls("processing")
        
        self.save_recording()
    
    def save_recording(self):
        self.status_indicator.set_status("processing")
        self.update_idletasks() # Ensure UI updates before blocking (though we are moving to thread)
        
        threading.Thread(target=self._save_and_transcribe_thread, daemon=True).start()
    
    def _save_and_transcribe_thread(self):
        import wave
        import json

        try:
            final_audio_path = os.path.join(self.folder, "audio_total.wav")
            with wave.open(final_audio_path, 'wb') as wf:
                wf.setnchannels(2)
                wf.setsampwidth(pyaudio.PyAudio().get_sample_size(pyaudio.paInt16))
                wf.setframerate(self.RATE)
                wf.writeframes(b''.join(self.frames))

            # Detener pipeline del copiloto y persistir estado/resumen final
            copilot_state = None
            copilot_transcript = ""
            if self.copilot_coordinator:
                try:
                    copilot_state = self.copilot_coordinator.state
                    copilot_transcript = self.copilot_coordinator.get_full_transcript()
                    self.copilot_coordinator.stop(run_final_analysis=True)
                except Exception as e:
                    print(f"[Copilot] error al detener pipeline: {e}")
                # transcribers se cierran en _stop_copilot_pipeline
                for t in (self.copilot_mic_transcriber, self.copilot_sys_transcriber):
                    if t:
                        try:
                            t.stop()
                        except Exception:
                            pass
                self.copilot_coordinator = None
                self.copilot_mic_transcriber = None
                self.copilot_sys_transcriber = None
                self.mic_converter = None
                self.sys_converter = None

            if copilot_state and copilot_state.total_analyses > 0:
                try:
                    with open(os.path.join(self.folder, "copilot_state.json"), "w", encoding="utf-8") as f:
                        f.write(copilot_state.to_json())
                    if copilot_transcript:
                        with open(os.path.join(self.folder, "copilot_transcripcion_vivo.txt"), "w", encoding="utf-8") as f:
                            f.write(copilot_transcript)
                except Exception as e:
                    print(f"[Copilot] no se pudo persistir estado: {e}")

                if self.copilot_analyzer:
                    try:
                        print("\n🤖 Generando acta final del copiloto...")
                        acta = self.copilot_analyzer.final_summary(copilot_state, copilot_transcript)
                        with open(os.path.join(self.folder, "copilot_resumen.md"), "w", encoding="utf-8") as f:
                            f.write(acta)
                    except Exception as e:
                        print(f"[Copilot] resumen final fallo: {e}")

                # Persistir chat
                if self.copilot_chat and self.copilot_chat.history:
                    try:
                        with open(os.path.join(self.folder, "copilot_chat.md"), "w", encoding="utf-8") as f:
                            f.write(self.copilot_chat.dump_markdown())
                        logbus.log(f"[Copilot] Chat guardado ({len(self.copilot_chat.history)} mensajes)")
                    except Exception as e:
                        logbus.log(f"[Copilot] no se pudo persistir chat: {e}")

                # Persistir costos
                if self.cost_tracker:
                    try:
                        breakdown = self.cost_tracker.breakdown
                        cost_path = os.path.join(self.folder, "copilot_costos.json")
                        with open(cost_path, "w", encoding="utf-8") as f:
                            json.dump(breakdown.to_dict(), f, ensure_ascii=False, indent=2)
                        logbus.log(
                            f"[Copilot] Costo total: ${breakdown.total_usd:.4f} "
                            f"(streaming ${breakdown.streaming_usd:.4f}, "
                            f"haiku ${breakdown.haiku_usd:.4f}, "
                            f"sonnet ${breakdown.sonnet_usd:.4f})"
                        )
                    except Exception as e:
                        logbus.log(f"[Copilot] no se pudo persistir costos: {e}")

            print(f"\n🤖 Generando transcripción FINAL de la sesión completa...")
            transcribe_audio(final_audio_path, self.screenshots_log, output_folder=self.folder)

            # Schedule UI update on main thread
            self.after(0, self._on_transcription_complete)

        except Exception as e:
            print(f"Error saving/transcribing: {e}")
            self.after(0, lambda: self.status_indicator.set_status("idle")) # Or error status
            # Re-enable buttons if error
            self.after(0, self._enable_buttons)

    def _on_transcription_complete(self):
        self.status_indicator.set_status("ready")
        self._enable_buttons()
        self.load_sessions()
        
    def _enable_buttons(self):
        self._set_recording_controls("idle")
    
    def take_screenshot(self):
        if not self.recording:
            return
        
        try:
            elapsed_ms = int((len(self.frames) * CHUNK_SIZE / self.RATE) * 1000)
            ss_filename = f"captura_{self.screenshot_counter}_{datetime.datetime.now().strftime('%H%M%S')}.png"
            ss_path = os.path.join(self.folder, ss_filename)
            
            # Minimizar la ventana temporalmente para capturar lo que está detrás
            self.iconify()
            self.update()
            time.sleep(0.15)  # Esperar a que Windows actualice la pantalla
            
            # Capturar toda la pantalla
            ImageGrab.grab(all_screens=True).save(ss_path)
            
            # Restaurar la ventana
            self.deiconify()
            self.update()
            
            self.screenshots_log.append((elapsed_ms, ss_filename))
            self.screenshot_counter += 1
            
            self.screenshot_label.configure(text=str(self.screenshot_counter - 1))
            print(f"\n[P] Captura {self.screenshot_counter - 1} guardada ({elapsed_ms/1000:.1f}s)")

            # Pasar la captura al Copiloto si esta activo
            if self.copilot_coordinator:
                self.copilot_coordinator.add_image(ss_path)
                self.recent_images_for_chat.append(ss_path)
                self.recent_images_for_chat = self.recent_images_for_chat[-5:]
        except Exception as e:
            print(f"\nError en captura: {e}")
            # Asegurar que la ventana se restaure en caso de error
            self.deiconify()
    
    def update_time_label(self):
        # Mantenido por compatibilidad pero la lógica real ahora está en update_gui_visuals
        pass
    
    def on_session_select(self, session):
        path = session.get('path')
        if not path or not os.path.isdir(path):
            print(f"Carpeta no encontrada: {path}")
            return
        try:
            os.startfile(path)
        except Exception as e:
            print(f"Error abriendo carpeta: {e}")

    def on_session_delete(self, session):
        from tkinter import messagebox
        import shutil

        path = session.get('path')
        if not path or not os.path.isdir(path):
            print(f"Carpeta no encontrada: {path}")
            return

        confirm = messagebox.askyesno(
            "Eliminar sesión",
            f"¿Eliminar permanentemente la sesión:\n\n  {session['name']}\n\n"
            f"Esta acción no se puede deshacer.",
            icon="warning"
        )
        if not confirm:
            return

        try:
            shutil.rmtree(path)
            print(f"Sesión eliminada: {path}")
            self.load_sessions()
        except Exception as e:
            print(f"Error eliminando sesión: {e}")
            messagebox.showerror("Error al eliminar", f"No se pudo eliminar la carpeta:\n\n{e}")
    
    def analyze_session(self):
        print("Funcionalidad de análisis: pendiente de implementar")
    
    def test_microphone(self):
        self.mic_test_result.configure(text="Prueba en progreso...", text_color="#ffaa00")
        self.update()
        
        self.test_thread = threading.Thread(target=self._test_microphone_thread, daemon=True)
        self.test_thread.start()
    
    def _test_microphone_thread(self):
        import wave
        import array
        
        with pyaudio.PyAudio() as p:
            try:
                selected_mic = self.mic_selector.get_selected_device()
                if not selected_mic:
                    wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
                    mic_dev = p.get_device_info_by_index(wasapi_info["defaultInputDevice"])
                else:
                    mic_dev = selected_mic
                
                self.mic_test_result.configure(
                    text=f"Dispositivo: {mic_dev['name']}\nHabla al micrófono durante 3 segundos...",
                    text_color="#ffaa00"
                )
                self.update()
                
                mic_channels = int(mic_dev['maxInputChannels'])
                stream = p.open(format=pyaudio.paInt16,
                               channels=mic_channels,
                               rate=int(mic_dev['defaultSampleRate']),
                               input=True,
                               input_device_index=mic_dev['index'],
                               frames_per_buffer=CHUNK_SIZE)
                
                frames = []
                max_volume = 0
                start_time = time.time()
                
                while time.time() - start_time < 3:
                    data = stream.read(CHUNK_SIZE, exception_on_overflow=False)
                    samples = array.array('h', data)
                    
                    # Aplicar ganancia
                    for i in range(len(samples)):
                        val = int(samples[i] * MIC_GAIN)
                        if val > 32767: val = 32767
                        elif val < -32768: val = -32768
                        samples[i] = val
                        
                    frames.append(samples.tobytes())
                    
                    # Calcular volumen promedio entre todos los canales
                    if len(samples) > 0:
                        volume = sum(abs(sample) for sample in samples) / len(samples)
                        max_volume = max(max_volume, volume)
                        self.current_mic_level = volume # Actualizar para visualizador circular
                
                stream.stop_stream()
                stream.close()
                
                test_path = "test_microfono.wav"
                with wave.open(test_path, 'wb') as wf:
                    wf.setnchannels(mic_channels)
                    wf.setsampwidth(pyaudio.PyAudio().get_sample_size(pyaudio.paInt16))
                    wf.setframerate(int(mic_dev['defaultSampleRate']))
                    wf.writeframes(b''.join(frames))
                
                if max_volume > 100:
                    result_text = f"✅ Prueba completada\n" \
                                  f"Volumen máximo: {max_volume:.0f}\n" \
                                  f"Archivo guardado: {test_path}\n" \
                                  f"Reproduce el archivo para verificar"
                    result_color = "#00aa00"
                else:
                    result_text = f"❌ Prueba completada\n" \
                                  f"Volumen máximo: {max_volume:.0f}\n" \
                                  f"No se detectó audio del micrófono"
                    result_color = "#aa0000"
                
                self.mic_test_result.configure(text=result_text, text_color=result_color)
                self.update()
                
            except Exception as e:
                self.mic_test_result.configure(
                    text=f"❌ Error en prueba: {str(e)}",
                    text_color="#aa0000"
                )
                self.update()
    
    def test_dual_channels(self):
        self.dual_test_result.configure(text="Prueba en progreso...", text_color="#ffaa00")
        self.update()
        
        self.test_thread = threading.Thread(target=self._test_dual_channels_thread, daemon=True)
        self.test_thread.start()
        self._update_test_visuals()

    def _update_test_visuals(self):
        # Esta función ayuda a que los visualizadores se muevan durante las pruebas
        if hasattr(self, 'test_thread') and self.test_thread.is_alive():
            self.audio_visualizer.update_level(self.current_mic_level)
            self.after(50, self._update_test_visuals)
    
    def _test_dual_channels_thread(self):
        import wave
        import array
        
        with pyaudio.PyAudio() as p:
            try:
                wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
                
                system_dev = p.get_device_info_by_index(wasapi_info["defaultOutputDevice"])
                if not system_dev["isLoopbackDevice"]:
                    for lb in p.get_loopback_device_info_generator():
                        if system_dev["name"] in lb["name"]: 
                            system_dev = lb
                            break
                
                selected_mic = self.mic_selector.get_selected_device()
                if not selected_mic:
                    mic_dev = p.get_device_info_by_index(wasapi_info["defaultInputDevice"])
                else:
                    mic_dev = selected_mic
                
                self.dual_test_result.configure(
                    text=f"Sistema: {system_dev['name']}\nMicrófono: {mic_dev['name']}\n" \
                          f"Reproduce audio y habla al micrófono durante 5 segundos...",
                    text_color="#ffaa00"
                )
                self.update()
                
                RATE = int(system_dev['defaultSampleRate'])
                system_channels = int(system_dev["maxInputChannels"])
                mic_channels = int(mic_dev["maxInputChannels"])
                
                system_stream = p.open(format=pyaudio.paInt16,
                                       channels=system_channels,
                                       rate=RATE,
                                       input=True,
                                       input_device_index=system_dev["index"],
                                       frames_per_buffer=CHUNK_SIZE)
                
                mic_stream = p.open(format=pyaudio.paInt16,
                                   channels=mic_channels,
                                   rate=RATE,
                                   input=True,
                                   input_device_index=mic_dev["index"],
                                   frames_per_buffer=CHUNK_SIZE)
                
                frames = []
                start_time = time.time()
                system_detected = False
                mic_detected = False
                
                while time.time() - start_time < 5:
                    try:
                        system_data = system_stream.read(CHUNK_SIZE, exception_on_overflow=False)
                        mic_data = mic_stream.read(CHUNK_SIZE, exception_on_overflow=False)
                        
                        combined_frame = combine_frames(system_data, mic_data, system_channels, mic_channels)
                        frames.append(combined_frame)
                        
                        system_samples = array.array('h', system_data)
                        mic_samples = array.array('h', mic_data)
                        
                        system_volume = sum(abs(sample) for sample in system_samples) / len(system_samples) if system_samples else 0
                        mic_volume = sum(abs(sample) for sample in mic_samples) / len(mic_samples) if mic_samples else 0
                        
                        if system_volume > 100:
                            system_detected = True
                        if mic_volume > 100:
                            mic_detected = True
                        
                        self.current_mic_level = mic_volume # Para que se mueva la barra en la GUI
                        
                    except Exception as e:
                        print(f"Error: {e}")
                        break
                
                system_stream.stop_stream()
                system_stream.close()
                mic_stream.stop_stream()
                mic_stream.close()
                
                test_path = "test_dualestereo.wav"
                with wave.open(test_path, 'wb') as wf:
                    wf.setnchannels(2)
                    wf.setsampwidth(pyaudio.PyAudio().get_sample_size(pyaudio.paInt16))
                    wf.setframerate(RATE)
                    wf.writeframes(b''.join(frames))
                
                result_text = f"✅ Prueba completada\n" \
                            f"Sistema: {'✓ Detectado' if system_detected else '✗ No detectado'}\n" \
                            f"Micrófono: {'✓ Detectado' if mic_detected else '✗ No detectado'}\n" \
                            f"Archivo guardado: {test_path}\n" \
                            f"Reproduce el archivo para verificar (izquierdo=sistema, derecho=micro)"
                
                self.dual_test_result.configure(text=result_text, text_color="#00aa00")
                self.update()
                
            except Exception as e:
                self.dual_test_result.configure(
                    text=f"❌ Error en prueba: {str(e)}",
                    text_color="#aa0000"
                )
                self.update()
    
    def test_screenshot(self):
        try:
            ss_filename = f"prueba_screenshot_{datetime.datetime.now().strftime('%H%M%S')}.png"
            ss_path = os.path.join(os.getcwd(), ss_filename)
            
            # Minimizar la ventana temporalmente para capturar lo que está detrás
            self.iconify()
            self.update()
            time.sleep(0.15)  # Esperar a que Windows actualice la pantalla
            
            # Capturar toda la pantalla (incluyendo todos los monitores)
            ImageGrab.grab(all_screens=True).save(ss_path)
            
            # Restaurar la ventana
            self.deiconify()
            self.update()
            
            self.screenshot_test_result.configure(
                text=f"✅ Captura realizada\nArchivo guardado: {ss_filename}\n" \
                      f"Verifica el archivo para confirmar que la captura funciona correctamente",
                text_color="#00aa00"
            )
            self.update()
        except Exception as e:
            self.screenshot_test_result.configure(
                text=f"❌ Error en captura: {str(e)}",
                text_color="#aa0000"
            )
            self.update()
            # Asegurar que la ventana se restaure en caso de error
            self.deiconify()
    
    def show_audio_devices(self):
        list_audio_devices()
    
    def bind_keyboard_shortcuts(self):
        self.bind('<p>', lambda e: self.on_key_p(e))
        self.bind('<P>', lambda e: self.on_key_p(e))
        self.bind('<Control-e>', lambda e: self.on_ctrl_e(e))
        self.bind('<Control-E>', lambda e: self.on_ctrl_e(e))
        self.bind('<Control-q>', lambda e: self.on_ctrl_q(e))
        self.bind('<Control-Q>', lambda e: self.on_ctrl_q(e))
    
    def on_key_p(self, event):
        if self.recording:
            self.take_screenshot()
    
    def on_ctrl_e(self, event):
        if self.recording and self.frames:
            self.extract_snapshot()
    
    def on_ctrl_q(self, event):
        if self.recording:
            self.stop_recording()
    
    def extract_snapshot(self):
        if not self.frames:
            return
        
        import shutil
        import threading
        
        current_frames = list(self.frames)
        current_ss = list(self.screenshots_log)
        timestamp = datetime.datetime.now().strftime("%H%M%S")
        subfolder = os.path.join(self.folder, f"avance_{timestamp}")
        os.makedirs(subfolder, exist_ok=True)
        
        print(f"\n[EXTRAER] Creando snapshot en: {subfolder}")
        
        def process_task():
            import wave
            
            audio_path = os.path.join(subfolder, "audio_avance.wav")
            with wave.open(audio_path, 'wb') as wf:
                wf.setnchannels(2)
                wf.setsampwidth(pyaudio.PyAudio().get_sample_size(pyaudio.paInt16))
                wf.setframerate(self.RATE)
                wf.writeframes(b''.join(current_frames))
            
            for _, ss_name in current_ss:
                src = os.path.join(self.folder, ss_name)
                dst = os.path.join(subfolder, ss_name)
                if os.path.exists(src): 
                    shutil.copy2(src, dst)
            
            from ..transcription.transcriber import transcribe_audio
            transcribe_audio(audio_path, current_ss, output_folder=subfolder)
        
        threading.Thread(target=process_task, daemon=True).start()
    
    def toggle_companion_mode(self):
        if self.companion_server is None:
            self._start_companion_mode()
        else:
            self._stop_companion_mode()

    def _start_companion_mode(self):
        try:
            self.companion_server = CompanionServer(port=5000)
            self.companion_server.start()
            self.companion_session_id = f"session_{int(time.time())}_{secrets.token_hex(2)}"
            # Si ya hay grabacion activa, bindear directo a la carpeta de la
            # sesion para que las fotos del movil vayan al lugar correcto sin
            # esperar al proximo start_recording.
            if self.recording and self.folder:
                target_folder = self.folder
                self.companion_tmp_folder = None
            else:
                target_folder = os.path.join(
                    os.getcwd(), "uploads", self.companion_session_id
                )
                self.companion_tmp_folder = target_folder
            self.companion_url = self.companion_server.bind_session(
                self.companion_session_id, target_folder
            )
            # Y arrancar el polling si la grabacion ya esta corriendo (en el
            # flujo normal lo arranca start_recording).
            if self.recording:
                self._schedule_companion_poll()

            qr_bytes = self.companion_server.qr_image_bytes(self.companion_url)
            pil_img = Image.open(io.BytesIO(qr_bytes)).resize((260, 260), Image.NEAREST)
            self._companion_qr_image = ImageTk.PhotoImage(pil_img)
            self.companion_qr_label.configure(image=self._companion_qr_image, text="")

            self.companion_status_label.configure(
                text="🟢 Servidor activo — escanea el QR",
                text_color="#22c55e"
            )
            self.companion_url_label.configure(text=self.companion_url)
            self._refresh_mode_buttons()
        except Exception as e:
            print(f"Error iniciando Modo Compañero: {e}")
            self.companion_status_label.configure(
                text=f"❌ Error: {e}",
                text_color="#ef4444"
            )
            if self.companion_server:
                try:
                    self.companion_server.stop()
                except Exception:
                    pass
                self.companion_server = None
            self._refresh_mode_buttons()

    def _stop_companion_mode(self):
        if self.companion_server:
            self.companion_server.stop()
            self.companion_server = None
        self.companion_session_id = None
        self.companion_url = None
        self.companion_known_files.clear()
        self._companion_qr_image = None
        self.companion_qr_label.configure(image="", text="(QR aparecerá aquí al activar)")
        self.companion_url_label.configure(text="")
        self.companion_count_label.configure(text="📸 Fotos recibidas del móvil: 0")
        self.companion_status_label.configure(text="🔴 Servidor inactivo", text_color="#aa3333")
        self._refresh_mode_buttons()

    def toggle_copilot(self):
        if not self.copilot_enabled:
            self._enable_copilot()
        else:
            self._disable_copilot()

    def _enable_copilot(self):
        try:
            self.cost_tracker = CostTracker(on_update=self._on_cost_update)
            self.copilot_analyzer = CopilotAnalyzer(cost_tracker=self.cost_tracker)
            self.copilot_chat = CopilotChat(cost_tracker=self.cost_tracker)
            logbus.log("[Copilot] Analyzer + Chat creados (Anthropic OK)")
        except Exception as e:
            logbus.log(f"[Copilot] No se pudo iniciar: {e}")
            self.copilot_panel.summary_label.configure(
                text=f"❌ {e}", text_color="#ef4444"
            )
            return
        self.copilot_enabled = True
        self._refresh_mode_buttons()
        self.copilot_panel.set_status("listo")
        # Si ya estás grabando, arrancar el pipeline al toque
        if self.recording:
            logbus.log("[Copilot] Activado durante grabación: arrancando pipeline...")
            self._start_copilot_pipeline()
            self.copilot_panel.summary_label.configure(
                text="Capturando audio en vivo. Primer análisis en ~25s.",
                text_color="#aaaaaa",
            )
        else:
            self.copilot_panel.summary_label.configure(
                text="Listo. El copiloto se activará al iniciar la grabación.",
                text_color="#aaaaaa",
            )

    def _disable_copilot(self):
        self._stop_copilot_pipeline()
        self.copilot_enabled = False
        self.copilot_analyzer = None
        self.copilot_chat = None
        self.cost_tracker = None
        self.recent_images_for_chat = []
        self._refresh_mode_buttons()
        self.copilot_panel.reset()

    def _start_copilot_pipeline(self):
        if not self.copilot_enabled or not self.copilot_analyzer:
            logbus.log("[Copilot] _start_copilot_pipeline: no enabled o sin analyzer")
            return
        try:
            logbus.log("[Copilot] Creando coordinator...")
            self.copilot_coordinator = CopilotCoordinator(
                analyzer=self.copilot_analyzer,
                on_state_update=self._copilot_on_state_update,
                on_status=self._copilot_on_status,
                on_pending_images=self._copilot_on_pending_images,
            )
            logbus.log("[Copilot] Creando 2 streaming transcribers (Yo + Otros)...")
            # Mic = una sola voz garantizada -> label fijo, sin diarizacion del server.
            self.copilot_mic_transcriber = StreamingTranscriber(
                cost_tracker=self.cost_tracker, label="Yo",
            )
            # Sistema = puede traer N participantes remotos (Meet/Zoom) -> activamos
            # diarizacion server-side. Las etiquetas combinadas seran "Otros:A",
            # "Otros:B", etc.
            self.copilot_sys_transcriber = StreamingTranscriber(
                cost_tracker=self.cost_tracker, label="Otros",
                speaker_labels=True, max_speakers=6,
            )
            self.copilot_coordinator.attach_transcriber(self.copilot_mic_transcriber)
            self.copilot_coordinator.attach_transcriber(self.copilot_sys_transcriber)
            logbus.log("[Copilot] Conectando a AssemblyAI streaming (x2)...")
            self.copilot_mic_transcriber.start()
            self.copilot_sys_transcriber.start()
            self.copilot_coordinator.start()
            self.copilot_panel.set_status("listo")
            logbus.log("[Copilot] Pipeline iniciado OK")
        except Exception as e:
            logbus.log(f"[Copilot] Pipeline no arrancó: {e}")
            import traceback
            tb = traceback.format_exc()
            for line in tb.splitlines():
                logbus.log(line)
            self.copilot_panel.summary_label.configure(
                text=f"❌ Pipeline: {e}", text_color="#ef4444"
            )
            self._stop_copilot_pipeline()

    def _stop_copilot_pipeline(self, run_final: bool = True):
        if self.copilot_coordinator:
            try:
                self.copilot_coordinator.stop(run_final_analysis=run_final)
            except Exception as e:
                print(f"[Copilot] stop coordinator: {e}")
        for tname, t in (
            ("mic", self.copilot_mic_transcriber),
            ("sys", self.copilot_sys_transcriber),
        ):
            if t:
                try:
                    t.stop()
                except Exception as e:
                    print(f"[Copilot] stop transcriber {tname}: {e}")
        # Coordinator y transcribers se descartan; el analyzer se conserva
        # mientras el copiloto siga "habilitado".
        self.copilot_coordinator = None
        self.copilot_mic_transcriber = None
        self.copilot_sys_transcriber = None
        self.mic_converter = None
        self.sys_converter = None

    def _copilot_on_state_update(self, state: MeetingState):
        # Llamado desde el thread del coordinator -> bounce al hilo Tk
        self.after(0, lambda s=state: self.copilot_panel.update_state(s))

    def _copilot_on_status(self, status: str):
        self.after(0, lambda st=status: self.copilot_panel.set_status(st))

    def _on_cost_update(self, breakdown):
        # Viene de threads del tracker (HTTP o feed audio) -> bounce a Tk
        self.after(0, self.copilot_panel.update_cost, breakdown)

    def _copilot_on_pending_images(self, count: int):
        self.after(0, self.copilot_panel.set_pending_images, count)

    def _on_chat_send(self, user_text: str):
        if not self.copilot_enabled or not self.copilot_chat:
            self.bottom_panel.add_chat_message(
                "system", "El Copiloto no está activo. Pulsa '🤖 Activar Copiloto' primero."
            )
            return
        self.bottom_panel.add_chat_message("user", user_text)
        self.bottom_panel.set_sending(True)
        threading.Thread(target=self._chat_worker, args=(user_text,), daemon=True).start()

    def _chat_worker(self, user_text: str):
        try:
            state = self.copilot_coordinator.state if self.copilot_coordinator else MeetingState()
            transcript = (
                self.copilot_coordinator.get_full_transcript()
                if self.copilot_coordinator else ""
            )
            reply = self.copilot_chat.send(
                user_text, state, transcript,
                recent_images=self.recent_images_for_chat,
            )
            self.after(0, self._chat_on_reply, reply)
        except Exception as e:
            logbus.log(f"[Chat] error: {e}")
            self.after(0, self._chat_on_reply, f"❌ Error: {e}")

    def _chat_on_reply(self, reply: str):
        self.bottom_panel.add_chat_message("assistant", reply)
        self.bottom_panel.set_sending(False)
        # El chat puede haber mutado el estado via tools -> re-render del panel
        if self.copilot_coordinator:
            self.copilot_panel.update_state(self.copilot_coordinator.state)

    def _copy_to_clipboard(self, text: str):
        try:
            self.clipboard_clear()
            self.clipboard_append(text)
            self.update()
            print(f"[Copilot] Copiado al portapapeles: {text[:60]}...")
        except Exception as e:
            print(f"[Copilot] Copy fallo: {e}")

    def _schedule_companion_poll(self):
        """Arranca el loop de polling si no esta ya activo (idempotente)."""
        if self._companion_poll_scheduled:
            return
        self._companion_poll_scheduled = True
        self.after(1000, self._poll_companion_uploads)

    def _import_pending_companion_photos(self, src_folder: str):
        """Mueve fotos que el movil dejo en `src_folder` antes de empezar a
        grabar, al folder de la sesion actual, y las registra en el log con
        elapsed_ms=0."""
        import shutil
        for fname in sorted(os.listdir(src_folder)):
            if not (fname.startswith("capture_") and fname.endswith(".jpg")):
                continue
            src = os.path.join(src_folder, fname)
            dst_name = f"movil_{fname}"
            dst = os.path.join(self.folder, dst_name)
            try:
                shutil.move(src, dst)
            except Exception as e:
                print(f"Error importando foto pre-sesion: {e}")
                continue
            self.companion_known_files.add(fname)
            self.screenshots_log.append((0, dst_name))
            self.screenshot_counter += 1
            try:
                self.screenshot_label.configure(
                    text=str(self.screenshot_counter - 1)
                )
                self.companion_count_label.configure(
                    text=f"📸 Fotos recibidas del móvil: {len(self.companion_known_files)}"
                )
            except Exception:
                pass
            logbus.log(
                f"[Companion] Foto pre-sesion rescatada -> {dst_name}"
            )
            if self.copilot_coordinator:
                self.copilot_coordinator.add_image(dst)
                self.recent_images_for_chat.append(dst)
                self.recent_images_for_chat = self.recent_images_for_chat[-5:]

    def _poll_companion_uploads(self):
        """Watch the companion upload folder while recording and import new
        photos into the active session as screenshots."""
        if not self.recording or not self.companion_server:
            self._companion_poll_scheduled = False
            return
        folder = self.companion_server.session_folder
        if folder and os.path.isdir(folder):
            try:
                for fname in os.listdir(folder):
                    if not (fname.startswith("capture_") and fname.endswith(".jpg")):
                        continue
                    if fname in self.companion_known_files:
                        continue
                    self.companion_known_files.add(fname)

                    # Bring the photo into the active session folder.
                    # Si el server ya bindeo en self.folder (caso normal),
                    # un simple rename evita dejar el original colgado y
                    # contaminar la proxima sesion.
                    src = os.path.join(folder, fname)
                    dst_name = f"movil_{fname}"
                    dst = os.path.join(self.folder, dst_name)
                    try:
                        if os.path.normpath(folder) == os.path.normpath(self.folder):
                            os.rename(src, dst)
                        else:
                            import shutil
                            shutil.move(src, dst)
                    except Exception as e:
                        print(f"Error moviendo foto del móvil: {e}")
                        continue

                    if hasattr(self, "RATE") and self.RATE:
                        elapsed_ms = int((len(self.frames) * CHUNK_SIZE / self.RATE) * 1000)
                    else:
                        elapsed_ms = int((time.time() - (self.start_time or time.time())) * 1000)
                    self.screenshots_log.append((elapsed_ms, dst_name))
                    self.screenshot_counter += 1
                    self.screenshot_label.configure(text=str(self.screenshot_counter - 1))
                    self.companion_count_label.configure(
                        text=f"📸 Fotos recibidas del móvil: {len(self.companion_known_files)}"
                    )
                    print(f"[Companion] Foto integrada en sesión: {dst_name}")

                    # Pasar la foto del movil al Copiloto si esta activo
                    if self.copilot_coordinator:
                        self.copilot_coordinator.add_image(dst)
                        self.recent_images_for_chat.append(dst)
                        self.recent_images_for_chat = self.recent_images_for_chat[-5:]
            except Exception as e:
                print(f"Error sondeando carpeta companion: {e}")
        # Re-schedule via helper para no duplicar loops si por algun motivo
        # `_schedule_companion_poll` se vuelve a llamar.
        self._companion_poll_scheduled = False
        self._schedule_companion_poll()

    def toggle_preview(self):
        if self.recording:
            return  # No preview while recording — the recorder feeds the waveforms directly
        if self.preview_active:
            self._stop_preview()
        else:
            self._start_preview()

    def _start_preview(self):
        self.preview_active = True
        self.preview_btn.configure(text="⏹ Stop Preview", fg_color="#7a1f1f", hover_color="#a02828")
        self.preview_thread = threading.Thread(target=self._preview_loop, daemon=True)
        self.preview_thread.start()
        self._update_preview_visuals()

    def _stop_preview(self):
        self.preview_active = False
        self.preview_btn.configure(text="▶ Preview", fg_color="#2c5282", hover_color="#3182ce")

    def _update_preview_visuals(self):
        if self.preview_active:
            self.waveform.redraw()
            self.after(50, self._update_preview_visuals)

    def _preview_loop(self):
        with pyaudio.PyAudio() as p:
            try:
                wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)

                system_dev = p.get_device_info_by_index(wasapi_info["defaultOutputDevice"])
                if not system_dev["isLoopbackDevice"]:
                    for lb in p.get_loopback_device_info_generator():
                        if system_dev["name"] in lb["name"]:
                            system_dev = lb
                            break

                selected_mic = self.mic_selector.get_selected_device()
                mic_dev = selected_mic if selected_mic else p.get_device_info_by_index(wasapi_info["defaultInputDevice"])

                RATE = int(system_dev['defaultSampleRate'])
                system_channels = int(system_dev["maxInputChannels"])
                mic_channels = int(mic_dev["maxInputChannels"])

                system_stream = p.open(
                    format=pyaudio.paInt16, channels=system_channels, rate=RATE,
                    input=True, input_device_index=system_dev["index"],
                    frames_per_buffer=CHUNK_SIZE
                )
                mic_stream = p.open(
                    format=pyaudio.paInt16, channels=mic_channels, rate=RATE,
                    input=True, input_device_index=mic_dev["index"],
                    frames_per_buffer=CHUNK_SIZE
                )
                self.preview_streams = [system_stream, mic_stream]

                while self.preview_active and not self.recording:
                    try:
                        sys_data = system_stream.read(CHUNK_SIZE, exception_on_overflow=False)
                        mic_data = mic_stream.read(CHUNK_SIZE, exception_on_overflow=False)
                        sys_samples = array.array('h', sys_data)
                        mic_samples = array.array('h', mic_data)
                        if sys_samples:
                            self.waveform.push_samples("system", sys_samples[::max(1, system_channels)])
                        if mic_samples:
                            self.waveform.push_samples("mic", mic_samples[::max(1, mic_channels)])
                            self.current_mic_level = sum(abs(s) for s in mic_samples) / len(mic_samples)
                    except Exception as e:
                        print(f"Error en preview: {e}")
                        break

                for s in self.preview_streams:
                    try:
                        s.stop_stream()
                        s.close()
                    except Exception:
                        pass
                self.preview_streams = []
            except Exception as e:
                print(f"Error abriendo streams de preview: {e}")
                self.preview_active = False
                self.after(0, lambda: self.preview_btn.configure(
                    text="▶ Preview", fg_color="#2c5282", hover_color="#3182ce"
                ))

    def _on_close(self):
        try:
            self.preview_active = False
            self.recording = False
            if self.companion_server:
                self.companion_server.stop()
            self._stop_copilot_pipeline(run_final=False)
        except Exception:
            pass
        self.destroy()

    def run(self):
        self.load_devices()
        self.mainloop()
 

def launch_gui():
    app = EntenderGUI()
    app.run()


if __name__ == "__main__":
    launch_gui()
