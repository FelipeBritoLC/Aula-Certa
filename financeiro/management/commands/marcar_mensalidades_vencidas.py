from django.core.management.base import BaseCommand

from financeiro.models import Mensalidade


class Command(BaseCommand):
    """
    CA-MEN-04: marca como Vencida toda mensalidade pendente com vencimento
    passado. As telas do financeiro já fazem isso ao abrir; este comando
    serve para rodar no deploy (build.sh) ou numa tarefa agendada.
    """

    help = "Marca como vencidas as mensalidades pendentes com vencimento passado."

    def handle(self, *args, **options):
        total = Mensalidade.marcar_vencidas()
        self.stdout.write(self.style.SUCCESS(f"{total} mensalidade(s) marcada(s) como vencida(s)."))
