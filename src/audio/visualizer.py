import time
import keyboard
import pyaudiowpatch as pyaudio
import array

from .devices import select_microphone
from .processor import combine_frames
from ..config.settings import CHUNK_SIZE, MIC_GAIN

def get_amplitude_bar(volume, max_width=50):
    normalized = min(volume / 32767.0, 1.0)
    bar_length = int(normalized * max_width)
    
    if normalized < 0.2:
        bar_char = "░"
    elif normalized < 0.5:
        bar_char = "▒"
    elif normalized < 0.8:
        bar_char = "▓"
    else:
        bar_char = "█"
    
    return "|" + bar_char * bar_length + " " * (max_width - bar_length) + "|"

def visualize_wave_realtime():
    with pyaudio.PyAudio() as p:
        try:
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
            
            try:
                while True:
                    if keyboard.is_pressed('ctrl+c'):
                        break
                        
                    try:
                        data = stream.read(CHUNK_SIZE, exception_on_overflow=False)
                        samples = array.array('h', data)
                        
                        for i in range(len(samples)):
                            samples[i] = int(min(32767, max(-32768, samples[i] * MIC_GAIN)))
                        
                        volume = sum(abs(sample) for sample in samples) / len(samples)
                        bar = get_amplitude_bar(volume)
                        print(f"\r{bar} Vol: {volume:4.0f}", end="", flush=True)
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
