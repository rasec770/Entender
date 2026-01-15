import pyaudiowpatch as pyaudio # type: ignore
import wave
import keyboard # type: ignore
import datetime
import os
import time
from PIL import ImageGrab
import threading
import shutil
import ssl
import certifi
import httpx
import sys

# Configuración SSL usando certificados de certifi
os.environ['SSL_CERT_FILE'] = certifi.where()
os.environ['REQUESTS_CA_BUNDLE'] = certifi.where()

# Crear contexto SSL con certificados de certifi
ssl_context = ssl.create_default_context(cafile=certifi.where())

# Deshabilitar verificación SSL como respaldo (menos seguro pero funcional)
ssl._create_default_https_context = ssl._create_unverified_context
os.environ['PYTHONHTTPSVERIFY'] = '0'

# Parchear httpx para usar verify=False (solución para assemblyai)
_original_httpx_client = httpx.Client
_original_httpx_async_client = httpx.AsyncClient

def _patched_httpx_client(*args, **kwargs):
    kwargs.setdefault('verify', False)
    return _original_httpx_client(*args, **kwargs)

def _patched_httpx_async_client(*args, **kwargs):
    kwargs.setdefault('verify', False)
    return _original_httpx_async_client(*args, **kwargs)

httpx.Client = _patched_httpx_client #type: ignore
httpx.AsyncClient = _patched_httpx_async_client #type: ignore

import assemblyai as aai # type: ignore

# Configuración de AssemblyAI
aai.settings.api_key = "27222f8248e149739e5ee2fb394c6f42"

# Configuración de la grabación
CHUNK_SIZE = 512
MIC_GAIN = 4.0  # Factor de amplificación para el micrófono

def list_audio_devices():
    """Lista todos los dispositivos de audio disponibles."""
    with pyaudio.PyAudio() as p:
        print("\n=== DISPOSITIVOS DE AUDIO ===")
        
        for i in range(p.get_device_count()):
            dev = p.get_device_info_by_index(i)
            device_type = "INPUT" if dev['maxInputChannels'] > 0 else ""
            device_type += "OUTPUT" if dev['maxOutputChannels'] > 0 else ""
            
            print(f"ID {i}: {dev['name']}")
            print(f"  Tipo: {device_type}")
            print(f"  Canales: IN={dev['maxInputChannels']} OUT={dev['maxOutputChannels']}")
            print(f"  Sample Rate: {dev['defaultSampleRate']}")
            print(f"  Loopback: {dev['isLoopbackDevice']}")
            print()

def select_microphone():
    """Permite seleccionar un micrófono de forma interactiva."""
    with pyaudio.PyAudio() as p:
        microphones = []
        
        print("\n=== SELECCIÓN DE MICRÓFONO ===")
        print("Dispositivos de entrada disponibles:\n")
        
        for i in range(p.get_device_count()):
            dev = p.get_device_info_by_index(i)
            if dev['maxInputChannels'] > 0:
                microphones.append((i, dev))
                print(f"{len(microphones)}. {dev['name']}")
                print(f"   ID: {i}, Canales: {dev['maxInputChannels']}, Rate: {dev['defaultSampleRate']}")
                print()
        
        if not microphones:
            print("No se encontraron micrófonos disponibles.")
            return None
        
        while True:
            try:
                choice = input(f"Selecciona un micrófono (1-{len(microphones)}): ")
                choice_idx = int(choice) - 1
                
                if 0 <= choice_idx < len(microphones):
                    selected_id, selected_dev = microphones[choice_idx]
                    print(f"\n✓ Micrófono seleccionado: {selected_dev['name']}")
                    return selected_dev
                else:
                    print("Selección inválida. Intenta nuevamente.")
            except ValueError:
                print("Por favor ingresa un número válido.")

