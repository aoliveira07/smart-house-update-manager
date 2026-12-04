# Changelog

## 0.1.19 — 2026-12-04

- Corrige a rota HACS quando `admin_token` está configurado: a chamada usa
  diretamente `update.install` com a identidade do usuário administrativo.
- Não trata mais uma script criada pelo admin como impersonação; a script nativa
  permanece somente como fallback sem usuário quando não há token administrativo.
- Expõe no painel apenas o modo da identidade usada (`admin_token` ou
  `supervisor_token`), sem revelar credenciais.

## 0.1.18 — 2026-12-04

- Adiciona `admin_token` opcional para que as chamadas do Home Assistant,
  Marketplace e HACS usem uma identidade administrativa explicitamente configurada.
- Mantém o token do Supervisor separado para operações obrigatórias da API do Supervisor.
- Não expõe o token no Ingress nem o persiste no histórico de execuções.

## 0.1.17 — 2026-12-04

- Renderiza a versão real do App no selo do Ingress, evitando que uma instalação atualizada continue exibindo 0.1.15.

## 0.1.16 — 2026-12-04

- Corrige as atualizações do Marketplace/HACS após o aceite do administrador.
- Cria uma única script nativa do Home Assistant para executar `update.install`
  sem o usuário `Supervisor`, respeitando a política de aceite explícito.
- Mantém o bloqueio seguro quando nenhum usuário aceitou o aviso e adiciona
  regressões para a ponte, o aceite por usuário e a ausência de POST duplicado.

## 0.1.15 — 2026-12-03

- Consulta `marketplace/info` e `auth/current_user` para mostrar o estado real do aviso para o usuário do canal do SHUM, sem expor tokens.
- Trata o aceite do Marketplace como uma pré-condição por usuário: só adia o item HACS quando o Home Assistant confirma `warning_accepted=false` para essa identidade.
- Mantém o aceite como ação explícita do operador e deixa claro no Ingress por que o aceite feito pelo admin pode não liberar o usuário de serviço do App.

## 0.1.14 — 2026-12-03

- Adiciona no painel Ingress um atalho para o Marketplace global do Home Assistant.
- Explica que o aceite do aviso HACS é único por instância e continua sendo uma ação explícita do operador.

## 0.1.13 — 2026-12-03

- Trata o aviso pendente do Marketplace HACS como bloqueio do item HACS, não da fila inteira.
- Continua Core, OS e Apps independentes com fail-closed para o item HACS impedido.
- Finaliza a execução como `deferred` quando somente itens HACS aguardam intervenção explícita.

## 0.1.12 — 2026-12-03

- Identifica a recusa do HACS causada pelo aviso pendente do Marketplace,
  preserva a causa nos eventos e adia a execução sem repetir instalações.
- Mantém a aceitação do aviso como intervenção explícita no Home Assistant.

## 0.1.11 — 2026-12-03

- Reabre a próxima ocorrência quando o operador altera explicitamente o horário
  de manutenção ou reboot, permitindo testar a nova janela sem esperar o dia
  seguinte.

## 0.1.10 — 2026-12-03

- Alinha a versão exibida no painel Ingress, no manifesto, na imagem Docker e
  no código para evitar que uma instalação atualizada continue identificada
  como uma versão anterior.

## 0.1.9 — 2026-12-03

- Corrige a recuperação HACS para respeitar o intervalo configurado entre
  tentativas; a execução permanece bloqueada durante o cooldown e não dispara
  POSTs repetidos no mesmo instante após uma resposta perdida.
- Adiciona regressão que comprova o cooldown antes de uma nova tentativa segura.

## 0.1.8 — 2026-12-03

- Aceita respostas 2xx vazias do serviço REST do Home Assistant; a conclusão
  continua condicionada à validação posterior da entidade.
- Só repete HACS quando `in_progress` é explicitamente `false`; ausência do
  campo permanece fail-closed para evitar POST duplicado.
- O painel passa a mostrar as pendências descobertas mesmo quando a execução
  falha durante a recuperação, antes da validação pós-update.

## 0.1.7 — 2026-12-03

- Corrige a recuperação de updates HACS quando o POST perde a resposta sem deixar
  uma operação ativa: a nova tentativa só é preparada após confirmar entidade on,
  versão alvo ainda disponível, versão instalada antiga e `in_progress` ausente.
- Mantém fail-closed quando a operação externa continua incerta e adiciona teste
  de regressão para resposta perdida sem mutação.

## 0.1.6 — 2026-11-22

- Corrige a classificação de entidades de software HACS que expõem o contrato de update (`auto_update`, versões e release GitHub), mas não informam `platform=hacs` ou `device_class=software` no registro.
- Mantém firmware com precedência e deixa entidades sem evidência suficiente em `UNKNOWN`, sem instalação automática.
- Adiciona regressões para Kiosk Mode e para um update GitHub sem os marcadores HACS.

## 0.1.3 — 2026-10-06

- Reconhece atualização HACS baixada com a versão alvo instalada e reinício do Home Assistant requerido, sem reenviar o install nem transformar a etapa em falha.
- Limita a espera da confirmação HTTP do HACS a 60 segundos e deixa a operação durável seguir para reconciliação por estado, preservando o fail-closed para mutações incertas.
- Adiciona regressões para o cenário staged/restart-required e para o timeout de confirmação limitado.

## 0.1.2 — 2026-10-06

- Adicionada reconciliação automática para operações que expiraram sem confirmação.
- Jobs ainda ativos continuam protegidos; a versão instalada é aceita como evidência
  de sucesso mesmo depois do timeout.
- Jobs ausentes ou concluídos sem aplicar a versão entram em nova tentativa segura,
  com backoff e limite persistido de tentativas, liberando o lock quando esgotado.
- POSTs sem confirmação não são repetidos cegamente; permanecem em reconciliação
  limitada e só liberam o lock depois de provar que não há atividade crítica.
- Histórico e painel passam a registrar a fase `RECOVERY` e a tentativa de recuperação.
- Incluídos testes para recuperação após timeout, reinício do App e ausência de job.

## 0.1.1 — 2026-10-04

- Corrigido o bootstrap tardio da agenda: a primeira inicialização não repete manutenção ou reboot já perdidos.
- Falhas de preflight sem mutação incerta agora terminam como `deferred` e liberam o lock persistente.
- Operações incertas continuam em `blocked` e exigem reconciliação explícita antes de qualquer repetição.
- Adicionada validação pós-update que falha quando um item planejado permanece pendente na mesma versão alvo.
- Histórico e eventos registram origem, descoberta, seleção, operação e validação; o Ingress exibe resultado, motivo e pendências.
- Incluídos testes de regressão para bootstrap, timeout seguro e update ainda pendente.

## 0.1.0 — 2026-09-12

- Primeira entrega SH-005 para homologação.
- Manutenção e reboot diário independentes, estado SQLite e recuperação de jobs.
- Backup confirmado, Apps/HACS/Core/OS, classificação conservadora e auto-update nativo do Supervisor.
- Ingress administrativo, CSRF, histórico, configuração persistida e notificações.
- Dockerfile multiarch, workflows de testes e GHCR, testes automatizados e documentação.
- Nenhuma instalação real, publicação ou migração de automações realizada nesta entrega.

