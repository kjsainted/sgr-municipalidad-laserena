from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views, vistas_recuperacion, vistas_roles
from .forms import MunicipalPasswordChangeForm

app_name = 'cuentas'
urlpatterns = [
    path('delegacion/', views.cambiar_delegacion, name='cambiar_delegacion'),
    path('login/', views.IngresoView.as_view(), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page=reverse_lazy('cuentas:login')), name='logout'),
    path('perfil/', views.perfil, name='perfil'),
    path('correo/confirmar/<str:token>/', views.confirmar_correo, name='confirmar_correo'),
    path('foto/<int:pk>/', views.foto, name='foto'),
    path('clave/', auth_views.PasswordChangeView.as_view(form_class=MunicipalPasswordChangeForm, template_name='cuentas/password_change.html', success_url=reverse_lazy('cuentas:password_change_done')), name='password_change'),
    path('clave/lista/', auth_views.PasswordChangeDoneView.as_view(template_name='cuentas/password_change_done.html'), name='password_change_done'),
    path('recuperar/', vistas_recuperacion.solicitar, name='password_reset'),
    path('recuperar/verificar/', vistas_recuperacion.verificar, name='password_reset_done'),
    path('recuperar/reenviar/', vistas_recuperacion.reenviar, name='password_reset_resend'),
    path('recuperar/nueva-clave/', vistas_recuperacion.nueva_clave, name='password_reset_confirm'),
    path('recuperar/lista/', auth_views.PasswordResetCompleteView.as_view(template_name='cuentas/password_reset_complete.html',
         extra_context={'public_layout': True}), name='password_reset_complete'),
    path('usuarios/', views.usuarios, name='usuarios'),
    path('usuarios/nuevo/', views.usuario_form, name='usuario_crear'),
    path('usuarios/<int:pk>/', views.usuario_detalle, name='usuario_detalle'),
    path('usuarios/<int:pk>/editar/', views.usuario_form, name='usuario_editar'),
    path('usuarios/<int:pk>/estado/', views.usuario_estado, name='usuario_estado'),
    path('roles/', vistas_roles.roles, name='roles'),
    path('roles/nuevo/', vistas_roles.rol_form, name='rol_crear'),
    path('roles/<int:pk>/', vistas_roles.rol_detalle, name='rol_detalle'),
    path('roles/<int:pk>/editar/', vistas_roles.rol_form, name='rol_editar'),
    path('roles/<int:pk>/retirar/', vistas_roles.rol_retirar, name='rol_retirar'),
]