def test_microphone():
    """Prueba de grabación de micrófono por separado."""
    import array
    with pyaudio.PyAudio() as p:
        try:
            # Buscar micrófono
            wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
            mic_dev = p.get_device_info_by_index(wasapi_info["defaultInputDevice"])
            
            print(f"\n=== PRUEBA DE MICRÓFONO ===")
            print(f"Dispositivo: {mic_dev['name']}")
            print(f"Ganancia aplicada: {MIC_GAIN}x")
            print("Habla al micrófono durante 3 segundos...")
            
            stream = p.open(format=pyaudio.paInt16,
                           channels=1,
                           rate=int(mic_dev['defaultSampleRate']),
                           input=True,
                           input_device_index=mic_dev['index'],
                           frames_per_buffer=CHUNK_SIZE)
            
            frames = []
            start_time = time.time()
            
            while time.time() - start_time < 3:
                data = stream.read(CHUNK_SIZE, exception_on_overflow=False)
                
                # Aplicar ganancia
                samples = array.array('h', data)
                for i in range(len(samples)):
                    samples[i] = int(min(32767, max(-32768, samples[i] * MIC_GAIN)))
                
                frames.append(samples.tobytes())
                
                # Detectar si hay sonido
                volume = sum(abs(sample) for sample in memoryview(samples).cast('h')) / len(samples)
                if volume > 100:
                    print("♪", end='', flush=True)
            
            stream.stop_stream()
            stream.close()
            
            # Guardar prueba
            test_path = "test_microfono.wav"
            with wave.open(test_path, 'wb') as wf:
                wf.setnchannels(1)
                wf.setsampwidth(pyaudio.get_sample_size(pyaudio.paInt16))
                wf.setframerate(int(mic_dev['defaultSampleRate']))
                wf.writeframes(b''.join(frames))
            
            print(f"\n\nPrueba guardada en: {test_path}")
            print("Reproduce el archivo para verificar el micrófono.")
            
        except Exception as e:
            print(f"Error en prueba de micrófono: {e}")

def visualize_wave_realtime():
    """Visualiza la amplitud del micrófono en tiempo real usando ASCII."""
    import array
    
    with pyaudio.PyAudio() as p:
        try:
            # Seleccionar micrófono
            mic_dev = select_microphone()
            if not mic_dev:
                return
            
            RATE = int(mic_dev['defaultSampleRate'])
            
            print(f"\n=== VISUALIZACIÓN DE AMPLITUD EN TIEMPO REAL ===")
            print(f"Dispositivo: {mic_dev['name']}")
            print("Presiona Ctrl+C para detener la visualización...")
            print("+" + "-"*50 + "+")
            
            stream = p.open(format=pyaudio.paInt16,
                           channels=1,
                           rate=RATE,
                           input=True,
                           input_device_index=mic_dev['index'],
                           frames_per_buffer=CHUNK_SIZE)
            
            def get_amplitude_bar(volume, max_width=50):
                """Crea una barra de amplitud ASCII."""
                # Normalizar volumen (0-32767) a ancho de barra
                normalized = min(volume / 32767.0, 1.0)
                bar_length = int(normalized * max_width)
                
                # Crear barra con diferentes caracteres según intensidad
                if normalized < 0.2:
                    bar_char = "░"
                elif normalized < 0.5:
                    bar_char = "▒"
                elif normalized < 0.8:
                    bar_char = "▓"
                else:
                    bar_char = "█"
                
                return "|" + bar_char * bar_length + " " * (max_width - bar_length) + "|"
            
            try:
                while True:
                    if keyboard.is_pressed('ctrl+c'):
                        break
                        
                    try:
                        data = stream.read(CHUNK_SIZE, exception_on_overflow=False)
                        samples = array.array('h', data)
                        
                        # Aplicar ganancia
                        for i in range(len(samples)):
                            samples[i] = int(min(32767, max(-32768, samples[i] * MIC_GAIN)))
                        
                        # Calcular volumen RMS
                        volume = sum(abs(sample) for sample in samples) / len(samples)
                        
                        # Mostrar barra de amplitud
                        bar = get_amplitude_bar(volume)
                        print(f"\r{bar} Vol: {volume:4.0f}", end="", flush=True)
                        
                        # Pequeña pausa para no sobrecargar la terminal
                        time.sleep(0.05)
                        
                    except Exception as e:
                        print(f"\nError leyendo audio: {e}")
                        break
                        
            except KeyboardInterrupt:
                pass
            finally:
                stream.stop_stream()
                stream.close()
                print("\n\nVisualización detenida.")
                
        except Exception as e:
            print(f"Error en visualización: {e}")

