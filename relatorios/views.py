"""
Épico 30261 — Relatórios (US 30352, 30353, 30354).

Os três relatórios seguem o mesmo padrão: filtros na tela, tabela e
exportação em CSV com os mesmos filtros (?formato=csv).
"""
from collections import OrderedDict
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import Count, Sum
from django.shortcuts import render

from agenda.models import Aula
from alunos.models import Aluno
from dashboard.models import IndicadorFinanceiro
from financeiro.models import Mensalidade, ultimo_dia

from .exportacao import resposta_csv
from .forms import RelatorioAlunosForm, RelatorioAulasForm, RelatorioFinanceiroForm

ZERO = Decimal("0.00")


def _com_padrao(request, padrao):
    params = request.GET.copy()
    for chave, valor in padrao.items():
        params.setdefault(chave, valor)
    return params


def _quer_csv(request):
    return request.GET.get("formato") == "csv"


@login_required
def indice(request):
    return render(request, "relatorios/indice.html")


# ------------------------------------------------------------- US 30352
@login_required
def relatorio_alunos(request):
    """CA-RALU-01/02: alunos com situação, disciplina, série e contrato vigente."""
    form = RelatorioAlunosForm(request.GET or None, professor=request.user)
    alunos = Aluno.objects.filter(professor=request.user).prefetch_related("contratos__vigencias").order_by("nome")
    if form.is_valid():
        if form.cleaned_data.get("situacao"):
            alunos = alunos.filter(situacao=form.cleaned_data["situacao"])
        if form.cleaned_data.get("disciplina"):
            alunos = alunos.filter(disciplina=form.cleaned_data["disciplina"])

    linhas = []
    for aluno in alunos:
        contrato = next((c for c in aluno.contratos.all() if c.status == "VIGENTE"), None)
        vigencia = contrato.vigencia_atual if contrato else None
        linhas.append({
            "aluno": aluno,
            "contrato": vigencia.get_modalidade_display() if vigencia else "",
            "valor": vigencia.valor if vigencia else None,
        })

    if _quer_csv(request):
        return resposta_csv(
            "relatorio-alunos.csv",
            ["Aluno", "Situação", "Disciplina", "Série/nível", "Telefone", "Contrato vigente", "Valor do contrato (R$)"],
            [[l["aluno"].nome, l["aluno"].get_situacao_display(), l["aluno"].disciplina, l["aluno"].serie_nivel,
              l["aluno"].telefone, l["contrato"] or "Sem contrato", l["valor"]] for l in linhas],
        )
    return render(request, "relatorios/alunos.html", {"form": form, "linhas": linhas})


# ------------------------------------------------------------- US 30353
@login_required
def relatorio_aulas(request):
    """CA-RAUL-01/02: aulas realizadas e horas por aluno no período."""
    form = RelatorioAulasForm(_com_padrao(request, RelatorioAulasForm.padrao()))
    linhas, total_aulas, total_minutos = [], 0, 0
    if form.is_valid():
        agregados = (
            Aula.objects.filter(
                professor=request.user,
                status=Aula.Status.REALIZADA,
                data_hora_inicio__date__gte=form.cleaned_data["inicio"],
                data_hora_inicio__date__lte=form.cleaned_data["fim"],
            )
            .values("aluno__id", "aluno__nome")
            .annotate(aulas=Count("id"), minutos=Sum("duracao_minutos"))
            .order_by("aluno__nome")
        )
        for item in agregados:
            linhas.append({
                "aluno_id": item["aluno__id"],
                "aluno": item["aluno__nome"],
                "aulas": item["aulas"],
                "horas": Decimal(item["minutos"]) / 60,
            })
            total_aulas += item["aulas"]
            total_minutos += item["minutos"]
    total_horas = Decimal(total_minutos) / 60

    if _quer_csv(request) and form.is_valid():
        return resposta_csv(
            "relatorio-aulas.csv",
            ["Aluno", "Aulas realizadas", "Horas"],
            [[l["aluno"], l["aulas"], l["horas"]] for l in linhas] + [["Total", total_aulas, total_horas]],
        )
    return render(
        request,
        "relatorios/aulas.html",
        {"form": form, "linhas": linhas, "total_aulas": total_aulas, "total_horas": total_horas},
    )


