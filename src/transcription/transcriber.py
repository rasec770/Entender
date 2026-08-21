import os
import datetime
import assemblyai as aai #type: ignore

from ..config.ssl import configure_ssl, patch_httpx_for_ssl
from ..config.settings import get_api_key

configure_ssl()
patch_httpx_for_ssl()

def transcribe_audio(file_path, screenshots=None, output_folder=None):
    aai.settings.api_key = get_api_key("ASSEMBLYAI_API_KEY")
    print(f"\n[AI] Procesando transcripción para: {os.path.basename(file_path)}...")
    
    config = aai.TranscriptionConfig(
        speaker_labels=True,
        format_text=True,
        punctuate=True,
        language_code="es"
    )
    config.speech_models = ["universal-3-pro", "universal-2"]
    transcriber = aai.Transcriber(config=config)
    
    try:
        transcript = transcriber.transcribe(file_path)
        if transcript.status == aai.TranscriptStatus.error:
            print(f"Error en transcripción: {transcript.error}")
            return

        md_filename = os.path.join(output_folder or os.path.dirname(file_path), "transcripcion.md")
        ss_list = sorted(screenshots or [], key=lambda x: x[0])

        with open(md_filename, "w", encoding="utf-8") as f:
            f.write(f"# Transcripción de Avance - {datetime.datetime.now().strftime('%H:%M:%S')}\n\n")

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
                # Algunos modelos (ej. universal-3-pro) no siempre devuelven
                # utterances. Caemos al texto plano y dependemos del anexo de
                # capturas para no perder la asociacion timestamp <-> imagen.
                f.write(transcript.text + "\n\n")  # type: ignore

            while ss_index < len(ss_list):
                ms_time, ss_name = ss_list[ss_index]
                f.write(f"![Captura final en {ms_time/1000:.1f}s]({ss_name})\n\n")
                ss_index += 1

            # Anexo: indice completo de capturas con su timestamp mm:ss.
            # Garantiza la trazabilidad temporal aunque el modelo no haya
            # devuelto utterances (caso en el que no se pudo intercalar inline).
            if ss_list:
                f.write("\n---\n\n## 📸 Capturas de la sesión\n\n")
                for ms_time, ss_name in ss_list:
                    mins = int(ms_time / 1000 / 60)
                    secs = int(ms_time / 1000 % 60)
                    f.write(f"- **[{mins:02d}:{secs:02d}]** ![]({ss_name})\n")

        print(f"[AI] Carpeta de avance lista: {os.path.dirname(md_filename)}")
                    
    except Exception as e:
        print(f"Error en el proceso de IA: {e}")
