"""
Épico 30271 — Gestão de Contratos (US 30327, 30329, 30330, 30331).
"""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from agenda.models import Aula
from alunos.models import Aluno
from contratos.models import Contrato, Vigencia

HOJE = timezone.localdate


def criar_aluno(professor, cpf="12345678901", **extra):
    aluno = Aluno(professor=professor, nome="Maria Silva", cpf=cpf, telefone="83999999999", **extra)
    aluno.full_clean()
    aluno.save()
    return aluno


def contrato_padrao(aluno, inicio=None, valor="400.00"):
    return Contrato.criar(
        aluno=aluno, modalidade="MENSALIDADE", valor=Decimal(valor),
        carga_horaria_semanal=Decimal("2"), data_inicio=inicio or HOJE(),
    )


def form(**extra):
    dados = {"modalidade": "MENSALIDADE", "valor": "400.00", "carga_horaria_semanal": "2",
             "data_inicio": HOJE().isoformat()}
    dados.update(extra)
    return dados


@pytest.fixture
def aluno(professor):
    return criar_aluno(professor)


# ------------------------------------------------------------- US 30327
class TestCriarContrato:
    def test_criar_contrato_pela_tela(self, logado, aluno):
        resposta = logado.post(reverse("contratos:criar", args=[aluno.pk]), form())
        contrato = Contrato.objects.get()
        assert resposta.url == reverse("contratos:detalhe", args=[contrato.pk])
        assert contrato.vigente and contrato.professor == aluno.professor
        vigencia = contrato.vigencia_atual
        assert (vigencia.modalidade, vigencia.valor, vigencia.carga_horaria_semanal) == (
            "MENSALIDADE", Decimal("400.00"), Decimal("2.0")
        )

    def test_contrato_aparece_na_ficha(self, logado, aluno):
        contrato_padrao(aluno)
        html = logado.get(reverse("alunos:detalhe", args=[aluno.pk])).content.decode()
        assert "Mensalidade fixa" in html and "R$ 400,00" in html and "Ver contrato" in html

    def test_ficha_sem_contrato_oferece_criar(self, logado, aluno):
        html = logado.get(reverse("alunos:detalhe", args=[aluno.pk])).content.decode()
        assert "Nenhum contrato vigente." in html
        assert reverse("contratos:criar", args=[aluno.pk]) in html

    def test_aluno_ja_tem_contrato_vigente(self, logado, aluno):
        contrato_padrao(aluno)
        resposta = logado.post(reverse("contratos:criar", args=[aluno.pk]), form())
        assert "O aluno já possui um contrato vigente." in resposta.content.decode()
        assert Contrato.objects.count() == 1

    def test_banco_impede_dois_contratos_vigentes(self, aluno):
        contrato_padrao(aluno)
        with pytest.raises(IntegrityError), transaction.atomic():
            Contrato.objects.create(professor=aluno.professor, aluno=aluno, data_inicio=HOJE())

    @pytest.mark.parametrize("valor", ["0", "-10"])
    def test_valor_invalido(self, logado, aluno, valor):
        resposta = logado.post(reverse("contratos:criar", args=[aluno.pk]), form(valor=valor))
        assert "O valor deve ser maior que zero." in resposta.content.decode()
        assert not Contrato.objects.exists()

    def test_valor_zero_tambem_e_barrado_no_modelo(self, aluno):
        with pytest.raises(ValidationError):
            Contrato.criar(aluno, "MENSALIDADE", Decimal("0"), Decimal("2"), HOJE())

    def test_carga_horaria_invalida(self, logado, aluno):
        resposta = logado.post(reverse("contratos:criar", args=[aluno.pk]), form(carga_horaria_semanal="0"))
        assert resposta.context["form"].errors.get("carga_horaria_semanal")

    def test_aluno_inativo_nao_recebe_contrato(self, logado, professor):
        inativo = criar_aluno(professor, cpf="11122233344", situacao="INATIVO")
        resposta = logado.post(reverse("contratos:criar", args=[inativo.pk]), form())
        assert "Só é possível criar contrato para aluno ativo." in resposta.content.decode()

    def test_valor_inicial_sugerido_pelo_valor_hora(self, logado, professor):
        aluno = criar_aluno(professor, cpf="11122233344", valor_hora=Decimal("90.00"))
        resposta = logado.get(reverse("contratos:criar", args=[aluno.pk]))
        assert resposta.context["form"].initial["valor"] == Decimal("90.00")

    def test_aluno_de_outro_professor(self, logado, outro_professor):
        alheio = criar_aluno(outro_professor)
        assert logado.post(reverse("contratos:criar", args=[alheio.pk]), form()).status_code == 404


