# Casos de teste funcionais — Sprint 03 (CT51–CT106)

**User story:** 30359 — Documentar o sistema · continua a numeração da
especificação das Sprints 01 e 02 (CT01–CT50).
**Origem:** um caso para cada cenário BDD (Dado / Quando / Então) dos
critérios de aceitação do planejamento da Sprint 03 no OpenProject.
**Automação:** `tests/funcionais/test_sprint03.py` — um teste por caso, com o
mesmo número (`test_ct51_…`), pelas telas do sistema e com login real.
Roda no CI a cada push.

Pré-condição comum (exceto quando indicado): professor autenticado, sem
dados além dos citados no caso. "Hoje" é a data da execução.

## Conta do professor (Felipe)

| CT | US | Cenário | Passos | Resultado esperado |
|----|----|---------|--------|--------------------|
| CT51 | 30313 | Cadastro com dados válidos | Sem login, abrir **Criar conta**, informar nome "Ana Lima", e-mail e senha forte confirmada. | Conta criada, usuário entra direto no painel vazio, com "Bem-vindo(a), Ana!". |
| CT52 | 30313 | E-mail já cadastrado | Repetir o cadastro com um e-mail que já tem conta. | Mensagem "Já existe uma conta com este e-mail."; nenhuma conta nova. |
| CT53 | 30313 | Senha fraca | Cadastrar com a senha `12345678`. | Erro de senha inteiramente numérica; nenhuma conta criada. |
| CT54 | 30314 | Completar o perfil | **Perfil**: informar telefone, cidade "João Pessoa" e disciplinas. Salvar. | "Perfil atualizado"; dados gravados. |
| CT55 | 30314 | E-mail de outra conta | No perfil, trocar o e-mail para o de outro professor. | "Já existe uma conta com este e-mail."; nada é salvo. |
| CT56 | 30315 | Entrar com e-mail | Na tela de login, informar o e-mail (não o usuário) e a senha. | Login aceito e painel exibido. |
| CT57 | 30315 | Senha errada | Informar senha incorreta. | "Usuário ou senha inválidos.", sem dizer qual campo errou. |
| CT58 | 30315 | Voltar à página pedida | Sem login, abrir `/agenda/`; fazer login. | Após o login, o sistema abre a agenda. |
| CT59 | 30316 | Sair | Clicar em **Sair**; tentar abrir a agenda. | Volta ao login; a agenda exige novo login. |
| CT60 | 30317 | Redefinir pelo e-mail | **Esqueci a senha** com e-mail cadastrado; abrir o link recebido; definir nova senha. | E-mail com link enviado; login funciona com a nova senha. |
| CT61 | 30317 | E-mail sem conta | **Esqueci a senha** com e-mail inexistente. | Mesma mensagem neutra ("Se existir uma conta com esse e-mail…"); nenhum e-mail enviado. |
| CT62 | 30317 | Link já usado | Usar o link de redefinição uma vez e abri-lo de novo. | Mensagem de link inválido ou expirado. |
| CT63 | 30318 | Alterar a senha | **Senha**: senha atual correta + nova senha confirmada. | "Senha alterada."; usuário continua logado. |
| CT64 | 30318 | Senha atual errada | Informar a senha atual incorreta. | "Senha atual incorreta."; senha mantida. |
| CT65 | 30319 | Preferências iniciais | Conta nova, abrir **Preferências**. | Antecedência "24 horas", vencimento "Dia 10", valor-hora "Não informado". |
| CT66 | 30320 | Alterar preferências | Editar: valor-hora 80, antecedência 12 h, vencimento dia 5. Abrir **Nova mensalidade**. | Vencimento sugerido no dia 5. |
| CT67 | 30320 | Dia de vencimento inválido | Informar dia de vencimento 31. | "O dia de vencimento deve estar entre 1 e 28." |

## Contratos (Felipe)

