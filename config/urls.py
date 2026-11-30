from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from accounts.forms import LoginForm

urlpatterns = [
    path("admin/", admin.site.urls),
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="registration/login.html",
            authentication_form=LoginForm,
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("conta/", include("accounts.urls")),
    path("", include("dashboard.urls")),
    path("alunos/", include("alunos.urls")),
    path("agenda/", include("agenda.urls")),
    path("financeiro/", include("financeiro.urls")),
    path("contratos/", include("contratos.urls")),
    path("relatorios/", include("relatorios.urls")),
]
