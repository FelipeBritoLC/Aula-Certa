"""
Épico 30256 — Gestão de Autenticação e Conta (US 30313–30320).
"""
import re
from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.urls import reverse

from accounts.backends import EmailOuUsuarioBackend
from accounts.models import Professor, professor_de
from alunos.models import Aluno

User = get_user_model()
SENHA = "Aula-Certa-2026"


def dados_cadastro(**extra):
    dados = {"nome": "Ana Lima", "email": "ana@email.com", "senha": SENHA, "confirmacao": SENHA}
    dados.update(extra)
    return dados


@pytest.fixture
def ana(db):
    return User.objects.create_user(
        username="ana@email.com", email="ana@email.com", password=SENHA, first_name="Ana"
    )


@pytest.fixture
def ana_logada(client, ana):
    client.force_login(ana)
    return client


def link_do_email(mensagem):
    return re.search(r"https?://[^/]+(/conta/senha/redefinir/\S+)", mensagem.body).group(1)


# ------------------------------------------------------------- US 30313
class TestCriarConta:
    def test_cadastro_cria_conta_e_entra_logado(self, client, db):
        resposta = client.post(reverse("conta:criar"), dados_cadastro())
        assert resposta.status_code == 302
        assert resposta.url == reverse("dashboard:index")
        usuario = User.objects.get(email="ana@email.com")
        assert usuario.first_name == "Ana" and usuario.last_name == "Lima"
        assert client.get(reverse("dashboard:index")).status_code == 200

    def test_senha_e_guardada_com_hash(self, client, db):
        client.post(reverse("conta:criar"), dados_cadastro())
        usuario = User.objects.get(email="ana@email.com")
        assert usuario.password != SENHA
        assert usuario.check_password(SENHA)

    def test_conta_nova_ja_tem_preferencias_padrao(self, client, db):
        client.post(reverse("conta:criar"), dados_cadastro())
        professor = User.objects.get(email="ana@email.com").professor
        assert professor.antecedencia_minima_cancelamento_horas == 24
        assert professor.dia_vencimento_padrao == 10
        assert professor.valor_hora_padrao is None

    def test_conta_nova_nao_ve_dados_de_outros(self, client, professor):
        Aluno.objects.create(professor=professor, nome="Aluno de outro", cpf="12345678901", telefone="83999999999")
        client.post(reverse("conta:criar"), dados_cadastro())
        assert client.get(reverse("dashboard:index")).context["total_alunos_ativos"] == 0
        assert "Aluno de outro" not in client.get(reverse("alunos:listar")).content.decode()

    @pytest.mark.parametrize("email", ["ana@email.com", "ANA@Email.com"])
    def test_email_ja_cadastrado(self, client, ana, email):
        resposta = client.post(reverse("conta:criar"), dados_cadastro(email=email))
        assert "Já existe uma conta com este e-mail." in resposta.content.decode()
        assert User.objects.count() == 1

    @pytest.mark.parametrize("senha", ["12345678", "curta1", "password"])
    def test_senha_fraca_e_recusada(self, client, db, senha):
        resposta = client.post(reverse("conta:criar"), dados_cadastro(senha=senha, confirmacao=senha))
        assert resposta.status_code == 200
        assert resposta.context["form"].errors.get("senha")
        assert not User.objects.exists()

    def test_senha_so_numerica_tem_mensagem_clara(self, client, db):
        resposta = client.post(reverse("conta:criar"), dados_cadastro(senha="83749201", confirmacao="83749201"))
        assert "inteiramente numérica" in resposta.content.decode()

    def test_confirmacao_diferente(self, client, db):
        resposta = client.post(reverse("conta:criar"), dados_cadastro(confirmacao="Outra-Senha-2026"))
        assert "As senhas não conferem." in resposta.content.decode()
        assert not User.objects.exists()

    def test_usuario_logado_e_redirecionado(self, ana_logada):
        assert ana_logada.get(reverse("conta:criar")).status_code == 302


