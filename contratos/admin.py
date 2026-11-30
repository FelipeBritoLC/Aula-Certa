from django.contrib import admin

from .models import Contrato, Vigencia


class VigenciaInline(admin.TabularInline):
    model = Vigencia
    extra = 0


@admin.register(Contrato)
class ContratoAdmin(admin.ModelAdmin):
    list_display = ("aluno", "status", "data_inicio", "data_encerramento")
    list_filter = ("status",)
    search_fields = ("aluno__nome",)
    inlines = [VigenciaInline]