def test_dual_channels():
    """Prueba para verificar que ambos canales se graban correctamente."""
    with pyaudio.PyAudio() as p:
        try:
            # Obtener dispositivos
            wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
            
            # Sistema
            system_dev = p.get_device_info_by_index(wasapi_info["defaultOutputDevice"])
            if not system_dev["isLoopbackDevice"]:
                for lb in p.get_loopback_device_info_generator():
                    if system_dev["name"] in lb["name"]: 
                        system_dev = lb
                        break
            
            # Micrófono
            mic_dev = p.get_device_info_by_index(wasapi_info["defaultInputDevice"])
            
            RATE = int(system_dev['defaultSampleRate'])
            system_channels = int(system_dev["maxInputChannels"])
            mic_channels = int(mic_dev["maxInputChannels"])
            
            print(f"\n=== PRUEBA DE CANALES DUALES ===")
            print(f"Sistema: {system_dev['name']}")
            print(f"Micrófono: {mic_dev['name']}")
            print("Reproduce audio y habla al micrófono durante 5 segundos...")
            print("S = sonido del sistema, M = sonido del micrófono")
            
            # Crear streams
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
                    
                    # Detectar actividad en ambos canales
                    system_volume = sum(abs(sample) for sample in memoryview(system_data).cast('h')) / len(system_data)
                    mic_volume = sum(abs(sample) for sample in memoryview(mic_data).cast('h')) / len(mic_data)
                    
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
            
            # Guardar prueba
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

def get_folder_name():
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    folder_name = f"sesion_{timestamp}"
    if not os.path.exists(folder_name):
        os.makedirs(folder_name)
    return folder_name

def transcribe_audio(file_path, screenshots=None, output_folder=None):
    """
    Transcribe un archivo de audio y genera un Markdown en la carpeta especificada.
    """
    print(f"\n[AI] Procesando transcripción para: {os.path.basename(file_path)}...")
    
    config = aai.TranscriptionConfig(
        speaker_labels=True,
        format_text=True,
        punctuate=True,
        language_code="es"
    )
    config.speech_models = ["universal"]
    transcriber = aai.Transcriber(config=config)
    
    try:
        transcript = transcriber.transcribe(file_path)
        if transcript.status == aai.TranscriptStatus.error:
            print(f"Error en transcripción: {transcript.error}")
            return

        md_filename = os.path.join(output_folder or os.path.dirname(file_path), "transcripcion.md")
        
        with open(md_filename, "w", encoding="utf-8") as f:
            f.write(f"# Transcripción de Avance - {datetime.datetime.now().strftime('%H:%M:%S')}\n\n")
            
            ss_list = sorted(screenshots or [], key=lambda x: x[0])
            ss_index = 0
            
            if transcript.utterances:
                for u in transcript.utterances:
                    timestamp_str = f"[{int(u.start/1000/60):02d}:{int(u.start/1000%60):02d}]"
                    f.write(f"### {timestamp_str} Speaker {u.speaker}\n")
                    
                    words_text = []
                    for word in u.words:
                        while ss_index < len(ss_list) and ss_list[ss_index][0] <= word.start:
                            if words_text:
                                f.write(" ".join(words_text) + "\n")
                                words_text = []
                            ms_time, ss_name = ss_list[ss_index]
                            f.write(f"\n![Captura en {ms_time/1000:.1f}s]({ss_name})\n\n")
                            ss_index += 1
                        words_text.append(word.text)
                    
                    if words_text:
                        f.write(" ".join(words_text) + "\n\n")
            else:
                f.write(transcript.text + "\n\n")

            while ss_index < len(ss_list):
                ms_time, ss_name = ss_list[ss_index]
                f.write(f"![Captura final en {ms_time/1000:.1f}s]({ss_name})\n\n")
                ss_index += 1
                
        print(f"[AI] Carpeta de avance lista: {os.path.dirname(md_filename)}")
                    
    except Exception as e:
        print(f"Error en el proceso de IA: {e}")