# ------------------------------------------------------------- US 30315
class TestLogin:
    def test_login_com_email(self, client, ana):
        resposta = client.post(reverse("login"), {"username": "ana@email.com", "password": SENHA})
        assert resposta.status_code == 302
        assert resposta.url == reverse("dashboard:index")

    def test_email_sem_diferenciar_maiusculas(self, client, ana):
        resposta = client.post(reverse("login"), {"username": "  ANA@email.COM ", "password": SENHA})
        assert resposta.status_code == 302

    def test_login_com_nome_de_usuario_continua_funcionando(self, client, professor):
        resposta = client.post(reverse("login"), {"username": "prof1", "password": "senha123"})
        assert resposta.status_code == 302

    def test_senha_errada_tem_mensagem_generica(self, client, ana):
        resposta = client.post(reverse("login"), {"username": "ana@email.com", "password": "errada"})
        html = resposta.content.decode()
        assert "Usuário ou senha inválidos." in html
        assert client.get(reverse("dashboard:index")).status_code == 302

    def test_volta_para_a_pagina_pedida(self, client, ana):
        resposta = client.get(reverse("agenda:listar"))
        assert resposta.url == f"{reverse('login')}?next={reverse('agenda:listar')}"
        login = client.post(
            f"{reverse('login')}?next={reverse('agenda:listar')}",
            {"username": "ana@email.com", "password": SENHA, "next": reverse("agenda:listar")},
        )
        assert login.url == reverse("agenda:listar")

    def test_tela_tem_links_de_conta_e_senha(self, client, db):
        html = client.get(reverse("login")).content.decode()
        assert reverse("conta:criar") in html
        assert reverse("conta:senha_recuperar") in html

    def test_usuario_inativo_nao_entra(self, client, ana):
        ana.is_active = False
        ana.save()
        resposta = client.post(reverse("login"), {"username": "ana@email.com", "password": SENHA})
        assert resposta.status_code == 200

    def test_backend_ignora_email_ambiguo(self, db):
        User.objects.create_user(username="a1", email="dup@email.com", password=SENHA)
        User.objects.create_user(username="a2", email="dup@email.com", password=SENHA)
        assert EmailOuUsuarioBackend().authenticate(None, username="dup@email.com", password=SENHA) is None

    def test_backend_sem_credenciais(self, db):
        assert EmailOuUsuarioBackend().authenticate(None, username=None, password=None) is None


# ------------------------------------------------------------- US 30316
class TestEncerrarSessao:
    def test_sair_leva_ao_login_e_bloqueia_paginas(self, ana_logada):
        resposta = ana_logada.post(reverse("logout"))
        assert resposta.url == reverse("login")
        assert ana_logada.get(reverse("agenda:listar")).status_code == 302

    def test_sair_so_por_post(self, ana_logada):
        assert ana_logada.get(reverse("logout")).status_code == 405
        assert ana_logada.get(reverse("dashboard:index")).status_code == 200

    def test_menu_tem_botao_sair_e_links_da_conta(self, ana_logada):
        html = ana_logada.get(reverse("dashboard:index")).content.decode()
        assert reverse("logout") in html
        assert reverse("conta:perfil") in html and reverse("conta:preferencias") in html


