from django.urls import path
from . import views
from . import public_views
from . import views_integrado
from . import views_tablero
from . import views_funcionarios
from . import views_evidencias
from . import views_alertas
from . import views_historico
from . import views_operacion
from . import views_revision
from . import pwa
from . import autocompletar

app_name = 'gestion'
urlpatterns = [
    path('manifest.webmanifest', pwa.manifest, name='manifest'),
    path('service-worker.js', pwa.service_worker, name='service_worker'),
    path('movil/', views_evidencias.movil, name='movil'),
    path('evidencias/<str:tipo>/<int:pk>/enviar/', views_evidencias.enviar_evidencia, name='evidencia_enviar'),
    path('evidencias/<int:pk>/', views_evidencias.detalle, name='evidencia_detalle'),
    path('evidencias/<int:pk>/archivo/', views_evidencias.archivo, name='evidencia_archivo'),
    path('cartas/tablero/', views_tablero.cartas_tablero, name='cartas_tablero'),
    path('cartas/<int:pk>/avanzar/', views_tablero.cartas_mover, name='cartas_mover'),
    path('tubo/', views_integrado.tablero, name='tablero'),
    path('tubo/<int:pk>/avanzar/', views_integrado.mover, name='tubo_mover'),
    path('funcionarios/rut/', views_funcionarios.rut_funcionario, name='rut_funcionario'),
    path('sgr/', views_integrado.resultados, name='resultados_sgr'),
    path('alertas/', views_alertas.bandeja, name='alertas'),
    path('monitoreo/', views_operacion.monitoreo, name='monitoreo'),
    path('alertas/actualizar/', views_alertas.generar, name='alertas_actualizar'),
    path('alertas/configurar/', views_alertas.configurar, name='alertas_configurar'),
    path('alertas/<int:pk>/revisar/', views_alertas.marcar_revisada, name='alerta_revisar'),
    path('sgr/periodo/', views_integrado.gestionar_periodo, name='gestionar_periodo'),
    path('sgr/historico/', views_historico.comparar_periodos, name='comparar_periodos'),
    path('sgr/actividad/', views_integrado.registrar, name='actividad_crear'),
    path('sgr/ausencia/', views_integrado.registrar, {'ausencia': True}, name='ausencia_crear'),
    path('sgr/reclamo/', views_integrado.registrar, {'reclamo': True}, name='reclamo_crear'),
    path('sgr/items/', views_integrado.items_actividad, name='items_actividad'),
    path('sgr/actividad/<int:pk>/verificar/', views_integrado.verificar_actividad, name='actividad_verificar'),
    path('sgr/actividad/<int:pk>/pertinencia/', views_revision.revisar_pertinencia, name='actividad_pertinencia'),
    path('sgr/meta/<int:pk>/funcionario/<int:user_pk>/', views_integrado.meta_funcionario, name='meta_funcionario'),
    path('sgr/meta/<int:pk>/', views_integrado.configurar_meta, name='meta_configurar'),
    path('', views.inicio, name='inicio'),
    path('consulta/', public_views.consulta_publica, name='consulta_publica'),
    path('gestion/atenciones/<int:pk>/correo-consulta/', public_views.enviar_codigo_consulta, name='enviar_codigo_consulta'),
    path('api/health/', views.health, name='health'),
    path('portal/', views.portal, name='portal'),
    path('portal/atenciones/<int:pk>/', views.portal_detalle, name='portal_detalle'),
    path('catalogos/subatenciones/', views.subatenciones, name='subatenciones'),
    path('gestion/<slug:modulo>/', views.listado, name='listado'),
    path('gestion/<slug:modulo>/tabla/', views.tabla, name='tabla'),
    path('gestion/autocompletar/<slug:campo>/', autocompletar.autocompletar, name='autocompletar'),
    path('gestion/<slug:modulo>/crear/', views.crear, name='crear'),
    path('gestion/<slug:modulo>/exportar/', views.exportar, name='exportar'),
    path('gestion/<slug:modulo>/<int:pk>/', views.detalle, name='detalle'),
    path('gestion/<slug:modulo>/<int:pk>/editar/', views.editar, name='editar'),
    path('gestion/<slug:modulo>/<int:pk>/archivar/', views.archivar, name='archivar'),
]
