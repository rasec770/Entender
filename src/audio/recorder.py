import wave
import os
import datetime
import time
import keyboard #type: ignore
import threading
import shutil
import pyaudiowpatch as pyaudio #type: ignore
import array
from PIL import ImageGrab

from .devices import select_microphone
from .processor import combine_frames
from ..transcription.transcriber import transcribe_audio
from ..config.settings import CHUNK_SIZE, MIC_GAIN

SESSIONS_DIR = "uploads"


def get_folder_name():
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    folder_name = os.path.join(SESSIONS_DIR, f"sesion_{timestamp}")
    os.makedirs(folder_name, exist_ok=True)
    return folder_name

def record_dual_audio(main_folder, selected_mic=None):
    screenshot_counter = 1
    screenshots_log = []
    frames = []
    
    def take_screenshot():
        nonlocal screenshot_counter
        try:
            RATE = int(pyaudio.PyAudio().get_device_info_by_index(pyaudio.PyAudio().get_host_api_info_by_type(pyaudio.paWASAPI)["defaultOutputDevice"])['defaultSampleRate'])
            elapsed_ms = int((len(frames) * CHUNK_SIZE / RATE) * 1000)
            ss_filename = f"captura_{screenshot_counter}_{datetime.datetime.now().strftime('%H%M%S')}.png"
            ss_path = os.path.join(main_folder, ss_filename)
            # Capturar toda la pantalla (incluyendo todos los monitores)
            ImageGrab.grab(all_screens=True).save(ss_path)
            screenshots_log.append((elapsed_ms, ss_filename))
            print(f"\n[P] Captura {screenshot_counter} guardada ({elapsed_ms/1000:.1f}s)")
            screenshot_counter += 1
        except Exception as e:
            print(f"\nError en captura: {e}")

    def extract_snapshot():
        if not frames: return
        
        current_frames = list(frames)
        current_ss = list(screenshots_log)
        timestamp = datetime.datetime.now().strftime("%H%M%S")
        subfolder = os.path.join(main_folder, f"avance_{timestamp}")
        os.makedirs(subfolder, exist_ok=True)
        
        print(f"\n[EXTRAER] Creando snapshot en: {subfolder}")

        def process_task():
            audio_path = os.path.join(subfolder, "audio_avance.wav")
            with wave.open(audio_path, 'wb') as wf:
                wf.setnchannels(2)
                wf.setsampwidth(pyaudio.get_sample_size(pyaudio.paInt16))
                wf.setframerate(RATE)
                wf.writeframes(b''.join(current_frames))
            
            for _, ss_name in current_ss:
                src = os.path.join(main_folder, ss_name)
                dst = os.path.join(subfolder, ss_name)
                if os.path.exists(src): 
                    shutil.copy2(src, dst)
            
            transcribe_audio(audio_path, current_ss, output_folder=subfolder)

        threading.Thread(target=process_task, daemon=True).start()

    keyboard.add_hotkey('p', take_screenshot)
    keyboard.add_hotkey('ctrl+e', extract_snapshot)

    with pyaudio.PyAudio() as p:
        try:
            wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
            system_dev = p.get_device_info_by_index(wasapi_info["defaultOutputDevice"])
            if not system_dev["isLoopbackDevice"]:
                for lb in p.get_loopback_device_info_generator():
                    if system_dev["name"] in lb["name"]: 
                        system_dev = lb
                        break
            
            if selected_mic:
                mic_dev = selected_mic
            else:
                mic_dev = p.get_device_info_by_index(wasapi_info["defaultInputDevice"])
            
            RATE = int(system_dev['defaultSampleRate'])
            system_channels = int(system_dev["maxInputChannels"])
            mic_channels = int(mic_dev["maxInputChannels"])
            
            print(f"\n[INFO] Dispositivo Sistema: {system_dev['name']} ({system_channels} canales, {RATE}Hz)")
            print(f"[INFO] Dispositivo Micro: {mic_dev['name']} ({mic_channels} canales, {RATE}Hz)")
            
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

            print(f"\n>>> SISTEMA ACTIVO (Grabaciรณn Dual)")
            print(f" - 'P': Capturar pantalla")
            print(f" - 'Ctrl + E': Extraer avance actual (Nueva carpeta)")
            print(f" - 'Ctrl + Q': Terminar sesiรณn y guardar total\n")
            print(f" - Canal Izquierdo (Mono Mix): Sistema")
            print(f" - Canal Derecho (Mono Mix): Micrรณfono\n")

            while not keyboard.is_pressed('ctrl+q'):
                try:
                    system_data = system_stream.read(CHUNK_SIZE, exception_on_overflow=False)
                    mic_data = mic_stream.read(CHUNK_SIZE, exception_on_overflow=False)
                    combined_frame = combine_frames(system_data, mic_data, system_channels, mic_channels)
                    frames.append(combined_frame)
                except Exception as e:
                    print(f"Error leyendo streams: {e}")
                    break

            print("\nFinalizando grabaciรณn total...")
            system_stream.stop_stream()
            system_stream.close()
            mic_stream.stop_stream()
            mic_stream.close()
            keyboard.remove_hotkey('p')
            keyboard.remove_hotkey('ctrl+e')

            final_audio_path = os.path.join(main_folder, "audio_total.wav")
            with wave.open(final_audio_path, 'wb') as wf:
                wf.setnchannels(2)
                wf.setsampwidth(pyaudio.get_sample_size(pyaudio.paInt16))
                wf.setframerate(RATE)
                wf.writeframes(b''.join(frames))
            
            return final_audio_path, screenshots_log

        except Exception as e:
            print(f"Error: {e}")
            return None, []

