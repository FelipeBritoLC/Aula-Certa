"""
Épico 30261 — Relatórios (US 30352, 30353, 30354).
"""
from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone

from agenda.models import Aula
from alunos.models import Aluno
from contratos.models import Contrato
from financeiro.models import Mensalidade, Pagamento

HOJE = timezone.localdate


def criar_aluno(professor, nome, cpf, **extra):
    aluno = Aluno(professor=professor, nome=nome, cpf=cpf, telefone="83999999999", **extra)
    aluno.full_clean()
    aluno.save()
    return aluno


def mes_anterior(d):
    return (d.replace(day=1) - timedelta(days=1)).replace(day=1)


def csv_de(resposta):
    texto = resposta.content.decode("utf-8-sig")
    return [linha.split(";") for linha in texto.strip().splitlines()]


# ------------------------------------------------------------- US 30352
class TestRelatorioAlunos:
    @pytest.fixture
    def cenario(self, professor):
        maria = criar_aluno(professor, "Maria Silva", "12345678901", disciplina="Matemática", serie_nivel="9º ano")
        Contrato.criar(maria, "MENSALIDADE", Decimal("400"), Decimal("2"), HOJE())
        criar_aluno(professor, "Bruno Costa", "11122233344", disciplina="Física")
        criar_aluno(professor, "Carla Dias", "55566677788", disciplina="Matemática", situacao="INATIVO")
        return maria

    def test_alunos_ativos(self, logado, cenario):
        resposta = logado.get(reverse("relatorios:alunos"), {"situacao": "ATIVO"})
        nomes = [l["aluno"].nome for l in resposta.context["linhas"]]
        assert nomes == ["Bruno Costa", "Maria Silva"]
        html = resposta.content.decode()
        assert "Mensalidade fixa — R$ 400,00" in html and "Sem contrato" in html

    def test_filtro_por_disciplina(self, logado, cenario):
        resposta = logado.get(reverse("relatorios:alunos"), {"disciplina": "Matemática"})
        assert [l["aluno"].nome for l in resposta.context["linhas"]] == ["Carla Dias", "Maria Silva"]
        assert ("Matemática", "Matemática") in resposta.context["form"].fields["disciplina"].choices

    def test_exportar_csv_com_os_mesmos_filtros(self, logado, cenario):
        resposta = logado.get(reverse("relatorios:alunos"), {"situacao": "ATIVO", "formato": "csv"})
        assert resposta["Content-Type"].startswith("text/csv")
        assert "relatorio-alunos.csv" in resposta["Content-Disposition"]
        linhas = csv_de(resposta)
        assert linhas[0][0] == "Aluno"
        assert [l[0] for l in linhas[1:]] == ["Bruno Costa", "Maria Silva"]
        assert linhas[2][5:] == ["Mensalidade fixa", "400,00"]

    def test_nao_mostra_alunos_de_outro_professor(self, logado, outro_professor):
        criar_aluno(outro_professor, "Alheio", "99988877766")
        assert logado.get(reverse("relatorios:alunos")).context["linhas"] == []


# ------------------------------------------------------------- US 30353
class TestRelatorioAulas:
    def test_horas_por_aluno_no_mes(self, logado, professor):
        maria = criar_aluno(professor, "Maria Silva", "12345678901")
        bruno = criar_aluno(professor, "Bruno Costa", "11122233344")
        base = timezone.make_aware(datetime(2026, 11, 2, 8, 0))
        for i in range(8):
            Aula.objects.create(professor=professor, aluno=maria, status="REALIZADA",
                                data_hora_inicio=base + timedelta(days=i % 20, hours=i), duracao_minutos=60)
        for i in range(4):
            Aula.objects.create(professor=professor, aluno=bruno, status="REALIZADA",
                                data_hora_inicio=base + timedelta(days=i, hours=10), duracao_minutos=90)
        Aula.objects.create(professor=professor, aluno=bruno, status="CANCELADA",
                            data_hora_inicio=base + timedelta(days=5, hours=12), duracao_minutos=60)
        resposta = logado.get(reverse("relatorios:aulas"), {"inicio": "2026-11-01", "fim": "2026-11-30"})
        linhas = {l["aluno"]: (l["aulas"], l["horas"]) for l in resposta.context["linhas"]}
        assert linhas == {"Maria Silva": (8, Decimal(8)), "Bruno Costa": (4, Decimal(6))}
        assert resposta.context["total_aulas"] == 12
        assert resposta.context["total_horas"] == Decimal(14)

        csv = csv_de(logado.get(reverse("relatorios:aulas"), {"inicio": "2026-11-01", "fim": "2026-11-30", "formato": "csv"}))
        assert csv[-1] == ["Total", "12", "14,00"]

    def test_periodo_padrao_e_o_mes_atual(self, logado):
        form = logado.get(reverse("relatorios:aulas")).context["form"]
        assert form.cleaned_data["inicio"] == HOJE().replace(day=1)

    def test_periodo_invalido(self, logado):
        resposta = logado.get(reverse("relatorios:aulas"), {"inicio": "2026-11-30", "fim": "2026-11-01"})
        assert "A data final deve ser igual ou posterior à inicial." in resposta.content.decode()


