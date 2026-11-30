from datetime import timedelta

from django import forms
from django.utils import timezone

from alunos.models import Aluno
from financeiro.forms import CompetenciaField

DATA = {"widget": forms.DateInput(attrs={"type": "date", "class": "form-control"}, format="%Y-%m-%d")}


class RelatorioAlunosForm(forms.Form):
    """US-30352 — filtros por situação e disciplina (CA-RALU-01)."""

    situacao = forms.ChoiceField(
        label="Situação", required=False,
        choices=[("", "Todas")] + list(Aluno.Situacao.choices),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    disciplina = forms.ChoiceField(
        label="Disciplina", required=False, widget=forms.Select(attrs={"class": "form-select"}),
    )

    def __init__(self, *args, professor=None, **kwargs):
        super().__init__(*args, **kwargs)
        disciplinas = (
            Aluno.objects.filter(professor=professor).exclude(disciplina="")
            .values_list("disciplina", flat=True).distinct().order_by("disciplina")
        )
        self.fields["disciplina"].choices = [("", "Todas")] + [(d, d) for d in disciplinas]


class RelatorioAulasForm(forms.Form):
    """US-30353 — período do relatório (CA-RAUL-01)."""

    inicio = forms.DateField(label="De", **DATA)
    fim = forms.DateField(label="Até", **DATA)

    @staticmethod
    def padrao():
        hoje = timezone.localdate()
        return {"inicio": hoje.replace(day=1).isoformat(), "fim": hoje.isoformat()}

    def clean(self):
        dados = super().clean()
        if dados.get("inicio") and dados.get("fim") and dados["fim"] < dados["inicio"]:
            self.add_error("fim", "A data final deve ser igual ou posterior à inicial.")
        return dados


class RelatorioFinanceiroForm(forms.Form):
    """US-30354 — período em meses (CA-RFIN-01)."""

    inicio = CompetenciaField(label="Do mês")
    fim = CompetenciaField(label="Até o mês")

    MESES_MAXIMOS = 24

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")

    @staticmethod
    def padrao():
        """Os três últimos meses, incluindo o atual."""
        atual = timezone.localdate().replace(day=1)
        inicio = atual
        for _ in range(2):
            inicio = (inicio.replace(day=1) - timedelta(days=1)).replace(day=1)
        return {"inicio": inicio.strftime("%Y-%m"), "fim": atual.strftime("%Y-%m")}

    def clean(self):
        dados = super().clean()
        inicio, fim = dados.get("inicio"), dados.get("fim")
        if inicio and fim:
            if fim < inicio:
                self.add_error("fim", "O mês final deve ser igual ou posterior ao inicial.")
            elif (fim.year - inicio.year) * 12 + fim.month - inicio.month >= self.MESES_MAXIMOS:
                self.add_error("fim", "O período deve ter no máximo 24 meses.")
        return dados
