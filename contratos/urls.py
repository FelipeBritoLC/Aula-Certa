from django.urls import path

from . import views

app_name = "contratos"

urlpatterns = [
    path("novo/<int:aluno_pk>/", views.criar_contrato, name="criar"),
    path("<int:pk>/", views.detalhe_contrato, name="detalhe"),
    path("<int:pk>/renovar/", views.renovar_contrato, name="renovar"),
    path("<int:pk>/encerrar/", views.encerrar_contrato, name="encerrar"),
]
