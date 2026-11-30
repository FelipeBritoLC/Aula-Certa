"""Comando seed_demo: cenário de demonstração usado no manual e na apresentação."""
from io import StringIO

import pytest
from django.contrib.auth.models import User
from django.core.management import call_command

from agenda.models import Aula
from alunos.models import Aluno
from contratos.models import Contrato
from dashboard.management.commands.seed_demo import EMAIL
from financeiro.models import Mensalidade, situacao_financeira

pytestmark = pytest.mark.django_db


def rodar(*args):
    saida = StringIO()
    call_command("seed_demo", *args, stdout=saida)
    return saida.getvalue()


def test_cria_cenario_completo(monkeypatch):
    monkeypatch.setenv("AULACERTA_SEED_PASSWORD", "Demo-Senha-2026")
    assert "criado" in rodar()
    usuario = User.objects.get(username=EMAIL)
    assert usuario.check_password("Demo-Senha-2026")
    assert Aluno.objects.filter(professor=usuario).count() == 4
    assert Contrato.objects.filter(professor=usuario, status="VIGENTE").count() == 3
    assert set(Aula.objects.filter(professor=usuario).values_list("status", flat=True)) == {
        "REALIZADA", "AGENDADA", "FALTA", "CANCELADA"}
    bruno = Aluno.objects.get(professor=usuario, nome="Bruno Costa")
    Mensalidade.marcar_vencidas()
    assert situacao_financeira(bruno)["codigo"] == "INADIMPLENTE"


def test_sem_senha_cria_usuario_sem_senha_utilizavel(monkeypatch):
    monkeypatch.delenv("AULACERTA_SEED_PASSWORD", raising=False)
    rodar()
    assert not User.objects.get(username=EMAIL).has_usable_password()


def test_e_idempotente_e_recria(monkeypatch):
    monkeypatch.delenv("AULACERTA_SEED_PASSWORD", raising=False)
    rodar()
    aulas = Aula.objects.count()
    assert "já existe" in rodar()
    assert Aula.objects.count() == aulas
    rodar("--recriar")
    assert User.objects.filter(username=EMAIL).count() == 1
    assert Aula.objects.count() == aulas


def test_nenhum_pagamento_no_futuro_no_inicio_do_mes(monkeypatch):
    """Rodado no dia 1º, o cenário não pode registrar pagamento com data futura."""
    from datetime import date
    from unittest import mock

    from financeiro.models import Pagamento

    monkeypatch.delenv("AULACERTA_SEED_PASSWORD", raising=False)
    with mock.patch("django.utils.timezone.localdate", return_value=date(2026, 12, 1)):
        rodar()
    assert not Pagamento.objects.filter(data_pagamento__gt=date(2026, 12, 1)).exists()
