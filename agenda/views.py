from datetime import timedelta
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from alunos.models import Aluno

from . import visoes
from .forms import (
    AgendamentoForm,
    CancelarAulaForm,
    DetalhesAulaForm,
    EditarAulaForm,
    FaltasFiltroForm,
    HistoricoFiltroForm,
    RecorrenciaForm,
    RegistrarAulaForm,
    RegistrarFaltaForm,
    RemarcarAulaForm,
)
from .models import Aula
from .recorrencia import gerar_aulas_recorrentes

POR_PAGINA_HISTORICO = 10


def _erros_no_form(form, exc):
    if hasattr(exc, "message_dict"):
        for campo, erros in exc.message_dict.items():
            for erro in erros:
                form.add_error(campo if campo in form.fields else None, erro)
    else:
        for erro in exc.messages:
            form.add_error(None, erro)


@login_required
def criar_agendamento(request):
    """US-30332 — Criar agendamento de aula."""
    if request.method == "POST":
        form = AgendamentoForm(request.POST, professor=request.user)
        if form.is_valid():
            try:
                aula = form.save()
            except ValidationError:
                pass
            else:
                messages.success(request, "Aula agendada com sucesso.")
                return redirect("agenda:detalhe", pk=aula.pk)
    else:
        form = AgendamentoForm(professor=request.user)

    return render(
        request,
        "agenda/form.html",
        {"form": form, "titulo": "Agendar aula", "botao": "Agendar"},
    )


@login_required
def listar_agenda(request):
    """
    US-30337 — Consultar agenda de aulas (visões diária, semanal e mensal).

    Parâmetros (todos opcionais): visao=dia|semana|mes, data=AAAA-MM-DD,
    status=AGENDADA|REALIZADA|CANCELADA|FALTA. A lógica fica em agenda/visoes.py.
    """
    visao, data, status = visoes.interpretar_parametros(request.GET)
    contexto = visoes.montar_contexto(request.user, visao, data, status)
    return render(request, "agenda/lista.html", contexto)


@login_required
def detalhe_aula(request, pk):
    aula = get_object_or_404(Aula, pk=pk, professor=request.user)
    return render(request, "agenda/detalhe.html", {"aula": aula})


@login_required
def editar_aula(request, pk):
    """
    US-30333 — Definir informações da aula agendada.

    CA-DEF-03: só aulas AGENDADAS são editáveis; para as demais, o professor
    é avisado e devolvido à ficha da aula, sem nenhuma alteração.
    """
    aula = get_object_or_404(Aula, pk=pk, professor=request.user)

    if not aula.pode_editar:
        messages.warning(
            request,
            "Somente aulas com status Agendada podem ser editadas.",
        )
        return redirect("agenda:detalhe", pk=aula.pk)

    if request.method == "POST":
        form = EditarAulaForm(request.POST, instance=aula)
        if form.is_valid():
            form.save()
            messages.success(request, "Informações da aula atualizadas.")
            return redirect("agenda:detalhe", pk=aula.pk)
    else:
        form = EditarAulaForm(instance=aula)

    return render(
        request,
        "agenda/form.html",
        {"form": form, "aula": aula, "titulo": "Editar aula", "botao": "Salvar alterações"},
    )


@login_required
def registrar_aula_realizada(request, pk):
    """US-30338 / Task 31621 — Registrar aula realizada."""
    aula = get_object_or_404(Aula, pk=pk, professor=request.user)

    if aula.status != Aula.Status.AGENDADA:
        messages.warning(request, "Somente aulas agendadas podem ser registradas como realizadas.")
        return redirect("agenda:detalhe", pk=aula.pk)

    if request.method == "POST":
        form = RegistrarAulaForm(request.POST)
        if form.is_valid():
            try:
                aula.registrar_como_realizada(
                    conteudo_trabalhado=form.cleaned_data["conteudo_trabalhado"],
                    observacoes=form.cleaned_data["observacoes"],
                    material_utilizado=form.cleaned_data["material_utilizado"],
                    avaliacao_desempenho=form.cleaned_data["avaliacao_desempenho"],
                    recomendacoes=form.cleaned_data["recomendacoes"],
                )
            except ValidationError as exc:
                for field, errs in exc.message_dict.items():
                    for err in errs:
                        form.add_error(field if field in form.fields else None, err)
            else:
                messages.success(request, "Aula registrada como realizada.")
                return redirect("agenda:detalhe", pk=aula.pk)
    else:
        form = RegistrarAulaForm()

    return render(request, "agenda/registrar.html", {"form": form, "aula": aula})


