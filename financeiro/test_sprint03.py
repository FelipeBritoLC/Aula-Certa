"""
Épico 30260 na Sprint 03: pagamentos (US 30345), mensalidades (US 30346,
30347), histórico e situação financeira (US 30348, 30349) e pendências
(US 30351).
"""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from accounts.models import professor_de
from agenda.models import Aula
from alunos.models import Aluno
from contratos.models import Contrato
from financeiro.models import Mensalidade, Pagamento, situacao_financeira, sugerir_valor

HOJE = timezone.localdate


def criar_aluno(professor, nome="Maria Silva", cpf="12345678901"):
    aluno = Aluno(professor=professor, nome=nome, cpf=cpf, telefone="83999999999")
    aluno.full_clean()
    aluno.save()
    return aluno


def mes(deslocamento=0):
    """Primeiro dia do mês atual deslocado em meses."""
    d = HOJE().replace(day=1)
    for _ in range(abs(deslocamento)):
        d = (d - timedelta(days=1)).replace(day=1) if deslocamento < 0 else (d + timedelta(days=32)).replace(day=1)
    return d


def lancar(aluno, valor="400.00", vencimento_em=10, competencia=None):
    return Mensalidade.lancar(
        aluno, competencia or mes(), Decimal(valor), HOJE() + timedelta(days=vencimento_em)
    )


@pytest.fixture
def maria(professor):
    return criar_aluno(professor)


# ------------------------------------------------------------- US 30346
class TestLancarMensalidade:
    def test_lancar_pela_tela(self, logado, maria):
        vencimento = HOJE() + timedelta(days=10)
        resposta = logado.post(reverse("financeiro:nova_mensalidade"), {
            "aluno": maria.pk, "competencia": mes().strftime("%Y-%m"), "valor_total": "400.00",
            "data_vencimento": vencimento.isoformat(), "observacoes": "",
        })
        assert resposta.url == reverse("financeiro:mensalidades")
        m = Mensalidade.objects.get()
        assert (m.competencia, m.valor_total, m.status) == (mes(), Decimal("400.00"), "PENDENTE")
        maria.refresh_from_db()
        assert maria.saldo_devedor == Decimal("400.00")

    def test_sugere_valor_do_contrato_e_vencimento_padrao(self, logado, professor, maria):
        Contrato.criar(maria, "MENSALIDADE", Decimal("400"), Decimal("2"), mes())
        prefs = professor_de(professor)
        prefs.dia_vencimento_padrao = 5
        prefs.save()
        resposta = logado.get(reverse("financeiro:nova_mensalidade"), {"aluno": maria.pk, "competencia": mes().strftime("%Y-%m")})
        inicial = resposta.context["form"].initial
        assert inicial["valor_total"] == Decimal("400")
        assert inicial["data_vencimento"] == mes().replace(day=5)
        assert "Valor do contrato (mensalidade fixa)." in resposta.content.decode()

    def test_sugestao_por_aula_avulsa_conta_aulas_cobraveis(self, professor, maria):
        Contrato.criar(maria, "AULA_AVULSA", Decimal("80"), Decimal("2"), mes(-1))
        competencia = mes(-1)
        for dia, status, cobravel in [(3, "REALIZADA", False), (5, "REALIZADA", False), (7, "CANCELADA", True), (9, "CANCELADA", False), (11, "FALTA", False)]:
            Aula.objects.create(professor=professor, aluno=maria, status=status, cobravel=cobravel,
                                data_hora_inicio=timezone.make_aware(timezone.datetime(competencia.year, competencia.month, dia, 14)))
        valor, explicacao = sugerir_valor(maria, competencia)
        assert valor == Decimal("240")
        assert explicacao == "3 aula(s) cobrável(is) no mês × R$ 80,00 por aula."

    def test_sem_contrato_nao_sugere_valor(self, maria):
        assert sugerir_valor(maria, mes()) == (None, "O aluno não tem contrato vigente; informe o valor.")

    def test_competencia_repetida(self, logado, maria):
        lancar(maria)
        resposta = logado.post(reverse("financeiro:nova_mensalidade"), {
            "aluno": maria.pk, "competencia": mes().strftime("%Y-%m"), "valor_total": "400.00",
            "data_vencimento": (HOJE() + timedelta(days=10)).isoformat(),
        })
        assert "Já existe mensalidade deste aluno nesta competência." in resposta.content.decode()
        assert Mensalidade.objects.count() == 1

    def test_valor_zero(self, logado, maria):
        resposta = logado.post(reverse("financeiro:nova_mensalidade"), {
            "aluno": maria.pk, "competencia": mes().strftime("%Y-%m"), "valor_total": "0",
            "data_vencimento": HOJE().isoformat(),
        })
        assert "O valor deve ser maior que zero." in resposta.content.decode()
        with pytest.raises(ValidationError):
            Mensalidade.lancar(maria, mes(), Decimal("0"), HOJE())

    def test_aluno_de_outro_professor_nao_aparece(self, logado, outro_professor):
        alheio = criar_aluno(outro_professor)
        form = logado.get(reverse("financeiro:nova_mensalidade")).context["form"]
        assert alheio not in form.fields["aluno"].queryset

    def test_lancar_ja_vencida_entra_como_vencida(self, maria):
        assert lancar(maria, vencimento_em=-3).status == "VENCIDO"


