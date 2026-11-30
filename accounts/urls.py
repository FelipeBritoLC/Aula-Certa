from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = "conta"

urlpatterns = [
    path("criar/", views.criar_conta, name="criar"),
    path("perfil/", views.perfil, name="perfil"),
    path("preferencias/", views.preferencias, name="preferencias"),
    path("preferencias/editar/", views.editar_preferencias, name="preferencias_editar"),
    path("senha/", views.AlterarSenhaView.as_view(), name="senha_alterar"),
    path("senha/esqueci/", views.RecuperarSenhaView.as_view(), name="senha_recuperar"),
    path(
        "senha/esqueci/enviado/",
        auth_views.PasswordResetDoneView.as_view(template_name="accounts/senha_recuperar_enviado.html"),
        name="senha_recuperar_enviado",
    ),
    path(
        "senha/redefinir/<uidb64>/<token>/",
        views.RedefinirSenhaView.as_view(),
        name="senha_redefinir",
    ),
    path(
        "senha/redefinida/",
        auth_views.PasswordResetCompleteView.as_view(template_name="accounts/senha_redefinida.html"),
        name="senha_redefinida",
    ),
]
