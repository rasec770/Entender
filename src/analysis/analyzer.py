import os
import httpx
from openai import OpenAI
from openai.types.chat import ChatCompletionMessageParam

from ..config import settings


def get_client():
    """Cliente de OpenRouter creado al vuelo con la key vigente."""
    http_client = httpx.Client(timeout=120.0, verify=False)
    return OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=settings.OPENROUTER_API_KEY,
        http_client=http_client,
    )

def analizar_transcripcion(archivo_md):
    print(f"Leyendo archivo: {archivo_md}")
    
    try:
        with open(archivo_md, "r", encoding="utf-8") as f:
            contenido = f.read()
    except Exception as e:
        print(f"Error al leer el archivo: {e}")
        return

    print("Enviando a OpenRouter (Claude Sonnet 4.6)...")
    
    prompt_sistema = """
    Eres un asistente experto en análisis de reuniones y clases. 
    Has recibido una transcripción en formato Markdown con marcas de tiempo, hablantes e imágenes.
    
    Tu tarea inicial es:
    - Hacer un resumen ejecutivo.
    - Extraer los puntos clave (Action Items).
    - Explicar el contexto de las imágenes si las hay.
    - Responder siempre en español.
    
    Después de este resumen, el usuario podrá hacerte preguntas adicionales sobre el contenido.
    """

    mensajes: list[ChatCompletionMessageParam] = [
        {"role": "system", "content": prompt_sistema},
        {"role": "user", "content": f"Aquí está el contenido de la sesión para analizar:\n\n{contenido}"}
    ]

    try:
        response = get_client().chat.completions.create(
            model="anthropic/claude-sonnet-4.6",
            messages=mensajes,
            extra_headers={
                "HTTP-Referer": "https://localhost",
                "X-Title": "Transcriptor Inteligente",
            }
        )
        
        resultado_inicial = response.choices[0].message.content or ""
        mensajes.append({"role": "assistant", "content": resultado_inicial})

        print("\n=== RESUMEN DE LA SESIÓN ===")
        print(resultado_inicial)
        print("============================\n")

        nombre_analisis = archivo_md.replace(".md", "_analisis.md")
        with open(nombre_analisis, "w", encoding="utf-8") as f:
            f.write(resultado_inicial)
        print(f"Resumen guardado en: {nombre_analisis}")

        print("\n--- Modo Chat Activo ---")
        print("Haz preguntas sobre la sesión (o escribe 'salir' para terminar):")
        
        while True:
            pregunta = input("\nTú: ")
            
            if pregunta.lower() in ["salir", "exit", "quit", "adios", "bye"]:
                print("Cerrando el analizador. ¡Hasta luego!")
                break
            
            if not pregunta.strip():
                continue

            mensajes.append({"role": "user", "content": pregunta})
            
            try:
                print("Pensando...")
                chat_response = get_client().chat.completions.create(
                    model="anthropic/claude-sonnet-4.6",
                    messages=mensajes
                )
                
                respuesta_ia = chat_response.choices[0].message.content or ""
                print(f"\nIA: {respuesta_ia}")
                mensajes.append({"role": "assistant", "content": respuesta_ia})
                
            except Exception as e:
                print(f"Error en el chat: {e}")

    except Exception as e:
        print(f"Error al conectar con OpenRouter: {e}")

def analizar_sesion():
    carpetas_sesion = [d for d in os.listdir(".") if os.path.isdir(d) and d.startswith("sesion_")]
    
    if not carpetas_sesion:
        print("No se encontraron carpetas de sesión.")
    else:
        ultima_sesion = max(carpetas_sesion, key=os.path.getmtime)
        print(f"\n>>> Sesión detectada: {ultima_sesion}")
        
        opciones = []
        
        for root, dirs, files in os.walk(ultima_sesion):
            for f in files:
                if f.endswith(".md") and "_analisis" not in f:
                    ruta_completa = os.path.join(root, f)
                    nombre_amigable = "FINAL (Sesión Completa)" if f == "transcripcion.md" and root == ultima_sesion else f"AVANCE: {os.path.basename(root)}"
                    if "avance_" in root or f == "transcripcion.md":
                        opciones.append((nombre_amigable, ruta_completa))

        if not opciones:
            print(f"No se encontraron transcripciones en {ultima_sesion}")
        else:
            print("\nSelecciona qué avance deseas analizar:")
            for i, (nombre, _) in enumerate(opciones):
                print(f"{i + 1}. {nombre}")
            
            try:
                seleccion = int(input("\nNúmero de opción: ")) - 1
                if 0 <= seleccion < len(opciones):
                    nombre_sel, ruta_sel = opciones[seleccion]
                    print(f"\nIniciando análisis de: {nombre_sel}")
                    analizar_transcripcion(ruta_sel)
                else:
                    print("Selección inválida.")
            except ValueError:
                print("Por favor, introduce un número válido.")
