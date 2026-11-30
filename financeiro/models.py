from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone

from alunos.models import Aluno

DIAS_TOLERANCIA_INADIMPLENCIA = 5


class Mensalidade(models.Model):
    """
    Cobrança do aluno numa competência (mensalidade, pacote ou aulas avulsas).

    US-30346 "Cadastrar mensalidade do aluno":
    CA-MEN-01: lançada pela tela com aluno, competência, valor e vencimento;
               o valor é sugerido pelo contrato vigente (sugerir_valor) e o
               vencimento pelo dia padrão das preferências.
    CA-MEN-02: uma mensalidade por aluno e competência; valor maior que zero.
    CA-MEN-04: pendente com vencimento passado vira Vencida automaticamente
               (marcar_vencidas, chamado nas telas e no comando
               marcar_mensalidades_vencidas).

    US-30347 "Atualizar informações da mensalidade":
    CA-MEN-03: mensalidade paga não muda; o valor não fica menor que o já pago.

    O saldo devedor do aluno (Aluno.saldo_devedor) acompanha os lançamentos,
    as alterações e os pagamentos.
    """

    class Status(models.TextChoices):
        PENDENTE = "PENDENTE", "Pendente"
        PAGO = "PAGO", "Pago"
        VENCIDO = "VENCIDO", "Vencido"

    aluno = models.ForeignKey(Aluno, on_delete=models.CASCADE, related_name="mensalidades")
    competencia = models.DateField(help_text="Use o primeiro dia do mês de referência.")
    valor_total = models.DecimalField(max_digits=10, decimal_places=2)
    data_vencimento = models.DateField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDENTE)
    observacoes = models.TextField(blank=True)
    data_criacao = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-competencia"]
        constraints = [
            models.CheckConstraint(
                check=models.Q(valor_total__gt=0),
                name="mensalidade_valor_total_positivo",
            ),
        ]
        indexes = [
            models.Index(fields=["aluno", "status"], name="idx_mensalidade_aluno_status"),
            models.Index(fields=["data_vencimento", "status"], name="idx_mensalidade_venc_status"),
        ]

    def __str__(self):
        return f"{self.aluno} — {self.competencia:%m/%Y}"

    @property
    def valor_pago(self):
        total = self.pagamentos.aggregate(total=models.Sum("valor_pago"))["total"]
        return total or Decimal("0.00")

    @property
    def saldo(self):
        return self.valor_total - self.valor_pago

    def dias_em_atraso(self):
        if self.status == self.Status.PAGO:
            return 0
        delta = (timezone.localdate() - self.data_vencimento).days
        return max(delta, 0)

    @property
    def vencida(self):
        return self.status != self.Status.PAGO and self.data_vencimento < timezone.localdate()

    # ----------------------------------------------------------- regras
    @classmethod
    def marcar_vencidas(cls, queryset=None):
        """CA-MEN-04: pendentes com vencimento passado passam a Vencida."""
        queryset = cls.objects.all() if queryset is None else queryset
        return queryset.filter(
            status=cls.Status.PENDENTE, data_vencimento__lt=timezone.localdate()
        ).update(status=cls.Status.VENCIDO)

    def status_calculado(self):
        if self.saldo <= 0:
            return self.Status.PAGO
        if self.data_vencimento < timezone.localdate():
            return self.Status.VENCIDO
        return self.Status.PENDENTE

    @staticmethod
    def _validar(aluno, competencia, valor_total, exceto=None):
        erros = {}
        if valor_total is None or valor_total <= 0:
            erros["valor_total"] = "O valor deve ser maior que zero."
        repetida = Mensalidade.objects.filter(aluno=aluno, competencia=competencia)
        if exceto is not None:
            repetida = repetida.exclude(pk=exceto.pk)
        if repetida.exists():
            erros["competencia"] = "Já existe mensalidade deste aluno nesta competência."
        if erros:
            raise ValidationError(erros)

    @classmethod
    @transaction.atomic
    def lancar(cls, aluno, competencia, valor_total, data_vencimento, observacoes=""):
        """US-30346 — lança a mensalidade e soma o valor ao saldo devedor do aluno."""
        competencia = competencia.replace(day=1)
        cls._validar(aluno, competencia, valor_total)
        mensalidade = cls(
            aluno=aluno,
            competencia=competencia,
            valor_total=valor_total,
            data_vencimento=data_vencimento,
            observacoes=(observacoes or "").strip(),
        )
        mensalidade.status = mensalidade.Status.VENCIDO if data_vencimento < timezone.localdate() else mensalidade.Status.PENDENTE
        mensalidade.full_clean()
        mensalidade.save()
        aluno.saldo_devedor = aluno.saldo_devedor + valor_total
        aluno.save(update_fields=["saldo_devedor"])
        return mensalidade

    @transaction.atomic
    def alterar(self, competencia, valor_total, data_vencimento, observacoes=""):
        """US-30347 — ajusta a mensalidade (CA-MEN-02/03) e o saldo do aluno."""
        if self.status == self.Status.PAGO:
            raise ValidationError("Mensalidades pagas não podem ser alteradas.")
        competencia = competencia.replace(day=1)
        self._validar(self.aluno, competencia, valor_total, exceto=self)
        pago = self.valor_pago
        if valor_total < pago:
            raise ValidationError(
                {"valor_total": f"O valor não pode ser menor que o já pago (R$ {formatar_reais(pago)})."}
            )
        diferenca = valor_total - self.valor_total
        self.competencia = competencia
        self.valor_total = valor_total
        self.data_vencimento = data_vencimento
        self.observacoes = (observacoes or "").strip()
        self.status = self.status_calculado()
        self.full_clean()
        self.save()
        aluno = self.aluno
        aluno.saldo_devedor = max(aluno.saldo_devedor + diferenca, Decimal("0.00"))
        aluno.save(update_fields=["saldo_devedor"])
        return self