# ------------------------------------------------------------- US 30354
class TestRelatorioFinanceiro:
    @pytest.fixture
    def cenario(self, professor):
        maria = criar_aluno(professor, "Maria Silva", "12345678901")
        bruno = criar_aluno(professor, "Bruno Costa", "11122233344")
        atual = HOJE().replace(day=1)
        anterior = mes_anterior(atual)
        m1 = Mensalidade.lancar(maria, anterior, Decimal("400.00"), anterior.replace(day=10))
        Pagamento.registrar(m1, Decimal("400.00"), "PIX")
        Mensalidade.lancar(bruno, anterior, Decimal("300.00"), anterior.replace(day=10))  # vencida, em atraso
        m3 = Mensalidade.lancar(maria, atual, Decimal("400.00"), HOJE() + timedelta(days=10))
        Pagamento.registrar(m3, Decimal("100.00"), "PIX")
        return {"atual": atual, "anterior": anterior}

    def test_valores_por_mes(self, logado, cenario):
        resposta = logado.get(reverse("relatorios:financeiro"), {
            "inicio": cenario["anterior"].strftime("%Y-%m"), "fim": cenario["atual"].strftime("%Y-%m"),
        })
        anterior, atual = resposta.context["meses"]
        assert (anterior["faturado"], anterior["recebido"], anterior["em_aberto"], anterior["em_atraso"]) == (
            Decimal("700.00"), Decimal("400.00"), Decimal("300.00"), Decimal("300.00"))
        assert (atual["faturado"], atual["recebido"], atual["em_aberto"], atual["em_atraso"]) == (
            Decimal("400.00"), Decimal("100.00"), Decimal("300.00"), Decimal("0.00"))
        assert resposta.context["totais"]["faturado"] == Decimal("1100.00")

    def test_detalhamento_por_aluno(self, logado, cenario):
        resposta = logado.get(reverse("relatorios:financeiro"), {
            "inicio": cenario["anterior"].strftime("%Y-%m"), "fim": cenario["atual"].strftime("%Y-%m"),
        })
        por_aluno = {l["aluno"].nome: (l["faturado"], l["recebido"], l["em_aberto"]) for l in resposta.context["por_aluno"]}
        assert por_aluno == {
            "Bruno Costa": (Decimal("300.00"), Decimal("0.00"), Decimal("300.00")),
            "Maria Silva": (Decimal("800.00"), Decimal("500.00"), Decimal("300.00")),
        }

    def test_consistencia_com_o_painel(self, logado, cenario):
        """CA-RFIN-02: o mês atual bate com o painel de indicadores."""
        atual = cenario["atual"].strftime("%Y-%m")
        relatorio = logado.get(reverse("relatorios:financeiro"), {"inicio": atual, "fim": atual}).context["meses"][0]
        painel = logado.get(reverse("dashboard:index")).context
        assert relatorio["faturado"] == painel["faturamento_gerado"]
        assert relatorio["em_aberto"] == painel["valor_pendente"]

    def test_mes_sem_dados_aparece_zerado(self, logado, cenario):
        resposta = logado.get(reverse("relatorios:financeiro"), {"inicio": "2026-01", "fim": "2026-02"})
        assert [l["faturado"] for l in resposta.context["meses"]] == [Decimal("0.00"), Decimal("0.00")]

    def test_padrao_sao_os_ultimos_tres_meses(self, logado, cenario):
        assert len(logado.get(reverse("relatorios:financeiro")).context["meses"]) == 3

    def test_csv(self, logado, cenario):
        resposta = logado.get(reverse("relatorios:financeiro"), {
            "inicio": cenario["anterior"].strftime("%Y-%m"), "fim": cenario["atual"].strftime("%Y-%m"), "formato": "csv",
        })
        linhas = csv_de(resposta)
        assert linhas[0] == ["Mês", "Faturado (R$)", "Recebido (R$)", "Em aberto (R$)", "Em atraso (R$)"]
        assert linhas[-1] == ["Total", "1100,00", "500,00", "600,00", "300,00"]

    def test_grafico_recebe_os_dados(self, logado, cenario):
        resposta = logado.get(reverse("relatorios:financeiro"))
        html = resposta.content.decode()
        assert 'id="relatorio-financeiro-dados"' in html
        assert "js/relatorio-financeiro.js" in html
        assert resposta.context["grafico"]["faturado"][-1] == 400.0

    def test_periodo_invalido(self, logado):
        resposta = logado.get(reverse("relatorios:financeiro"), {"inicio": "2026-11", "fim": "2026-01"})
        assert "O mês final deve ser igual ou posterior ao inicial." in resposta.content.decode()
        resposta = logado.get(reverse("relatorios:financeiro"), {"inicio": "2023-01", "fim": "2026-01"})
        assert "no máximo 24 meses" in resposta.content.decode()

    def test_isolamento(self, logado, outro_professor):
        alheio = criar_aluno(outro_professor, "Alheio", "99988877766")
        Mensalidade.lancar(alheio, HOJE().replace(day=1), Decimal("999.00"), HOJE())
        resposta = logado.get(reverse("relatorios:financeiro"))
        assert resposta.context["totais"]["faturado"] == Decimal("0.00")
        assert resposta.context["por_aluno"] == []


class TestIndiceEMenu:
    def test_indice_e_menu(self, logado):
        html = logado.get(reverse("relatorios:indice")).content.decode()
        for nome in ["alunos", "aulas", "financeiro"]:
            assert reverse(f"relatorios:{nome}") in html
        assert reverse("relatorios:indice") in logado.get(reverse("dashboard:index")).content.decode()

    @pytest.mark.parametrize("rota", ["relatorios:indice", "relatorios:alunos", "relatorios:aulas", "relatorios:financeiro"])
    def test_exige_login(self, client, db, rota):
        assert client.get(reverse(rota)).status_code == 302
