from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse_lazy

from .forms import CadastroProfessorForm, PerfilForm, PreferenciasForm
from .models import professor_de

BACKEND_LOGIN = "accounts.backends.EmailOuUsuarioBackend"


def criar_conta(request):
    """
    US-30313 — Criar cadastro básico do professor.

    CA-CONTA-03: após o cadastro o professor entra logado, numa conta vazia
    (todos os dados do sistema são filtrados pelo professor logado).
    """
    if request.user.is_authenticated:
        return redirect("dashboard:index")

    if request.method == "POST":
        form = CadastroProfessorForm(request.POST)
        if form.is_valid():
            usuario = form.save()
            login(request, usuario, backend=BACKEND_LOGIN)
            messages.success(request, f"Bem-vindo(a), {usuario.first_name}! Sua conta foi criada.")
            return redirect("dashboard:index")
    else:
        form = CadastroProfessorForm()
    return render(request, "accounts/criar_conta.html", {"form": form})


@login_required
def perfil(request):
    """US-30314 — Completar dados do perfil do professor."""
    professor = professor_de(request.user)
    if request.method == "POST":
        form = PerfilForm(request.POST, instance=professor)
        if form.is_valid():
            form.save()
            messages.success(request, "Perfil atualizado.")
            return redirect("conta:perfil")
    else:
        form = PerfilForm(instance=professor)
    return render(request, "accounts/perfil.html", {"form": form})


@login_required
def preferencias(request):
    """US-30319 — Visualizar preferências do professor (CA-PREF-01/02)."""
    return render(request, "accounts/preferencias.html", {"professor": professor_de(request.user)})


@login_required
def editar_preferencias(request):
    """US-30320 — Alterar preferências do professor (CA-PREF-01)."""
    professor = professor_de(request.user)
    if request.method == "POST":
        form = PreferenciasForm(request.POST, instance=professor)
        if form.is_valid():
            form.save()
            messages.success(request, "Preferências atualizadas.")
            return redirect("conta:preferencias")
    else:
        form = PreferenciasForm(instance=professor)
    return render(request, "accounts/preferencias_form.html", {"form": form})


class AlterarSenhaView(auth_views.PasswordChangeView):
    """
    US-30318 — Alterar senha de acesso.

    CA-SENHA-01: exige a senha atual. CA-SENHA-02: nova senha validada e
    confirmada. CA-SENHA-03: o professor continua logado (a view do Django
    atualiza a sessão com update_session_auth_hash).
    """

    template_name = "accounts/alterar_senha.html"
    success_url = reverse_lazy("conta:perfil")

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        for field in form.fields.values():
            field.widget.attrs.setdefault("class", "form-control")
        form.error_messages = {**form.error_messages, "password_incorrect": "Senha atual incorreta."}
        return form

    def form_valid(self, form):
        messages.success(self.request, "Senha alterada.")
        return super().form_valid(form)


class RecuperarSenhaView(auth_views.PasswordResetView):
    """
    US-30317 — Solicitar recuperação de senha.

    CA-RSENHA-01: a confirmação é a mesma exista ou não a conta (o Django só
    envia e-mail para contas ativas com aquele endereço).
    CA-RSENHA-02: link válido por 24 horas (PASSWORD_RESET_TIMEOUT) e de uso
    único — o token deixa de valer quando a senha muda.
    """

    template_name = "accounts/senha_recuperar.html"
    email_template_name = "accounts/email/redefinir_senha.txt"
    subject_template_name = "accounts/email/redefinir_senha_assunto.txt"
    success_url = reverse_lazy("conta:senha_recuperar_enviado")

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["email"].widget.attrs.setdefault("class", "form-control")
        return form


class RedefinirSenhaView(auth_views.PasswordResetConfirmView):
    """US-30317 — nova senha pelo link (CA-RSENHA-03: mesmas regras do cadastro)."""

    template_name = "accounts/senha_redefinir.html"
    success_url = reverse_lazy("conta:senha_redefinida")

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        for field in form.fields.values():
            field.widget.attrs.setdefault("class", "form-control")
        return form
