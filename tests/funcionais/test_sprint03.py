"""
Casos de teste funcionais da Sprint 03 (CT51–CT106).

Um caso por cenário BDD do planejamento da Sprint 03 (OpenProject), pelas
telas e com login real. Especificação: docs/testes/casos-sprint03.md.
"""
import re
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core import mail
from django.utils import timezone

from accounts.models import professor_de
from agenda.models import Aula
from alunos.models import Aluno
from contratos.models import Contrato
from financeiro.models import Mensalidade, Pagamento

from .apoio import (  # noqa: F401 (fixtures)
    CONTEUDO_VALIDO,
    SENHA,
    criar_aluno,
    criar_aula,
    hasher_rapido,
    horario,
    navegador,
    outro_professor,
    professor,
)

SENHA_NOVA = "Aula-Certa-2026"
HOJE = timezone.localdate


def cadastro(**extra):
    dados = {"nome": "Ana Lima", "email": "ana@email.com", "senha": SENHA_NOVA, "confirmacao": SENHA_NOVA}
    dados.update(extra)
    return dados


def com_contrato(aluno, modalidade="MENSALIDADE", valor="400", inicio=None):
    Contrato.criar(aluno, modalidade, Decimal(valor), Decimal("2"), inicio or HOJE())
    return aluno


def primeiro_dia(deslocamento=0):
    d = HOJE().replace(day=1)
    for _ in range(abs(deslocamento)):
        d = (d - timedelta(days=1)).replace(day=1)
    return d


def proxima(dia_semana):
    d = HOJE() + timedelta(days=2)
    while d.weekday() != dia_semana:
        d += timedelta(days=1)
    return d


def link_redefinicao():
    return re.search(r"https?://[^/]+(/conta/senha/redefinir/\S+)", mail.outbox[-1].body).group(1)


# ================================================== US 30313 — cadastro
class TestUS30313CriarCadastro:
    def test_ct51_cadastro_com_dados_validos(self, client, db):
        resposta = client.post("/conta/criar/", cadastro(), follow=True)
        assert resposta.redirect_chain[-1][0] == "/"
        assert resposta.context["total_alunos_ativos"] == 0
        assert "Bem-vindo(a), Ana!" in resposta.content.decode()

    def test_ct52_email_ja_cadastrado(self, client, db):
        User.objects.create_user(username="ana@email.com", email="ana@email.com", password=SENHA_NOVA)
        resposta = client.post("/conta/criar/", cadastro())
        assert "Já existe uma conta com este e-mail" in resposta.content.decode()
        assert User.objects.count() == 1

    def test_ct53_senha_so_numerica(self, client, db):
        resposta = client.post("/conta/criar/", cadastro(senha="12345678", confirmacao="12345678"))
        assert "inteiramente numérica" in resposta.content.decode()
        assert not User.objects.exists()


# ================================================== US 30314 — perfil
class TestUS30314Perfil:
    def test_ct54_completar_perfil(self, navegador, professor):
        resposta = navegador.post("/conta/perfil/", {
            "nome": "Prof Teste", "email": "prof@email.com", "telefone": "83999990000",
            "cidade": "João Pessoa", "disciplinas": "Matemática",
        }, follow=True)
        assert "Perfil atualizado" in resposta.content.decode()
        assert professor_de(professor).cidade == "João Pessoa"

    def test_ct55_email_de_outra_conta(self, navegador, outro_professor):
        outro_professor.email = "outro@email.com"
        outro_professor.save()
        resposta = navegador.post("/conta/perfil/", {"nome": "Prof", "email": "outro@email.com"})
        assert "Já existe uma conta com este e-mail" in resposta.content.decode()


# ================================================== US 30315 — login
class TestUS30315Login:
    def test_ct56_login_com_email(self, client, db):
        User.objects.create_user(username="ana@email.com", email="ana@email.com", password=SENHA_NOVA)
        resposta = client.post("/login/", {"username": "ana@email.com", "password": SENHA_NOVA})
        assert resposta.status_code == 302 and client.get("/").status_code == 200

    def test_ct57_senha_errada(self, client, professor):
        resposta = client.post("/login/", {"username": "professor", "password": "errada"})
        assert "Usuário ou senha inválidos." in resposta.content.decode()

    def test_ct58_volta_para_a_pagina_pedida(self, client, professor):
        resposta = client.post("/login/?next=/agenda/", {"username": "professor", "password": SENHA, "next": "/agenda/"})
        assert resposta.url == "/agenda/"