class TestVencidasAutomaticas:
    """CA-MEN-04."""

    def test_lista_marca_vencidas(self, logado, maria):
        m = lancar(maria)
        Mensalidade.objects.filter(pk=m.pk).update(data_vencimento=HOJE() - timedelta(days=1))
        resposta = logado.get(reverse("financeiro:mensalidades"))
        m.refresh_from_db()
        assert m.status == "VENCIDO"
        assert "Vencido" in resposta.content.decode()

    def test_comando_marca_vencidas(self, maria):
        m = lancar(maria)
        Mensalidade.objects.filter(pk=m.pk).update(data_vencimento=HOJE() - timedelta(days=1))
        call_command("marcar_mensalidades_vencidas", stdout=open("/dev/null", "w"))
        m.refresh_from_db()
        assert m.status == "VENCIDO"

    def test_vence_hoje_ainda_esta_no_prazo(self, maria):
        m = lancar(maria, vencimento_em=0)
        Mensalidade.marcar_vencidas()
        m.refresh_from_db()
        assert m.status == "PENDENTE"


# ------------------------------------------------------------- US 30347
class TestEditarMensalidade:
    def dados(self, m, **extra):
        d = {"competencia": m.competencia.strftime("%Y-%m"), "valor_total": str(m.valor_total),
             "data_vencimento": m.data_vencimento.isoformat(), "observacoes": ""}
        d.update(extra)
        return d

    def test_ajustar_valor_e_vencimento(self, logado, maria):
        m = lancar(maria)
        novo_venc = HOJE() + timedelta(days=15)
        resposta = logado.post(reverse("financeiro:editar_mensalidade", args=[m.pk]),
                               self.dados(m, valor_total="350.00", data_vencimento=novo_venc.isoformat()), follow=True)
        assert "Mensalidade atualizada." in resposta.content.decode()
        m.refresh_from_db()
        maria.refresh_from_db()
        assert (m.valor_total, m.data_vencimento) == (Decimal("350.00"), novo_venc)
        assert maria.saldo_devedor == Decimal("350.00")

    def test_mensalidade_paga_nao_muda(self, logado, maria):
        m = lancar(maria)
        Pagamento.registrar(m, m.valor_total, "PIX")
        resposta = logado.get(reverse("financeiro:editar_mensalidade", args=[m.pk]), follow=True)
        assert "Mensalidades pagas não podem ser alteradas." in resposta.content.decode()
        with pytest.raises(ValidationError):
            m.alterar(m.competencia, Decimal("500"), m.data_vencimento)

    def test_valor_menor_que_o_ja_pago(self, logado, maria):
        m = lancar(maria)
        Pagamento.registrar(m, Decimal("150.00"), "PIX")
        resposta = logado.post(reverse("financeiro:editar_mensalidade", args=[m.pk]), self.dados(m, valor_total="100.00"))
        assert "O valor não pode ser menor que o já pago (R$ 150,00)." in resposta.content.decode()

    def test_reduzir_ate_o_pago_quita(self, maria):
        m = lancar(maria)
        Pagamento.registrar(m, Decimal("150.00"), "PIX")
        m.alterar(m.competencia, Decimal("150.00"), m.data_vencimento)
        assert m.status == "PAGO"

    def test_adiar_vencimento_volta_para_pendente(self, maria):
        m = lancar(maria, vencimento_em=-3)
        m.alterar(m.competencia, m.valor_total, HOJE() + timedelta(days=5))
        assert m.status == "PENDENTE"

    def test_trocar_para_competencia_ja_usada(self, maria):
        lancar(maria, competencia=mes(-1))
        m = lancar(maria)
        with pytest.raises(ValidationError, match="nesta competência"):
            m.alterar(mes(-1), m.valor_total, m.data_vencimento)

    def test_mensalidade_de_outro_professor(self, logado, outro_professor):
        m = lancar(criar_aluno(outro_professor))
        assert logado.get(reverse("financeiro:editar_mensalidade", args=[m.pk])).status_code == 404