| CT | US | Cenário | Passos | Resultado esperado |
|----|----|---------|--------|--------------------|
| CT68 | 30327 | Criar contrato | Ficha do aluno sem contrato → **Novo contrato**: mensalidade fixa, R$ 400,00, 2 h/semana, início hoje. | Ficha mostra "Mensalidade fixa" e o botão "Ver contrato". |
| CT69 | 30327 | Aluno já tem contrato | Tentar criar outro contrato para aluno com contrato vigente. | "O aluno já possui um contrato vigente." |
| CT70 | 30327 | Valor inválido | Criar contrato com valor 0. | "O valor deve ser maior que zero." |
| CT71 | 30329 | Ver contrato | Abrir o contrato vigente. | Modalidade, "R$ 400,00", situação "Vigente" e o histórico de vigências. |
| CT72 | 30329 | Contrato de outro professor | Abrir pela URL o contrato de aluno de outro professor. | Página não encontrada (404). |
| CT73 | 30330 | Renovar com novo valor | Contrato iniciado há 30 dias → **Renovar**: R$ 450,00 a partir de amanhã. | Vigência de R$ 400,00 termina hoje; nova vigência de R$ 450,00 começa amanhã. |
| CT74 | 30330 | Data anterior à vigência atual | Renovar com início 15 dias antes da vigência atual. | Erro: a nova condição deve começar depois do início da vigência atual. |
| CT75 | 30331 | Encerrar com aulas futuras | Aluno com 3 aulas agendadas nos próximos dias → **Encerrar** hoje, motivo "Mudança de cidade". | Contrato "Encerrado" e aviso "Há 3 aula(s) agendada(s) depois do encerramento". |
| CT76 | 30331 | Encerrar sem motivo | Encerrar sem informar o motivo. | "Informe o motivo do encerramento." |

## Agenda e registro de aulas (Júlio)

| CT | US | Cenário | Passos | Resultado esperado |
|----|----|---------|--------|--------------------|
| CT77 | 30334 | Gerar aulas semanais | Aluno com contrato → **Agenda recorrente**: terças e quintas, 14:00, 60 min, por 26 dias a partir de uma terça. | "8 aulas criadas". |
| CT78 | 30334 | Uma ocorrência conflita | Igual ao CT77, com outro aluno já agendado na 2ª quinta às 14:00. | "7 aulas criadas" e "1 aula não foi criada por conflito: dd/mm às 14:00". |
| CT79 | 30334 | Aluno sem contrato | Gerar recorrência para aluno sem contrato vigente. | "É preciso um contrato vigente para gerar a agenda recorrente." |
| CT80 | 30335 | Remarcar aula | Aula daqui a 3 dias às 14:00 → **Remarcar** para daqui a 4 dias às 16:00, motivo "Aluna em prova". | Aula no novo horário, exibindo a data original e o motivo. |
| CT81 | 30335 | Remarcar para horário ocupado | Remarcar para um horário que já tem aula. | "Conflito de horário"; aula mantida. |
| CT82 | 30336 | Cancelar com antecedência | Cancelar aula daqui a 3 dias, motivo "Viagem". | Aula cancelada, **não** cobrável; o horário fica livre para nova aula. |
| CT83 | 30336 | Cancelar em cima da hora | Abrir **Cancelar** em aula daqui a 5 horas (antecedência mínima 24 h); confirmar. | Aviso "Cancelamento fora do prazo: a aula será cobrada."; aula cancelada e cobrável. |
| CT84 | 30340 | Registrar falta justificada | **Registrar falta** → Justificada, observação "Atestado médico". | Aula com situação Falta (justificada), destacada na agenda do dia. |
| CT85 | 30340 | Falta em aula realizada | Tentar registrar falta em aula já realizada. | "Somente aulas agendadas podem ter falta registrada". |
| CT86 | 30341 | Consultar faltas do período | Aluno com 2 faltas justificadas e 1 não justificada → **Agenda → Faltas**, filtrar aluno e período. | 3 faltas listadas; totais 2 justificadas e 1 não justificada. |
| CT87 | 30342 | Histórico completo | Aluno com 15 aulas → **Ver histórico completo**. | 10 aulas na 1ª página, 15 no total, com paginação. |
| CT88 | 30343 | Filtrar histórico | Aluno com 12 faltas → filtrar situação "Falta". | 12 resultados; o link da página 2 mantém o filtro. |

## Financeiro (Maicon e Felipe)