# ================================================== US 30316 — sair
class TestUS30316Sair:
    def test_ct59_sair_do_sistema(self, navegador):
        assert navegador.post("/logout/").url == "/login/"
        assert navegador.get("/agenda/").status_code == 302


# ================================================== US 30317 — recuperar senha
class TestUS30317RecuperarSenha:
    def test_ct60_redefinir_pelo_email(self, client, db):
        User.objects.create_user(username="ana@email.com", email="ana@email.com", password=SENHA_NOVA)
        client.post("/conta/senha/esqueci/", {"email": "ana@email.com"})
        pagina = client.get(link_redefinicao(), follow=True).redirect_chain[-1][0]
        client.post(pagina, {"new_password1": "Outra-Senha-2026", "new_password2": "Outra-Senha-2026"})
        assert client.login(username="ana@email.com", password="Outra-Senha-2026")

    def test_ct61_email_sem_conta(self, client, db):
        resposta = client.post("/conta/senha/esqueci/", {"email": "ninguem@email.com"}, follow=True)
        assert "Se existir uma conta com esse e-mail" in resposta.content.decode()
        assert mail.outbox == []

    def test_ct62_link_ja_usado(self, client, db):
        User.objects.create_user(username="ana@email.com", email="ana@email.com", password=SENHA_NOVA)
        client.post("/conta/senha/esqueci/", {"email": "ana@email.com"})
        link = link_redefinicao()
        pagina = client.get(link, follow=True).redirect_chain[-1][0]
        client.post(pagina, {"new_password1": "Outra-Senha-2026", "new_password2": "Outra-Senha-2026"})
        assert "inválido ou expirou" in client.get(link, follow=True).content.decode()


# ================================================== US 30318 — alterar senha
class TestUS30318AlterarSenha:
    def test_ct63_alterar_a_senha(self, navegador):
        resposta = navegador.post("/conta/senha/", {
            "old_password": SENHA, "new_password1": SENHA_NOVA, "new_password2": SENHA_NOVA,
        }, follow=True)
        assert "Senha alterada." in resposta.content.decode()
        assert navegador.get("/").status_code == 200

    def test_ct64_senha_atual_errada(self, navegador):
        resposta = navegador.post("/conta/senha/", {
            "old_password": "errada", "new_password1": SENHA_NOVA, "new_password2": SENHA_NOVA,
        })
        assert "Senha atual incorreta." in resposta.content.decode()


# ================================================== US 30319 / 30320 — preferências
class TestUS30319E30320Preferencias:
    def test_ct65_ver_preferencias_iniciais(self, navegador):
        html = navegador.get("/conta/preferencias/").content.decode()
        assert "24 horas" in html and "Dia 10" in html and "Não informado" in html

    def test_ct66_alterar_preferencias(self, navegador, professor):
        navegador.post("/conta/preferencias/editar/", {
            "valor_hora_padrao": "80.00", "antecedencia_minima_cancelamento_horas": "12", "dia_vencimento_padrao": "5",
        })
        aluno = criar_aluno(professor)
        inicial = navegador.get("/financeiro/mensalidades/nova/", {"aluno": aluno.pk}).context["form"].initial
        assert inicial["data_vencimento"].day == 5

    def test_ct67_dia_de_vencimento_invalido(self, navegador):
        resposta = navegador.post("/conta/preferencias/editar/", {
            "valor_hora_padrao": "", "antecedencia_minima_cancelamento_horas": "24", "dia_vencimento_padrao": "31",
        })
        assert "O dia de vencimento deve estar entre 1 e 28." in resposta.content.decode()


