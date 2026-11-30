from django.urls import path

from . import views

app_name = "financeiro"

urlpatterns = [
    path("mensalidades/", views.listar_mensalidades, name="mensalidades"),
    path("mensalidades/nova/", views.nova_mensalidade, name="nova_mensalidade"),
    path("mensalidades/<int:pk>/editar/", views.editar_mensalidade, name="editar_mensalidade"),
    path("mensalidades/<int:mensalidade_id>/pagar/", views.registrar_pagamento, name="pagar"),
    path("pagamentos/", views.listar_pagamentos, name="pagamentos"),
    path("pendencias/", views.pendencias, name="pendencias"),
    path("inadimplentes/", views.identificar_inadimplentes, name="inadimplentes"),
    path("aluno/<int:aluno_pk>/", views.historico_financeiro, name="historico"),
]
