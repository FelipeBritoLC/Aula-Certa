from datetime import date, timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.models import professor_de
from alunos.models import Aluno

from .forms import (
    EditarMensalidadeForm,
    MensalidadeForm,
    PagamentoForm,
    PagamentosFiltroForm,
    PendenciasFiltroForm,
)
from .models import (
    DIAS_TOLERANCIA_INADIMPLENCIA,
    Mensalidade,
    Pagamento,
    situacao_financeira,
    sugerir_valor,
)


def _mensalidades_do(professor):
    return Mensalidade.objects.filter(aluno__professor=professor)


def _marcar_vencidas(professor):
    """CA-MEN-04: atualiza o status das vencidas antes de mostrar a tela."""
    Mensalidade.marcar_vencidas(_mensalidades_do(professor))


def _erros_no_form(form, exc):
    if hasattr(exc, "message_dict"):
        for campo, erros in exc.message_dict.items():
            for erro in erros:
                form.add_error(campo if campo in form.fields else None, erro)
    else:
        for erro in exc.messages:
            form.add_error(None, erro)


@login_required
def listar_mensalidades(request):
    """Lista das mensalidades do professor, com acesso a lançar, editar e pagar."""
    _marcar_vencidas(request.user)
    mensalidades = (
        _mensalidades_do(request.user)
        .select_related("aluno")
        .order_by("-competencia", "aluno__nome")
    )
    return render(request, "financeiro/lista_mensalidades.html", {"mensalidades": mensalidades})


def _sugestao(professor, aluno_pk, competencia_txt):
    """Valor e vencimento sugeridos para o aluno/competência da query string (CA-MEN-01)."""
    hoje = timezone.localdate()
    try:
        competencia = date.fromisoformat(f"{competencia_txt}-01") if competencia_txt else hoje.replace(day=1)
    except ValueError:
        competencia = hoje.replace(day=1)
    dia = professor_de(professor).dia_vencimento_padrao
    inicial = {"competencia": competencia, "data_vencimento": competencia.replace(day=dia)}
    explicacao = ""
    aluno = Aluno.objects.filter(pk=aluno_pk, professor=professor).first() if aluno_pk else None
    if aluno is not None:
        inicial["aluno"] = aluno
        valor, explicacao = sugerir_valor(aluno, competencia)
        if valor is not None:
            inicial["valor_total"] = valor
    return inicial, explicacao


@login_required
def nova_mensalidade(request):
    """US-30346 — Cadastrar mensalidade do aluno (CA-MEN-01/02/04)."""
    explicacao = ""
    if request.method == "POST":
        form = MensalidadeForm(request.POST, professor=request.user)
        if form.is_valid():
            dados = form.cleaned_data
            try:
                mensalidade = Mensalidade.lancar(
                    aluno=dados["aluno"],
                    competencia=dados["competencia"],
                    valor_total=dados["valor_total"],
                    data_vencimento=dados["data_vencimento"],
                    observacoes=dados["observacoes"],
                )
            except ValidationError as exc:
                _erros_no_form(form, exc)
            else:
                messages.success(
                    request,
                    f"Mensalidade de {mensalidade.competencia:%m/%Y} lançada para {mensalidade.aluno.nome}.",
                )
                return redirect("financeiro:mensalidades")
    else:
        inicial, explicacao = _sugestao(request.user, request.GET.get("aluno"), request.GET.get("competencia"))
        form = MensalidadeForm(professor=request.user, initial=inicial)

    return render(request, "financeiro/mensalidade_form.html", {"form": form, "explicacao": explicacao})