# ================================================== US 30327 — criar contrato
class TestUS30327CriarContrato:
    def form(self, **extra):
        dados = {"modalidade": "MENSALIDADE", "valor": "400.00", "carga_horaria_semanal": "2",
                 "data_inicio": HOJE().isoformat()}
        dados.update(extra)
        return dados

    def test_ct68_criar_contrato(self, navegador, professor):
        aluno = criar_aluno(professor)
        navegador.post(f"/contratos/novo/{aluno.pk}/", self.form())
        ficha = navegador.get(f"/alunos/{aluno.pk}/").content.decode()
        assert "Mensalidade fixa" in ficha and "Ver contrato" in ficha

    def test_ct69_aluno_ja_tem_contrato(self, navegador, professor):
        aluno = com_contrato(criar_aluno(professor))
        resposta = navegador.post(f"/contratos/novo/{aluno.pk}/", self.form())
        assert "O aluno já possui um contrato vigente." in resposta.content.decode()

    def test_ct70_valor_invalido(self, navegador, professor):
        aluno = criar_aluno(professor)
        resposta = navegador.post(f"/contratos/novo/{aluno.pk}/", self.form(valor="0"))
        assert "O valor deve ser maior que zero." in resposta.content.decode()


# ================================================== US 30329 — ver contrato
class TestUS30329VerContrato:
    def test_ct71_ver_contrato(self, navegador, professor):
        aluno = com_contrato(criar_aluno(professor))
        html = navegador.get(f"/contratos/{aluno.contrato_vigente.pk}/").content.decode()
        for texto in ["Mensalidade fixa", "R$ 400,00", "Histórico de vigências", "Vigente"]:
            assert texto in html

    def test_ct72_contrato_de_outro_professor(self, navegador, outro_professor):
        aluno = com_contrato(criar_aluno(outro_professor))
        assert navegador.get(f"/contratos/{aluno.contrato_vigente.pk}/").status_code == 404


# ================================================== US 30330 — renovar
class TestUS30330Renovar:
    def test_ct73_renovar_com_novo_valor(self, navegador, professor):
        aluno = com_contrato(criar_aluno(professor), inicio=HOJE() - timedelta(days=30))
        contrato = aluno.contrato_vigente
        nova = HOJE() + timedelta(days=1)
        navegador.post(f"/contratos/{contrato.pk}/renovar/", {
            "modalidade": "MENSALIDADE", "valor": "450.00", "carga_horaria_semanal": "2", "data_inicio": nova.isoformat(),
        })
        antiga, atual = contrato.vigencias.order_by("data_inicio")
        assert (antiga.valor, antiga.data_fim, atual.valor, atual.data_inicio) == (
            Decimal("400"), HOJE(), Decimal("450"), nova)

    def test_ct74_data_anterior_a_vigencia_atual(self, navegador, professor):
        contrato = com_contrato(criar_aluno(professor)).contrato_vigente
        resposta = navegador.post(f"/contratos/{contrato.pk}/renovar/", {
            "modalidade": "MENSALIDADE", "valor": "450", "carga_horaria_semanal": "2",
            "data_inicio": (HOJE() - timedelta(days=15)).isoformat(),
        })
        assert "deve começar depois do início da vigência atual" in resposta.content.decode()


# ================================================== US 30331 — encerrar
class TestUS30331Encerrar:
    def test_ct75_encerrar_lista_aulas_futuras(self, navegador, professor):
        aluno = com_contrato(criar_aluno(professor), inicio=HOJE() - timedelta(days=30))
        for dias in (3, 10, 17):
            criar_aula(professor, aluno, horario(dias=dias))
        resposta = navegador.post(f"/contratos/{aluno.contrato_vigente.pk}/encerrar/", {
            "data_encerramento": HOJE().isoformat(), "motivo": "Mudança de cidade",
        }, follow=True)
        html = resposta.content.decode()
        assert "Encerrado" in html and "Há 3 aula(s) agendada(s) depois do encerramento" in html

    def test_ct76_encerrar_sem_motivo(self, navegador, professor):
        contrato = com_contrato(criar_aluno(professor)).contrato_vigente
        resposta = navegador.post(f"/contratos/{contrato.pk}/encerrar/", {"data_encerramento": HOJE().isoformat(), "motivo": ""})
        assert "Informe o motivo do encerramento." in resposta.content.decode()