# ------------------------------------------------------------- US 30345
class TestConsultarPagamentos:
    def test_pagamentos_do_mes_com_total(self, logado, professor, maria):
        bruno = criar_aluno(professor, nome="Bruno", cpf="11122233344")
        Pagamento.registrar(lancar(maria), Decimal("400.00"), "PIX")
        Pagamento.registrar(lancar(bruno), Decimal("300.00"), "DINHEIRO")
        Pagamento.registrar(lancar(bruno, competencia=mes(-1)), Decimal("250.00"), "PIX")
        resposta = logado.get(reverse("financeiro:pagamentos"))
        assert len(resposta.context["pagamentos"]) == 3
        assert resposta.context["total"] == Decimal("950.00")
        assert "R$ 950,00" in resposta.content.decode()

    def test_filtrar_por_aluno(self, logado, professor, maria):
        bruno = criar_aluno(professor, nome="Bruno", cpf="11122233344")
        Pagamento.registrar(lancar(maria), Decimal("400.00"), "PIX")
        Pagamento.registrar(lancar(bruno), Decimal("300.00"), "PIX")
        resposta = logado.get(reverse("financeiro:pagamentos"), {"aluno": maria.pk})
        assert [p.mensalidade.aluno for p in resposta.context["pagamentos"]] == [maria]

    def test_filtrar_por_periodo(self, logado, maria):
        m = lancar(maria)
        Pagamento.registrar(m, Decimal("100.00"), "PIX", data_pagamento=date(2026, 1, 15))
        Pagamento.registrar(m, Decimal("100.00"), "PIX", data_pagamento=HOJE())
        resposta = logado.get(reverse("financeiro:pagamentos"), {"inicio": "2026-01-01", "fim": "2026-01-31"})
        assert resposta.context["total"] == Decimal("100.00")

    def test_nao_mostra_pagamentos_de_outro_professor(self, logado, outro_professor):
        Pagamento.registrar(lancar(criar_aluno(outro_professor)), Decimal("400.00"), "PIX")
        assert list(logado.get(reverse("financeiro:pagamentos")).context["pagamentos"]) == []