def combine_frames(system_frame, mic_frame, system_channels, mic_channels):
    """Combina sistema (izquierdo) y micrófono (derecho) en estéreo."""
    import array
    
    # Convertir frames a arrays de samples (int16 -> 'h')
    system_samples = array.array('h', system_frame)
    mic_samples = array.array('h', mic_frame)
    
    # Crear array estéreo (2 samples por frame)
    combined = array.array('h')
    
    # Cantidad de frames capturados (en tiempo, no samples)
    # Cada frame tiene N samples (donde N es el número de canales)
    frames_count = min(len(system_samples) // system_channels, len(mic_samples) // mic_channels)
    
    for i in range(frames_count):
        # Canal izquierdo (Sistema): Promediamos si es multi-canal
        if system_channels >= 2:
            # Tomamos el promedio de los primeros dos canales (L+R)
            left_val = (system_samples[i * system_channels] + system_samples[i * system_channels + 1]) // 2
        else:
            left_val = system_samples[i * system_channels]
            
        # Canal derecho (Micrófono): Aplicar ganancia y promediar si es multi-canal
        if mic_channels >= 2:
            right_val = (mic_samples[i * mic_channels] + mic_samples[i * mic_channels + 1]) // 2
        else:
            right_val = mic_samples[i * mic_channels]
        
        # Aplicar ganancia al micrófono con límite para evitar clipping
        right_val = int(min(32767, max(-32768, right_val * MIC_GAIN)))
            
        combined.extend([left_val, right_val])
    
    return combined.tobytes()

def record_dual_audio(main_folder, selected_mic=None):
    screenshot_counter = 1
    screenshots_log = [] # Lista de (ms_time, filename)
    frames = []
    
    def take_screenshot():
        nonlocal screenshot_counter
        try:
            elapsed_ms = int((len(frames) * CHUNK_SIZE / RATE) * 1000)
            ss_filename = f"captura_{screenshot_counter}_{datetime.datetime.now().strftime('%H%M%S')}.png"
            ss_path = os.path.join(main_folder, ss_filename)
            ImageGrab.grab().save(ss_path)
            screenshots_log.append((elapsed_ms, ss_filename))
            print(f"\n[P] Captura {screenshot_counter} guardada ({elapsed_ms/1000:.1f}s)")
            screenshot_counter += 1
        except Exception as e:
            print(f"\nError en captura: {e}")

    def extract_snapshot():
        """Copia el estado actual a una subcarpeta y procesa en segundo plano."""
        if not frames: return
        
        # 1. Preparar datos (copia rápida)
        current_frames = list(frames)
        current_ss = list(screenshots_log)
        timestamp = datetime.datetime.now().strftime("%H%M%S")
        subfolder = os.path.join(main_folder, f"avance_{timestamp}")
        os.makedirs(subfolder, exist_ok=True)
        
        print(f"\n[EXTRAER] Creando snapshot en: {subfolder}")

        def process_task():
            # a. Guardar Audio WAV
            audio_path = os.path.join(subfolder, "audio_avance.wav")
            with wave.open(audio_path, 'wb') as wf:
                wf.setnchannels(2); wf.setsampwidth(pyaudio.get_sample_size(pyaudio.paInt16))
                wf.setframerate(RATE); wf.writeframes(b''.join(current_frames))
            
            # b. Copiar screenshots necesarias
            for _, ss_name in current_ss:
                src = os.path.join(main_folder, ss_name)
                dst = os.path.join(subfolder, ss_name)
                if os.path.exists(src): shutil.copy2(src, dst)
            
            # c. Transcribir
            transcribe_audio(audio_path, current_ss, output_folder=subfolder)

        threading.Thread(target=process_task, daemon=True).start()

    keyboard.add_hotkey('p', take_screenshot)
    keyboard.add_hotkey('ctrl+e', extract_snapshot)

    with pyaudio.PyAudio() as p:
        try:
            # Obtener dispositivo de sistema (loopback)
            wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
            system_dev = p.get_device_info_by_index(wasapi_info["defaultOutputDevice"])
            if not system_dev["isLoopbackDevice"]:
                for lb in p.get_loopback_device_info_generator():
                    if system_dev["name"] in lb["name"]: 
                        system_dev = lb
                        break
            
            # Obtener dispositivo de micrófono
            if selected_mic:
                mic_dev = selected_mic
            else:
                mic_dev = p.get_device_info_by_index(wasapi_info["defaultInputDevice"])
            
            RATE = int(system_dev['defaultSampleRate'])
            
            system_channels = int(system_dev["maxInputChannels"])
            mic_channels = int(mic_dev["maxInputChannels"])
            
            print(f"\n[INFO] Dispositivo Sistema: {system_dev['name']} ({system_channels} canales, {RATE}Hz)")
            print(f"[INFO] Dispositivo Micro: {mic_dev['name']} ({mic_channels} canales, {RATE}Hz)")
            
            # Crear streams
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

            print(f"\n>>> SISTEMA ACTIVO (Grabación Dual)")
            print(f" - 'P': Capturar pantalla")
            print(f" - 'Ctrl + E': Extraer avance actual (Nueva carpeta)")
            print(f" - 'Ctrl + Q': Terminar sesión y guardar total\n")
            print(f" - Canal Izquierdo (Mono Mix): Sistema")
            print(f" - Canal Derecho (Mono Mix): Micrófono\n")

            while not keyboard.is_pressed('ctrl+q'):
                try:
                    system_data = system_stream.read(CHUNK_SIZE, exception_on_overflow=False)
                    mic_data = mic_stream.read(CHUNK_SIZE, exception_on_overflow=False)
                    
                    # Combinar ambos streams
                    combined_frame = combine_frames(system_data, mic_data, system_channels, mic_channels)
                    frames.append(combined_frame)
                    
                except Exception as e:
                    print(f"Error leyendo streams: {e}")
                    break

            print("\nFinalizando grabación total...")
            system_stream.stop_stream(); system_stream.close()
            mic_stream.stop_stream(); mic_stream.close()
            keyboard.remove_hotkey('p')
            keyboard.remove_hotkey('ctrl+e')

            # Guardar el audio total final
            final_audio_path = os.path.join(main_folder, "audio_total.wav")
            with wave.open(final_audio_path, 'wb') as wf:
                wf.setnchannels(2); wf.setsampwidth(pyaudio.get_sample_size(pyaudio.paInt16))
                wf.setframerate(RATE); wf.writeframes(b''.join(frames))
            
            return final_audio_path, screenshots_log

        except Exception as e:
            print(f"Error: {e}"); return None, []

def show_main_menu():
    """Muestra un menú principal mejorado visualmente."""
    print("\n" + "="*60)
    print(" 🎙️  ENTENDER - SISTEMA DE GRABACIÓN Y TRANSCRIPCIÓN")
    print("="*60)
    print()
    print(" 📋 MENÚ PRINCIPAL")
    print(" ─" * 40)
    print()
    print(" 1️⃣  🎬  Iniciar grabación (micrófono por defecto)")
    print(" 2️⃣  🎯  Seleccionar micrófono específico")
    print(" 3️⃣  📊  Visualizar amplitud del micrófono")
    print(" 4️⃣  ⚙️  Configuración y herramientas")
    print(" 5️⃣  ❌  Salir del programa")
    print()
    print(" ─" * 40)
    print(" 💡 Atajos rápidos:")
    print("    python main.py --devices   (Lista dispositivos)")
    print("    python main.py --test      (Pruebas de audio)")
    print("    python main.py --visualize (Visualización directo)")
    print()

def show_submenu():
    """Muestra el submenú de configuración y herramientas."""
    print("\n" + "="*60)
    print(" ⚙️  CONFIGURACIÓN Y HERRAMIENTAS")
    print("="*60)
    print()
    print(" 📋 SUBMENÚ")
    print(" ─" * 40)
    print()
    print(" 1️⃣  📋  Listar todos los dispositivos de audio")
    print(" 2️⃣  🎤  Probar micrófono (grabación 3 seg)")
    print(" 3️⃣  🎧  Probar canales duales (sistema + micrófono)")
    print(" 4️⃣  🔙  Volver al menú principal")
    print()
    print(" ─" * 40)

def wait_for_return():
    """Espera a que el usuario presione Enter para continuar."""
    try:
        input("\n 🔄 Presiona Enter para volver al menú principal...")
    except KeyboardInterrupt:
        print("\n\n ⚠️  Interrupción detectada.")

def handle_menu_option(choice):
    """Maneja las opciones del menú principal."""
    if choice == "1":
        # Iniciar grabación con micrófono por defecto
        folder = get_folder_name()
        audio_total_path, all_screenshots = record_dual_audio(folder)
        
        if audio_total_path:
            print("\n 🤖 Generando transcripción FINAL de la sesión completa...")
            transcribe_audio(audio_total_path, all_screenshots, output_folder=folder)
            show_goodbye()
            print(f"\n 📁 Carpeta principal: {folder}")
        wait_for_return()
        return True
        
    elif choice == "2":
        # Seleccionar micrófono específico
        mic_dev = select_microphone()
        if mic_dev:
            folder = get_folder_name()
            audio_total_path, all_screenshots = record_dual_audio(folder, selected_mic=mic_dev)
            
            if audio_total_path:
                print("\n 🤖 Generando transcripción FINAL de la sesión completa...")
                transcribe_audio(audio_total_path, all_screenshots, output_folder=folder)
                show_goodbye()
                print(f"\n 📁 Carpeta principal: {folder}")
        else:
            print("\n ❌ No se seleccionó micrófono.")
        wait_for_return()
        return True
        
    elif choice == "3":
        # Visualizar amplitud del micrófono
        visualize_wave_realtime()
        wait_for_return()
        return True
        
    elif choice == "4":
        # Submenú de configuración
        return handle_submenu()
        
    elif choice == "5":
        # Salir del programa
        print("\n 👋 ¡Hasta pronto!")
        return False
        
    else:
        print("\n ❌ Opción no válida. Por favor, selecciona una opción del 1 al 5.")
        wait_for_return()
        return True

def handle_submenu():
    """Maneja las opciones del submenú de configuración."""
    while True:
        show_submenu()
        try:
            choice = input("\n 🎯 Selecciona una opción (1-4): ").strip()
            
            if choice == "1":
                list_audio_devices()
                wait_for_return()
            elif choice == "2":
                test_microphone()
                wait_for_return()
            elif choice == "3":
                test_dual_channels()
                wait_for_return()
            elif choice == "4":
                return True
            else:
                print("\n ❌ Opción no válida. Por favor, selecciona una opción del 1 al 4.")
                wait_for_return()
                
        except KeyboardInterrupt:
            print("\n\n ⚠️  Volviendo al menú principal...")
            return True
        except Exception as e:
            print(f"\n ❌ Error: {e}")
            wait_for_return()

def show_goodbye():
    """Mensaje de despedida mejorado."""
    print("\n" + "="*60)
    print(" ✅ SESIÓN FINALIZADA")
    print(" 📁 Tus archivos han sido guardados correctamente")
    print(" 🎧 ¡Gracias por usar ENTENDER!")
    print("="*60)

if __name__ == "__main__":
    import sys
    
    # Modo de diagnóstico
    if len(sys.argv) > 1:
        if sys.argv[1] == "--test":
            print("=== MODO DE PRUEBA ===")
            test_microphone()
            test_dual_channels()
            sys.exit(0)
        elif sys.argv[1] == "--devices":
            list_audio_devices()
            sys.exit(0)
        elif sys.argv[1] == "--select-mic":
            mic_dev = select_microphone()
            if mic_dev:
                print(f"\nMicrófono seleccionado: {mic_dev['name']} (ID: {mic_dev['index']})")
            sys.exit(0)
        elif sys.argv[1] == "--visualize":
            visualize_wave_realtime()
            sys.exit(0)
    
    # Bucle principal del menú
    try:
        while True:
            show_main_menu()
            
            try:
                choice = input("\n 🎯 Selecciona una opción (1-5): ").strip()
                continue_running = handle_menu_option(choice)
                
                if not continue_running:
                    break
                    
            except KeyboardInterrupt:
                print("\n\n ⚠️  Interrupción detectada. Volviendo al menú principal...")
                time.sleep(1)
                continue
            except Exception as e:
                print(f"\n ❌ Error inesperado: {e}")
                wait_for_return()
                continue
                
    except Exception as e:
        print(f"\n ❌ Error fatal: {e}")
        sys.exit(1)