# ================================================== US 30334 — recorrente
class TestUS30334Recorrente:
    def dados(self, aluno, inicio):
        return {"aluno": aluno.pk, "dias_semana": ["1", "3"], "horario": "14:00", "duracao_minutos": 60,
                "modalidade": "PRESENCIAL", "local": "", "inicio": inicio.isoformat(),
                "fim": (inicio + timedelta(days=25)).isoformat()}

    def test_ct77_gerar_aulas_semanais(self, navegador, professor):
        aluno = com_contrato(criar_aluno(professor))
        resposta = navegador.post("/agenda/recorrente/", self.dados(aluno, proxima(1)))
        assert "8 aulas criadas" in resposta.content.decode()

    def test_ct78_uma_ocorrencia_conflita(self, navegador, professor):
        aluno = com_contrato(criar_aluno(professor))
        inicio = proxima(1)
        outro = criar_aluno(professor, nome="Bruno", cpf="11122233344")
        quinta = inicio + timedelta(days=9)
        criar_aula(professor, outro, timezone.make_aware(datetime.combine(quinta, time(14, 0))))
        html = navegador.post("/agenda/recorrente/", self.dados(aluno, inicio)).content.decode()
        assert "7 aulas criadas" in html
        assert f"1 aula não foi criada por conflito: {quinta:%d/%m} às 14:00" in html

    def test_ct79_aluno_sem_contrato(self, navegador, professor):
        aluno = criar_aluno(professor)
        resposta = navegador.post("/agenda/recorrente/", self.dados(aluno, proxima(1)))
        assert "É preciso um contrato vigente para gerar a agenda recorrente." in resposta.content.decode()


# ================================================== US 30335 — remarcar
class TestUS30335Remarcar:
    def test_ct80_remarcar_aula(self, navegador, professor):
        aula = criar_aula(professor, criar_aluno(professor), horario(dias=3, hora=14))
        nova = horario(dias=4, hora=16)
        navegador.post(f"/agenda/{aula.pk}/remarcar/", {"data_hora_inicio": nova.strftime("%Y-%m-%dT%H:%M"), "motivo": "Aluna em prova"})
        html = navegador.get(f"/agenda/{aula.pk}/").content.decode()
        assert f"data original {horario(dias=3, hora=14):%d/%m/%Y %H:%M} — Aluna em prova" in html

    def test_ct81_remarcar_para_horario_ocupado(self, navegador, professor):
        aluno = criar_aluno(professor)
        criar_aula(professor, aluno, horario(dias=4, hora=16))
        aula = criar_aula(professor, aluno, horario(dias=3, hora=14))
        resposta = navegador.post(f"/agenda/{aula.pk}/remarcar/", {
            "data_hora_inicio": horario(dias=4, hora=16).strftime("%Y-%m-%dT%H:%M"), "motivo": "Troca",
        })
        assert "Conflito de horário" in resposta.content.decode()


# ================================================== US 30336 — cancelar
class TestUS30336Cancelar:
    def test_ct82_cancelar_com_antecedencia(self, navegador, professor):
        aula = criar_aula(professor, criar_aluno(professor), horario(dias=3))
        navegador.post(f"/agenda/{aula.pk}/cancelar/", {"motivo": "Viagem"})
        aula.refresh_from_db()
        assert aula.status == "CANCELADA" and not aula.cobravel
        criar_aula(professor, aula.aluno, horario(dias=3))  # horário livre

    def test_ct83_cancelar_em_cima_da_hora(self, navegador, professor):
        aula = criar_aula(professor, criar_aluno(professor), timezone.now() + timedelta(hours=5))
        assert "Cancelamento fora do prazo: a aula será cobrada." in navegador.get(f"/agenda/{aula.pk}/cancelar/").content.decode()
        navegador.post(f"/agenda/{aula.pk}/cancelar/", {"motivo": "Imprevisto"})
        aula.refresh_from_db()
        assert aula.status == "CANCELADA" and aula.cobravel


