from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone

from alunos.models import Aluno


class Contrato(models.Model):
    """
    Contrato de aulas do aluno (proposta, item 4.3).

    As condições comerciais ficam em Vigencia, para preservar o histórico
    quando o contrato é renovado ou tem as condições alteradas.

    US-30327 "Criar contrato de aluno":
    CA-CON-01: aluno, modalidade de cobrança, valor (> 0), carga horária
               semanal e data de início.
    CA-CON-02: no máximo um contrato vigente por aluno (constraint parcial no
               banco) e só aluno ativo recebe contrato.
    CA-CON-03: o contrato vigente aparece na ficha do aluno.

    US-30330 "Renovar contrato do aluno":
    CA-CON-06: renovar encerra a vigência atual na véspera da nova e cria
               outra, preservando o histórico.
    CA-CON-07: a nova vigência começa depois do início da vigência atual.

    US-30331 "Cancelar contrato do aluno":
    CA-CON-08: encerrar exige data e motivo; contrato encerrado não gera
               aulas recorrentes nem sugere valor de mensalidade.
    CA-CON-09: o sistema lista as aulas agendadas depois do encerramento.
    """

    class Status(models.TextChoices):
        VIGENTE = "VIGENTE", "Vigente"
        ENCERRADO = "ENCERRADO", "Encerrado"

    class Modalidade(models.TextChoices):
        AULA_AVULSA = "AULA_AVULSA", "Por aula avulsa"
        MENSALIDADE = "MENSALIDADE", "Mensalidade fixa"
        PACOTE = "PACOTE", "Pacote de horas"

    professor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="contratos"
    )
    aluno = models.ForeignKey(Aluno, on_delete=models.PROTECT, related_name="contratos")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.VIGENTE)
    data_inicio = models.DateField()
    data_encerramento = models.DateField(null=True, blank=True)
    motivo_encerramento = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-data_inicio", "-pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["aluno"],
                condition=models.Q(status="VIGENTE"),
                name="um_contrato_vigente_por_aluno",
            ),
            models.CheckConstraint(
                check=models.Q(data_encerramento__isnull=True)
                | models.Q(data_encerramento__gte=models.F("data_inicio")),
                name="contrato_encerramento_apos_inicio",
            ),
        ]
        indexes = [models.Index(fields=["professor", "status"], name="idx_contrato_prof_status")]

    def __str__(self):
        return f"Contrato de {self.aluno} desde {self.data_inicio:%d/%m/%Y}"

    # ------------------------------------------------------------ consulta
    @property
    def vigente(self):
        return self.status == self.Status.VIGENTE

    def vigencia_em(self, data):
        return (
            self.vigencias.filter(data_inicio__lte=data)
            .filter(models.Q(data_fim__isnull=True) | models.Q(data_fim__gte=data))
            .first()
        )

    @property
    def vigencia_atual(self):
        """A vigência em vigor hoje; se o contrato ainda não começou, a primeira."""
        hoje = timezone.localdate()
        return self.vigencia_em(hoje) or self.vigencias.order_by("data_inicio").first()

    @property
    def ultima_vigencia(self):
        return self.vigencias.order_by("-data_inicio").first()

    @property
    def proxima_vigencia(self):
        """Condição já renovada que ainda vai começar (se houver)."""
        return self.vigencias.filter(data_inicio__gt=timezone.localdate()).order_by("data_inicio").first()

    def aulas_apos_encerramento(self):
        """CA-CON-09: aulas ainda agendadas depois da data de encerramento."""
        if not self.data_encerramento:
            return self.aluno.aulas.none()
        return self.aluno.aulas.filter(
            status="AGENDADA", data_hora_inicio__date__gt=self.data_encerramento
        ).order_by("data_hora_inicio")

    # ---------------------------------------------------------- operações
    @classmethod
    @transaction.atomic
    def criar(cls, aluno, modalidade, valor, carga_horaria_semanal, data_inicio):
        """US-30327 — cria o contrato e a primeira vigência."""
        if not aluno.is_ativo():
            raise ValidationError("Só é possível criar contrato para aluno ativo.")
        if aluno.contratos.filter(status=cls.Status.VIGENTE).exists():
            raise ValidationError("O aluno já possui um contrato vigente.")
        contrato = cls.objects.create(professor=aluno.professor, aluno=aluno, data_inicio=data_inicio)
        Vigencia.criar(contrato, modalidade, valor, carga_horaria_semanal, data_inicio)
        return contrato

    @transaction.atomic
    def renovar(self, modalidade, valor, carga_horaria_semanal, data_inicio):
        """US-30330 — nova vigência a partir de data_inicio (CA-CON-06/07)."""
        if not self.vigente:
            raise ValidationError("Somente contratos vigentes podem ser renovados.")
        atual = self.ultima_vigencia
        if data_inicio <= atual.data_inicio:
            raise ValidationError(
                {"data_inicio": "A nova vigência deve começar depois do início da vigência atual "
                                f"({atual.data_inicio:%d/%m/%Y})."}
            )
        atual.data_fim = data_inicio - timedelta(days=1)
        atual.save(update_fields=["data_fim"])
        return Vigencia.criar(self, modalidade, valor, carga_horaria_semanal, data_inicio)

    @transaction.atomic
    def encerrar(self, data, motivo):
        """US-30331 — encerra o contrato na data informada (CA-CON-08)."""
        motivo = (motivo or "").strip()
        erros = {}
        if not self.vigente:
            raise ValidationError("Este contrato já está encerrado.")
        if not motivo:
            erros["motivo"] = "Informe o motivo do encerramento."
        if data is None:
            erros["data_encerramento"] = "Informe a data de encerramento."
        elif data < self.data_inicio:
            erros["data_encerramento"] = (
                f"A data de encerramento não pode ser anterior ao início do contrato ({self.data_inicio:%d/%m/%Y})."
            )
        if erros:
            raise ValidationError(erros)

        # Condições renovadas que começariam depois do encerramento deixam de existir.
        self.vigencias.filter(data_inicio__gt=data).delete()
        ultima = self.ultima_vigencia
        if ultima.data_fim is None or ultima.data_fim > data:
            ultima.data_fim = data
            ultima.save(update_fields=["data_fim"])

        self.status = self.Status.ENCERRADO
        self.data_encerramento = data
        self.motivo_encerramento = motivo
        self.save(update_fields=["status", "data_encerramento", "motivo_encerramento"])
        return self


