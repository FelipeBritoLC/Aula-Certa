"""
Épicos 30258/30270 na Sprint 03: agenda recorrente (US 30334), remarcação
(US 30335), cancelamento (US 30336), falta (US 30340/30341) e histórico
(US 30342/30343).
"""
from datetime import date, datetime, time, timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils import timezone

from accounts.models import professor_de
from agenda.models import Aula
from agenda.recorrencia import datas_da_recorrencia, gerar_aulas_recorrentes
from alunos.models import Aluno
from contratos.models import Contrato

CONTEUDO = "Frações: soma e subtração com denominadores diferentes, exercícios 1 a 12."


def criar_aluno(professor, nome="Maria Silva", cpf="12345678901", **extra):
    aluno = Aluno(professor=professor, nome=nome, cpf=cpf, telefone="83999999999", **extra)
    aluno.full_clean()
    aluno.save()
    return aluno


def com_contrato(aluno, inicio=None):
    Contrato.criar(aluno, "MENSALIDADE", Decimal("400"), Decimal("2"), inicio or timezone.localdate())
    return aluno


def em(dias, hora=14, minuto=0):
    return (timezone.localtime() + timedelta(days=dias)).replace(hour=hora, minute=minuto, second=0, microsecond=0)


def criar_aula(professor, aluno, inicio=None, **extra):
    aula = Aula(professor=professor, aluno=aluno, data_hora_inicio=inicio or em(2), **extra)
    aula.full_clean()
    aula.save()
    return aula


def proxima(dia_semana, a_partir=None):
    """Próxima data (depois de amanhã em diante) que cai no dia da semana (0 = segunda)."""
    dia = (a_partir or timezone.localdate()) + timedelta(days=2)
    while dia.weekday() != dia_semana:
        dia += timedelta(days=1)
    return dia


@pytest.fixture
def maria(professor):
    return com_contrato(criar_aluno(professor))


# ------------------------------------------------------------- US 30334
class TestAgendaRecorrente:
    def test_datas_da_recorrencia(self):
        # terças e quintas de 03/11/2026 a 28/11/2026 = 8 datas
        datas = list(datas_da_recorrencia(["1", "3"], date(2026, 11, 3), date(2026, 11, 28)))
        assert len(datas) == 8
        assert datas[0] == date(2026, 11, 3) and datas[-1] == date(2026, 11, 26)

    def test_gera_aulas_semanais(self, maria):
        inicio = proxima(1)  # terça
        resultado = gerar_aulas_recorrentes(
            maria, ["1", "3"], time(14, 0), 60, "PRESENCIAL", "", inicio, inicio + timedelta(days=25)
        )
        assert len(resultado.criadas) == 8
        assert resultado.conflitos == []
        assert all(a.status == "AGENDADA" for a in resultado.criadas)
        assert {timezone.localtime(a.data_hora_inicio).weekday() for a in resultado.criadas} == {1, 3}

    def test_ocorrencia_em_conflito_nao_e_criada(self, professor, maria):
        inicio = proxima(1)
        quinta = inicio + timedelta(days=9)
        outro = criar_aluno(professor, nome="Bruno", cpf="11122233344")
        criar_aula(professor, outro, timezone.make_aware(datetime.combine(quinta, time(14, 0))))
        resultado = gerar_aulas_recorrentes(
            maria, ["1", "3"], time(14, 0), 60, "PRESENCIAL", "", inicio, inicio + timedelta(days=25)
        )
        assert len(resultado.criadas) == 7
        assert [timezone.localtime(c).date() for c in resultado.conflitos] == [quinta]

    def test_sem_contrato_vigente(self, professor):
        aluno = criar_aluno(professor, cpf="55566677788")
        with pytest.raises(ValidationError, match="contrato vigente"):
            gerar_aulas_recorrentes(aluno, ["0"], time(9, 0), 60, "ONLINE", "", proxima(0), proxima(0))

    def test_ignora_datas_no_passado_e_antes_do_contrato(self, professor):
        aluno = com_contrato(criar_aluno(professor, cpf="55566677788"), inicio=timezone.localdate() + timedelta(days=10))
        hoje = timezone.localdate()
        resultado = gerar_aulas_recorrentes(
            aluno, [str(d) for d in range(7)], time(10, 0), 60, "ONLINE", "",
            hoje - timedelta(days=2), hoje + timedelta(days=12),
        )
        assert len(resultado.no_passado) >= 2
        assert resultado.antes_do_contrato
        assert all(timezone.localtime(a.data_hora_inicio).date() >= aluno.contrato_vigente.data_inicio for a in resultado.criadas)

    def test_periodo_maior_que_seis_meses(self, maria):
        with pytest.raises(ValidationError, match="6 meses"):
            gerar_aulas_recorrentes(maria, ["0"], time(9, 0), 60, "ONLINE", "", proxima(0), proxima(0) + timedelta(days=200))

    def test_pela_tela(self, logado, maria):
        inicio = proxima(1)
        resposta = logado.post(reverse("agenda:recorrente"), {
            "aluno": maria.pk, "dias_semana": ["1", "3"], "horario": "14:00", "duracao_minutos": 60,
            "modalidade": "PRESENCIAL", "local": "", "inicio": inicio.isoformat(),
            "fim": (inicio + timedelta(days=25)).isoformat(),
        })
        assert resposta.status_code == 200
        assert "8 aulas criadas" in resposta.content.decode()
        assert Aula.objects.filter(aluno=maria).count() == 8

    def test_pela_tela_aluno_sem_contrato(self, logado, professor):
        aluno = criar_aluno(professor, cpf="55566677788")
        resposta = logado.post(reverse("agenda:recorrente"), {
            "aluno": aluno.pk, "dias_semana": ["1"], "horario": "14:00", "duracao_minutos": 60,
            "modalidade": "PRESENCIAL", "inicio": proxima(1).isoformat(), "fim": proxima(1).isoformat(),
        })
        assert "É preciso um contrato vigente para gerar a agenda recorrente." in resposta.content.decode()
        assert not Aula.objects.exists()

    def test_tela_valida_dias_e_periodo(self, logado, maria):
        resposta = logado.post(reverse("agenda:recorrente"), {
            "aluno": maria.pk, "horario": "14:00", "duracao_minutos": 60, "modalidade": "PRESENCIAL",
            "inicio": proxima(1).isoformat(), "fim": (proxima(1) - timedelta(days=3)).isoformat(),
        })
        html = resposta.content.decode()
        assert "Escolha pelo menos um dia da semana." in html
        assert "A data final deve ser igual ou posterior à inicial." in html

    def test_tela_avisa_quando_ninguem_tem_contrato(self, logado, professor):
        criar_aluno(professor)
        html = logado.get(reverse("agenda:recorrente")).content.decode()
        assert "Nenhum aluno ativo tem contrato vigente." in html
        assert "(sem contrato vigente)" in html