# ================================================== US 30340 / 30341 — faltas
class TestUS30340E30341Faltas:
    def test_ct84_registrar_falta_justificada(self, navegador, professor):
        aula = criar_aula(professor, criar_aluno(professor), horario(dias=2))
        navegador.post(f"/agenda/{aula.pk}/falta/", {"tipo_falta": "JUSTIFICADA", "observacoes": "Atestado médico"})
        aula.refresh_from_db()
        assert (aula.status, aula.tipo_falta) == ("FALTA", "JUSTIFICADA")
        dia = timezone.localtime(aula.data_hora_inicio).date()
        assert "aula--falta" in navegador.get("/agenda/", {"visao": "dia", "data": dia.isoformat()}).content.decode()

    def test_ct85_falta_em_aula_realizada(self, navegador, professor):
        aula = criar_aula(professor, criar_aluno(professor))
        aula.registrar_como_realizada(CONTEUDO_VALIDO)
        resposta = navegador.post(f"/agenda/{aula.pk}/falta/", {"tipo_falta": "JUSTIFICADA"}, follow=True)
        assert "Somente aulas agendadas podem ter falta registrada" in resposta.content.decode()

    def test_ct86_consultar_faltas_do_periodo(self, navegador, professor):
        aluno = criar_aluno(professor)
        for i, justificada in enumerate([True, True, False]):
            criar_aula(professor, aluno, horario(dias=2 + i)).registrar_falta(justificada=justificada)
        resposta = navegador.get("/agenda/faltas/", {
            "aluno": aluno.pk, "inicio": HOJE().isoformat(), "fim": (HOJE() + timedelta(days=10)).isoformat(),
        })
        assert len(resposta.context["faltas"]) == 3
        assert resposta.context["totais"] == {"justificadas": 2, "nao_justificadas": 1}


# ================================================== US 30342 / 30343 — histórico
class TestUS30342E30343Historico:
    def test_ct87_historico_completo(self, navegador, professor):
        aluno = criar_aluno(professor)
        for i in range(15):
            criar_aula(professor, aluno, horario(dias=2 + i))
        resposta = navegador.get(f"/agenda/aluno/{aluno.pk}/historico/")
        assert len(resposta.context["page_obj"]) == 10 and resposta.context["page_obj"].paginator.count == 15

    def test_ct88_filtrar_historico(self, navegador, professor):
        aluno = criar_aluno(professor)
        aulas = [criar_aula(professor, aluno, horario(dias=2 + i)) for i in range(12)]
        for aula in aulas:
            aula.registrar_falta(justificada=False)
        resposta = navegador.get(f"/agenda/aluno/{aluno.pk}/historico/", {"situacao": "FALTA"})
        assert resposta.context["page_obj"].paginator.count == 12
        assert "situacao=FALTA&page=2" in resposta.content.decode()


# ================================================== US 30345 — pagamentos
class TestUS30345Pagamentos:
    def test_ct89_pagamentos_do_mes(self, navegador, professor):
        aluno = criar_aluno(professor)
        for valor, deslocamento in [("400", 0), ("300", -1), ("250", -2)]:
            m = Mensalidade.lancar(aluno, primeiro_dia(deslocamento), Decimal(valor), HOJE())
            Pagamento.registrar(m, m.valor_total, "PIX")
        resposta = navegador.get("/financeiro/pagamentos/")
        assert len(resposta.context["pagamentos"]) == 3 and resposta.context["total"] == Decimal("950")

    def test_ct90_filtrar_por_aluno(self, navegador, professor):
        maria, bruno = criar_aluno(professor), criar_aluno(professor, nome="Bruno", cpf="11122233344")
        for aluno in (maria, bruno):
            m = Mensalidade.lancar(aluno, primeiro_dia(), Decimal("100"), HOJE())
            Pagamento.registrar(m, m.valor_total, "PIX")
        resposta = navegador.get("/financeiro/pagamentos/", {"aluno": maria.pk})
        assert [p.mensalidade.aluno for p in resposta.context["pagamentos"]] == [maria]