# ------------------------------------------------------------- US 30351
class TestPendencias:
    def test_total_a_receber_e_situacao(self, logado, professor, maria):
        bruno = criar_aluno(professor, nome="Bruno", cpf="11122233344")
        lancar(maria, "400.00", vencimento_em=10)
        lancar(bruno, "350.00", vencimento_em=5)
        lancar(maria, "400.00", vencimento_em=-10, competencia=mes(-1))
        pago = lancar(bruno, "100.00", competencia=mes(-1))
        Pagamento.registrar(pago, pago.valor_total, "PIX")
        resposta = logado.get(reverse("financeiro:pendencias"))
        assert len(resposta.context["mensalidades"]) == 3
        assert resposta.context["total"] == Decimal("1150.00")
        html = resposta.content.decode()
        assert "Vencida" in html and "No prazo" in html

    def test_filtrar_somente_vencidas(self, logado, maria):
        lancar(maria, vencimento_em=10)
        lancar(maria, vencimento_em=-10, competencia=mes(-1))
        resposta = logado.get(reverse("financeiro:pendencias"), {"situacao": "VENCIDO"})
        assert [m.status for m in resposta.context["mensalidades"]] == ["VENCIDO"]

    def test_pagamento_parcial_continua_pendente_com_saldo(self, logado, maria):
        m = lancar(maria)
        Pagamento.registrar(m, Decimal("150.00"), "PIX")
        resposta = logado.get(reverse("financeiro:pendencias"))
        assert resposta.context["total"] == Decimal("250.00")


# ------------------------------------------------------ US 30348 / 30349
class TestHistoricoESituacao:
    def test_historico_cronologico_com_saldo(self, logado, maria):
        setembro = lancar(maria, "400.00", competencia=mes(-2))
        Pagamento.registrar(setembro, Decimal("400.00"), "PIX", data_pagamento=mes(-2) + timedelta(days=5))
        outubro = lancar(maria, "400.00", competencia=mes(-1))
        Pagamento.registrar(outubro, Decimal("150.00"), "DINHEIRO", data_pagamento=mes(-1) + timedelta(days=5))
        lancar(maria, "400.00")
        resposta = logado.get(reverse("financeiro:historico", args=[maria.pk]))
        lancamentos = resposta.context["lancamentos"]
        assert [item["tipo"] for item in lancamentos] == ["Mensalidade", "Pagamento", "Mensalidade", "Pagamento", "Mensalidade"]
        assert lancamentos[-1]["saldo"] == Decimal("650.00")
        assert resposta.context["situacao"]["total_em_aberto"] == Decimal("650.00")

    def test_situacao_inadimplente_na_ficha(self, logado, maria):
        lancar(maria, vencimento_em=-10)
        html = logado.get(reverse("alunos:detalhe", args=[maria.pk])).content.decode()
        assert "situacao-financeira--inadimplente" in html and "Inadimplente" in html

    @pytest.mark.parametrize("vencimento, esperado", [(-6, "INADIMPLENTE"), (-5, "PENDENTE"), (3, "PENDENTE")])
    def test_fronteira_da_inadimplencia(self, maria, vencimento, esperado):
        lancar(maria, vencimento_em=vencimento)
        assert situacao_financeira(maria)["codigo"] == esperado

    def test_situacao_em_dia(self, maria):
        m = lancar(maria)
        Pagamento.registrar(m, m.valor_total, "PIX")
        situacao = situacao_financeira(maria)
        assert (situacao["codigo"], situacao["total_em_aberto"]) == ("EM_DIA", Decimal("0.00"))

    def test_historico_de_aluno_de_outro_professor(self, logado, outro_professor):
        assert logado.get(reverse("financeiro:historico", args=[criar_aluno(outro_professor).pk])).status_code == 404

    def test_abas_do_financeiro(self, logado):
        html = logado.get(reverse("financeiro:pagamentos")).content.decode()
        for nome in ["mensalidades", "pagamentos", "pendencias", "inadimplentes"]:
            assert reverse(f"financeiro:{nome}") in html