@login_required
def editar_mensalidade(request, pk):
    """US-30347 — Atualizar informações da mensalidade (CA-MEN-02/03)."""
    mensalidade = get_object_or_404(
        Mensalidade.objects.select_related("aluno"), pk=pk, aluno__professor=request.user
    )
    if mensalidade.status == Mensalidade.Status.PAGO:
        messages.warning(request, "Mensalidades pagas não podem ser alteradas.")
        return redirect("financeiro:mensalidades")

    if request.method == "POST":
        form = EditarMensalidadeForm(request.POST)
        if form.is_valid():
            try:
                mensalidade.alterar(**form.cleaned_data)
            except ValidationError as exc:
                _erros_no_form(form, exc)
                mensalidade.refresh_from_db()
            else:
                messages.success(request, "Mensalidade atualizada.")
                return redirect("financeiro:mensalidades")
    else:
        form = EditarMensalidadeForm(
            initial={
                "competencia": mensalidade.competencia,
                "valor_total": mensalidade.valor_total,
                "data_vencimento": mensalidade.data_vencimento,
                "observacoes": mensalidade.observacoes,
            }
        )
    return render(request, "financeiro/mensalidade_form.html", {"form": form, "mensalidade": mensalidade})


@login_required
def registrar_pagamento(request, mensalidade_id):
    """
    US-30344 / Task 31622 — Registrar pagamento do aluno.

    Cenário: Erro em valor inválido — tratado pela validação do form
    (min_value) e pelo ValidationError do model (defesa em profundidade).
    """
    mensalidade = get_object_or_404(
        Mensalidade, pk=mensalidade_id, aluno__professor=request.user
    )

    if request.method == "POST":
        form = PagamentoForm(request.POST)
        if form.is_valid():
            try:
                Pagamento.registrar(
                    mensalidade=mensalidade,
                    valor_pago=form.cleaned_data["valor_pago"],
                    forma_pagamento=form.cleaned_data["forma_pagamento"],
                    data_pagamento=form.cleaned_data.get("data_pagamento"),
                    observacoes=form.cleaned_data.get("observacoes", ""),
                )
            except ValidationError as exc:
                for field, errs in exc.message_dict.items():
                    for err in errs:
                        form.add_error(None, err)
            else:
                messages.success(request, "Pagamento registrado com sucesso.")
                return redirect("financeiro:mensalidades")
    else:
        form = PagamentoForm(initial={"valor_pago": mensalidade.saldo})

    return render(
        request,
        "financeiro/registrar_pagamento.html",
        {"form": form, "mensalidade": mensalidade},
    )


@login_required
def listar_pagamentos(request):
    """US-30345 — Consultar pagamentos registrados (CA-PAG-03)."""
    params = request.GET.copy()
    for chave, valor in PagamentosFiltroForm.padrao().items():
        params.setdefault(chave, valor)
    form = PagamentosFiltroForm(params, professor=request.user)

    pagamentos = Pagamento.objects.filter(mensalidade__aluno__professor=request.user).select_related(
        "mensalidade__aluno"
    )
    if form.is_valid():
        dados = form.cleaned_data
        if dados.get("aluno"):
            pagamentos = pagamentos.filter(mensalidade__aluno=dados["aluno"])
        if dados.get("inicio"):
            pagamentos = pagamentos.filter(data_pagamento__gte=dados["inicio"])
        if dados.get("fim"):
            pagamentos = pagamentos.filter(data_pagamento__lte=dados["fim"])
    pagamentos = pagamentos.order_by("-data_pagamento", "-data_registro")
    total = pagamentos.aggregate(total=Sum("valor_pago"))["total"] or Decimal("0.00")
    return render(
        request, "financeiro/pagamentos.html", {"form": form, "pagamentos": pagamentos, "total": total}
    )