# ================================================== US 30346 — lançar mensalidade
class TestUS30346LancarMensalidade:
    def test_ct91_lancar_com_sugestoes(self, navegador, professor):
        aluno = com_contrato(criar_aluno(professor))
        inicial = navegador.get("/financeiro/mensalidades/nova/", {"aluno": aluno.pk}).context["form"].initial
        assert inicial["valor_total"] == Decimal("400") and inicial["data_vencimento"].day == 10
        navegador.post("/financeiro/mensalidades/nova/", {
            "aluno": aluno.pk, "competencia": primeiro_dia().strftime("%Y-%m"), "valor_total": "400",
            "data_vencimento": inicial["data_vencimento"].isoformat(),
        })
        assert Mensalidade.objects.get().aluno == aluno

    def test_ct92_competencia_repetida(self, navegador, professor):
        aluno = criar_aluno(professor)
        Mensalidade.lancar(aluno, primeiro_dia(), Decimal("400"), HOJE())
        resposta = navegador.post("/financeiro/mensalidades/nova/", {
            "aluno": aluno.pk, "competencia": primeiro_dia().strftime("%Y-%m"), "valor_total": "400",
            "data_vencimento": HOJE().isoformat(),
        })
        assert "Já existe mensalidade deste aluno nesta competência." in resposta.content.decode()

    def test_ct93_vencimento_passou(self, navegador, professor):
        m = Mensalidade.lancar(criar_aluno(professor), primeiro_dia(), Decimal("400"), HOJE() + timedelta(days=5))
        Mensalidade.objects.filter(pk=m.pk).update(data_vencimento=HOJE() - timedelta(days=1))
        navegador.get("/financeiro/mensalidades/")
        m.refresh_from_db()
        assert m.status == "VENCIDO"


# ================================================== US 30347 — editar mensalidade
class TestUS30347EditarMensalidade:
    def dados(self, m, **extra):
        d = {"competencia": m.competencia.strftime("%Y-%m"), "valor_total": str(m.valor_total),
             "data_vencimento": m.data_vencimento.isoformat()}
        d.update(extra)
        return d

    def test_ct94_ajustar_valor_por_acordo(self, navegador, professor):
        m = Mensalidade.lancar(criar_aluno(professor), primeiro_dia(), Decimal("400"), HOJE() + timedelta(days=5))
        resposta = navegador.post(f"/financeiro/mensalidades/{m.pk}/editar/", self.dados(m, valor_total="350"), follow=True)
        assert "Mensalidade atualizada." in resposta.content.decode()

    def test_ct95_mensalidade_paga(self, navegador, professor):
        m = Mensalidade.lancar(criar_aluno(professor), primeiro_dia(), Decimal("400"), HOJE())
        Pagamento.registrar(m, m.valor_total, "PIX")
        resposta = navegador.get(f"/financeiro/mensalidades/{m.pk}/editar/", follow=True)
        assert "Mensalidades pagas não podem ser alteradas." in resposta.content.decode()

    def test_ct96_valor_menor_que_o_pago(self, navegador, professor):
        m = Mensalidade.lancar(criar_aluno(professor), primeiro_dia(), Decimal("400"), HOJE())
        Pagamento.registrar(m, Decimal("150"), "PIX")
        resposta = navegador.post(f"/financeiro/mensalidades/{m.pk}/editar/", self.dados(m, valor_total="100"))
        assert "não pode ser menor que o já pago" in resposta.content.decode()


# ================================================== US 30348 / 30349 — histórico e situação
class TestUS30348E30349HistoricoESituacao:
    def test_ct97_historico_financeiro(self, navegador, professor):
        aluno = criar_aluno(professor)
        for deslocamento in (-2, -1, 0):
            m = Mensalidade.lancar(aluno, primeiro_dia(deslocamento), Decimal("400"), HOJE() + timedelta(days=5))
            if deslocamento < 0:
                Pagamento.registrar(m, Decimal("400"), "PIX")
        resposta = navegador.get(f"/financeiro/aluno/{aluno.pk}/")
        assert len(resposta.context["lancamentos"]) == 5
        assert resposta.context["situacao"]["total_em_aberto"] == Decimal("400")

    def test_ct98_aluno_inadimplente(self, navegador, professor):
        aluno = criar_aluno(professor)
        Mensalidade.lancar(aluno, primeiro_dia(), Decimal("400"), HOJE() - timedelta(days=10))
        html = navegador.get(f"/alunos/{aluno.pk}/").content.decode()
        assert "Inadimplente" in html

    def test_ct99_aluno_em_dia(self, navegador, professor):
        aluno = criar_aluno(professor)
        m = Mensalidade.lancar(aluno, primeiro_dia(), Decimal("400"), HOJE())
        Pagamento.registrar(m, m.valor_total, "PIX")
        assert "Em dia" in navegador.get(f"/alunos/{aluno.pk}/").content.decode()


