from django.urls import path

from . import views

app_name = "relatorios"

urlpatterns = [
    path("", views.indice, name="indice"),
    path("alunos/", views.relatorio_alunos, name="alunos"),
    path("aulas/", views.relatorio_aulas, name="aulas"),
    path("financeiro/", views.relatorio_financeiro, name="financeiro"),
]
