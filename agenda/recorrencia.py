"""
US-30334 — Criar agenda recorrente de aulas.

CA-REC-01: a partir do contrato vigente, o professor escolhe dias da semana,
           horário, duração e período (até 6 meses); o sistema cria as aulas.
CA-REC-02: ocorrências em conflito com aulas existentes não são criadas e são
           listadas; as demais são criadas normalmente.
CA-REC-03: não são geradas aulas no passado, antes do início do contrato, nem
           para aluno sem contrato vigente (contrato encerrado não gera aulas).
"""
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import Aula

PERIODO_MAXIMO_DIAS = 186  # cerca de 6 meses
MSG_SEM_CONTRATO = "É preciso um contrato vigente para gerar a agenda recorrente."
DIAS_DA_SEMANA = [
    ("0", "Segunda"), ("1", "Terça"), ("2", "Quarta"), ("3", "Quinta"),
    ("4", "Sexta"), ("5", "Sábado"), ("6", "Domingo"),
]


@dataclass
class ResultadoRecorrencia:
    criadas: list = field(default_factory=list)
    conflitos: list = field(default_factory=list)
    no_passado: list = field(default_factory=list)
    antes_do_contrato: list = field(default_factory=list)

    @property
    def total_ignoradas(self):
        return len(self.conflitos) + len(self.no_passado) + len(self.antes_do_contrato)


def datas_da_recorrencia(dias_semana, inicio: date, fim: date):
    """Datas entre inicio e fim (inclusive) que caem nos dias da semana (0 = segunda)."""
    dias = {int(d) for d in dias_semana}
    dia = inicio
    while dia <= fim:
        if dia.weekday() in dias:
            yield dia
        dia += timedelta(days=1)


def _e_conflito(erro: ValidationError):
    mensagens = getattr(erro, "message_dict", {}).get("data_hora_inicio", [])
    return any("Conflito de horário" in m for m in mensagens)


@transaction.atomic
def gerar_aulas_recorrentes(
    aluno, dias_semana, horario, duracao_minutos, modalidade, local, inicio, fim, agora=None
):
    """Cria as aulas da recorrência e devolve o que foi criado e o que foi ignorado."""
    contrato = aluno.contrato_vigente
    if contrato is None:
        raise ValidationError(MSG_SEM_CONTRATO)
    if (fim - inicio).days > PERIODO_MAXIMO_DIAS:
        raise ValidationError("O período deve ter no máximo 6 meses.")

    agora = agora or timezone.now()
    resultado = ResultadoRecorrencia()
    for dia in datas_da_recorrencia(dias_semana, inicio, fim):
        inicio_aula = timezone.make_aware(datetime.combine(dia, horario))
        if inicio_aula < agora:
            resultado.no_passado.append(inicio_aula)
            continue
        if dia < contrato.data_inicio:
            resultado.antes_do_contrato.append(inicio_aula)
            continue

        aula = Aula(
            professor=aluno.professor,
            aluno=aluno,
            data_hora_inicio=inicio_aula,
            duracao_minutos=duracao_minutos,
            modalidade=modalidade,
            local=local,
        )
        try:
            aula.full_clean()
        except ValidationError as erro:
            if _e_conflito(erro):
                resultado.conflitos.append(inicio_aula)
                continue
            raise
        aula.save()
        resultado.criadas.append(aula)
    return resultado
