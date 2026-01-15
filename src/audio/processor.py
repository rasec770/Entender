import array

from ..config.settings import MIC_GAIN

def combine_frames(system_frame, mic_frame, system_channels, mic_channels):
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
