from django import forms
from django.core.exceptions import ValidationError

from alunos.models import Aluno

from .models import Aula
from .recorrencia import DIAS_DA_SEMANA, MSG_SEM_CONTRATO, PERIODO_MAXIMO_DIAS


class AgendamentoForm(forms.ModelForm):
    """US-30332 / Task 31620 — Criar agendamento de aula."""

    duracao_minutos = forms.IntegerField(
        label="Duração (min)",
        min_value=1,
        initial=60,
        widget=forms.NumberInput(attrs={"min": 1, "step": 5}),
    )

    class Meta:
        model = Aula
        fields = ["aluno", "data_hora_inicio", "duracao_minutos", "modalidade", "local"]
        widgets = {
            "data_hora_inicio": forms.DateTimeInput(
                attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"
            ),
        }

    def __init__(self, *args, professor=None, **kwargs):
        super().__init__(*args, **kwargs)
        self._professor = professor
        self.fields["aluno"].queryset = Aluno.objects.filter(
            professor=professor, situacao=Aluno.Situacao.ATIVO
        )
        self.fields["data_hora_inicio"].input_formats = ["%Y-%m-%dT%H:%M"]
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")

    def save(self, commit=True):
        aula = super().save(commit=False)
        aula.professor = self._professor
        try:
            aula.full_clean()
        except ValidationError as exc:
            for field, errs in exc.message_dict.items():
                for err in errs:
                    self.add_error(field if field in self.fields else None, err)
            raise
        if commit:
            aula.save()
        return aula


class EditarAulaForm(forms.ModelForm):
    """
    US-30333 — Definir informações da aula agendada.

    Edita horário, duração, modalidade e local de uma aula ainda AGENDADA
    (CA-DEF-01). As regras de conflito de horário (CA-DEF-02) e de
    bloqueio para aulas já realizadas/canceladas/com falta (CA-DEF-03)
    vivem em Aula.clean(), que o ModelForm executa na validação — assim
    a mesma regra vale para o formulário, o admin e qualquer outro caminho.
    O aluno não é editável aqui (trocar o aluno seria outra aula).
    """

    duracao_minutos = forms.IntegerField(
        label="Duração (min)",
        min_value=1,
        initial=60,
        widget=forms.NumberInput(attrs={"min": 1, "step": 5}),
    )

    class Meta:
        model = Aula
        fields = ["data_hora_inicio", "duracao_minutos", "modalidade", "local"]
        widgets = {
            "data_hora_inicio": forms.DateTimeInput(
                attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["data_hora_inicio"].input_formats = ["%Y-%m-%dT%H:%M"]
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")
        self.fields["modalidade"].widget.attrs["class"] = "form-select"


class RegistrarAulaForm(forms.Form):
    """Task 31621 — Registrar aula realizada (CA-REG-01)."""

    conteudo_trabalhado = forms.CharField(
        widget=forms.Textarea(
            attrs={
                "rows": 4,
                "class": "form-control",
                "minlength": 50,
                "aria-describedby": "conteudo-contador",
                # static/js/contador-caracteres.js
                "data-contador-minimo": 50,
                "data-contador-alvo": "conteudo-contador",
                "data-contador-botao": "btn-concluir",
            }
        ),
        label="Conteúdo ministrado (mínimo 50 caracteres)",
    )
    observacoes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 2, "class": "form-control"}),
    )

    # US-30339 / Task 32582 — detalhes complementares (opcionais, CA-DET-01)
    material_utilizado = forms.CharField(
        required=False,
        label="Material utilizado",
        widget=forms.Textarea(attrs={"rows": 2, "class": "form-control"}),
    )
    avaliacao_desempenho = forms.ChoiceField(
        required=False,
        label="Avaliação do desempenho",
        choices=[("", "Não avaliado")] + list(Aula.Avaliacao.choices),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    recomendacoes = forms.CharField(
        required=False,
        label="Recomendações para as próximas aulas",
        widget=forms.Textarea(attrs={"rows": 2, "class": "form-control"}),
    )

    def clean_conteudo_trabalhado(self):
        conteudo = self.cleaned_data["conteudo_trabalhado"].strip()
        if len(conteudo) < 50:
            raise ValidationError("O conteúdo ministrado deve ter pelo menos 50 caracteres.")
        return conteudo


class DetalhesAulaForm(forms.ModelForm):
    """
    US-30339 / Task 32582 — informar ou corrigir os detalhes complementares
    de uma aula já realizada. A restrição a aulas REALIZADA (CA-DET-02) vive
    em Aula.clean(), executado pelo ModelForm na validação.
    """

    class Meta:
        model = Aula
        fields = ["material_utilizado", "avaliacao_desempenho", "recomendacoes"]
        labels = {
            "material_utilizado": "Material utilizado",
            "avaliacao_desempenho": "Avaliação do desempenho",
            "recomendacoes": "Recomendações para as próximas aulas",
        }
        widgets = {
            "material_utilizado": forms.Textarea(attrs={"rows": 3}),
            "recomendacoes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["avaliacao_desempenho"].choices = [("", "Não avaliado")] + list(
            Aula.Avaliacao.choices
        )
        for nome, field in self.fields.items():
            classe = "form-select" if nome == "avaliacao_desempenho" else "form-control"
            field.widget.attrs["class"] = classe


class RegistrarFaltaForm(forms.Form):
    """US-30340 — tipo da falta obrigatório (CA-FAL-01)."""

    tipo_falta = forms.ChoiceField(
        label="Tipo da falta",
        choices=Aula.TipoFalta.choices,
        widget=forms.RadioSelect,
        error_messages={"required": "Informe se a falta é justificada ou não justificada."},
    )
    observacoes = forms.CharField(
        required=False,
        label="Observações",
        widget=forms.Textarea(attrs={"rows": 2, "class": "form-control"}),
    )


DATA_INPUT = {"widget": forms.DateInput(attrs={"type": "date", "class": "form-control"}, format="%Y-%m-%d")}
DATA_HORA_INPUT = forms.DateTimeInput(attrs={"type": "datetime-local", "class": "form-control"}, format="%Y-%m-%dT%H:%M")


class AlunoComContratoChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, aluno):
        return aluno.nome if aluno.contrato_vigente else f"{aluno.nome} (sem contrato vigente)"


