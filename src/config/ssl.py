import os
import ssl
import certifi
import httpx

def configure_ssl():
    os.environ['SSL_CERT_FILE'] = certifi.where()
    os.environ['REQUESTS_CA_BUNDLE'] = certifi.where()
    ssl_context = ssl.create_default_context(cafile=certifi.where())
    ssl._create_default_https_context = ssl._create_unverified_context
    os.environ['PYTHONHTTPSVERIFY'] = '0'
    return ssl_context

def patch_httpx_for_ssl():
    _original_httpx_client = httpx.Client
    _original_httpx_async_client = httpx.AsyncClient

    def _patched_httpx_client(*args, **kwargs):
        kwargs.setdefault('verify', False)
        return _original_httpx_client(*args, **kwargs)

    def _patched_httpx_async_client(*args, **kwargs):
        kwargs.setdefault('verify', False)
        return _original_httpx_async_client(*args, **kwargs)

    httpx.Client = _patched_httpx_client
    httpx.AsyncClient = _patched_httpx_async_client