@login_required
def pendencias(request):
    """US-30351 — Consultar pendências financeiras (CA-INA-03)."""
    _marcar_vencidas(request.user)
    form = PendenciasFiltroForm(request.GET or None, professor=request.user)
    abertas = (
        _mensalidades_do(request.user)
        .exclude(status=Mensalidade.Status.PAGO)
        .select_related("aluno")
        .order_by("data_vencimento")
    )
    if form.is_valid():
        if form.cleaned_data.get("aluno"):
            abertas = abertas.filter(aluno=form.cleaned_data["aluno"])
        if form.cleaned_data.get("situacao"):
            abertas = abertas.filter(status=form.cleaned_data["situacao"])
    abertas = list(abertas)
    total = sum((m.saldo for m in abertas), Decimal("0.00"))
    return render(
        request, "financeiro/pendencias.html", {"form": form, "mensalidades": abertas, "total": total}
    )


@login_required
def historico_financeiro(request, aluno_pk):
    """
    US-30348 — Consultar histórico financeiro do aluno (CA-HFIN-01).

    Mensalidades (débitos) e pagamentos (créditos) em ordem cronológica, com
    o saldo acumulado em cada linha.
    """
    aluno = get_object_or_404(Aluno, pk=aluno_pk, professor=request.user)
    Mensalidade.marcar_vencidas(aluno.mensalidades.all())

    lancamentos = []
    for m in aluno.mensalidades.all():
        lancamentos.append({
            "data": m.competencia, "ordem": 0, "tipo": "Mensalidade",
            "descricao": f"Competência {m.competencia:%m/%Y} — vence em {m.data_vencimento:%d/%m/%Y} ({m.get_status_display().lower()})",
            "debito": m.valor_total, "credito": None, "mensalidade": m,
        })
    for p in Pagamento.objects.filter(mensalidade__aluno=aluno).select_related("mensalidade"):
        lancamentos.append({
            "data": p.data_pagamento, "ordem": 1, "tipo": "Pagamento",
            "descricao": f"{p.get_forma_pagamento_display()} — competência {p.mensalidade.competencia:%m/%Y}",
            "debito": None, "credito": p.valor_pago, "mensalidade": p.mensalidade,
        })
    lancamentos.sort(key=lambda item: (item["data"], item["ordem"]))

    saldo = Decimal("0.00")
    for item in lancamentos:
        saldo += (item["debito"] or 0) - (item["credito"] or 0)
        item["saldo"] = saldo

    return render(
        request,
        "financeiro/historico.html",
        {"aluno": aluno, "lancamentos": lancamentos, "situacao": situacao_financeira(aluno)},
    )


@login_required
def identificar_inadimplentes(request):
    """
    US-30350 / Task 31623 — Identificar alunos inadimplentes.

    CA-INA-01: registros onde data_vencimento < hoje - 5 dias e
               status_pagamento != 'PAGO'.
    CA-INA-02: agregação de débitos pendentes por aluno.
    """
    _marcar_vencidas(request.user)
    limite = timezone.localdate() - timedelta(days=DIAS_TOLERANCIA_INADIMPLENCIA)

    # Valor não numérico ou negativo é ignorado (antes gerava erro 500).
    filtro_dias = request.GET.get("min_dias", "").strip()
    if not filtro_dias.isdigit():
        filtro_dias = ""

    mensalidades_vencidas = (
        _mensalidades_do(request.user)
        .filter(data_vencimento__lt=limite)
        .exclude(status=Mensalidade.Status.PAGO)
        .select_related("aluno")
    )

    agregados = {}
    for mensalidade in mensalidades_vencidas:
        dias = mensalidade.dias_em_atraso()
        if filtro_dias and dias < int(filtro_dias):
            continue
        registro = agregados.setdefault(
            mensalidade.aluno_id,
            {"aluno": mensalidade.aluno, "total_em_atraso": 0, "max_dias_atraso": 0},
        )
        registro["total_em_atraso"] += mensalidade.saldo
        registro["max_dias_atraso"] = max(registro["max_dias_atraso"], dias)

    inadimplentes = sorted(
        agregados.values(), key=lambda item: item["max_dias_atraso"], reverse=True
    )

    return render(
        request,
        "financeiro/inadimplentes.html",
        {"inadimplentes": inadimplentes, "filtro_dias": filtro_dias},
    )
