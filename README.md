# AulaCerta

Sistema web de gestão para professores particulares: alunos, contratos,
agenda, registro pedagógico das aulas, cobranças e relatórios em um só
lugar. Projeto da disciplina Desenvolvimento e Execução de Projetos de
Software (IFPB), desenvolvido em três sprints.

- **Manual do usuário:** [`docs/manual-do-usuario.md`](docs/manual-do-usuario.md)
- **Documentação técnica** (arquitetura, modelo de dados, regras, decisões):
  [`docs/documentacao-tecnica.md`](docs/documentacao-tecnica.md)
- **Testes** (especificações, cobertura, ciclo funcional): [`docs/testes/`](docs/testes/)
- **Homologação:** https://aulacerta-web.onrender.com

## Funcionalidades por sprint

| Sprint | US (OpenProject) | Funcionalidade | App |
|---|---|---|---|
| 01 | 30356 · 30357 | Ambiente inicial e estrutura do banco | `config/`, `*/migrations/` |
| 01 | 30321 · 30323 | Cadastrar e consultar alunos | `alunos` |
| 01 | 30332 · 30338 | Agendar aula e registrar aula realizada | `agenda` |
| 01 | 30344 · 30350 | Registrar pagamento e identificar inadimplentes | `financeiro` |
| 01 | 30355 | Painel de indicadores | `dashboard` |
| 02 | 30325 · 30322 | Alterar aluno e dados complementares (acadêmicos, responsável) | `alunos` |
| 02 | 30333 · 30337 · 30339 | Editar aula, agenda dia/semana/mês, detalhes da aula realizada | `agenda` |
| 02 | 30358 | Testes da aplicação e CI | `tests/`, `docs/testes/` |
| 03 | 30313 – 30318 | Criar conta, perfil, login por e-mail, sair, recuperar e alterar senha | `accounts` |
| 03 | 30319 · 30320 | Ver e configurar preferências (valor-hora, antecedência, vencimento) | `accounts` |
| 03 | 30327 · 30329 – 30331 | Criar, consultar, renovar e encerrar contrato, com histórico de vigências | `contratos` |
| 03 | 30334 – 30336 | Agenda recorrente, remarcar e cancelar aula (com cobrança fora do prazo) | `agenda` |
| 03 | 30340 – 30343 | Registrar e consultar faltas, histórico de aulas do aluno com filtros | `agenda` |
| 03 | 30345 – 30349 · 30351 | Pagamentos, lançar e editar mensalidade, histórico e situação financeira, pendências | `financeiro` |
| 03 | 30352 – 30354 | Relatórios de alunos, aulas realizadas e financeiro, com CSV | `relatorios` |
| 03 | 30359 | Documentação do sistema | `docs/`, este README |

## Stack

Python 3.12 · Django 5.0 · PostgreSQL 16 · Bootstrap 5 · Chart.js 4 ·
pytest · Jest · GitHub Actions · Render (gunicorn + WhiteNoise).

## Como rodar

### Com Docker (recomendado)

```bash
cp .env.example .env
docker compose up --build
```

A aplicação sobe em `http://localhost:8000` com as migrations aplicadas.
Abra **Criar conta** na tela de login para começar, ou carregue o
cenário de demonstração (abaixo).

### Sem Docker

Requer Python 3.12. Para desenvolvimento, dá para usar SQLite em vez de
PostgreSQL.

```bash
python -m venv venv
source venv/bin/activate           # Windows: venv\Scripts\activate
pip install -r requirements.txt

export USE_SQLITE=True SECRET_KEY=dev DEBUG=True   # ou DB_* no .env para PostgreSQL
python manage.py migrate
python manage.py runserver
```

### Dados de demonstração

```bash
export AULACERTA_SEED_PASSWORD="uma-senha-local"   # PowerShell: $env:AULACERTA_SEED_PASSWORD = "..."
python manage.py seed_demo
```

Cria a professora `professora.demo@aulacerta.app` (Helena Rocha) com
quatro alunos, contratos nas três modalidades, aulas realizadas com
detalhes, falta, cancelamento cobrável, agenda das próximas semanas e
mensalidades pagas, pendentes e uma inadimplente — tudo relativo à data
de hoje. Rodar de novo não duplica nada; `--recriar` apaga e refaz o
cenário. Sem a variável de senha, o usuário é criado sem senha utilizável.

