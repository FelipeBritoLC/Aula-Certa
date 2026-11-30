"""Exportação CSV no padrão brasileiro: ';' como separador e vírgula decimal."""
import csv
from decimal import Decimal

from django.http import HttpResponse


def _celula(valor):
    if valor is None:
        return ""
    if isinstance(valor, Decimal):
        return f"{valor:.2f}".replace(".", ",")
    if isinstance(valor, float):
        return f"{valor:.2f}".replace(".", ",")
    return str(valor)


def resposta_csv(nome_arquivo, cabecalho, linhas):
    """CSV em UTF-8 com BOM, para o Excel reconhecer os acentos."""
    resposta = HttpResponse(content_type="text/csv; charset=utf-8")
    resposta["Content-Disposition"] = f'attachment; filename="{nome_arquivo}"'
    resposta.write("﻿")
    escritor = csv.writer(resposta, delimiter=";")
    escritor.writerow(cabecalho)
    for linha in linhas:
        escritor.writerow([_celula(v) for v in linha])
    return resposta
