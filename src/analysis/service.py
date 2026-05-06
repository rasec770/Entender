import httpx
import base64
import os
from openai import OpenAI
from ..config.settings import OPENROUTER_API_KEY

def get_ai_client():
    http_client = httpx.Client(timeout=120.0, verify=False)
    return OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=OPENROUTER_API_KEY,
        http_client=http_client,
    )

def image_to_base64(image_path):
    """Convierte una imagen a base64 para enviarla al modelo multimodal."""
    try:
        with open(image_path, "rb") as img_file:
            return base64.b64encode(img_file.read()).decode('utf-8')
    except Exception as e:
        print(f"Error leyendo imagen {image_path}: {e}")
        return None

def build_multimodal_content(text, images=None):
    """
    Construye el contenido multimodal para el mensaje.
    images: lista de rutas de imagen o lista de dicts con 'path' y 'timestamp'
    """
    content = []
    
    # Agregar texto primero
    content.append({
        "type": "text",
        "text": text
    })
    
    # Agregar imágenes si existen
    if images:
        for img in images:
            # Soportar tanto rutas simples como dicts con metadata
            if isinstance(img, str):
                img_path = img
                img_label = os.path.basename(img)
            elif isinstance(img, dict):
                img_path = img.get('path', '')
                img_label = img.get('label', os.path.basename(img_path))
            else:
                continue
            
            if os.path.exists(img_path):
                base64_data = image_to_base64(img_path)
                if base64_data:
                    # Agregar descripción de la imagen
                    content.append({
                        "type": "text",
                        "text": f"\n--- Imagen: {img_label} ---"
                    })
                    content.append({
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{base64_data}"
                        }
                    })
    
    return content

def generate_session_summary(markdown_content, images=None):
    """
    Genera un resumen de la sesión incluyendo análisis visual de las imágenes.
    
    Args:
        markdown_content: Contenido de la transcripción en formato Markdown
        images: Lista de rutas de imágenes a analizar visualmente
    """
    client = get_ai_client()
    
    has_images = images and len(images) > 0
    
    prompt_sistema = f"""
    Eres un asistente experto en análisis de reuniones y clases. 
    Has recibido una transcripción en formato Markdown con marcas de tiempo y hablantes.
    {"También has recibido capturas de pantalla tomadas durante la sesión que debes analizar visualmente." if has_images else ""}
    
    Tu tarea es generar un RESUMEN ESTRUCTURADO de lo que ha sucedido hasta ahora.
    
    El formato de respuesta debe ser:
    
    # 📝 Resumen Ejecutivo
    [Resumen breve de la discusión]
    
    ## 🔑 Puntos Clave
    - [Punto 1]
    - [Punto 2]
    ...
    
    {"## 📸 Contexto Visual" if has_images else ""}
    {"[Describe lo que ves en las imágenes y cómo se relaciona con la conversación]" if has_images else ""}
    
    ## 🚀 Próximos Pasos (Action Items)
    [Lista de tareas o conclusiones]
    
    Responde siempre en español. Usa Markdown para el formato.
    {"IMPORTANTE: Analiza las imágenes adjuntas y describe su contenido relevante para la sesión." if has_images else ""}
    """

    # Construir contenido multimodal
    user_text = f"Aquí está el contenido de la sesión hasta el momento:\n\n{markdown_content}"
    user_content = build_multimodal_content(user_text, images) if has_images else user_text

    messages = [
        {"role": "system", "content": prompt_sistema},
        {"role": "user", "content": user_content}
    ]

    try:
        response = client.chat.completions.create(
            model="moonshotai/kimi-k2.6",
            messages=messages,
            extra_headers={
                "HTTP-Referer": "https://entender.app",
                "X-Title": "Transcriptor Inteligente",
            }
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"Error generando resumen: {str(e)}"

def chat_with_context(context, history, new_question, images=None):
    """
    Chat con contexto de la sesión, incluyendo análisis visual de imágenes.
    
    Args:
        context: Texto de la transcripción
        history: list of {'role': 'user'|'assistant', 'content': '...'}
        new_question: Pregunta del usuario
        images: Lista de rutas de imágenes para contexto visual
    """
    client = get_ai_client()
    
    has_images = images and len(images) > 0
    
    system_prompt = f"""Eres un asistente experto en análisis de reuniones. 
    Responde preguntas basándote ESTRICTAMENTE en la transcripción proporcionada{"y las imágenes adjuntas" if has_images else ""}. 
    Si algo no está en el texto{"o las imágenes" if has_images else ""}, indícalo.
    {"Puedes describir y analizar el contenido visual de las imágenes cuando sea relevante." if has_images else ""}
    Responde siempre en español."""

    messages = [{"role": "system", "content": system_prompt}]
    
    # Inyectar contexto con imágenes (solo en el primer mensaje)
    context_text = f"CONTEXTO DE LA SESIÓN:\n{context}\n\nINSTRUCCIÓN: Responde a las preguntas del usuario sobre este contexto."
    context_content = build_multimodal_content(context_text, images) if has_images else context_text
    messages.append({"role": "user", "content": context_content})
    
    # Añadir historial (sin imágenes para no duplicar)
    messages.extend(history)
    
    # Añadir nueva pregunta
    messages.append({"role": "user", "content": new_question})

    try:
        response = client.chat.completions.create(
            model="moonshotai/kimi-k2.6",
            messages=messages
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"Error en chat: {str(e)}"
