"""Installable web client. Never cache private pages, photos or API responses."""
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_GET


@require_GET
def manifest(request):
    response = JsonResponse({'id': '/movil/', 'name': 'SGR · Trabajo en terreno', 'short_name': 'SGR',
        'lang': 'es-CL', 'start_url': '/movil/', 'scope': '/', 'display': 'standalone',
        'background_color': '#ffffff', 'theme_color': '#8b1d19',
        'icons': [{'src': f'/static/sgr/pwa-{size}.png', 'sizes': f'{size}x{size}', 'type': 'image/png'}
                  for size in (192, 512)]}, content_type='application/manifest+json')
    return response


@require_GET
def service_worker(request):
    response = HttpResponse("""self.addEventListener('install', event => self.skipWaiting());
self.addEventListener('activate', event => event.waitUntil(self.clients.claim()));
self.addEventListener('fetch', event => {
  if (event.request.mode === 'navigate' && event.request.method === 'GET') {
    event.respondWith(fetch(event.request).catch(() => new Response(
      '<!doctype html><html lang="es"><meta name="viewport" content="width=device-width,initial-scale=1"><meta charset="utf-8"><title>Sin conexión · SGR</title><body><h1>Sin conexión</h1><p>Conéctate a Internet para consultar o enviar evidencias. No se ha guardado información nueva.</p><a href="/movil/">Volver a intentar</a></body></html>',
      {status: 503, headers: {'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store'}})));
  }
});""", content_type='application/javascript')
    response['Cache-Control'] = 'no-cache'
    response['Service-Worker-Allowed'] = '/'
    return response
