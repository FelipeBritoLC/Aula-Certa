"""
Cenário de demonstração completo (Sprints 01 a 03), relativo à data de hoje.

Cria uma professora com quatro alunos, contratos nas três modalidades,
aulas realizadas com detalhes, falta, cancelamento cobrável, agenda futura,
mensalidades pagas, pendentes e uma inadimplente. Útil para apresentar o
sistema e para as imagens do manual do usuário.

Uso:
    AULACERTA_SEED_PASSWORD="uma-senha" python manage.py seed_demo
    python manage.py seed_demo --recriar   # apaga e cria de novo
"""
import os
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import professor_de
from agenda.models import Aula
from agenda.recorrencia import gerar_aulas_recorrentes
from alunos.models import Aluno
from contratos.models import Contrato
from financeiro.models import Mensalidade, Pagamento

EMAIL = "professora.demo@aulacerta.app"

CONTEUDOS = [
    ("Equações do 2º grau: fórmula de Bhaskara e análise do discriminante.", "Lista 4 de exercícios", "BOM",
     "Refazer as questões 5 a 8 antes da próxima aula."),
    ("Funções afins: coeficientes, gráfico e problemas de proporcionalidade.", "Livro Dante, capítulo 3", "OTIMO",
     "Avançar para função quadrática."),
    ("Frações e números decimais: operações e problemas do cotidiano.", "Jogo de frações e lista 2", "REGULAR",
     "Revisar MMC e simplificação de frações."),
    ("Cinemática: movimento uniforme e uniformemente variado, gráficos.", "Simulado ENEM 2025", "BOM",
     "Resolver os exercícios de queda livre."),
]


def _mes(hoje, deslocamento):
    d = hoje.replace(day=1)
    for _ in range(abs(deslocamento)):
        d = (d - timedelta(days=1)).replace(day=1)
    return d


