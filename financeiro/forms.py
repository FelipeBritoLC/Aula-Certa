from decimal import Decimal

from django import forms
from django.utils import timezone

from alunos.models import Aluno

from .models import Mensalidade, Pagamento


class PagamentoForm(forms.Form):
    """US-30344 / Task 31622 — Registrar pagamento do aluno (CA-PAG-01)."""

    valor_pago = forms.DecimalField(
        max_digits=10, decimal_places=2, min_value=0.01,
        label="Valor recebido (R$)",
        error_messages={"min_value": "Valor inválido: o valor pago deve ser maior que zero."},
    )
    forma_pagamento = forms.ChoiceField(choices=Pagamento.FormaPagamento.choices)
    data_pagamento = forms.DateField(
        widget=forms.DateInput(attrs={"type": "date"}), required=False
    )
    observacoes = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 2}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")


# ---------------------------------------------------------------- Sprint 03

DATA = {"widget": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}


class CompetenciaField(forms.DateField):
    """Mês de referência no formato AAAA-MM (input type=month)."""

    widget = forms.DateInput(attrs={"type": "month"}, format="%Y-%m")

    def __init__(self, **kwargs):
        kwargs.setdefault("input_formats", ["%Y-%m", "%Y-%m-%d"])
        super().__init__(**kwargs)

    def clean(self, value):
        data = super().clean(value)
        return data.replace(day=1) if data else data


def _estilizar(form):
    for field in form.fields.values():
        classe = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
        field.widget.attrs.setdefault("class", classe)


class _DadosMensalidadeForm(forms.Form):
    competencia = CompetenciaField(label="Competência (mês de referência)")
    valor_total = forms.DecimalField(
        label="Valor (R$)", max_digits=10, decimal_places=2, min_value=Decimal("0.01"),
        error_messages={"min_value": "O valor deve ser maior que zero."},
    )
    data_vencimento = forms.DateField(label="Vencimento", **DATA)
    observacoes = forms.CharField(label="Observações", required=False,
                                  widget=forms.Textarea(attrs={"rows": 2}))


class MensalidadeForm(_DadosMensalidadeForm):
    """US-30346 — Cadastrar mensalidade do aluno (CA-MEN-01/02)."""

    aluno = forms.ModelChoiceField(queryset=Aluno.objects.none(), label="Aluno")

    def __init__(self, *args, professor=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["aluno"].queryset = Aluno.objects.filter(professor=professor).order_by("nome")
        self.order_fields(["aluno", "competencia", "valor_total", "data_vencimento", "observacoes"])
        _estilizar(self)


class EditarMensalidadeForm(_DadosMensalidadeForm):
    """US-30347 — Atualizar informações da mensalidade."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _estilizar(self)


class _PeriodoForm(forms.Form):
    aluno = forms.ModelChoiceField(queryset=Aluno.objects.none(), required=False, empty_label="Todos os alunos")
    inicio = forms.DateField(label="De", required=False, **DATA)
    fim = forms.DateField(label="Até", required=False, **DATA)

    def __init__(self, *args, professor=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["aluno"].queryset = Aluno.objects.filter(professor=professor).order_by("nome")
        _estilizar(self)

    def clean(self):
        dados = super().clean()
        if dados.get("inicio") and dados.get("fim") and dados["fim"] < dados["inicio"]:
            self.add_error("fim", "A data final deve ser igual ou posterior à inicial.")
        return dados


class PagamentosFiltroForm(_PeriodoForm):
    """US-30345 — filtros por aluno e período (CA-PAG-03)."""

    @staticmethod
    def padrao():
        hoje = timezone.localdate()
        return {"inicio": hoje.replace(day=1).isoformat(), "fim": hoje.isoformat()}


class PendenciasFiltroForm(forms.Form):
    """US-30351 — filtros por aluno e situação (CA-INA-03)."""

    aluno = forms.ModelChoiceField(queryset=Aluno.objects.none(), required=False, empty_label="Todos os alunos")
    situacao = forms.ChoiceField(
        label="Situação", required=False,
        choices=[("", "Todas"), (Mensalidade.Status.PENDENTE, "No prazo"), (Mensalidade.Status.VENCIDO, "Vencida")],
    )

    def __init__(self, *args, professor=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["aluno"].queryset = Aluno.objects.filter(professor=professor).order_by("nome")
        _estilizar(self)