@login_required
def informar_detalhes(request, pk):
    """
    US-30339 / Task 32582 — Informar detalhes da aula realizada.

    CA-DET-02: disponível apenas para aulas REALIZADA; para as demais, o
    professor é avisado e devolvido à página da aula.
    """
    aula = get_object_or_404(Aula, pk=pk, professor=request.user)

    if aula.status != Aula.Status.REALIZADA:
        messages.warning(
            request,
            "Os detalhes complementares só podem ser informados em aulas realizadas.",
        )
        return redirect("agenda:detalhe", pk=aula.pk)

    if request.method == "POST":
        form = DetalhesAulaForm(request.POST, instance=aula)
        if form.is_valid():
            form.save()
            messages.success(request, "Detalhes da aula salvos.")
            return redirect("agenda:detalhe", pk=aula.pk)
    else:
        form = DetalhesAulaForm(instance=aula)

    return render(request, "agenda/detalhes.html", {"form": form, "aula": aula})


@login_required
def registrar_falta(request, pk):
    """US-30340 — Registrar falta do aluno (CA-FAL-01/02)."""
    aula = get_object_or_404(Aula, pk=pk, professor=request.user)

    if aula.status != Aula.Status.AGENDADA:
        messages.warning(request, "Somente aulas agendadas podem ter falta registrada.")
        return redirect("agenda:detalhe", pk=aula.pk)

    if request.method == "POST":
        form = RegistrarFaltaForm(request.POST)
        if form.is_valid():
            aula.registrar_falta(
                justificada=form.cleaned_data["tipo_falta"] == Aula.TipoFalta.JUSTIFICADA,
                observacoes=form.cleaned_data["observacoes"],
            )
            messages.success(request, f"Falta registrada ({aula.get_tipo_falta_display().lower()}).")
            return redirect("agenda:detalhe", pk=aula.pk)
    else:
        form = RegistrarFaltaForm()
    return render(request, "agenda/registrar_falta.html", {"form": form, "aula": aula})


@login_required
def agenda_recorrente(request):
    """US-30334 — Criar agenda recorrente de aulas (CA-REC-01..03)."""
    if request.method == "POST":
        form = RecorrenciaForm(request.POST, professor=request.user)
        if form.is_valid():
            dados = form.cleaned_data
            try:
                resultado = gerar_aulas_recorrentes(
                    aluno=dados["aluno"],
                    dias_semana=dados["dias_semana"],
                    horario=dados["horario"],
                    duracao_minutos=dados["duracao_minutos"],
                    modalidade=dados["modalidade"],
                    local=dados["local"],
                    inicio=dados["inicio"],
                    fim=dados["fim"],
                )
            except ValidationError as exc:
                _erros_no_form(form, exc)
            else:
                return render(
                    request,
                    "agenda/recorrente_resultado.html",
                    {"resultado": resultado, "aluno": dados["aluno"]},
                )
    else:
        hoje = timezone.localdate()
        form = RecorrenciaForm(
            professor=request.user,
            initial={"aluno": request.GET.get("aluno"), "inicio": hoje, "fim": hoje + timedelta(weeks=4)},
        )
    tem_contrato = any(a.contrato_vigente for a in form.fields["aluno"].queryset)
    return render(request, "agenda/recorrente.html", {"form": form, "tem_contrato": tem_contrato})


@login_required
def remarcar_aula(request, pk):
    """US-30335 — Alterar data e horário da aula (CA-REM-01..03)."""
    aula = get_object_or_404(Aula, pk=pk, professor=request.user)
    if aula.status != Aula.Status.AGENDADA:
        messages.warning(request, "Somente aulas agendadas podem ser remarcadas.")
        return redirect("agenda:detalhe", pk=aula.pk)

    if request.method == "POST":
        form = RemarcarAulaForm(request.POST)
        if form.is_valid():
            try:
                aula.remarcar(form.cleaned_data["data_hora_inicio"], form.cleaned_data["motivo"])
            except ValidationError as exc:
                _erros_no_form(form, exc)
                aula.refresh_from_db()
            else:
                messages.success(request, "Aula remarcada.")
                return redirect("agenda:detalhe", pk=aula.pk)
    else:
        form = RemarcarAulaForm(initial={"data_hora_inicio": timezone.localtime(aula.data_hora_inicio)})
    return render(request, "agenda/remarcar.html", {"form": form, "aula": aula})


