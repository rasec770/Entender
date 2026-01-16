import os
import ssl
import certifi

def configure_ssl():
    """Configura SSL para evitar errores de certificados en entornos corporativos"""
    # Configurar certificados
    os.environ['SSL_CERT_FILE'] = certifi.where()
    os.environ['REQUESTS_CA_BUNDLE'] = certifi.where()
    
    # Deshabilitar verificación SSL globalmente
    os.environ['PYTHONHTTPSVERIFY'] = '0'
    os.environ['CURL_CA_BUNDLE'] = ''
    
    # Para httpx - deshabilitar verificación SSL
    os.environ['SSL_NO_VERIFY'] = '1'
    
    # Configurar contexto SSL por defecto sin verificación
    ssl._create_default_https_context = ssl._create_unverified_context
    
    return ssl.create_default_context(cafile=certifi.where())

def patch_httpx_for_ssl():
    """
    Configura httpx para ignorar verificación SSL.
    Usa monkey-patching seguro que no rompe herencia.
    """
    try:
        import httpx
        
        # Guardar los __init__ originales
        _original_client_init = httpx.Client.__init__
        _original_async_client_init = httpx.AsyncClient.__init__
        
        def _patched_client_init(self, *args, **kwargs):
            kwargs.setdefault('verify', False)
            _original_client_init(self, *args, **kwargs)
        
        def _patched_async_client_init(self, *args, **kwargs):
            kwargs.setdefault('verify', False)
            _original_async_client_init(self, *args, **kwargs)
        
        # Parchear solo el __init__, no la clase completa
        httpx.Client.__init__ = _patched_client_init
        httpx.AsyncClient.__init__ = _patched_async_client_init
        
    except ImportError:
        pass