| CT | US | Cenário | Passos | Resultado esperado |
|----|----|---------|--------|--------------------|
| CT89 | 30345 | Pagamentos do mês | 3 pagamentos (R$ 400, 300 e 250) feitos hoje → **Financeiro → Pagamentos**. | 3 pagamentos listados; total R$ 950,00. |
| CT90 | 30345 | Filtrar por aluno | Pagamentos de Maria e Bruno → filtrar Maria. | Só o pagamento de Maria. |
| CT91 | 30346 | Lançar com sugestões | Aluno com contrato de R$ 400,00 → **Nova mensalidade**; salvar. | Valor sugerido R$ 400,00 e vencimento no dia padrão (10); mensalidade lançada. |
| CT92 | 30346 | Competência repetida | Lançar 2ª mensalidade do mesmo aluno no mesmo mês. | "Já existe mensalidade deste aluno nesta competência." |
| CT93 | 30346 | Vencimento passou | Mensalidade pendente com vencimento ontem → abrir **Mensalidades**. | Situação muda para Vencido. |
| CT94 | 30347 | Ajustar valor por acordo | Mensalidade pendente de R$ 400,00 → **Editar** para R$ 350,00. | "Mensalidade atualizada." |
| CT95 | 30347 | Mensalidade paga | Tentar editar mensalidade paga. | "Mensalidades pagas não podem ser alteradas." |
| CT96 | 30347 | Valor menor que o pago | Mensalidade com R$ 150,00 pagos → editar para R$ 100,00. | Erro: o valor não pode ser menor que o já pago. |
| CT97 | 30348 | Histórico financeiro | Aluno com 3 mensalidades (2 pagas) → **Histórico financeiro**. | 5 lançamentos (3 mensalidades + 2 pagamentos); em aberto R$ 400,00. |
| CT98 | 30349 | Aluno inadimplente | Mensalidade vencida há 10 dias → abrir a ficha. | Situação "Inadimplente". |
| CT99 | 30349 | Aluno em dia | Todas as mensalidades pagas → abrir a ficha. | Situação "Em dia". |
| CT100 | 30351 | Ver o que falta receber | 2 mensalidades no prazo (R$ 400 e 350) e 1 vencida (R$ 400) → **Pendências**. | 3 pendências; total R$ 1.150,00. |
| CT101 | 30351 | Somente vencidas | Filtrar pendências por "Vencido". | Só a mensalidade vencida. |

## Relatórios (Maicon e Júlio)

| CT | US | Cenário | Passos | Resultado esperado |
|----|----|---------|--------|--------------------|
| CT102 | 30352 | Relatório de alunos ativos | 5 alunos ativos e 2 inativos → **Relatórios → Alunos**, situação Ativo. | 5 alunos listados. |
| CT103 | 30352 | Exportar CSV | No relatório de alunos, **Exportar CSV**. | Download de arquivo CSV com os alunos (abre no Excel). |
| CT104 | 30353 | Horas por aluno | Em nov/2026, Maria com 8 aulas de 60 min e Bruno com 4 de 90 min → **Aulas realizadas** no mês. | 12 aulas e 14 horas no total. |
| CT105 | 30354 | Financeiro por mês | 3 meses com mensalidade de R$ 400,00 e R$ 100,00 pagos em cada → **Financeiro**. | R$ 400,00 faturados por mês; R$ 300,00 recebidos no total. |
| CT106 | 30354 | Consistência com o painel | Relatório financeiro só do mês atual × painel. | Faturado e em aberto iguais aos do painel. |

## Execução

| Data | Ambiente | Executor | Resultado |
|------|----------|----------|-----------|
| 30/11/2026 | Automatizado (`tests/funcionais/test_sprint03.py`, SQLite) | Suíte de testes | ✅ 56/56 aprovados |
| | Homologação (Render) | | ☐ pendente |

Para executar só estes casos:

```bash
USE_SQLITE=True pytest tests/funcionais/test_sprint03.py -v
```

Defeito encontrado e corrigido durante a execução: no CT78, a mensagem de
conflito da agenda recorrente saía quebrada em duas linhas no HTML; o
template foi ajustado para exibir a frase inteira.