class Command(BaseCommand):
    help = "Cria um cenário de demonstração completo para apresentar o AulaCerta."

    def add_arguments(self, parser):
        parser.add_argument("--recriar", action="store_true", help="Apaga o cenário existente e cria de novo.")

    def handle(self, *args, **options):
        User = get_user_model()
        existente = User.objects.filter(username=EMAIL).first()
        if existente and not options["recriar"]:
            self.stdout.write(f"O cenário de demonstração já existe ({EMAIL}). Use --recriar para refazer.")
            return
        with transaction.atomic():
            if existente:
                Aula.objects.filter(professor=existente).delete()
                Contrato.objects.filter(professor=existente).delete()
                existente.delete()
            self._criar(User)
        self.stdout.write(self.style.SUCCESS(f"Cenário de demonstração criado. Login: {EMAIL}"))

    def _criar(self, User):
        hoje = timezone.localdate()
        agora = timezone.now()

        usuario = User.objects.create_user(
            username=EMAIL, email=EMAIL, first_name="Helena", last_name="Rocha",
            password=os.environ.get("AULACERTA_SEED_PASSWORD") or None,
        )
        if not os.environ.get("AULACERTA_SEED_PASSWORD"):
            usuario.set_unusable_password()
            usuario.save(update_fields=["password"])
        prefs = professor_de(usuario)
        prefs.telefone, prefs.cidade, prefs.disciplinas = "83998887766", "João Pessoa", "Matemática, Física"
        prefs.valor_hora_padrao = Decimal("80.00")
        prefs.save()

        def aluno(**dados):
            a = Aluno(professor=usuario, **dados)
            a.full_clean()
            a.save()
            return a

        maria = aluno(nome="Maria Silva", cpf="52998224725", telefone="83991112222", email="maria@email.com",
                      data_nascimento=date(hoje.year - 17, 3, 14), disciplina="Matemática", serie_nivel="3º ano EM",
                      escola="Escola Estadual Lyceu", responsavel_nome="Clara Silva", responsavel_telefone="83993334444",
                      responsavel_parentesco="Mãe", observacoes="Preparação para o ENEM.")
        pedro = aluno(nome="Pedro Henrique Lima", cpf="11144477735", telefone="83992223333",
                      data_nascimento=date(hoje.year - 13, 8, 2), disciplina="Matemática", serie_nivel="8º ano",
                      escola="Escola Municipal Centro", responsavel_nome="Ana Lima", responsavel_telefone="83994445555",
                      responsavel_parentesco="Mãe", valor_hora=Decimal("70.00"))
        bruno = aluno(nome="Bruno Costa", cpf="39053344705", telefone="83995556666", email="bruno@email.com",
                      data_nascimento=date(hoje.year - 19, 1, 20), disciplina="Física", serie_nivel="Pré-vestibular")
        aluno(nome="Carla Dias", cpf="15350946056", telefone="83996667777", disciplina="Matemática",
              serie_nivel="1º ano EM", situacao=Aluno.Situacao.INATIVO)

        inicio_contratos = _mes(hoje, 2)
        Contrato.criar(maria, "MENSALIDADE", Decimal("400.00"), Decimal("2"), inicio_contratos)
        Contrato.criar(pedro, "AULA_AVULSA", Decimal("70.00"), Decimal("1"), inicio_contratos)
        Contrato.criar(bruno, "PACOTE", Decimal("600.00"), Decimal("2"), inicio_contratos)

        # Aulas passadas (realizadas, uma falta e um cancelamento cobrável)
        def passada(a, dias_atras, hora, i, duracao=60):
            inicio = timezone.make_aware(datetime.combine(hoje - timedelta(days=dias_atras), time(hora)))
            conteudo, material, avaliacao, recomendacao = CONTEUDOS[i % len(CONTEUDOS)]
            return Aula.objects.create(
                professor=usuario, aluno=a, data_hora_inicio=inicio, duracao_minutos=duracao,
                modalidade="PRESENCIAL", status="REALIZADA", conteudo_trabalhado=conteudo,
                material_utilizado=material, avaliacao_desempenho=avaliacao, recomendacoes=recomendacao,
                data_registro=inicio + timedelta(minutes=duracao),
            )

        for i, dias in enumerate([40, 33, 26, 19, 12, 5]):
            passada(maria, dias, 14, i)
        for i, dias in enumerate([38, 31, 17, 10]):
            passada(pedro, dias, 16, i + 2)
        for i, dias in enumerate([36, 29, 15, 8]):
            passada(bruno, dias, 18, i + 3, duracao=90)

        Aula.objects.create(
            professor=usuario, aluno=pedro, status="FALTA", tipo_falta="JUSTIFICADA", observacoes="Atestado médico",
            data_hora_inicio=timezone.make_aware(datetime.combine(hoje - timedelta(days=24), time(16))),
            data_registro=agora - timedelta(days=24),
        )
        Aula.objects.create(
            professor=usuario, aluno=bruno, status="CANCELADA", cobravel=True, motivo_cancelamento="Imprevisto no trabalho",
            data_hora_inicio=timezone.make_aware(datetime.combine(hoje - timedelta(days=22), time(18))),
            data_cancelamento=agora - timedelta(days=22, hours=-14), duracao_minutos=90,
        )

        # Agenda das próximas semanas (recorrência a partir do contrato)
        fim = hoje + timedelta(days=21)
        gerar_aulas_recorrentes(maria, ["1", "3"], time(14), 60, "PRESENCIAL", "Casa da aluna", hoje, fim)
        gerar_aulas_recorrentes(pedro, ["2"], time(16), 60, "ONLINE", "Google Meet", hoje, fim)
        gerar_aulas_recorrentes(bruno, ["0"], time(18), 90, "PRESENCIAL", "", hoje, fim)

        # Mensalidades: Maria em dia; Pedro com mês anterior pago; Bruno inadimplente
        for deslocamento in (2, 1):
            m = Mensalidade.lancar(maria, _mes(hoje, deslocamento), Decimal("400.00"), _mes(hoje, deslocamento).replace(day=10))
            Pagamento.registrar(m, m.valor_total, "PIX", data_pagamento=_mes(hoje, deslocamento).replace(day=8))
        Mensalidade.lancar(maria, _mes(hoje, 0), Decimal("400.00"), hoje + timedelta(days=10))

        m = Mensalidade.lancar(pedro, _mes(hoje, 1), Decimal("280.00"), _mes(hoje, 0).replace(day=10))
        Pagamento.registrar(m, m.valor_total, "DINHEIRO", data_pagamento=min(_mes(hoje, 0).replace(day=5), hoje))

        m = Mensalidade.lancar(bruno, _mes(hoje, 1), Decimal("600.00"), hoje - timedelta(days=20))
        Pagamento.registrar(m, Decimal("200.00"), "PIX", data_pagamento=hoje - timedelta(days=18))
        Mensalidade.lancar(bruno, _mes(hoje, 0), Decimal("600.00"), hoje + timedelta(days=7))
