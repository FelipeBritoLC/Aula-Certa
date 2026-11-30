# Documentação técnica — AulaCerta

Referência para quem vai manter o código: arquitetura, modelo de dados,
regras de negócio e decisões técnicas. Para usar o sistema, veja o
[manual do usuário](manual-do-usuario.md); para instalar e rodar, o
[README](../README.md).

## 1. Arquitetura

Monólito Django 5 renderizado no servidor (templates + Bootstrap 5), com
pequenos scripts em JavaScript puro para interações pontuais. Um único
banco PostgreSQL 16 em produção; SQLite nos testes.

```mermaid
flowchart TB
    N[Navegador] -->|páginas HTML e formulários| D
    N -->|fetch JSON do painel| D
    subgraph D["Django — gunicorn + WhiteNoise"]
        direction LR
        accounts --> alunos
        alunos --> contratos
        alunos --> agenda
        alunos --> financeiro
        contratos -.->|valor sugerido| financeiro
        agenda -.->|aulas cobráveis| financeiro
        financeiro --> dashboard
        financeiro --> relatorios
        agenda --> relatorios
    end
    D --> DB[(PostgreSQL)]
    D -.->|SMTP| E[Servidor de e-mail]
```

| App | Responsabilidade | US principais |
|-----|------------------|---------------|
| `accounts` | Cadastro, login por e-mail, senha, perfil e preferências do professor (`Professor`). | 30313–30320 |
| `alunos` | Cadastro, consulta, edição e ficha do aluno. | 30321–30325 |
| `contratos` | Contrato do aluno e histórico de vigências (condições ao longo do tempo). | 30327–30331 |
| `agenda` | Aulas: agendamento, recorrência, remarcação, cancelamento, registro, faltas, histórico e visões dia/semana/mês. | 30332–30343 |
| `financeiro` | Mensalidades, pagamentos, pendências, inadimplência e situação financeira. | 30344–30351 |
| `dashboard` | Painel de indicadores, View SQL e endpoint JSON. Comandos `seed_sprint1` e `seed_demo`. | 30355 |
| `relatorios` | Relatórios de alunos, aulas e financeiro, com exportação CSV. | 30352–30354 |

Cada app segue a mesma divisão: regras de negócio nos **models** (métodos
como `Aula.cancelar`, `Contrato.renovar`, `Mensalidade.lancar`), validação
de entrada nos **forms** e as **views** apenas orquestram. Assim as regras
valem igualmente para as telas, o Django Admin e os comandos.

## 2. Modelo de dados

```mermaid
erDiagram
    USER ||--|| PROFESSOR : "preferências"
    USER ||--o{ ALUNO : "cadastra"
    USER ||--o{ AULA : "ministra"
    USER ||--o{ CONTRATO : "firma"
    ALUNO ||--o{ CONTRATO : "tem"
    CONTRATO ||--|{ VIGENCIA : "histórico"
    ALUNO ||--o{ AULA : "assiste"
    ALUNO ||--o{ MENSALIDADE : "deve"
    MENSALIDADE ||--o{ PAGAMENTO : "recebe"

    PROFESSOR {
        string telefone
        string cidade
        string disciplinas
        decimal valor_hora_padrao "nulo ou > 0"
        int antecedencia_minima_cancelamento_horas "padrão 24"
        int dia_vencimento_padrao "1 a 28, padrão 10"
    }
    ALUNO {
        string nome
        string cpf "único por professor"
        string telefone
        date data_nascimento
        string disciplina
        string serie_nivel
        string responsavel_nome "obrigatório se menor"
        decimal valor_hora "nulo ou > 0"
        decimal saldo_devedor ">= 0"
        string situacao "ATIVO | INATIVO"
    }
    CONTRATO {
        string status "VIGENTE | ENCERRADO"
        date data_inicio
        date data_encerramento
        string motivo_encerramento
    }
    VIGENCIA {
        string modalidade "MENSALIDADE | PACOTE | AULA_AVULSA"
        decimal valor "> 0"
        decimal carga_horaria_semanal "> 0"
        date data_inicio
        date data_fim "nulo = vigente"
    }
    AULA {
        datetime data_hora_inicio
        int duracao_minutos "> 0"
        string modalidade "PRESENCIAL | ONLINE"
        string status "AGENDADA | REALIZADA | CANCELADA | FALTA"
        text conteudo_trabalhado ">= 50 caracteres"
        string avaliacao_desempenho
        string tipo_falta "JUSTIFICADA | NAO_JUSTIFICADA"
        bool cobravel
        datetime data_cancelamento
        datetime data_hora_original "remarcação"
        datetime data_registro
    }
    MENSALIDADE {
        date competencia "1º dia do mês"
        decimal valor_total "> 0"
        date data_vencimento
        string status "PENDENTE | PAGO | VENCIDO"
    }
    PAGAMENTO {
        decimal valor_pago "> 0"
        date data_pagamento
        string forma_pagamento
    }
```

