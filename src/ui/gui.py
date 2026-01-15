import os
import threading
import time
import datetime
import array

import customtkinter as ctk
import pyaudiowpatch as pyaudio
from PIL import ImageGrab

from .widgets import AudioVisualizer, StatusIndicator, DeviceSelector, SessionList
from ..audio.devices import list_audio_devices
from ..audio.recorder import record_dual_audio, get_folder_name
from ..transcription.transcriber import transcribe_audio
from ..config.settings import CHUNK_SIZE, MIC_GAIN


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
        self.create_widgets()
        self.load_sessions()
    
    def setup_window(self):
        self.title("ENTENDER - Sistema de Grabación")
        self.geometry("1000x700")
        self.minsize(800, 600)
    
    def setup_theme(self):
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
    
    def create_widgets(self):
        self.create_sidebar()
        self.create_main_content()
    
    def create_sidebar(self):
        self.sidebar = ctk.CTkFrame(self, width=250)
        self.sidebar.pack(side="left", fill="y", padx=10, pady=10)
        
        title = ctk.CTkLabel(
            self.sidebar,
            text="🎙️ ENTENDER",
            font=("Arial", 24, "bold")
        )
        title.pack(pady=(20, 30))
        
        self.status_indicator = StatusIndicator(self.sidebar)
        self.status_indicator.pack(pady=20, fill="x", padx=10)
        
        self.audio_visualizer = AudioVisualizer(self.sidebar, width=200, height=120)
        self.audio_visualizer.pack(pady=20, fill="x", padx=10)
        
        devices_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        devices_frame.pack(pady=20, fill="x", padx=10)
        
        self.mic_selector = DeviceSelector(
            devices_frame,
            device_type="input",
            on_change=self.on_device_change
        )
        self.mic_selector.pack(fill="x", pady=10)
        
        controls_frame = ctk.CTkFrame(self.sidebar)
        controls_frame.pack(pady=20, fill="x", padx=10)
        
        self.start_btn = ctk.CTkButton(
            controls_frame,
            text="▶ Grabar",
            fg_color="#00aa00",
            hover_color="#00ff00",
            height=50,
            command=self.start_recording
        )
        self.start_btn.pack(pady=10, fill="x", padx=10)
        
        self.stop_btn = ctk.CTkButton(
            controls_frame,
            text="⏹ Detener",
            fg_color="#aa0000",
            hover_color="#ff0000",
            height=50,
            command=self.stop_recording,
            state="disabled"
        )
        self.stop_btn.pack(pady=10, fill="x", padx=10)
        
        self.screenshot_btn = ctk.CTkButton(
            controls_frame,
            text="📸 Capturar Pantalla",
            height=40,
            command=self.take_screenshot,
            state="disabled"
        )
        self.screenshot_btn.pack(pady=10, fill="x", padx=10)
        
        self.refresh_btn = ctk.CTkButton(
            controls_frame,
            text="🔄 Actualizar Dispositivos",
            height=40,
            command=self.refresh_devices
        )
        self.refresh_btn.pack(pady=10, fill="x", padx=10)
        
        self.analyze_btn = ctk.CTkButton(
            controls_frame,
            text="🤖 Analizar Última Sesión",
            height=40,
            command=self.analyze_session
        )
        self.analyze_btn.pack(pady=10, fill="x", padx=10)
    
    def create_main_content(self):
        self.main_content = ctk.CTkFrame(self)
        self.main_content.pack(side="right", fill="both", expand=True, padx=10, pady=10)
        
        tabs = ctk.CTkTabview(self.main_content)
        tabs.pack(fill="both", expand=True)
        
        self.tab_recording = tabs.add("Grabación")
        self.tab_sessions = tabs.add("Sesiones")
        
        self.create_recording_tab()
        self.create_sessions_tab()
    
    def create_recording_tab(self):
        info_frame = ctk.CTkFrame(self.tab_recording)
        info_frame.pack(fill="x", padx=20, pady=20)
        
        self.session_info_label = ctk.CTkLabel(
            info_frame,
            text="No hay sesión activa",
            font=("Arial", 14, "bold")
        )
        self.session_info_label.pack(pady=10)
        
        self.time_label = ctk.CTkLabel(
            info_frame,
            text="Tiempo: 00:00:00",
            font=("Arial", 18)
        )
        self.time_label.pack(pady=5)
        
        self.screenshot_label = ctk.CTkLabel(
            info_frame,
            text="Capturas: 0",
            font=("Arial", 14)
        )
        self.screenshot_label.pack(pady=5)
        
        instructions_frame = ctk.CTkFrame(self.tab_recording, fg_color="transparent")
        instructions_frame.pack(fill="x", padx=20, pady=10)
        
        instructions = ctk.CTkLabel(
            instructions_frame,
            text="Instrucciones:\n"
                  "• Usa 'P' para capturar pantalla (durante grabación)\n"
                  "• Usa 'Ctrl+E' para extraer avance actual\n"
                  "• Usa 'Ctrl+Q' para detener grabación\n\n"
                  "La grabación captura:\n"
                  "• Audio del sistema (canal izquierdo)\n"
                  "• Audio del micrófono (canal derecho)",
            font=("Arial", 12),
            anchor="w",
            justify="left"
        )
        instructions.pack(fill="x", pady=10)
    
    def create_sessions_tab(self):
        self.session_list = SessionList(
            self.tab_sessions,
            on_select=self.on_session_select
        )
        self.session_list.pack(fill="both", expand=True, padx=10, pady=10)
    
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
        for item in os.listdir("."):
            if os.path.isdir(item) and item.startswith("sesion_"):
                mtime = os.path.getmtime(item)
                time_str = datetime.datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M:%S")
                sessions.append({
                    'name': item,
                    'path': os.path.abspath(item),
                    'time': time_str,
                    'mtime': mtime
                })
        
        sessions.sort(key=lambda x: x['mtime'], reverse=True)
        self.session_list.set_sessions(sessions)
    
    def start_recording(self):
        self.recording = True
        self.frames = []
        self.screenshots_log = []
        self.screenshot_counter = 1
        self.start_time = time.time()
        
        self.folder = get_folder_name()
        self.selected_mic = self.mic_selector.get_selected_device()
        
        self.status_indicator.set_status("recording")
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.screenshot_btn.configure(state="normal")
        
        self.session_info_label.configure(text=f"Sesión: {self.folder}")
        self.update_time_label()
        
        self.recording_thread = threading.Thread(target=self.recording_loop, daemon=True)
        self.recording_thread.start()
    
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
            
            while self.recording:
                try:
                    system_data = system_stream.read(CHUNK_SIZE, exception_on_overflow=False)
                    mic_data = mic_stream.read(CHUNK_SIZE, exception_on_overflow=False)
                    
                    combined_frame = self.combine_frames(system_data, mic_data, system_channels, mic_channels)
                    self.frames.append(combined_frame)
                    
                    mic_samples = array.array('h', mic_data)
                    volume = sum(abs(sample) for sample in mic_samples) / len(mic_samples)
                    self.audio_visualizer.update_level(volume)
                    
                except Exception as e:
                    print(f"Error leyendo streams: {e}")
                    break
            
            system_stream.stop_stream()
            system_stream.close()
            mic_stream.stop_stream()
            mic_stream.close()
    
    def combine_frames(self, system_frame, mic_frame, system_channels, mic_channels):
        system_samples = array.array('h', system_frame)
        mic_samples = array.array('h', mic_frame)
        combined = array.array('h')
        
        frames_count = min(len(system_samples) // system_channels, len(mic_samples) // mic_channels)
        
        for i in range(frames_count):
            if system_channels >= 2:
                left_val = (system_samples[i * system_channels] + system_samples[i * system_channels + 1]) // 2
            else:
                left_val = system_samples[i * system_channels]
                
            if mic_channels >= 2:
                right_val = (mic_samples[i * mic_channels] + mic_samples[i * mic_channels + 1]) // 2
            else:
                right_val = mic_samples[i * mic_channels]
            
            right_val = int(min(32767, max(-32768, right_val * MIC_GAIN)))
            combined.extend([left_val, right_val])
        
        return combined.tobytes()
    
    def stop_recording(self):
        self.recording = False
        
        if self.recording_thread:
            self.recording_thread.join(timeout=5)
        
        self.status_indicator.set_status("processing")
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="disabled")
        self.screenshot_btn.configure(state="disabled")
        
        self.save_recording()
    
    def save_recording(self):
        import wave
        
        final_audio_path = os.path.join(self.folder, "audio_total.wav")
        with wave.open(final_audio_path, 'wb') as wf:
            wf.setnchannels(2)
            wf.setsampwidth(pyaudio.PyAudio().get_sample_size(pyaudio.paInt16))
            wf.setframerate(self.RATE)
            wf.writeframes(b''.join(self.frames))
        
        print(f"\n🤖 Generando transcripción FINAL de la sesión completa...")
        transcribe_audio(final_audio_path, self.screenshots_log, output_folder=self.folder)
        
        self.status_indicator.set_status("ready")
        self.start_btn.configure(state="normal")
        
        self.load_sessions()
    
    def take_screenshot(self):
        if not self.recording:
            return
        
        try:
            elapsed_ms = int((len(self.frames) * CHUNK_SIZE / self.RATE) * 1000)
            ss_filename = f"captura_{self.screenshot_counter}_{datetime.datetime.now().strftime('%H%M%S')}.png"
            ss_path = os.path.join(self.folder, ss_filename)
            ImageGrab.grab().save(ss_path)
            self.screenshots_log.append((elapsed_ms, ss_filename))
            self.screenshot_counter += 1
            
            self.screenshot_label.configure(text=f"Capturas: {self.screenshot_counter - 1}")
            print(f"\n[P] Captura {self.screenshot_counter - 1} guardada ({elapsed_ms/1000:.1f}s)")
        except Exception as e:
            print(f"\nError en captura: {e}")
    
    def update_time_label(self):
        if self.recording and self.start_time:
            elapsed = time.time() - self.start_time
            hours = int(elapsed // 3600)
            minutes = int((elapsed % 3600) // 60)
            seconds = int(elapsed % 60)
            self.time_label.configure(text=f"Tiempo: {hours:02d}:{minutes:02d}:{seconds:02d}")
            self.after(100, self.update_time_label)
    
    def on_session_select(self, session):
        pass
    
    def analyze_session(self):
        print("Funcionalidad de análisis: pendiente de implementar")
    
    def run(self):
        self.load_devices()
        self.mainloop()


def launch_gui():
    app = EntenderGUI()
    app.run()


if __name__ == "__main__":
    launch_gui()
