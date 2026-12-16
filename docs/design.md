# Bot de Lucky Drops (PoE2) — Design

## Por quê
Um grupo de amigos mantém uma mensagem no Discord com os drops valiosos de cada um.
Hoje alguém copia, edita e reenvia a mensagem a cada drop: trabalhoso e propenso a perder edições.
O bot recebe só o drop novo e mantém o placar sozinho.

## Objetivos
- `/drop item valor [pessoa]` registra um drop (valor em div, aceita decimal).
- Placar numa mensagem fixada no canal, editada pelo bot a cada mudança.
- Formato igual ao atual: título da liga, cada pessoa com seus itens `• Item (N div)`.
- Total em div por pessoa; pessoas ordenadas por total (ranking). Pessoas sem drop aparecem com 0.
- `/desfazer` remove o último drop que você registrou; `/remover` lista seus drops para escolher qual apagar.
- `/novaliga nome` arquiva a liga atual e começa outra.
- `/placar` posta (ou re-posta) e fixa o placar no canal atual.
- Importar a mensagem atual como dados iniciais.
- Apelidos (Paylon, Nidi...) mapeados para usuários do Discord via arquivo de configuração.

## Não-objetivos
- Sem preços automáticos (poe.ninja etc.); valor é digitado.
- Sem bloqueio de valor mínimo (a regra dos 5 div fica só no título).
- Sem interface web.

## Abordagens consideradas
1. **Python + discord.py + SQLite (escolhida)** — simples, slash commands nativos, dados persistem em arquivo.
2. Node + discord.js — equivalente, sem vantagem para o caso.
3. Só editar a mensagem como "banco" (sem SQLite) — frágil: mensagem apagada = dados perdidos; limite de 2000 caracteres.

## Decisões técnicas (escolha do builder)
- SQLite em `data/drops.db`; tabelas `leagues`, `players`, `drops`.
- Placar renderizado como embed (limite maior que 2000 chars de mensagem comum); ID da mensagem salvo no banco.
- Pessoa sem apelido configurado aparece com o nome de exibição do Discord.
- Importação: script `import_existing.py` que lê um texto no formato atual.