def test_microphone():
    with pyaudio.PyAudio() as p:
        try:
            wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
            mic_dev = p.get_device_info_by_index(wasapi_info["defaultInputDevice"])
            
            print(f"\n=== PRUEBA DE MICRร�FONO ===")
            print(f"Dispositivo: {mic_dev['name']}")
            print(f"Ganancia aplicada: {MIC_GAIN}x")
            print("Habla al micrรณfono durante 3 segundos...")
            
            mic_channels = int(mic_dev['maxInputChannels'])
            stream = p.open(format=pyaudio.paInt16,
                           channels=mic_channels,
                           rate=int(mic_dev['defaultSampleRate']),
                           input=True,
                           input_device_index=mic_dev['index'],
                           frames_per_buffer=CHUNK_SIZE)
            
            frames = []
            start_time = time.time()
            
            while time.time() - start_time < 3:
                data = stream.read(CHUNK_SIZE, exception_on_overflow=False)
                samples = array.array('h', data)
                for i in range(len(samples)):
                    val = int(samples[i] * MIC_GAIN)
                    if val > 32767: val = 32767
                    elif val < -32768: val = -32768
                    samples[i] = val
                frames.append(samples.tobytes())
                volume = sum(abs(sample) for sample in samples) / len(samples)
                if volume > 100:
                    print("โ�ช", end='', flush=True)
            
            stream.stop_stream()
            stream.close()
            
            test_path = "test_microfono.wav"
            with wave.open(test_path, 'wb') as wf:
                wf.setnchannels(mic_channels)
                wf.setsampwidth(pyaudio.get_sample_size(pyaudio.paInt16))
                wf.setframerate(int(mic_dev['defaultSampleRate']))
                wf.writeframes(b''.join(frames))
            
            print(f"\n\nPrueba guardada en: {test_path}")
            print("Reproduce el archivo para verificar el micrรณfono.")
            
        except Exception as e:
            print(f"Error en prueba de micrรณfono: {e}")

def test_dual_channels():
    with pyaudio.PyAudio() as p:
        try:
            wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
            
            system_dev = p.get_device_info_by_index(wasapi_info["defaultOutputDevice"])
            if not system_dev["isLoopbackDevice"]:
                for lb in p.get_loopback_device_info_generator():
                    if system_dev["name"] in lb["name"]: 
                        system_dev = lb
                        break
            
            mic_dev = p.get_device_info_by_index(wasapi_info["defaultInputDevice"])
            
            RATE = int(system_dev['defaultSampleRate'])
            system_channels = int(system_dev["maxInputChannels"])
            mic_channels = int(mic_dev["maxInputChannels"])
            
            print(f"\n=== PRUEBA DE CANALES DUALES ===")
            print(f"Sistema: {system_dev['name']}")
            print(f"Micrรณfono: {mic_dev['name']}")
            print("Reproduce audio y habla al micrรณfono durante 5 segundos...")
            print("S = sonido del sistema, M = sonido del micrรณfono")
            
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
            
            while time.time() - start_time < 5:
                try:
                    system_data = system_stream.read(CHUNK_SIZE, exception_on_overflow=False)
                    mic_data = mic_stream.read(CHUNK_SIZE, exception_on_overflow=False)
                    combined_frame = combine_frames(system_data, mic_data, system_channels, mic_channels)
                    frames.append(combined_frame)
                    
                    system_volume = sum(abs(sample) for sample in array.array('h', system_data)) / len(array.array('h', system_data))
                    mic_volume = sum(abs(sample) for sample in array.array('h', mic_data)) / len(array.array('h', mic_data))
                    
                    if system_volume > 100:
                        print("S", end='', flush=True)
                    if mic_volume > 100:
                        print("M", end='', flush=True)
                        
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
                wf.setsampwidth(pyaudio.get_sample_size(pyaudio.paInt16))
                wf.setframerate(RATE)
                wf.writeframes(b''.join(frames))
            
            print(f"\n\nPrueba dual guardada en: {test_path}")
            print("Reproduce el archivo - canal izquierdo=sistema, derecho=micro")
            
        except Exception as e:
            print(f"Error en prueba dual: {e}")