# ------------------------------------------------------------- US 30317
class TestRecuperarSenha:
    def test_envia_link_e_permite_nova_senha(self, client, ana):
        resposta = client.post(reverse("conta:senha_recuperar"), {"email": "ana@email.com"})
        assert resposta.url == reverse("conta:senha_recuperar_enviado")
        assert len(mail.outbox) == 1
        assert mail.outbox[0].to == ["ana@email.com"]
        assert "24 horas" in mail.outbox[0].body

        link = link_do_email(mail.outbox[0])
        formulario = client.get(link, follow=True)
        assert formulario.context["validlink"]
        nova = "Nova-Senha-2026"
        concluido = client.post(formulario.redirect_chain[-1][0], {"new_password1": nova, "new_password2": nova})
        assert concluido.url == reverse("conta:senha_redefinida")
        assert client.login(username="ana@email.com", password=nova)

    def test_email_sem_conta_tem_a_mesma_resposta(self, client, db):
        resposta = client.post(reverse("conta:senha_recuperar"), {"email": "ninguem@email.com"})
        assert resposta.url == reverse("conta:senha_recuperar_enviado")
        assert mail.outbox == []

    def test_link_ja_usado_fica_invalido(self, client, ana):
        client.post(reverse("conta:senha_recuperar"), {"email": "ana@email.com"})
        link = link_do_email(mail.outbox[0])
        pagina = client.get(link, follow=True).redirect_chain[-1][0]
        client.post(pagina, {"new_password1": "Nova-Senha-2026", "new_password2": "Nova-Senha-2026"})
        reuso = client.get(link, follow=True)
        assert not reuso.context["validlink"]
        assert "inválido ou expirou" in reuso.content.decode()

    def test_link_expira_em_24_horas(self, settings, ana, monkeypatch):
        assert settings.PASSWORD_RESET_TIMEOUT == 24 * 60 * 60
        token = default_token_generator.make_token(ana)
        agora = default_token_generator._now()
        monkeypatch.setattr(default_token_generator, "_now", lambda: agora + timedelta(hours=25))
        assert not default_token_generator.check_token(ana, token)

    def test_nova_senha_segue_as_regras(self, client, ana):
        client.post(reverse("conta:senha_recuperar"), {"email": "ana@email.com"})
        pagina = client.get(link_do_email(mail.outbox[0]), follow=True).redirect_chain[-1][0]
        resposta = client.post(pagina, {"new_password1": "12345678", "new_password2": "12345678"})
        assert resposta.status_code == 200
        assert resposta.context["form"].errors


# ------------------------------------------------------------- US 30318
class TestAlterarSenha:
    def test_altera_e_continua_logado(self, ana_logada, ana):
        nova = "Outra-Senha-2026"
        resposta = ana_logada.post(
            reverse("conta:senha_alterar"),
            {"old_password": SENHA, "new_password1": nova, "new_password2": nova},
            follow=True,
        )
        assert "Senha alterada." in resposta.content.decode()
        assert ana_logada.get(reverse("dashboard:index")).status_code == 200
        ana.refresh_from_db()
        assert ana.check_password(nova)

    def test_senha_atual_errada(self, ana_logada, ana):
        resposta = ana_logada.post(
            reverse("conta:senha_alterar"),
            {"old_password": "errada", "new_password1": "Outra-Senha-2026", "new_password2": "Outra-Senha-2026"},
        )
        assert "Senha atual incorreta." in resposta.content.decode()
        ana.refresh_from_db()
        assert ana.check_password(SENHA)

    def test_confirmacao_diferente(self, ana_logada):
        resposta = ana_logada.post(
            reverse("conta:senha_alterar"),
            {"old_password": SENHA, "new_password1": "Outra-Senha-2026", "new_password2": "Outra-Senha-2027"},
        )
        assert resposta.context["form"].errors.get("new_password2")


# ------------------------------------------------------------- US 30314
class TestPerfil:
    def dados(self, **extra):
        dados = {"nome": "Ana Lima", "email": "ana@email.com", "telefone": "83999990000",
                 "cidade": "João Pessoa", "disciplinas": "Matemática, Física"}
        dados.update(extra)
        return dados

    def test_completar_perfil(self, ana_logada, ana):
        resposta = ana_logada.post(reverse("conta:perfil"), self.dados(), follow=True)
        assert "Perfil atualizado" in resposta.content.decode()
        professor = Professor.objects.get(user=ana)
        assert (professor.telefone, professor.cidade, professor.disciplinas) == (
            "83999990000", "João Pessoa", "Matemática, Física"
        )
        ana.refresh_from_db()
        assert ana.get_full_name() == "Ana Lima"

    def test_email_de_outra_conta(self, ana_logada, professor):
        professor.email = "prof1@email.com"
        professor.save()
        resposta = ana_logada.post(reverse("conta:perfil"), self.dados(email="prof1@email.com"))
        assert "Já existe uma conta com este e-mail." in resposta.content.decode()

    def test_trocar_email_atualiza_o_login(self, client, ana_logada, ana):
        ana_logada.post(reverse("conta:perfil"), self.dados(email="ana.lima@email.com"))
        ana.refresh_from_db()
        assert ana.email == ana.username == "ana.lima@email.com"
        client.logout()
        assert client.login(username="ana.lima@email.com", password=SENHA)

    def test_tela_vem_preenchida(self, ana_logada):
        form = ana_logada.get(reverse("conta:perfil")).context["form"]
        assert form["email"].value() == "ana@email.com"

    def test_exige_login(self, client, db):
        assert client.get(reverse("conta:perfil")).status_code == 302


