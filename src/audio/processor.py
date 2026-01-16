import array

from ..config.settings import MIC_GAIN

def combine_frames(system_frame, mic_frame, system_channels, mic_channels):
    system_samples = array.array('h', system_frame)
    mic_samples = array.array('h', mic_frame)
    frames_count = min(len(system_samples) // system_channels, len(mic_samples) // mic_channels)
    
    # Pre-calcular factores de mezcla y ganancia
    combined = array.array('h', [0] * (frames_count * 2))
    
    if system_channels >= 2:
        def get_left(i): return (system_samples[i * system_channels] + system_samples[i * system_channels + 1]) // 2
    else:
        def get_left(i): return system_samples[i * system_channels]
        
    if mic_channels >= 2:
        def get_right(i): return (mic_samples[i * mic_channels] + mic_samples[i * mic_channels + 1]) // 2
    else:
        def get_right(i): return mic_samples[i * mic_channels]
    
    # Bucle optimizado
    for i in range(frames_count):
        left_val = get_left(i)
        right_val = get_right(i)
        
        # Aplicar ganancia al micro (canal derecho)
        right_val = int(right_val * MIC_GAIN)
        if right_val > 32767: right_val = 32767
        elif right_val < -32768: right_val = -32768
            
        combined[i * 2] = left_val
        combined[i * 2 + 1] = right_val
    
    return combined.tobytes()