# ------------------------------------------------------------- US 30335
class TestRemarcar:
    def test_remarcar_guarda_data_original_e_motivo(self, logado, professor, maria):
        aula = criar_aula(professor, maria, em(3, 14))
        nova = em(4, 16)
        resposta = logado.post(reverse("agenda:remarcar", args=[aula.pk]),
                               {"data_hora_inicio": nova.strftime("%Y-%m-%dT%H:%M"), "motivo": "Aluna em prova"})
        assert resposta.status_code == 302
        aula.refresh_from_db()
        assert timezone.localtime(aula.data_hora_inicio) == nova
        assert timezone.localtime(aula.data_hora_original) == em(3, 14)
        html = logado.get(reverse("agenda:detalhe", args=[aula.pk])).content.decode()
        assert "data original" in html and "Aluna em prova" in html

    def test_segunda_remarcacao_mantem_a_primeira_data(self, professor, maria):
        aula = criar_aula(professor, maria, em(3, 14))
        aula.remarcar(em(4, 14), "Motivo 1")
        aula.remarcar(em(5, 14), "Motivo 2")
        assert timezone.localtime(aula.data_hora_original) == em(3, 14)
        assert aula.motivo_remarcacao == "Motivo 2"

    def test_remarcar_para_horario_ocupado(self, logado, professor, maria):
        criar_aula(professor, maria, em(4, 16))
        aula = criar_aula(professor, maria, em(3, 14))
        resposta = logado.post(reverse("agenda:remarcar", args=[aula.pk]),
                               {"data_hora_inicio": em(4, 16, 30).strftime("%Y-%m-%dT%H:%M"), "motivo": "Troca"})
        assert "Conflito de horário" in resposta.content.decode()
        aula.refresh_from_db()
        assert timezone.localtime(aula.data_hora_inicio) == em(3, 14) and aula.data_hora_original is None

    def test_motivo_obrigatorio_e_data_retroativa(self, logado, professor, maria):
        aula = criar_aula(professor, maria)
        sem_motivo = logado.post(reverse("agenda:remarcar", args=[aula.pk]),
                                 {"data_hora_inicio": em(5).strftime("%Y-%m-%dT%H:%M"), "motivo": ""})
        assert "Informe o motivo da remarcação." in sem_motivo.content.decode()
        ontem = timezone.localtime() - timedelta(days=1)
        retro = logado.post(reverse("agenda:remarcar", args=[aula.pk]),
                            {"data_hora_inicio": ontem.strftime("%Y-%m-%dT%H:%M"), "motivo": "x"})
        assert "retroativa" in retro.content.decode()

    def test_mesma_data(self, professor, maria):
        aula = criar_aula(professor, maria)
        with pytest.raises(ValidationError, match="diferente"):
            aula.remarcar(aula.data_hora_inicio, "Nada muda")

    def test_aula_realizada_nao_remarca(self, logado, professor, maria):
        aula = criar_aula(professor, maria)
        aula.registrar_como_realizada(CONTEUDO)
        assert logado.get(reverse("agenda:remarcar", args=[aula.pk])).status_code == 302
        with pytest.raises(ValidationError):
            aula.remarcar(em(6), "Tentativa")


