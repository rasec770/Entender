import pyaudiowpatch as pyaudio

p = pyaudio.PyAudio()
try:
    info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
    print(f"Host API: {info['name']}")
    
    def print_dev(index):
        dev = p.get_device_info_by_index(index)
        print(f"  Device {index}: {dev['name']}")
        print(f"    Inputs: {dev['maxInputChannels']}, Outputs: {dev['maxOutputChannels']}")
        print(f"    Default Sample Rate: {dev['defaultSampleRate']}")

    print("\n[Default Output]")
    print_dev(info['defaultOutputDevice'])
    
    print("\n[Default Input]")
    print_dev(info['defaultInputDevice'])

    print("\n[All WASAPI Devices]")
    for i in range(p.get_device_count()):
        dev = p.get_device_info_by_index(i)
        if dev["hostApi"] == info["index"]:
            loopback = " [Loopback]" if dev.get("isLoopbackDevice") else ""
            print(f"Device {i}: {dev['name']}{loopback} (In:{dev['maxInputChannels']}, Out:{dev['maxOutputChannels']}, Rate:{dev['defaultSampleRate']})")

finally:
    p.terminate()