O comando antigo `seed_sprint1` (usuário `demo_sprint1`) continua
disponível com os dados mínimos da Sprint 01.

### E-mail (recuperação de senha)

Sem `EMAIL_HOST`, os e-mails são impressos no console do servidor — o
link de redefinição aparece no terminal. Para enviar de verdade, defina:

| Variável | Exemplo |
|---|---|
| `EMAIL_HOST` | `smtp.gmail.com` |
| `EMAIL_PORT` | `587` |
| `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` | conta e senha de app do SMTP |
| `EMAIL_USE_TLS` | `True` |
| `DEFAULT_FROM_EMAIL` | `AulaCerta <nao-responda@seu-dominio>` |

## Testes

```bash
export USE_SQLITE=True SECRET_KEY=teste DEBUG=True
python -m pytest                     # suíte Python
python -m pytest --cov               # com cobertura
python -m pytest tests/funcionais    # só os casos funcionais CT01–CT106

cd frontend_tests && npm ci && npx jest --coverage   # front-end
```

| Medida (fim da Sprint 03) | Resultado |
|---|---|
| Testes Python | 551 aprovados |
| Casos funcionais automatizados | 106 (CT01–CT106) |
| Cobertura do back-end | 98,1% (Agenda e Financeiro: 97,8%) |
| Testes de front-end (Jest) | 34 aprovados, 98,7% de cobertura |

O CI (`.github/workflows/ci.yml`) roda a suíte contra PostgreSQL 16 e os
testes Jest a cada push e pull request na `main`. As especificações estão
em `docs/testes/`: [casos da Sprint 03](docs/testes/casos-sprint03.md),
[cobertura](docs/testes/cobertura-sprint02.md) e
[ciclo funcional ponta a ponta](docs/testes/ciclo-funcional-sprint02.md).

## Deploy (Render)

`render.yaml` cria o banco PostgreSQL e o Web Service. A cada deploy o
`build.sh` instala as dependências, roda `collectstatic`, aplica as
migrations e atualiza mensalidades vencidas
(`marcar_mensalidades_vencidas`).

**Blueprint:** no Render, **New + → Blueprint** → selecione o repositório.
O banco, o serviço e a `SECRET_KEY` são criados automaticamente.

**Manual:** crie um PostgreSQL *Free* e um Web Service com Build Command
`bash build.sh` e Start Command `gunicorn config.wsgi:application`. Em
**Environment**, defina `SECRET_KEY` (nova), `DEBUG=False`,
`DATABASE_URL` (Internal Database URL do banco) e, para a recuperação de
senha, as variáveis `EMAIL_*` acima.

Depois do deploy, crie a conta pela tela **Criar conta**. Variáveis
opcionais, lidas pelo `build.sh` (o plano gratuito não tem Shell):

- `AULACERTA_SEED_PASSWORD` — cria o cenário de demonstração
  (`seed_demo`) com essa senha; a cada deploy a conta de demonstração
  volta ao estado inicial (as demais contas não são afetadas);
- `DJANGO_SUPERUSER_USERNAME` e `DJANGO_SUPERUSER_PASSWORD` — criam o
  usuário administrador do Django Admin.

No plano gratuito, o serviço "dorme" após 15 minutos sem acesso (a
primeira requisição seguinte leva cerca de 1 minuto) e o banco expira 30
dias após a criação, com 14 dias de carência para upgrade ou exportação.

## Estrutura de pastas

```
config/           settings e URLs do projeto
accounts/         conta do professor: cadastro, login, senha, perfil, preferências
alunos/           cadastro, consulta e ficha do aluno
contratos/        contratos e histórico de vigências
agenda/           aulas, recorrência, remarcação, cancelamento, faltas, histórico
financeiro/       mensalidades, pagamentos, pendências, inadimplência
dashboard/        painel, View SQL de indicadores, endpoint JSON, comandos seed
relatorios/       relatórios de alunos, aulas e financeiro (CSV)
templates/        layout base, login e partials
static/           CSS e JavaScript (gráficos, contador de caracteres)
tests/            testes funcionais (CT01–CT106) e ciclo ponta a ponta
frontend_tests/   testes Jest do JavaScript
docs/             manual, documentação técnica e documentos de teste
```