# ------------------------------------------------------------- US 30336
class TestCancelar:
    def test_cancelar_com_antecedencia(self, logado, professor, maria):
        aula = criar_aula(professor, maria, em(3))
        tela = logado.get(reverse("agenda:cancelar", args=[aula.pk])).content.decode()
        assert "dentro do prazo" in tela
        resposta = logado.post(reverse("agenda:cancelar", args=[aula.pk]), {"motivo": "Viagem"}, follow=True)
        aula.refresh_from_db()
        assert aula.status == "CANCELADA" and not aula.cobravel and aula.motivo_cancelamento == "Viagem"
        assert "O horário ficou livre" in resposta.content.decode()

    def test_cancelar_em_cima_da_hora_e_cobravel(self, logado, professor, maria):
        aula = criar_aula(professor, maria, timezone.now() + timedelta(hours=5))
        tela = logado.get(reverse("agenda:cancelar", args=[aula.pk])).content.decode()
        assert "Cancelamento fora do prazo: a aula será cobrada." in tela
        resposta = logado.post(reverse("agenda:cancelar", args=[aula.pk]), {"motivo": "Imprevisto"}, follow=True)
        aula.refresh_from_db()
        assert aula.cobravel
        assert "ela será cobrada" in resposta.content.decode()

    def test_fronteira_da_antecedencia(self, professor, maria):
        professor_de(professor)  # 24 h padrão
        aula = criar_aula(professor, maria, timezone.now() + timedelta(days=2))
        agora = aula.data_hora_inicio - timedelta(hours=24)
        assert not aula.cancelamento_seria_cobravel(agora)
        assert aula.cancelamento_seria_cobravel(agora + timedelta(minutes=1))

    def test_usa_a_antecedencia_das_preferencias(self, professor, maria):
        prefs = professor_de(professor)
        prefs.antecedencia_minima_cancelamento_horas = 2
        prefs.save()
        aula = criar_aula(professor, maria, timezone.now() + timedelta(hours=5))
        assert not aula.cancelamento_seria_cobravel()

    def test_horario_cancelado_fica_livre(self, professor, maria):
        aula = criar_aula(professor, maria, em(3))
        aula.cancelar("Viagem")
        nova = criar_aula(professor, maria, em(3))
        assert nova.pk

    def test_motivo_obrigatorio(self, logado, professor, maria):
        aula = criar_aula(professor, maria)
        resposta = logado.post(reverse("agenda:cancelar", args=[aula.pk]), {"motivo": "  "})
        assert "Informe o motivo do cancelamento." in resposta.content.decode()
        with pytest.raises(ValidationError):
            aula.cancelar("")

    def test_so_aula_agendada(self, logado, professor, maria):
        aula = criar_aula(professor, maria)
        aula.cancelar("Viagem")
        assert logado.post(reverse("agenda:cancelar", args=[aula.pk]), {"motivo": "x"}).status_code == 302
        with pytest.raises(ValidationError):
            aula.cancelar("De novo")

    def test_cancelada_aparece_riscada_na_agenda(self, logado, professor, maria):
        aula = criar_aula(professor, maria, em(2))
        aula.cancelar("Viagem")
        dia = timezone.localtime(aula.data_hora_inicio).date()
        html = logado.get(reverse("agenda:listar"), {"visao": "dia", "data": dia.isoformat()}).content.decode()
        assert "aula--cancelada" in html


