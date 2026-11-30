from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render

from alunos.models import Aluno

from .forms import CondicoesForm, EncerramentoForm
from .models import Contrato


def _erros_no_form(form, exc):
    if hasattr(exc, "message_dict"):
        for campo, erros in exc.message_dict.items():
            for erro in erros:
                form.add_error(campo if campo in form.fields else None, erro)
    else:
        for erro in exc.messages:
            form.add_error(None, erro)


@login_required
def criar_contrato(request, aluno_pk):
    """US-30327 — Criar contrato de aluno."""
    aluno = get_object_or_404(Aluno, pk=aluno_pk, professor=request.user)

    if request.method == "POST":
        form = CondicoesForm(request.POST)
        if form.is_valid():
            try:
                contrato = Contrato.criar(aluno=aluno, **form.cleaned_data)
            except ValidationError as exc:
                _erros_no_form(form, exc)
            else:
                messages.success(request, "Contrato criado.")
                return redirect("contratos:detalhe", pk=contrato.pk)
    else:
        form = CondicoesForm(initial={"valor": aluno.valor_hora_efetivo})

    return render(
        request,
        "contratos/form.html",
        {"form": form, "aluno": aluno, "titulo": f"Novo contrato — {aluno.nome}", "botao": "Criar contrato"},
    )


@login_required
def detalhe_contrato(request, pk):
    """US-30329 — Visualizar informações do contrato (CA-CON-04/05)."""
    contrato = get_object_or_404(
        Contrato.objects.select_related("aluno"), pk=pk, professor=request.user
    )
    return render(
        request,
        "contratos/detalhe.html",
        {
            "contrato": contrato,
            "vigencia": contrato.vigencia_atual,
            "proxima": contrato.proxima_vigencia,
            "vigencias": contrato.vigencias.order_by("-data_inicio"),
            "aulas_apos": contrato.aulas_apos_encerramento(),
        },
    )


@login_required
def renovar_contrato(request, pk):
    """US-30330 — Renovar contrato do aluno (CA-CON-06/07)."""
    contrato = get_object_or_404(Contrato.objects.select_related("aluno"), pk=pk, professor=request.user)
    if not contrato.vigente:
        messages.warning(request, "Somente contratos vigentes podem ser renovados.")
        return redirect("contratos:detalhe", pk=contrato.pk)

    if request.method == "POST":
        form = CondicoesForm(request.POST)
        if form.is_valid():
            try:
                contrato.renovar(**form.cleaned_data)
            except ValidationError as exc:
                _erros_no_form(form, exc)
            else:
                messages.success(request, "Contrato renovado. A vigência anterior ficou no histórico.")
                return redirect("contratos:detalhe", pk=contrato.pk)
    else:
        ultima = contrato.ultima_vigencia
        form = CondicoesForm(
            initial={
                "modalidade": ultima.modalidade,
                "valor": ultima.valor,
                "carga_horaria_semanal": ultima.carga_horaria_semanal,
            }
        )

    return render(
        request,
        "contratos/form.html",
        {
            "form": form,
            "aluno": contrato.aluno,
            "contrato": contrato,
            "titulo": f"Renovar contrato — {contrato.aluno.nome}",
            "botao": "Renovar contrato",
        },
    )


@login_required
def encerrar_contrato(request, pk):
    """US-30331 — Cancelar (encerrar) contrato do aluno (CA-CON-08/09)."""
    contrato = get_object_or_404(Contrato.objects.select_related("aluno"), pk=pk, professor=request.user)
    if not contrato.vigente:
        messages.warning(request, "Este contrato já está encerrado.")
        return redirect("contratos:detalhe", pk=contrato.pk)

    if request.method == "POST":
        form = EncerramentoForm(request.POST)
        if form.is_valid():
            try:
                contrato.encerrar(form.cleaned_data["data_encerramento"], form.cleaned_data["motivo"])
            except ValidationError as exc:
                _erros_no_form(form, exc)
            else:
                quantas = contrato.aulas_apos_encerramento().count()
                if quantas:
                    messages.warning(
                        request,
                        f"Contrato encerrado. Há {quantas} aula(s) agendada(s) depois do encerramento — "
                        "confira a lista abaixo e cancele as que não vão acontecer.",
                    )
                else:
                    messages.success(request, "Contrato encerrado.")
                return redirect("contratos:detalhe", pk=contrato.pk)
    else:
        form = EncerramentoForm()

    futuras = contrato.aluno.aulas.filter(status="AGENDADA").order_by("data_hora_inicio")
    return render(request, "contratos/encerrar.html", {"form": form, "contrato": contrato, "futuras": futuras})
