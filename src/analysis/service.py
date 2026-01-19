import httpx
from openai import OpenAI
from ..config.settings import OPENROUTER_API_KEY

def get_ai_client():
    http_client = httpx.Client(timeout=120.0, verify=False)
    return OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=OPENROUTER_API_KEY,
        http_client=http_client,
    )

def generate_session_summary(markdown_content):
    client = get_ai_client()
    
    prompt_sistema = """
    Eres un asistente experto en análisis de reuniones y clases. 
    Has recibido una transcripción en formato Markdown con marcas de tiempo, hablantes e imágenes.
    
    Tu tarea es generar un RESUMEN ESTRUCTURADO de lo que ha sucedido hasta ahora.
    
    El formato de respuesta debe ser:
    
    # 📝 Resumen Ejecutivo
    [Resumen breve de la discusión]
    
    ## 🔑 Puntos Clave
    - [Punto 1]
    - [Punto 2]
    ...
    
    ## 📸 Contexto Visual
    [Si hay imágenes mencionadas o descritas, explica su relevancia. Si no, omite esta sección]
    
    ## 🚀 Próximos Pasos (Action Items)
    [Lista de tareas o conclusiones]
    
    Responde siempre en español. Usa Markdown para el formato.
    """

    messages = [
        {"role": "system", "content": prompt_sistema},
        {"role": "user", "content": f"Aquí está el contenido de la sesión hasta el momento:\n\n{markdown_content}"}
    ]

    try:
        response = client.chat.completions.create(
            model="anthropic/claude-3.5-sonnet",
            messages=messages,
            extra_headers={
                "HTTP-Referer": "https://entender.app",
                "X-Title": "Transcriptor Inteligente",
            }
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"Error generando resumen: {str(e)}"

def chat_with_context(context, history, new_question):
    """
    history: list of {'role': 'user'|'assistant', 'content': '...'}
    """
    client = get_ai_client()
    
    system_prompt = """Eres un asistente experto en análisis de reuniones. 
    Responde preguntas basándote ESTRICTAMENTE en la transcripción proporcionada. 
    Si algo no está en el texto, indícalo.
    Responde siempre en español."""

    messages = [{"role": "system", "content": system_prompt}]
    
    # Inyectar contexto en el primer mensaje de usuario o como sistema
    messages.append({"role": "user", "content": f"CONTEXTO DE LA SESIÓN:\n{context}\n\nINSTRUCCIÓN: Responde a las preguntas del usuario sobre este contexto."})
    
    # Añadir historial
    messages.extend(history)
    
    # Añadir nueva pregunta
    messages.append({"role": "user", "content": new_question})

    try:
        response = client.chat.completions.create(
            model="anthropic/claude-3.5-sonnet",
            messages=messages
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"Error en chat: {str(e)}"