def formatar_reais(valor):
    """1234.5 -> '1.234,50' (padrão brasileiro)."""
    return f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def ultimo_dia(competencia):
    proximo = (competencia.replace(day=28) + timedelta(days=4)).replace(day=1)
    return proximo - timedelta(days=1)


def sugerir_valor(aluno, competencia):
    """
    CA-MEN-01: valor sugerido pelo contrato vigente do aluno.

    - Mensalidade fixa ou pacote: o valor do contrato.
    - Aula avulsa: valor por aula x aulas realizadas ou canceladas fora do
      prazo (cobráveis) na competência (proposta, item 4.6).
    Devolve (valor ou None, explicação).
    """
    contrato = aluno.contrato_vigente
    if contrato is None:
        return None, "O aluno não tem contrato vigente; informe o valor."
    vigencia = contrato.vigencia_em(competencia) or contrato.vigencia_em(ultimo_dia(competencia)) or contrato.vigencia_atual
    if vigencia.modalidade != contrato.Modalidade.AULA_AVULSA:
        return vigencia.valor, f"Valor do contrato ({vigencia.get_modalidade_display().lower()})."

    from django.db.models import Q

    aulas = aluno.aulas.filter(
        data_hora_inicio__date__gte=competencia,
        data_hora_inicio__date__lte=ultimo_dia(competencia),
    ).filter(Q(status="REALIZADA") | Q(status="CANCELADA", cobravel=True)).count()
    return vigencia.valor * aulas, f"{aulas} aula(s) cobrável(is) no mês × R$ {formatar_reais(vigencia.valor)} por aula."


def situacao_financeira(aluno):
    """
    US-30349 / CA-HFIN-02: situação do aluno (em dia, pendente ou
    inadimplente) e total em aberto, com a mesma regra de inadimplência da
    CA-INA-01 (vencida há mais de 5 dias e não paga).
    """
    abertas = list(aluno.mensalidades.exclude(status=Mensalidade.Status.PAGO))
    total = sum((m.saldo for m in abertas), Decimal("0.00"))
    limite = timezone.localdate() - timedelta(days=DIAS_TOLERANCIA_INADIMPLENCIA)
    if any(m.data_vencimento < limite for m in abertas):
        codigo, rotulo = "INADIMPLENTE", "Inadimplente"
    elif abertas:
        codigo, rotulo = "PENDENTE", "Pendente"
    else:
        codigo, rotulo = "EM_DIA", "Em dia"
    return {"codigo": codigo, "rotulo": rotulo, "total_em_aberto": total, "abertas": len(abertas)}


class Pagamento(models.Model):
    """
    US-30344 / Task 31622 — Registrar pagamento do aluno.

    Critérios de aceite implementados:
    CA-PAG-01: validação estrita de valor positivo.
    CA-PAG-02: a baixa transaciona a atualização do status da mensalidade
               para 'PAGO' e recalcula o saldo devedor do aluno.
    """

    class FormaPagamento(models.TextChoices):
        PIX = "PIX", "Pix"
        DINHEIRO = "DINHEIRO", "Dinheiro"
        CARTAO = "CARTAO", "Cartão"
        TRANSFERENCIA = "TRANSFERENCIA", "Transferência"
        OUTRO = "OUTRO", "Outro"

    mensalidade = models.ForeignKey(
        Mensalidade, on_delete=models.CASCADE, related_name="pagamentos"
    )
    valor_pago = models.DecimalField(max_digits=10, decimal_places=2)
    data_pagamento = models.DateField(default=timezone.localdate)
    forma_pagamento = models.CharField(max_length=15, choices=FormaPagamento.choices)
    observacoes = models.TextField(blank=True)
    data_registro = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-data_registro"]
        constraints = [
            models.CheckConstraint(
                check=models.Q(valor_pago__gt=0),
                name="pagamento_valor_pago_positivo",
            ),
        ]

    def __str__(self):
        return f"Pagamento de R$ {self.valor_pago} — {self.mensalidade}"

    def clean(self):
        # CA-PAG-01: valor estritamente positivo
        if self.valor_pago is None or self.valor_pago <= 0:
            raise ValidationError({"valor_pago": "Valor inválido: o valor pago deve ser maior que zero."})

    @classmethod
    @transaction.atomic
    def registrar(cls, mensalidade, valor_pago, forma_pagamento, data_pagamento=None, observacoes=""):
        """
        Cenário BDD (Task 31622):
        Dado uma mensalidade pendente; quando o valor recebido é registrado
        com sucesso; então o status da mensalidade muda para 'PAGO' e o
        saldo devedor do aluno é debitado no montante correspondente.
        """
        pagamento = cls(
            mensalidade=mensalidade,
            valor_pago=valor_pago,
            forma_pagamento=forma_pagamento,
            data_pagamento=data_pagamento or timezone.localdate(),
            observacoes=observacoes,
        )
        pagamento.full_clean()
        pagamento.save()

        aluno = mensalidade.aluno
        aluno.saldo_devedor = max(aluno.saldo_devedor - pagamento.valor_pago, Decimal("0.00"))
        aluno.save(update_fields=["saldo_devedor"])

        if mensalidade.saldo <= 0:
            mensalidade.status = Mensalidade.Status.PAGO
            mensalidade.save(update_fields=["status"])

        return pagamento
