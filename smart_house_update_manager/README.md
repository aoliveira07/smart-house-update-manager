# Smart House Update Manager

![Smart House Update Manager](logo.png)

Home Assistant App para atualizar Apps, software/HACS, Core e OS com backup prévio,
histórico persistente, validação e reboot preventivo diário independente.

Versão 0.1.19 para homologação. Use `dry_run: true` antes de iniciar pela primeira vez.
Não desative as automações existentes até concluir os testes reais.

A versão 0.1.19 permite configurar opcionalmente `admin_token` nas opções do App.
Quando preenchido, as chamadas do Home Assistant (incluindo Marketplace, HACS e
entidades `update.*`) usam esse token administrativo; para HACS o App chama
`update.install` diretamente com a identidade do usuário do token. O token do
Supervisor continua separado para as operações próprias do Supervisor. O token não
aparece no painel nem no histórico de execuções.

Sem `admin_token`, o App mantém o comportamento anterior: consulta o Marketplace
com a identidade do Supervisor e pode ter itens HACS adiados quando o aceite dessa
identidade não estiver registrado.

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
intervenção explícita no Home Assistant. Sem `admin_token`, a script nativa pode
ser usada como fallback sem usuário quando a instância já tiver um aceite válido;
essa script nunca impersona o usuário que a criou.

O painel usa Ingress e é restrito aos administradores do Home Assistant. Não há
porta publicada na rede local. Firmware fica manual por padrão e UNKNOWN nunca é
instalado automaticamente. O Supervisor conserva seu próprio auto-update nativo.

Consulte [DOCS.md](DOCS.md) para configuração, limitações, recuperação e migração.

