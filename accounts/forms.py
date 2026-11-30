from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.forms import AuthenticationForm

from .models import DIA_VENCIMENTO_MAXIMO, Professor

User = get_user_model()

MSG_EMAIL_EM_USO = "Já existe uma conta com este e-mail."


def _email_em_uso(email, exceto=None):
    contas = User.objects.filter(email__iexact=email) | User.objects.filter(username__iexact=email)
    if exceto is not None:
        contas = contas.exclude(pk=exceto.pk)
    return contas.exists()


def _estilizar(form):
    for field in form.fields.values():
        classe = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
        field.widget.attrs.setdefault("class", classe)


class LoginForm(AuthenticationForm):
    """US-30315: login com e-mail ou usuário (CA-LOGIN-01)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "E-mail ou usuário"
        self.fields["username"].widget.attrs.update({"autocomplete": "username"})
        _estilizar(self)


class CadastroProfessorForm(forms.Form):
    """
    US-30313 — Criar cadastro básico do professor.

    CA-CONTA-01: nome, e-mail e senha; o e-mail é único no sistema.
    CA-CONTA-02: senha com no mínimo 8 caracteres, não só numérica, comum ou
                 parecida com os dados do usuário (validadores do Django em
                 AUTH_PASSWORD_VALIDATORS); armazenada com hash.
    """

    nome = forms.CharField(label="Nome completo", max_length=150)
    email = forms.EmailField(label="E-mail", max_length=150)
    senha = forms.CharField(
        label="Senha", strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text="Mínimo de 8 caracteres, sem ser só números.",
    )
    confirmacao = forms.CharField(
        label="Confirme a senha", strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _estilizar(self)

    def clean_nome(self):
        return " ".join(self.cleaned_data["nome"].split())

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if _email_em_uso(email):
            raise forms.ValidationError(MSG_EMAIL_EM_USO)
        return email

    def clean(self):
        dados = super().clean()
        senha, confirmacao = dados.get("senha"), dados.get("confirmacao")
        if senha and confirmacao and senha != confirmacao:
            self.add_error("confirmacao", "As senhas não conferem.")
        elif senha:
            usuario = User(
                username=dados.get("email", ""),
                email=dados.get("email", ""),
                first_name=dados.get("nome", ""),
            )
            try:
                password_validation.validate_password(senha, usuario)
            except forms.ValidationError as erro:
                self.add_error("senha", erro)
        return dados

    def save(self):
        partes = self.cleaned_data["nome"].split(" ", 1)
        return User.objects.create_user(
            username=self.cleaned_data["email"],
            email=self.cleaned_data["email"],
            password=self.cleaned_data["senha"],
            first_name=partes[0],
            last_name=partes[1] if len(partes) > 1 else "",
        )


class PerfilForm(forms.ModelForm):
    """
    US-30314 — Completar dados do perfil do professor.

    CA-PERFIL-01: nome, telefone, cidade e disciplinas.
    CA-PERFIL-02: o e-mail continua único ao ser alterado.
    """

    nome = forms.CharField(label="Nome completo", max_length=150)
    email = forms.EmailField(label="E-mail", max_length=150)

    class Meta:
        model = Professor
        fields = ["telefone", "cidade", "disciplinas"]
        labels = {"telefone": "Telefone", "cidade": "Cidade", "disciplinas": "Disciplinas que leciona"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        usuario = self.instance.user
        self.fields["nome"].initial = usuario.get_full_name()
        self.fields["email"].initial = usuario.email
        self.order_fields(["nome", "email", "telefone", "cidade", "disciplinas"])
        _estilizar(self)

    def clean_nome(self):
        return " ".join(self.cleaned_data["nome"].split())

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if _email_em_uso(email, exceto=self.instance.user):
            raise forms.ValidationError(MSG_EMAIL_EM_USO)
        return email

    def save(self, commit=True):
        professor = super().save(commit=False)
        usuario = professor.user
        email_antigo = usuario.email
        partes = self.cleaned_data["nome"].split(" ", 1)
        usuario.first_name = partes[0]
        usuario.last_name = partes[1] if len(partes) > 1 else ""
        usuario.email = self.cleaned_data["email"]
        # Contas criadas pelo cadastro usam o e-mail como usuário: mantém os dois iguais.
        if email_antigo and usuario.username.lower() == email_antigo.lower():
            usuario.username = usuario.email
        if commit:
            usuario.save()
            professor.save()
        return professor


class PreferenciasForm(forms.ModelForm):
    """US-30320 — Alterar preferências do professor (CA-PREF-01)."""

    class Meta:
        model = Professor
        fields = [
            "valor_hora_padrao",
            "antecedencia_minima_cancelamento_horas",
            "dia_vencimento_padrao",
        ]
        widgets = {
            "valor_hora_padrao": forms.NumberInput(attrs={"step": "0.01", "min": "0.01"}),
            "antecedencia_minima_cancelamento_horas": forms.NumberInput(attrs={"min": "0"}),
            "dia_vencimento_padrao": forms.NumberInput(attrs={"min": "1", "max": str(DIA_VENCIMENTO_MAXIMO)}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["dia_vencimento_padrao"].error_messages.update({
            "min_value": "O dia de vencimento deve estar entre 1 e 28.",
            "max_value": "O dia de vencimento deve estar entre 1 e 28.",
        })
        _estilizar(self)

    def clean_valor_hora_padrao(self):
        valor = self.cleaned_data.get("valor_hora_padrao")
        if valor is not None and valor <= 0:
            raise forms.ValidationError("O valor-hora deve ser maior que zero.")
        return valor