# ================================================== US 30351 — pendências
class TestUS30351Pendencias:
    def test_ct100_ver_o_que_falta_receber(self, navegador, professor):
        maria, bruno = criar_aluno(professor), criar_aluno(professor, nome="Bruno", cpf="11122233344")
        Mensalidade.lancar(maria, primeiro_dia(), Decimal("400"), HOJE() + timedelta(days=5))
        Mensalidade.lancar(bruno, primeiro_dia(), Decimal("350"), HOJE() + timedelta(days=5))
        Mensalidade.lancar(maria, primeiro_dia(-1), Decimal("400"), HOJE() - timedelta(days=10))
        resposta = navegador.get("/financeiro/pendencias/")
        assert len(resposta.context["mensalidades"]) == 3
        assert "R$ 1.150,00" in resposta.content.decode()

    def test_ct101_somente_vencidas(self, navegador, professor):
        maria = criar_aluno(professor)
        Mensalidade.lancar(maria, primeiro_dia(), Decimal("400"), HOJE() + timedelta(days=5))
        Mensalidade.lancar(maria, primeiro_dia(-1), Decimal("400"), HOJE() - timedelta(days=10))
        resposta = navegador.get("/financeiro/pendencias/", {"situacao": "VENCIDO"})
        assert len(resposta.context["mensalidades"]) == 1


# ================================================== US 30352 / 30353 / 30354 — relatórios
class TestUS30352A30354Relatorios:
    def test_ct102_relatorio_de_alunos_ativos(self, navegador, professor):
        for i in range(5):
            criar_aluno(professor, nome=f"Ativo {i}", cpf=f"1000000000{i}")
        for i in range(2):
            criar_aluno(professor, nome=f"Inativo {i}", cpf=f"2000000000{i}", situacao="INATIVO")
        resposta = navegador.get("/relatorios/alunos/", {"situacao": "ATIVO"})
        assert len(resposta.context["linhas"]) == 5

    def test_ct103_exportar_csv(self, navegador, professor):
        criar_aluno(professor)
        resposta = navegador.get("/relatorios/alunos/", {"formato": "csv"})
        assert resposta["Content-Type"].startswith("text/csv")
        assert "Maria Silva" in resposta.content.decode("utf-8-sig")

    def test_ct104_horas_por_aluno(self, navegador, professor):
        maria, bruno = criar_aluno(professor), criar_aluno(professor, nome="Bruno", cpf="11122233344")
        base = timezone.make_aware(datetime(2026, 11, 2, 8, 0))
        for i in range(8):
            Aula.objects.create(professor=professor, aluno=maria, status="REALIZADA", duracao_minutos=60,
                                data_hora_inicio=base + timedelta(days=i))
        for i in range(4):
            Aula.objects.create(professor=professor, aluno=bruno, status="REALIZADA", duracao_minutos=90,
                                data_hora_inicio=base + timedelta(days=i, hours=4))
        resposta = navegador.get("/relatorios/aulas/", {"inicio": "2026-11-01", "fim": "2026-11-30"})
        assert (resposta.context["total_aulas"], resposta.context["total_horas"]) == (12, Decimal(14))

    def test_ct105_relatorio_financeiro_por_mes(self, navegador, professor):
        aluno = criar_aluno(professor)
        for deslocamento in (-2, -1, 0):
            m = Mensalidade.lancar(aluno, primeiro_dia(deslocamento), Decimal("400"), HOJE() + timedelta(days=5))
            Pagamento.registrar(m, Decimal("100"), "PIX")
        resposta = navegador.get("/relatorios/financeiro/")
        assert [l["faturado"] for l in resposta.context["meses"]] == [Decimal("400")] * 3
        assert resposta.context["totais"]["recebido"] == Decimal("300")

    def test_ct106_consistencia_com_o_painel(self, navegador, professor):
        aluno = criar_aluno(professor)
        m = Mensalidade.lancar(aluno, primeiro_dia(), Decimal("400"), HOJE() + timedelta(days=5))
        Pagamento.registrar(m, Decimal("100"), "PIX")
        mes = primeiro_dia().strftime("%Y-%m")
        relatorio = navegador.get("/relatorios/financeiro/", {"inicio": mes, "fim": mes}).context["meses"][0]
        painel = navegador.get("/").context
        assert (relatorio["faturado"], relatorio["em_aberto"]) == (painel["faturamento_gerado"], painel["valor_pendente"])