# ------------------------------------------------------------- US 30354
def _meses(inicio, fim):
    mes = inicio
    while mes <= fim:
        yield mes
        mes = (mes + timedelta(days=32)).replace(day=1)


@login_required
def relatorio_financeiro(request):
    """
    CA-RFIN-01: faturado, recebido, em aberto e em atraso por mês, com
    detalhamento por aluno. CA-RFIN-02: usa a mesma view SQL do painel
    (dashboard_indicadores_financeiros). CA-RFIN-03: exporta CSV.
    """
    Mensalidade.marcar_vencidas(Mensalidade.objects.filter(aluno__professor=request.user))
    form = RelatorioFinanceiroForm(_com_padrao(request, RelatorioFinanceiroForm.padrao()))
    meses, por_aluno, totais = [], [], {"faturado": ZERO, "recebido": ZERO, "em_aberto": ZERO, "em_atraso": ZERO}

    if form.is_valid():
        inicio, fim = form.cleaned_data["inicio"], form.cleaned_data["fim"]
        indicadores = {
            i.competencia: i
            for i in IndicadorFinanceiro.objects.filter(
                professor_id=request.user.pk, competencia__gte=inicio, competencia__lte=fim
            )
        }
        mensalidades = list(
            Mensalidade.objects.filter(
                aluno__professor=request.user, competencia__gte=inicio, competencia__lte=ultimo_dia(fim)
            ).select_related("aluno")
        )
        atraso_por_mes = {}
        for m in mensalidades:
            if m.status == Mensalidade.Status.VENCIDO:
                atraso_por_mes[m.competencia] = atraso_por_mes.get(m.competencia, ZERO) + m.saldo

        for mes in _meses(inicio, fim):
            indicador = indicadores.get(mes)
            linha = {
                "mes": mes,
                "faturado": indicador.faturamento_gerado if indicador else ZERO,
                "recebido": indicador.valor_total_pago if indicador else ZERO,
                "em_aberto": indicador.valor_pendente if indicador else ZERO,
                "em_atraso": atraso_por_mes.get(mes, ZERO),
            }
            meses.append(linha)
            for chave in totais:
                totais[chave] += linha[chave]

        alunos = OrderedDict()
        for m in sorted(mensalidades, key=lambda m: m.aluno.nome):
            registro = alunos.setdefault(
                m.aluno_id, {"aluno": m.aluno, "faturado": ZERO, "recebido": ZERO, "em_aberto": ZERO}
            )
            pago = m.valor_pago
            registro["faturado"] += m.valor_total
            registro["recebido"] += pago
            registro["em_aberto"] += max(m.valor_total - pago, ZERO)
        por_aluno = list(alunos.values())

    if _quer_csv(request) and form.is_valid():
        return resposta_csv(
            "relatorio-financeiro.csv",
            ["Mês", "Faturado (R$)", "Recebido (R$)", "Em aberto (R$)", "Em atraso (R$)"],
            [[f"{l['mes']:%m/%Y}", l["faturado"], l["recebido"], l["em_aberto"], l["em_atraso"]] for l in meses]
            + [["Total", totais["faturado"], totais["recebido"], totais["em_aberto"], totais["em_atraso"]]],
        )

    grafico = {
        "rotulos": [f"{l['mes']:%m/%Y}" for l in meses],
        "faturado": [float(l["faturado"]) for l in meses],
        "recebido": [float(l["recebido"]) for l in meses],
        "em_aberto": [float(l["em_aberto"]) for l in meses],
    }
    return render(
        request,
        "relatorios/financeiro.html",
        {"form": form, "meses": meses, "totais": totais, "por_aluno": por_aluno, "grafico": grafico},
    )