# ------------------------------------------------------------- US 30329
class TestVisualizarContrato:
    def test_detalhe_mostra_condicoes_e_historico(self, logado, aluno):
        contrato = contrato_padrao(aluno, inicio=HOJE() - timedelta(days=30))
        contrato.renovar("MENSALIDADE", Decimal("450.00"), Decimal("2"), HOJE())
        html = logado.get(reverse("contratos:detalhe", args=[contrato.pk])).content.decode()
        for texto in ["Mensalidade fixa", "R$ 450,00", "R$ 400,00", "Histórico de vigências", "Vigente", "em vigor"]:
            assert texto in html, texto

    def test_contrato_de_outro_professor(self, logado, outro_professor):
        contrato = contrato_padrao(criar_aluno(outro_professor))
        assert logado.get(reverse("contratos:detalhe", args=[contrato.pk])).status_code == 404

    def test_exige_login(self, client, aluno):
        contrato = contrato_padrao(aluno)
        assert client.get(reverse("contratos:detalhe", args=[contrato.pk])).status_code == 302


# ------------------------------------------------------------- US 30330
class TestRenovarContrato:
    def test_renovar_preserva_historico(self, logado, aluno):
        inicio = HOJE() - timedelta(days=30)
        contrato = contrato_padrao(aluno, inicio=inicio)
        nova = HOJE() + timedelta(days=1)
        resposta = logado.post(
            reverse("contratos:renovar", args=[contrato.pk]),
            form(valor="450.00", data_inicio=nova.isoformat()),
        )
        assert resposta.status_code == 302
        antiga, atual = contrato.vigencias.order_by("data_inicio")
        assert antiga.valor == Decimal("400.00") and antiga.data_fim == HOJE()
        assert atual.valor == Decimal("450.00") and atual.data_inicio == nova and atual.data_fim is None
        # hoje ainda vale a condição antiga; a nova aparece como próxima
        assert contrato.vigencia_atual == antiga
        assert contrato.proxima_vigencia == atual

    def test_data_anterior_a_vigencia_atual(self, logado, aluno):
        contrato = contrato_padrao(aluno)
        resposta = logado.post(
            reverse("contratos:renovar", args=[contrato.pk]),
            form(data_inicio=(HOJE() - timedelta(days=10)).isoformat()),
        )
        assert "deve começar depois do início da vigência atual" in resposta.content.decode()
        assert contrato.vigencias.count() == 1

    def test_mesma_data_da_vigencia_atual(self, aluno):
        contrato = contrato_padrao(aluno)
        with pytest.raises(ValidationError):
            contrato.renovar("MENSALIDADE", Decimal("450"), Decimal("2"), HOJE())

    def test_tela_vem_com_as_condicoes_atuais(self, logado, aluno):
        contrato = contrato_padrao(aluno)
        initial = logado.get(reverse("contratos:renovar", args=[contrato.pk])).context["form"].initial
        assert initial["valor"] == Decimal("400.00")

    def test_contrato_encerrado_nao_renova(self, logado, aluno):
        contrato = contrato_padrao(aluno, inicio=HOJE() - timedelta(days=5))
        contrato.encerrar(HOJE(), "Fim")
        assert logado.get(reverse("contratos:renovar", args=[contrato.pk])).status_code == 302
        with pytest.raises(ValidationError):
            contrato.renovar("MENSALIDADE", Decimal("450"), Decimal("2"), HOJE() + timedelta(days=1))

    def test_vigencia_em_uma_data(self, aluno):
        contrato = contrato_padrao(aluno, inicio=date(2026, 11, 1))
        contrato.renovar("MENSALIDADE", Decimal("450"), Decimal("2"), date(2026, 12, 1))
        assert contrato.vigencia_em(date(2026, 11, 30)).valor == Decimal("400")
        assert contrato.vigencia_em(date(2026, 12, 1)).valor == Decimal("450")
        assert contrato.vigencia_em(date(2026, 10, 31)) is None


