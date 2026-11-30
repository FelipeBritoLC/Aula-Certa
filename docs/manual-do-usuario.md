# Manual do usuário — AulaCerta

O AulaCerta organiza o dia a dia do professor particular em um só lugar: alunos, contratos, agenda, registro das aulas, cobranças e relatórios. Este manual mostra, passo a passo, como fazer cada tarefa.

As imagens usam o cenário de demonstração (`python manage.py seed_demo`), com a professora Helena e quatro alunos.

**Sumário**

1. [Criar conta e entrar](#1-criar-conta-e-entrar)
2. [Painel](#2-painel)
3. [Preferências da conta](#3-preferências-da-conta)
4. [Alunos](#4-alunos)
5. [Contratos](#5-contratos)
6. [Agenda](#6-agenda)
7. [Registro das aulas](#7-registro-das-aulas)
8. [Financeiro](#8-financeiro)
9. [Relatórios](#9-relatórios)
10. [Perguntas frequentes](#10-perguntas-frequentes)

---

## 1. Criar conta e entrar

**Primeiro acesso.** Na tela de login, clique em **Criar conta**. Informe nome, e-mail e uma senha com pelo menos 8 caracteres, que não seja só números. Você entra direto no sistema, com a conta vazia.

![Tela de login](manual/img/01-login.png)

![Criar conta](manual/img/02-criar-conta.png)

**Entrar.** Use o e-mail (ou o nome de usuário) e a senha. Se errar, a mensagem não diz qual campo está errado, por segurança.

**Esqueci a senha.** Clique em **Esqueci a senha** e informe o e-mail. Chega um link que vale por **24 horas** e só pode ser usado uma vez.

**Minha conta.** No rodapé do menu lateral ficam **Perfil** (nome, e-mail, telefone, cidade, disciplinas), **Preferências**, **Senha** (pede a senha atual) e **Sair**.

## 2. Painel

O painel resume o mês: alunos ativos, aulas realizadas, faturamento, valor pendente e inadimplência. Os gráficos mostram faturado x recebido e a situação das mensalidades; troque a competência para ver outros meses.

![Painel](manual/img/03-painel.png)

## 3. Preferências da conta

Em **Preferências** você define três valores que o sistema usa sozinho:

| Preferência | Para que serve |
| --- | --- |
| Valor-hora padrão | Vale para alunos sem valor-hora próprio e sugere o valor de novos contratos. |
| Antecedência mínima para cancelar sem cobrança | Cancelar uma aula com menos antecedência deixa a aula **cobrável**. Padrão: 24 horas. |
| Dia de vencimento padrão | Novas mensalidades já vêm com esse dia de vencimento (de 1 a 28). Padrão: dia 10. |

![Preferências](manual/img/06-preferencias.png)

## 4. Alunos

**Cadastrar.** Em **Alunos → + Novo aluno**, preencha nome, CPF e telefone (obrigatórios) e, se quiser, dados acadêmicos e do responsável. Para alunos **menores de 18 anos**, o nome e o telefone do responsável são obrigatórios. O CPF não pode se repetir entre os seus alunos.

![Lista de alunos](manual/img/04-alunos.png)

**Ficha do aluno.** Clique em **Ver** para abrir a ficha. Ela reúne dados cadastrais e acadêmicos, responsável, **situação financeira** (em dia, pendente ou inadimplente), **contrato vigente**, próximas aulas e o histórico das últimas aulas com conteúdo, desempenho e recomendações.

![Ficha do aluno](manual/img/05-ficha-aluno.png)

**Alterar ou inativar.** Em **Editar**, mude os dados ou a situação. Inativar não apaga nada: as aulas já agendadas continuam (o sistema avisa quantas são) e novos agendamentos ficam bloqueados.

## 5. Contratos

Cada aluno pode ter **um contrato vigente**, com modalidade de cobrança, valor, carga horária semanal e data de início.

| Modalidade | O valor representa |
| --- | --- |
| Mensalidade fixa | O valor cobrado por mês. |
| Pacote de horas | O preço do pacote. |
| Por aula avulsa | O preço de cada aula; a mensalidade soma as aulas realizadas e as canceladas fora do prazo. |

1. Na ficha do aluno, clique em **Novo contrato**, preencha as condições e salve.
2. Para mudar valor ou modalidade, abra o contrato e clique em **Renovar / alterar condições**. Escolha a data em que a nova condição começa: a anterior termina na véspera e fica no **histórico de vigências**.
3. Para encerrar, clique em **Encerrar contrato**, informe a data e o motivo. O sistema lista as aulas que continuam agendadas depois do encerramento, para você cancelar as que não vão acontecer.

![Contrato](manual/img/07-contrato.png)

## 6. Agenda

**Visões.** Em **Agenda**, alterne entre **Dia**, **Semana** e **Mês**, navegue com as setas e filtre por situação. Cada aula tem cor e ícone: ● agendada, ✓ realizada, ✕ cancelada (riscada) e ! falta.

![Agenda da semana](manual/img/08-agenda-semana.png)

**Agendar uma aula.** Clique em **+ Agendar aula**. O sistema não deixa marcar duas aulas no mesmo horário, nem aula no passado, nem para aluno inativo.

**Agenda recorrente.** Para alunos com contrato vigente, clique em **Agenda recorrente**: escolha os dias da semana, o horário, a duração e o período (até 6 meses). O sistema cria todas as aulas de uma vez. Horários que conflitarem com outras aulas não são criados e aparecem no resumo.

![Agenda recorrente](manual/img/09-agenda-recorrente.png)

**Remarcar.** Na aula agendada, clique em **Remarcar**, escolha a nova data e informe o motivo. A data original fica registrada na aula.

![Remarcar aula](manual/img/11-remarcar-aula.png)

**Cancelar.** Clique em **Cancelar aula** e informe o motivo. Antes de confirmar, o sistema avisa se o cancelamento está **fora do prazo** da sua antecedência mínima; nesse caso a aula fica marcada como **cobrável**. O horário cancelado fica livre na agenda.

![Cancelar aula](manual/img/12-cancelar-aula.png)

## 7. Registro das aulas

**Aula realizada.** Na aula, clique em **Registrar como realizada**. O conteúdo trabalhado precisa ter pelo menos 50 caracteres (um contador mostra quanto falta). Opcionalmente, informe material utilizado, avaliação do desempenho e recomendações; também dá para completar depois em **Informar detalhes**.

![Aula realizada com detalhes](manual/img/10-aula-realizada.png)

**Falta.** Clique em **Registrar falta** e escolha se ela é **justificada** ou **não justificada**. Em **Agenda → Faltas**, consulte as faltas por aluno e período, com os totais de cada tipo.

![Faltas](manual/img/13-faltas.png)

**Histórico do aluno.** Na ficha, clique em **Ver histórico completo**: todas as aulas, das mais recentes para as mais antigas, com filtros por situação e período.

![Histórico de aulas](manual/img/14-historico-aulas.png)

## 8. Financeiro

O menu **Financeiro** tem quatro abas: **Mensalidades**, **Pagamentos**, **Pendências** e **Inadimplentes**.

**Lançar mensalidade.** Clique em **+ Nova mensalidade** (de preferência a partir da ficha do aluno). O valor vem sugerido pelo contrato e o vencimento pelo seu dia padrão; você pode ajustar. Cada aluno tem uma mensalidade por mês de competência.

![Mensalidades](manual/img/15-mensalidades.png)

![Nova mensalidade](manual/img/16-nova-mensalidade.png)

**Registrar pagamento.** Na lista, clique em **Registrar pagamento**. O pagamento pode ser parcial: a mensalidade continua pendente com o saldo restante. Pago o total, ela fica **Paga**.

**Editar.** Mensalidades ainda não pagas podem ser ajustadas (por exemplo, um desconto combinado); o valor não pode ficar abaixo do que já foi pago.

**Vencidas e inadimplência.** Mensalidades pendentes com vencimento passado passam a **Vencido** automaticamente. O aluno é considerado **inadimplente** quando tem mensalidade vencida há mais de 5 dias.

**Pendências.** Mostra tudo o que falta receber, no prazo e vencido, com o total a receber.

![Pendências](manual/img/17-pendencias.png)

**Histórico financeiro do aluno.** Pela ficha ou clicando no nome do aluno: mensalidades e pagamentos em ordem de data, com o saldo acumulado.

![Histórico financeiro](manual/img/18-historico-financeiro.png)

## 9. Relatórios

Em **Relatórios** há três relatórios, todos com filtros e botão **Exportar CSV** (abre no Excel e no Google Planilhas):

- **Alunos:** situação, disciplina, série e contrato vigente, com filtro por situação e disciplina.
- **Aulas realizadas:** quantidade de aulas e horas por aluno no período.
- **Financeiro:** faturado, recebido, em aberto e em atraso por mês, com gráfico e detalhamento por aluno. Os números do mês atual são os mesmos do painel.

![Relatório financeiro](manual/img/19-relatorio-financeiro.png)

![Relatório de aulas](manual/img/20-relatorio-aulas.png)

## 10. Perguntas frequentes

**Posso agendar aula para um aluno sem contrato?** Sim, pelo **+ Agendar aula**. O contrato só é obrigatório para a agenda recorrente.

**Cancelei uma aula em cima da hora. Ela entra na cobrança?** Sim: ela fica marcada como cobrável e, no contrato por aula avulsa, entra na sugestão de valor da mensalidade.

**Um outro professor vê os meus alunos?** Não. Cada conta só enxerga os próprios alunos, aulas, contratos e cobranças.

**O e-mail de recuperação de senha não chegou.** Confira a caixa de spam. Se o sistema estiver sem servidor de e-mail configurado, peça ao administrador para definir as variáveis `EMAIL_*` (veja o README).