Restrições garantidas **no banco** (constraints), e não só nos formulários:

- CPF único por professor; valor-hora nulo ou positivo; saldo devedor ≥ 0.
- No máximo **um contrato vigente por aluno** (`UniqueConstraint` parcial
  com `condition=Q(status="VIGENTE")`); vigência com valor e carga > 0 e
  `data_fim ≥ data_inicio`.
- Duração da aula > 0; valores de mensalidade e pagamento > 0.
- Preferências do professor: valor-hora padrão > 0 ou nulo; dia de
  vencimento entre 1 e 28.

A View SQL `dashboard_indicadores_financeiros` (seção 5) é exposta pelo
modelo não gerenciado `dashboard.models.IndicadorFinanceiro`.

## 3. Regras de negócio

**Conta.** O login aceita usuário ou e-mail (`accounts.backends.EmailOuUsuarioBackend`,
comparação sem diferenciar maiúsculas; e-mail repetido em duas contas não
autentica). No cadastro, o `username` é o próprio e-mail. A recuperação de
senha usa os tokens do Django (`PASSWORD_RESET_TIMEOUT` = 24 h, uso único)
e responde com a mesma mensagem para e-mail existente ou não. O registro
`Professor` é criado sob demanda por `professor_de(user)`.

**Contratos.** `Contrato.criar` abre o contrato e a primeira vigência.
`renovar` fecha a vigência atual na véspera da nova data (que precisa ser
posterior ao início da atual) e abre outra; mudanças futuras ficam como
`proxima_vigencia`. `encerrar` fecha contrato e vigência e devolve as aulas
agendadas depois da data, para o professor decidir o que cancelar.
`vigencia_em(data)` responde qual condição valia em qualquer dia.

**Agenda.** Conflito de horário considera só aulas AGENDADA ou REALIZADA
(canceladas e faltas liberam o horário). `gerar_aulas_recorrentes`
(`agenda/recorrencia.py`) exige contrato vigente, limita o período a 186
dias, ignora datas passadas ou anteriores ao contrato e devolve as
criadas e as que conflitaram, sem abortar o lote. `Aula.remarcar` guarda a
data original e o motivo. `Aula.cancelar` marca `cobravel=True` quando a
antecedência é menor que a preferência do professor.

**Financeiro.** `Mensalidade.lancar` valida competência única por aluno e
soma o valor ao `saldo_devedor`; `Pagamento.registrar` baixa o saldo dentro
de uma transação e marca a mensalidade como paga ao quitar. `marcar_vencidas`
passa PENDENTE com vencimento passado para VENCIDO; roda ao abrir as telas
financeiras, o painel e a ficha, e no deploy (comando
`marcar_mensalidades_vencidas`). `sugerir_valor` usa a vigência do
contrato: valor fixo para mensalidade e pacote; para aula avulsa,
`(realizadas + canceladas cobráveis da competência) × valor`.
`situacao_financeira` classifica o aluno em **Em dia**, **Pendente** ou
**Inadimplente** (vencida há mais de 5 dias, `DIAS_TOLERANCIA_INADIMPLENCIA`).

**Isolamento.** Todo queryset de view filtra pelo professor logado
(`professor=request.user` ou `aluno__professor=request.user`) e busca
objetos com `get_object_or_404` nesse filtro: dados de outro professor
respondem 404.

## 4. Rotas

| Prefixo | Rotas principais |
|---------|------------------|
| `/login/`, `/logout/` | Login (e-mail ou usuário) e saída. |
| `/conta/` | `criar/`, `perfil/`, `preferencias/`, `preferencias/editar/`, `senha/`, `senha/esqueci/`, `senha/redefinir/<uidb64>/<token>/` |
| `/` | Painel; `api/dashboard/estatisticas/` (JSON). |
| `/alunos/` | Lista, `novo/`, `<pk>/`, `<pk>/editar/` |
| `/contratos/` | `novo/<aluno_pk>/`, `<pk>/`, `<pk>/renovar/`, `<pk>/encerrar/` |
| `/agenda/` | Visões (`?visao=` dia, semana ou mês), `nova/`, `recorrente/`, `faltas/`, `aluno/<pk>/historico/`, `<pk>/` com `editar/`, `registrar/`, `detalhes/`, `falta/`, `remarcar/`, `cancelar/` |
| `/financeiro/` | `inadimplentes/`, `mensalidades/`, `mensalidades/nova/`, `mensalidades/<pk>/editar/`, `mensalidades/<id>/pagar/`, `pagamentos/`, `pendencias/`, `aluno/<pk>/` |
| `/relatorios/` | Índice, `alunos/`, `aulas/`, `financeiro/` — todos aceitam `?formato=csv` |

