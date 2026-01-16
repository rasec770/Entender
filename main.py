import sys
import time
import os

if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'strict')

from src.config.ssl import configure_ssl, patch_httpx_for_ssl
from src.audio.devices import list_audio_devices, select_microphone
from src.audio.visualizer import visualize_wave_realtime
from src.audio.recorder import record_dual_audio, test_microphone, test_dual_channels, get_folder_name
from src.transcription.transcriber import transcribe_audio
from src.ui.menus import show_main_menu, show_submenu, wait_for_return, show_goodbye
from src.analysis.analyzer import analizar_sesion

configure_ssl()
patch_httpx_for_ssl()

def handle_menu_option(choice):
    if choice == "1":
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
        visualize_wave_realtime()
        wait_for_return()
        return True
        
    elif choice == "4":
        return handle_submenu()
        
    elif choice == "5":
        print("\n 👋 ¡Hasta pronto!")
        return False
        
    else:
        print("\n ❌ Opción no válida. Por favor, selecciona una opción del 1 al 5.")
        wait_for_return()
        return True

def handle_submenu():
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

if __name__ == "__main__":
    if len(sys.argv) > 1:
        if sys.argv[1] == "--gui":
            from src.ui.gui import launch_gui
            launch_gui()
            sys.exit(0)
        elif sys.argv[1] == "--test":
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
        elif sys.argv[1] == "--analyze":
            analizar_sesion()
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
        elif sys.argv[1] == "--analyze":
            analizar_sesion()
            sys.exit(0)
    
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
