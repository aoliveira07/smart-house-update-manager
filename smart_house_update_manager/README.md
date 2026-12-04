# Smart House Update Manager

![Smart House Update Manager](logo.png)

Home Assistant App para atualizar Apps, software/HACS, Core e OS com backup prévio,
histórico persistente, validação e reboot preventivo diário independente.

Versão 0.1.16 para homologação. Use `dry_run: true` antes de iniciar pela primeira vez.
Não desative as automações existentes até concluir os testes reais.

A versão 0.1.16 consulta o estado do Marketplace para diagnóstico, mas executa
instalações HACS/Marketplace através de uma única script nativa, sem usuário.
Isso permite que o aceite explícito feito uma vez pelo administrador seja usado
por automações, sem aceitar o aviso automaticamente e sem expor tokens.

A versão 0.1.15 também reconhece entidades HACS que não registram explicitamente a
origem no entity registry, desde que exponham o contrato completo de release e update.
Operações que expiraram sem confirmação continuam em reconciliação segura, aguardando
jobs ativos e tentando novamente somente depois de provar que a operação anterior terminou.
Respostas 2xx vazias do serviço do Home Assistant são aceitas, e as pendências continuam
visíveis no painel quando uma execução falha durante a recuperação. Após uma
resposta HACS perdida, o intervalo de recuperação configurado é respeitado antes
de qualquer nova tentativa segura.

Quando o Marketplace recusa a instalação porque nenhum usuário aceitou o aviso,
o App registra a causa, adia somente o item HACS e continua os demais updates
independentes sem repetir instalações. A aceitação inicial continua sendo uma
intervenção explícita no Home Assistant; depois dela, a script nativa permite o
fluxo automático.

O painel usa Ingress e é restrito aos administradores do Home Assistant. Não há
porta publicada na rede local. Firmware fica manual por padrão e UNKNOWN nunca é
instalado automaticamente. O Supervisor conserva seu próprio auto-update nativo.

Consulte [DOCS.md](DOCS.md) para configuração, limitações, recuperação e migração.