class Vigencia(models.Model):
    """Condições comerciais de um contrato num intervalo de datas."""

    contrato = models.ForeignKey(Contrato, on_delete=models.CASCADE, related_name="vigencias")
    modalidade = models.CharField(max_length=12, choices=Contrato.Modalidade.choices)
    valor = models.DecimalField(
        max_digits=10, decimal_places=2,
        help_text="Por aula (aula avulsa), por mês (mensalidade fixa) ou pelo pacote.",
    )
    carga_horaria_semanal = models.DecimalField(
        "carga horária semanal (horas)", max_digits=4, decimal_places=1
    )
    data_inicio = models.DateField()
    data_fim = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["data_inicio"]
        constraints = [
            models.CheckConstraint(check=models.Q(valor__gt=0), name="vigencia_valor_positivo"),
            models.CheckConstraint(
                check=models.Q(carga_horaria_semanal__gt=0), name="vigencia_carga_positiva"
            ),
            models.CheckConstraint(
                check=models.Q(data_fim__isnull=True) | models.Q(data_fim__gte=models.F("data_inicio")),
                name="vigencia_fim_apos_inicio",
            ),
        ]

    def __str__(self):
        return f"{self.get_modalidade_display()} — R$ {self.valor} desde {self.data_inicio:%d/%m/%Y}"

    @property
    def em_vigor(self):
        hoje = timezone.localdate()
        return self.data_inicio <= hoje and (self.data_fim is None or self.data_fim >= hoje)

    @classmethod
    def criar(cls, contrato, modalidade, valor, carga_horaria_semanal, data_inicio):
        vigencia = cls(
            contrato=contrato,
            modalidade=modalidade,
            valor=valor,
            carga_horaria_semanal=carga_horaria_semanal,
            data_inicio=data_inicio,
        )
        erros = {}
        if valor is None or valor <= 0:
            erros["valor"] = "O valor deve ser maior que zero."
        if carga_horaria_semanal is None or carga_horaria_semanal <= 0:
            erros["carga_horaria_semanal"] = "A carga horária semanal deve ser maior que zero."
        if erros:
            raise ValidationError(erros)
        vigencia.full_clean(exclude=["contrato"])
        vigencia.save()
        return vigencia
