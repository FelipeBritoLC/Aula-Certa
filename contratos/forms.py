from decimal import Decimal

from django import forms
from django.utils import timezone

from .models import Contrato


def _estilizar(form):
    for field in form.fields.values():
        classe = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
        field.widget.attrs.setdefault("class", classe)


class CondicoesForm(forms.Form):
    """Condições comerciais (CA-CON-01) — usado ao criar e ao renovar."""

    modalidade = forms.ChoiceField(label="Modalidade de cobrança", choices=Contrato.Modalidade.choices)
    valor = forms.DecimalField(
        label="Valor acordado (R$)", max_digits=10, decimal_places=2,
        help_text="Por aula (aula avulsa), por mês (mensalidade fixa) ou pelo pacote.",
        error_messages={"min_value": "O valor deve ser maior que zero."},
        min_value=Decimal("0.01"),
    )
    carga_horaria_semanal = forms.DecimalField(
        label="Carga horária semanal (horas)", max_digits=4, decimal_places=1, min_value=Decimal("0.5"),
        error_messages={"min_value": "A carga horária semanal deve ser de pelo menos meia hora."},
    )
    data_inicio = forms.DateField(
        label="Início", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["data_inicio"].initial = timezone.localdate()
        _estilizar(self)


class EncerramentoForm(forms.Form):
    """US-30331 — data e motivo obrigatórios (CA-CON-08)."""

    data_encerramento = forms.DateField(
        label="Data de encerramento",
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    motivo = forms.CharField(label="Motivo", max_length=255)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["data_encerramento"].initial = timezone.localdate()
        self.fields["motivo"].error_messages["required"] = "Informe o motivo do encerramento."
        _estilizar(self)