# ------------------------------------------------------- US 30319 / 30320
class TestPreferencias:
    def test_visualizar_valores_iniciais(self, ana_logada):
        html = ana_logada.get(reverse("conta:preferencias")).content.decode()
        assert "Não informado" in html
        assert "24 horas" in html
        assert "Dia 10" in html

    def test_alterar_preferencias(self, ana_logada, ana):
        resposta = ana_logada.post(
            reverse("conta:preferencias_editar"),
            {"valor_hora_padrao": "80.00", "antecedencia_minima_cancelamento_horas": "12", "dia_vencimento_padrao": "5"},
            follow=True,
        )
        assert "Preferências atualizadas" in resposta.content.decode()
        professor = professor_de(ana)
        assert professor.valor_hora_padrao == Decimal("80.00")
        assert professor.antecedencia_minima_cancelamento_horas == 12
        assert professor.dia_vencimento_padrao == 5

    @pytest.mark.parametrize("dia", ["0", "29", "31"])
    def test_dia_de_vencimento_invalido(self, ana_logada, dia):
        resposta = ana_logada.post(
            reverse("conta:preferencias_editar"),
            {"valor_hora_padrao": "", "antecedencia_minima_cancelamento_horas": "24", "dia_vencimento_padrao": dia},
        )
        assert "O dia de vencimento deve estar entre 1 e 28." in resposta.content.decode()

    def test_valor_hora_zero_e_recusado(self, ana_logada):
        resposta = ana_logada.post(
            reverse("conta:preferencias_editar"),
            {"valor_hora_padrao": "0", "antecedencia_minima_cancelamento_horas": "24", "dia_vencimento_padrao": "10"},
        )
        assert "O valor-hora deve ser maior que zero." in resposta.content.decode()

    def test_antecedencia_negativa_e_recusada(self, ana_logada):
        resposta = ana_logada.post(
            reverse("conta:preferencias_editar"),
            {"valor_hora_padrao": "", "antecedencia_minima_cancelamento_horas": "-1", "dia_vencimento_padrao": "10"},
        )
        assert resposta.context["form"].errors.get("antecedencia_minima_cancelamento_horas")

    def test_valor_hora_padrao_vale_para_aluno_sem_valor(self, ana_logada, ana):
        aluno = Aluno.objects.create(professor=ana, nome="Maria", cpf="12345678901", telefone="83999999999")
        assert aluno.valor_hora_efetivo is None
        ana_logada.post(
            reverse("conta:preferencias_editar"),
            {"valor_hora_padrao": "80.00", "antecedencia_minima_cancelamento_horas": "24", "dia_vencimento_padrao": "10"},
        )
        aluno.refresh_from_db()
        assert aluno.valor_hora_efetivo == Decimal("80.00")
        assert "(padrão do professor)" in ana_logada.get(reverse("alunos:detalhe", args=[aluno.pk])).content.decode()
        aluno.valor_hora = Decimal("100.00")
        assert aluno.valor_hora_efetivo == Decimal("100.00")

    def test_usuario_antigo_sem_perfil_ganha_um(self, db):
        usuario = User.objects.create_user(username="antigo", password=SENHA)
        Professor.objects.filter(user=usuario).delete()
        assert professor_de(usuario).dia_vencimento_padrao == 10
