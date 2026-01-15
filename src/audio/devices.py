import pyaudiowpatch as pyaudio

def list_audio_devices():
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