# ------------------------------------------------------ US 30340 / 30341
class TestFaltas:
    def test_registrar_falta_exige_tipo(self, logado, professor, maria):
        aula = criar_aula(professor, maria)
        resposta = logado.post(reverse("agenda:registrar_falta", args=[aula.pk]), {"observacoes": "x"})
        assert "Informe se a falta é justificada ou não justificada." in resposta.content.decode()
        aula.refresh_from_db()
        assert aula.status == "AGENDADA"

    def test_registrar_falta_justificada(self, logado, professor, maria):
        aula = criar_aula(professor, maria)
        resposta = logado.post(reverse("agenda:registrar_falta", args=[aula.pk]),
                               {"tipo_falta": "JUSTIFICADA", "observacoes": "Atestado médico"}, follow=True)
        assert "Falta registrada (justificada)." in resposta.content.decode()
        assert "Tipo de falta:</strong> Justificada" in resposta.content.decode()

    def _faltas(self, professor, aluno, tipos):
        for i, tipo in enumerate(tipos):
            aula = criar_aula(professor, aluno, em(2 + i))
            aula.registrar_falta(justificada=(tipo == "J"))

    def test_consultar_faltas_com_totais(self, logado, professor, maria):
        self._faltas(professor, maria, ["J", "J", "N"])
        fim = (timezone.localdate() + timedelta(days=10)).isoformat()
        resposta = logado.get(reverse("agenda:faltas"), {"aluno": maria.pk, "inicio": timezone.localdate().isoformat(), "fim": fim})
        assert len(resposta.context["faltas"]) == 3
        assert resposta.context["totais"] == {"justificadas": 2, "nao_justificadas": 1}

    def test_filtro_por_aluno_e_periodo(self, logado, professor, maria):
        bruno = criar_aluno(professor, nome="Bruno", cpf="11122233344")
        self._faltas(professor, maria, ["J"])
        self._faltas(professor, bruno, ["N"])
        hoje = timezone.localdate()
        por_aluno = logado.get(reverse("agenda:faltas"), {"aluno": bruno.pk, "inicio": hoje.isoformat(), "fim": (hoje + timedelta(days=10)).isoformat()})
        assert [a.aluno for a in por_aluno.context["faltas"]] == [bruno]
        fora = logado.get(reverse("agenda:faltas"), {"inicio": "2020-01-01", "fim": "2020-01-31"})
        assert list(fora.context["faltas"]) == []

    def test_padrao_e_o_mes_atual(self, logado):
        form = logado.get(reverse("agenda:faltas")).context["form"]
        assert form.cleaned_data["inicio"] == timezone.localdate().replace(day=1)

    def test_nao_mostra_faltas_de_outro_professor(self, logado, outro_professor):
        alheio = com_contrato(criar_aluno(outro_professor))
        aula = criar_aula(outro_professor, alheio)
        aula.registrar_falta(justificada=True)
        resposta = logado.get(reverse("agenda:faltas"), {"inicio": "2020-01-01", "fim": "2030-12-31"})
        assert list(resposta.context["faltas"]) == []


# ------------------------------------------------------ US 30342 / 30343
class TestHistorico:
    def _aulas(self, professor, aluno, n):
        aulas = []
        for i in range(n):
            aulas.append(criar_aula(professor, aluno, em(2 + i)))
        return aulas

    def test_historico_paginado_mais_recentes_primeiro(self, logado, professor, maria):
        self._aulas(professor, maria, 15)
        pagina1 = logado.get(reverse("agenda:historico", args=[maria.pk]))
        assert len(pagina1.context["page_obj"]) == 10
        datas = [a.data_hora_inicio for a in pagina1.context["page_obj"]]
        assert datas == sorted(datas, reverse=True)
        pagina2 = logado.get(reverse("agenda:historico", args=[maria.pk]), {"page": 2})
        assert len(pagina2.context["page_obj"]) == 5

    def test_filtro_por_situacao_e_mantido_na_paginacao(self, logado, professor, maria):
        aulas = self._aulas(professor, maria, 14)
        for aula in aulas[:12]:
            aula.registrar_falta(justificada=False)
        resposta = logado.get(reverse("agenda:historico", args=[maria.pk]), {"situacao": "FALTA"})
        assert resposta.context["page_obj"].paginator.count == 12
        assert "situacao=FALTA&page=2" in resposta.content.decode()

    def test_filtro_por_periodo(self, logado, professor, maria):
        aulas = self._aulas(professor, maria, 5)
        dia = timezone.localtime(aulas[2].data_hora_inicio).date().isoformat()
        resposta = logado.get(reverse("agenda:historico", args=[maria.pk]), {"inicio": dia, "fim": dia})
        assert list(resposta.context["page_obj"]) == [aulas[2]]

    def test_ficha_tem_link_para_historico(self, logado, maria):
        html = logado.get(reverse("alunos:detalhe", args=[maria.pk])).content.decode()
        assert reverse("agenda:historico", args=[maria.pk]) in html

    def test_aluno_de_outro_professor(self, logado, outro_professor):
        alheio = criar_aluno(outro_professor)
        assert logado.get(reverse("agenda:historico", args=[alheio.pk])).status_code == 404
