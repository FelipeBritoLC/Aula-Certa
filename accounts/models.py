from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

ANTECEDENCIA_PADRAO_HORAS = 24
DIA_VENCIMENTO_PADRAO = 10
DIA_VENCIMENTO_MAXIMO = 28  # todo mês tem pelo menos 28 dias


class Professor(models.Model):
    """
    Conta do professor: perfil e preferências (proposta, item 4.1).

    O login usa o usuário padrão do Django (contrib.auth.User); este modelo
    guarda o que é próprio do professor. É criado automaticamente junto com
    o usuário (accounts/signals.py).

    US-30314 "Completar dados do perfil do professor":
    CA-PERFIL-01: telefone, cidade e disciplinas que leciona.

    US-30319/30320 "Visualizar/Alterar preferências do professor":
    CA-PREF-01: valor-hora padrão (vazio ou maior que zero), antecedência
                mínima para cancelar sem cobrança (horas, zero ou mais) e dia
                de vencimento padrão das mensalidades (1 a 28).
    CA-PREF-02: conta nova começa com 24 horas de antecedência e vencimento
                no dia 10; o valor-hora começa não informado.
    CA-PREF-03: as preferências são usadas pelo sistema — valor-hora do aluno
                sem valor próprio (Aluno.valor_hora_efetivo), antecedência no
                cancelamento de aula (Aula.cancelamento_seria_cobravel) e dia
                de vencimento no lançamento de mensalidade.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="professor",
    )

    # Perfil (US-30314)
    telefone = models.CharField(max_length=20, blank=True)
    cidade = models.CharField(max_length=100, blank=True)
    disciplinas = models.CharField(
        max_length=200, blank=True,
        help_text="Disciplinas que leciona, separadas por vírgula.",
    )

    # Preferências (US-30319/30320)
    valor_hora_padrao = models.DecimalField(
        "valor-hora padrão (R$)",
        max_digits=8, decimal_places=2, null=True, blank=True,
        help_text="Usado quando o aluno não tem valor-hora próprio.",
    )
    antecedencia_minima_cancelamento_horas = models.PositiveIntegerField(
        "antecedência mínima para cancelar sem cobrança (horas)",
        default=ANTECEDENCIA_PADRAO_HORAS,
        help_text="Cancelamentos com menos antecedência tornam a aula cobrável.",
    )
    dia_vencimento_padrao = models.PositiveSmallIntegerField(
        "dia de vencimento padrão das mensalidades",
        default=DIA_VENCIMENTO_PADRAO,
        validators=[MinValueValidator(1), MaxValueValidator(DIA_VENCIMENTO_MAXIMO)],
        help_text="De 1 a 28, para existir em todos os meses.",
    )

    class Meta:
        verbose_name = "professor"
        verbose_name_plural = "professores"
        constraints = [
            models.CheckConstraint(
                check=models.Q(valor_hora_padrao__isnull=True) | models.Q(valor_hora_padrao__gt=0),
                name="professor_valor_hora_nulo_ou_positivo",
            ),
            models.CheckConstraint(
                check=models.Q(dia_vencimento_padrao__gte=1)
                & models.Q(dia_vencimento_padrao__lte=DIA_VENCIMENTO_MAXIMO),
                name="professor_dia_vencimento_entre_1_e_28",
            ),
        ]

    def __str__(self):
        return f"Professor: {self.user.get_username()}"

    @property
    def nome(self):
        return self.user.get_full_name() or self.user.get_username()


def professor_de(user):
    """
    Perfil do professor de um usuário, criado na hora se ainda não existir
    (usuários criados antes do app de contas, por exemplo).
    """
    professor, _ = Professor.objects.get_or_create(user=user)
    return professor
