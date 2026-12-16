# Bot de Lucky Drops (Path of Exile 2)

Bot de Discord que registra os drops da rapaziada (item + valor em div) e mantém um placar fixado e sempre atualizado, ordenado por total.

Este guia é para quem **não é programador**. Siga os passos na ordem, usando o PowerShell, dentro da pasta do projeto.

## O que você precisa

- Windows com **Python 3.11 ou mais novo** ([python.org](https://www.python.org/downloads/)). Na instalação, marque "Add Python to PATH".
- Uma conta no Discord e permissão para adicionar bots no servidor da rapaziada.

Para conferir o Python:

```powershell
python --version
```

## 1. Instalar as dependências

```powershell
python -m pip install -r requirements.txt
```

## 2. Criar o bot no Discord

1. Abra o [Discord Developer Portal](https://discord.com/developers/applications) e clique em **New Application**. Dê um nome (ex.: "Lucky Drops").
2. No menu da esquerda, vá em **Bot**.
3. Clique em **Reset Token** e copie o token que aparecer. Você vai colá-lo no `.env` no passo 4.
   - **Nunca compartilhe esse token.** Quem tiver o token controla o bot. Se vazar, clique em Reset Token de novo.
4. Não é preciso ligar nenhum "Privileged Gateway Intent". O bot usa só as permissões padrão (sem `message_content` e sem `members`).

## 3. Convidar o bot para o servidor

1. No Developer Portal, vá em **OAuth2 > URL Generator**.
2. Em **Scopes**, marque `bot` e `applications.commands`.
3. Em **Bot Permissions**, marque:
   - View Channels
   - Send Messages
   - Embed Links
   - Read Message History
   - Manage Messages (necessário para fixar o placar)
4. Copie a URL gerada no final da página, abra no navegador e escolha o servidor.

## 4. Configurar `.env` e `config.toml`

Copie os arquivos de exemplo:

```powershell
Copy-Item .env.example .env
```

```powershell
Copy-Item config.example.toml config.toml
```

### `.env`

Abra o `.env` no Bloco de Notas e preencha:

- `DISCORD_TOKEN=` cole o token do passo 2.
- `GUILD_ID=` o ID do seu servidor. Para achar: no Discord, ative o **Modo Desenvolvedor** (Configurações de Usuário > Avançado), clique com o botão direito no ícone do servidor e escolha **Copiar ID do servidor**. Com o `GUILD_ID` preenchido, os comandos aparecem no servidor quase na hora.
- `DB_PATH=` pode deixar como está (`data/drops.db`).

### `config.toml` (apelidos)

Na seção `[apelidos]`, ligue o apelido de cada amigo, **do jeito que está escrito na lista antiga**, ao ID dele no Discord (botão direito no usuário > **Copiar ID do usuário**). Exemplo:

```toml
[apelidos]
Paylon = 111111111111111111
Nidi = 222222222222222222
TORTUGA = 333333333333333333
Penemu = 444444444444444444
Seedola = 555555555555555555
Dread = 666666666666666666
Rogue = 777777777777777777
```

Isso faz o histórico importado ficar ligado a cada pessoa. Quem não estiver na lista aparece com o nome de exibição do Discord.

## 5. Importar a lista atual (uma vez só, antes de ligar o bot)

```powershell
python import_existing.py seed/lista_atual.txt
```

O comando mostra a liga e o total de cada jogador. Confira se bate com a lista antiga.

**Rode isso apenas uma vez.** Rodar de novo cria uma segunda liga com tudo repetido, porque a liga já tem drops. Se errar, apague `data/drops.db` (antes de usar o bot de verdade) e importe de novo.

## 6. Ligar o bot

```powershell
python run.py
```

Deixe a janela aberta. Depois, no canal onde quer o placar, use `/placar` **uma vez**. O bot posta e fixa o placar, e passa a atualizá-lo sozinho a cada drop.

## Comandos

| Comando | O que faz |
| --- | --- |
| `/drop item:Ataluis Bloodletting valor:31` | Registra um drop para você. O valor aceita vírgula (`4,5`) ou ponto. |
| `/drop item:Mageblood valor:4,5 pessoa:@amigo` | Registra o drop em nome de outra pessoa. |
| `/desfazer` | Desfaz o último drop que **você** registrou. |
| `/remover` | Mostra um menu com seus drops recentes para você apagar um. |
| `/placar` | Posta e fixa o placar no canal atual (útil se a mensagem sumir). |
| `/novaliga nome:1.1` | Arquiva o placar da liga atual no canal e começa uma liga nova do zero. Por padrão, só quem tem a permissão **Gerenciar Servidor**. |

## Seus dados

Tudo fica no arquivo `data/drops.db`. **Faça backup dele de vez em quando** (copie para outra pasta ou nuvem). Se apagar esse arquivo, perde todo o histórico.

## Deixar o bot online

O bot só funciona enquanto o `python run.py` estiver rodando. Se fechar a janela ou desligar o PC, ele fica offline e os comandos param de responder. Quando quiser que fique sempre no ar, dá para usar um PC que fica ligado o tempo todo ou hospedar em algum serviço gratuito de hospedagem de bots. Isso fica para depois, pois o bot funciona normalmente do jeito acima.

## Testes (opcional)

```powershell
python -m pytest
```