## 5. Indicadores do painel

### View SQL

A migration `dashboard.0001_indicadores_financeiros_view` cria a View
`dashboard_indicadores_financeiros`, por professor e competência, com
`total_mensalidades`, `faturamento_gerado`, `valor_total_pago`,
`valor_pendente`, `total_pendentes`, `total_vencidas` e
`indice_inadimplencia`. Os pagamentos são somados por mensalidade antes
da agregação principal, para que pagamentos parciais não dupliquem o
faturamento. Funciona em PostgreSQL e SQLite. O relatório financeiro
(US 30354) lê a mesma View, por isso os números batem com o painel.

### Endpoint

```text
GET /api/dashboard/estatisticas/?competencia=YYYY-MM
```

Autenticado; sem `competencia`, usa o mês atual. Meses sem dados retornam
a mesma estrutura com zeros; valores monetários e percentuais vêm como
strings decimais.

```json
{
  "competencia": "2026-09",
  "total_mensalidades": 3,
  "faturamento_gerado": "450.00",
  "valor_total_pago": "300.00",
  "valor_pendente": "150.00",
  "total_pendentes": 1,
  "total_vencidas": 0,
  "indice_inadimplencia": "33.3"
}
```

### Gráficos

`static/js/dashboard-charts.js` desenha, com Chart.js 4.4.7, barras
(faturado, recebido, pendente) e rosca (pagas, pendentes, vencidas). O
seletor de competência consulta o endpoint sem recarregar a página, com
estados de carregamento, vazio e erro e um resumo textual para leitores
de tela. `static/js/relatorio-financeiro.js` desenha o gráfico do
relatório financeiro a partir de um `json_script` da página.

### Invariantes testadas (`dashboard/test_consistencia.py`)

- valor pago + valor pendente = faturamento da competência;
- pagas + pendentes no prazo + vencidas = total de mensalidades;
- índice de inadimplência entre 0% e 100%;
- cards do painel usam só a competência atual.

## 6. Decisões técnicas

| Decisão | Motivo |
|---------|--------|
| Contrato separado em `Contrato` + `Vigencia`. | Renovar não pode reescrever o passado: cobranças e relatórios antigos continuam usando a condição que valia na época. |
| Um contrato vigente por aluno via constraint parcial no banco. | Garante a regra mesmo em acessos simultâneos ou pelo Admin. |
| Competência única da mensalidade só na validação, sem constraint. | Bases antigas da Sprint 01 têm competências repetidas; uma constraint quebraria a migration em produção. |
| `marcar_vencidas` ao abrir telas + comando no deploy, em vez de agendador. | O plano gratuito do Render não tem cron; a atualização preguiçosa mantém a situação correta sempre que alguém olha. |
| Recorrência cria aulas individuais (não uma regra). | Cada aula pode ser remarcada, cancelada ou registrada sozinha, com as mesmas validações das aulas avulsas. |
| Login por e-mail com backend próprio, mantendo `username`. | Evita um modelo de usuário customizado no meio do projeto (migração arriscada com dados já em produção). |
| Migration de dados antes das constraints de preferências (`accounts.0002`). | Normaliza valores antigos (valor-hora 0, dia inválido) para a constraint não falhar no deploy. |
| CSV com `;`, vírgula decimal e BOM UTF-8. | Abre direto no Excel em português sem configurar importação. |
| E-mail via variáveis `EMAIL_*`; sem `EMAIL_HOST`, backend de console. | Desenvolvimento e testes funcionam sem servidor SMTP. |

## 7. Testes

| Camada | Onde | Ferramenta |
|--------|------|------------|
| Unidade e integração (back) | `*/tests.py`, `*/test_*.py` | pytest + pytest-django |
| Funcionais (pelas telas, com login) | `tests/funcionais/` — CT01–CT106 | pytest + Django test client |
| Ciclo ponta a ponta | `tests/test_ciclo_ponta_a_ponta.py` | pytest |
| Front-end | `frontend_tests/*.test.js` | Jest + jsdom |

O CI (`.github/workflows/ci.yml`) roda a suíte Python contra PostgreSQL 16
e os testes Jest a cada push e pull request na `main`. Especificações dos
casos: `docs/testes/` (`casos-sprint03.md` para CT51–CT106).