# ------------------------------------------------------------- US 30331
class TestEncerrarContrato:
    def test_encerrar_lista_aulas_futuras(self, logado, aluno, professor):
        contrato = contrato_padrao(aluno, inicio=HOJE() - timedelta(days=30))
        base = timezone.localtime() + timedelta(days=3)
        for dias in (0, 7, 14):
            aula = Aula(professor=professor, aluno=aluno,
                        data_hora_inicio=(base + timedelta(days=dias)).replace(hour=14, minute=0, second=0, microsecond=0))
            aula.full_clean()
            aula.save()
        resposta = logado.post(
            reverse("contratos:encerrar", args=[contrato.pk]),
            {"data_encerramento": HOJE().isoformat(), "motivo": "Mudança de cidade"},
            follow=True,
        )
        contrato.refresh_from_db()
        assert contrato.status == "ENCERRADO" and contrato.motivo_encerramento == "Mudança de cidade"
        html = resposta.content.decode()
        assert "Há 3 aula(s) agendada(s) depois do encerramento" in html
        assert "Aulas agendadas depois do encerramento" in html
        assert contrato.aulas_apos_encerramento().count() == 3

    def test_motivo_obrigatorio(self, logado, aluno):
        contrato = contrato_padrao(aluno)
        resposta = logado.post(
            reverse("contratos:encerrar", args=[contrato.pk]),
            {"data_encerramento": HOJE().isoformat(), "motivo": ""},
        )
        assert "Informe o motivo do encerramento." in resposta.content.decode()
        contrato.refresh_from_db()
        assert contrato.vigente

    def test_motivo_so_com_espacos_no_modelo(self, aluno):
        contrato = contrato_padrao(aluno)
        with pytest.raises(ValidationError) as exc:
            contrato.encerrar(HOJE(), "   ")
        assert "motivo" in exc.value.message_dict

    def test_data_antes_do_inicio(self, logado, aluno):
        contrato = contrato_padrao(aluno)
        resposta = logado.post(
            reverse("contratos:encerrar", args=[contrato.pk]),
            {"data_encerramento": (HOJE() - timedelta(days=1)).isoformat(), "motivo": "Teste"},
        )
        assert "não pode ser anterior ao início do contrato" in resposta.content.decode()

    def test_encerrar_antes_de_renovacao_futura_descarta_a_renovacao(self, aluno):
        contrato = contrato_padrao(aluno, inicio=HOJE() - timedelta(days=30))
        contrato.renovar("MENSALIDADE", Decimal("450"), Decimal("2"), HOJE() + timedelta(days=10))
        contrato.encerrar(HOJE(), "Desistência")
        assert contrato.vigencias.count() == 1
        assert contrato.vigencias.get().data_fim == HOJE()

    def test_aluno_pode_ter_novo_contrato_apos_encerrar(self, aluno):
        contrato_padrao(aluno, inicio=HOJE() - timedelta(days=30)).encerrar(HOJE(), "Pausa")
        novo = contrato_padrao(aluno, inicio=HOJE() + timedelta(days=1))
        assert aluno.contrato_vigente == novo

    def test_encerrado_nao_encerra_de_novo(self, logado, aluno):
        contrato = contrato_padrao(aluno)
        contrato.encerrar(HOJE(), "Fim")
        assert logado.get(reverse("contratos:encerrar", args=[contrato.pk])).status_code == 302
        with pytest.raises(ValidationError):
            contrato.encerrar(HOJE(), "De novo")

    def test_ficha_lista_contratos_encerrados(self, logado, aluno):
        contrato_padrao(aluno).encerrar(HOJE(), "Fim")
        html = logado.get(reverse("alunos:detalhe", args=[aluno.pk])).content.decode()
        assert "Contratos encerrados" in html

    def test_vigencia_str_e_contrato_str(self, aluno):
        contrato = contrato_padrao(aluno, inicio=date(2026, 11, 1))
        assert str(contrato) == "Contrato de Maria Silva desde 01/11/2026"
        assert str(Vigencia.objects.get()).startswith("Mensalidade fixa — R$ 400.00")