class RecorrenciaForm(forms.Form):
    """US-30334 — Criar agenda recorrente de aulas (CA-REC-01)."""

    aluno = AlunoComContratoChoiceField(queryset=Aluno.objects.none(), label="Aluno")
    dias_semana = forms.MultipleChoiceField(
        label="Dias da semana", choices=DIAS_DA_SEMANA, widget=forms.CheckboxSelectMultiple,
        error_messages={"required": "Escolha pelo menos um dia da semana."},
    )
    horario = forms.TimeField(label="Horário", widget=forms.TimeInput(attrs={"type": "time", "class": "form-control"}, format="%H:%M"))
    duracao_minutos = forms.IntegerField(
        label="Duração (min)", min_value=1, initial=60,
        widget=forms.NumberInput(attrs={"min": 1, "step": 5, "class": "form-control"}),
    )
    modalidade = forms.ChoiceField(label="Modalidade", choices=Aula.Modalidade.choices,
                                   widget=forms.Select(attrs={"class": "form-select"}))
    local = forms.CharField(label="Local ou link", required=False, max_length=150,
                            widget=forms.TextInput(attrs={"class": "form-control"}))
    inicio = forms.DateField(label="De", **DATA_INPUT)
    fim = forms.DateField(label="Até", **DATA_INPUT)

    def __init__(self, *args, professor=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["aluno"].queryset = Aluno.objects.filter(
            professor=professor, situacao=Aluno.Situacao.ATIVO
        ).order_by("nome")
        self.fields["aluno"].widget.attrs["class"] = "form-select"

    def clean_aluno(self):
        aluno = self.cleaned_data["aluno"]
        if aluno.contrato_vigente is None:
            raise ValidationError(MSG_SEM_CONTRATO)
        return aluno

    def clean(self):
        dados = super().clean()
        inicio, fim = dados.get("inicio"), dados.get("fim")
        if inicio and fim:
            if fim < inicio:
                self.add_error("fim", "A data final deve ser igual ou posterior à inicial.")
            elif (fim - inicio).days > PERIODO_MAXIMO_DIAS:
                self.add_error("fim", "O período deve ter no máximo 6 meses.")
        return dados


class RemarcarAulaForm(forms.Form):
    """US-30335 — nova data/hora e motivo obrigatórios (CA-REM-01)."""

    data_hora_inicio = forms.DateTimeField(
        label="Nova data e horário", widget=DATA_HORA_INPUT, input_formats=["%Y-%m-%dT%H:%M"],
    )
    motivo = forms.CharField(
        label="Motivo da remarcação", max_length=255,
        widget=forms.TextInput(attrs={"class": "form-control"}),
        error_messages={"required": "Informe o motivo da remarcação."},
    )


class CancelarAulaForm(forms.Form):
    """US-30336 — motivo obrigatório (CA-CAN-01)."""

    motivo = forms.CharField(
        label="Motivo do cancelamento", max_length=255,
        widget=forms.TextInput(attrs={"class": "form-control"}),
        error_messages={"required": "Informe o motivo do cancelamento."},
    )


class _FiltroPeriodoForm(forms.Form):
    inicio = forms.DateField(label="De", required=False, **DATA_INPUT)
    fim = forms.DateField(label="Até", required=False, **DATA_INPUT)

    def clean(self):
        dados = super().clean()
        if dados.get("inicio") and dados.get("fim") and dados["fim"] < dados["inicio"]:
            self.add_error("fim", "A data final deve ser igual ou posterior à inicial.")
        return dados


class FaltasFiltroForm(_FiltroPeriodoForm):
    """US-30341 — filtros por aluno e período (CA-FAL-03)."""

    aluno = forms.ModelChoiceField(queryset=Aluno.objects.none(), required=False, empty_label="Todos os alunos",
                                   widget=forms.Select(attrs={"class": "form-select"}))

    def __init__(self, *args, professor=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["aluno"].queryset = Aluno.objects.filter(professor=professor).order_by("nome")
        self.order_fields(["aluno", "inicio", "fim"])


class HistoricoFiltroForm(_FiltroPeriodoForm):
    """US-30343 — filtros por situação e período (CA-HIS-02)."""

    situacao = forms.ChoiceField(
        label="Situação", required=False,
        choices=[("", "Todas")] + list(Aula.Status.choices),
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.order_fields(["situacao", "inicio", "fim"])