@login_required
def cancelar_aula(request, pk):
    """US-30336 — Cancelar aula agendada (CA-CAN-01..03)."""
    from accounts.models import professor_de

    aula = get_object_or_404(Aula, pk=pk, professor=request.user)
    if aula.status != Aula.Status.AGENDADA:
        messages.warning(request, "Somente aulas agendadas podem ser canceladas.")
        return redirect("agenda:detalhe", pk=aula.pk)

    if request.method == "POST":
        form = CancelarAulaForm(request.POST)
        if form.is_valid():
            aula.cancelar(form.cleaned_data["motivo"])
            if aula.cobravel:
                messages.warning(request, "Aula cancelada fora do prazo: ela será cobrada.")
            else:
                messages.success(request, "Aula cancelada. O horário ficou livre na agenda.")
            return redirect("agenda:detalhe", pk=aula.pk)
    else:
        form = CancelarAulaForm()
    return render(
        request,
        "agenda/cancelar.html",
        {
            "form": form,
            "aula": aula,
            "seria_cobravel": aula.cancelamento_seria_cobravel(),
            "antecedencia": professor_de(request.user).antecedencia_minima_cancelamento_horas,
        },
    )


@login_required
def consultar_faltas(request):
    """US-30341 — Consultar faltas registradas (CA-FAL-03)."""
    hoje = timezone.localdate()
    params = request.GET.copy()
    params.setdefault("inicio", hoje.replace(day=1).isoformat())
    params.setdefault("fim", hoje.isoformat())
    form = FaltasFiltroForm(params, professor=request.user)

    faltas = Aula.objects.filter(professor=request.user, status=Aula.Status.FALTA).select_related("aluno")
    if form.is_valid():
        dados = form.cleaned_data
        if dados.get("aluno"):
            faltas = faltas.filter(aluno=dados["aluno"])
        if dados.get("inicio"):
            faltas = faltas.filter(data_hora_inicio__date__gte=dados["inicio"])
        if dados.get("fim"):
            faltas = faltas.filter(data_hora_inicio__date__lte=dados["fim"])
    faltas = faltas.order_by("-data_hora_inicio")
    totais = faltas.aggregate(
        justificadas=Count("pk", filter=Q(tipo_falta=Aula.TipoFalta.JUSTIFICADA)),
        nao_justificadas=Count("pk", filter=Q(tipo_falta=Aula.TipoFalta.NAO_JUSTIFICADA)),
    )
    return render(request, "agenda/faltas.html", {"form": form, "faltas": faltas, "totais": totais})


@login_required
def historico_aluno(request, aluno_pk):
    """
    US-30342 — Consultar histórico de aulas do aluno (CA-HIS-01).
    US-30343 — Filtrar histórico de aulas (CA-HIS-02).
    """
    aluno = get_object_or_404(Aluno, pk=aluno_pk, professor=request.user)
    form = HistoricoFiltroForm(request.GET or None)
    aulas = aluno.aulas.order_by("-data_hora_inicio")
    if form.is_valid():
        dados = form.cleaned_data
        if dados.get("situacao"):
            aulas = aulas.filter(status=dados["situacao"])
        if dados.get("inicio"):
            aulas = aulas.filter(data_hora_inicio__date__gte=dados["inicio"])
        if dados.get("fim"):
            aulas = aulas.filter(data_hora_inicio__date__lte=dados["fim"])

    page_obj = Paginator(aulas, POR_PAGINA_HISTORICO).get_page(request.GET.get("page"))
    filtros = {k: v for k, v in request.GET.items() if k != "page" and v}
    return render(
        request,
        "agenda/historico.html",
        {"aluno": aluno, "form": form, "page_obj": page_obj, "filtros_qs": urlencode(filtros)},
    )
