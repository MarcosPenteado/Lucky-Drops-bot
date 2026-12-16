"""Discord bot layer: slash commands wired to the pure core."""
from __future__ import annotations

import logging
import math

import discord
from discord import app_commands
from discord.ext import commands

from lucky.render import fmt_div, render_board
from lucky.storage import League, Storage

log = logging.getLogger(__name__)

TITLE_FMT = "Lucky Drop da rapaziada (de qualquer fonte acima de 5 div) POE 2 {}"
BOARD_FAILED = " (placar não atualizou — use /placar)"
PIN_FAILED = (
    "Placar postado, mas não consegui fixar — dê ao bot a permissão Fixar Mensagens."
)
GENERIC_ERROR = "Erro: confira o placar antes de repetir."

esc = discord.utils.escape_markdown


def board_title(league_name: str) -> str:
    return TITLE_FMT.format(league_name)


def parse_valor(text: str) -> float:
    """Parse a div value; accepts decimal comma. Raises ValueError if invalid."""
    value = float(text.strip().replace(",", "."))
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"valor inválido: {text!r}")
    return value


def _config_nick(apelidos: dict[str, int], user_id: int) -> str | None:
    for nick, did in apelidos.items():
        if did == user_id:
            return nick
    return None


def _name_taken(
    storage: Storage, apelidos: dict[str, int], name: str, user_id: int
) -> bool:
    """True if `name` belongs to someone else (linked row or config entry)."""
    found = storage.find_player_by_name(name)
    if found is not None and found[1] is not None and found[1] != user_id:
        return True
    folded = name.casefold()
    return any(
        nick.casefold() == folded and did != user_id for nick, did in apelidos.items()
    )


def resolve_player(
    storage: Storage,
    apelidos: dict[str, int],
    user_id: int,
    display_name: str,
    username: str,
) -> int:
    """Find or create the player for a Discord user.

    Order: config nickname for this id > row linked to this id > display name.
    A display name that belongs to someone else gets "<display> (<username>)".
    """
    nick = _config_nick(apelidos, user_id)
    if nick is not None:
        return storage.get_or_create_player(nick, user_id)
    pid = storage.find_player_by_discord_id(user_id)
    if pid is not None:
        return pid
    name = display_name
    if _name_taken(storage, apelidos, name, user_id):
        name = f"{display_name} ({username})"
    return storage.get_or_create_player(name, user_id)


def lookup_player(
    storage: Storage, apelidos: dict[str, int], user_id: int, display_name: str
) -> int | None:
    """Like resolve_player, but never creates (or links) a row."""
    nick = _config_nick(apelidos, user_id)
    if nick is not None:
        found = storage.find_player_by_name(nick)
        if found is not None:
            return found[0]
    pid = storage.find_player_by_discord_id(user_id)
    if pid is not None:
        return pid
    if _name_taken(storage, apelidos, display_name, user_id):
        return None
    found = storage.find_player_by_name(display_name)
    return found[0] if found is not None else None


def _player_name(storage: Storage, player_id: int) -> str:
    row = storage._db.execute(
        "SELECT name FROM players WHERE id = ?", (player_id,)
    ).fetchone()
    return row["name"] if row else "?"


def _board_embed(storage: Storage) -> discord.Embed:
    title = board_title(storage.active_league().name)
    return discord.Embed(
        description=render_board(title, storage.standings(), 4096, escape=esc),
        color=discord.Color.gold(),
    )


class _RemoveSelect(discord.ui.Select):
    def __init__(self, bot: "LuckyBot", owner_id: int, drops) -> None:
        options = [
            discord.SelectOption(
                label=f"{d.item} ({fmt_div(d.value)} div)"[:100], value=str(d.id)
            )
            for d in drops
        ]
        super().__init__(placeholder="Escolha o drop a remover", options=options)
        self.bot_ = bot
        self.owner_id = owner_id

    async def callback(self, interaction: discord.Interaction) -> None:
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("Não é o seu menu.", ephemeral=True)
            return
        # component interaction: defer() = deferred message update
        await interaction.response.defer()
        ok = self.bot_.storage.remove_drop(int(self.values[0]))
        suffix = await self.bot_.safe_update_board() if ok else ""
        await interaction.edit_original_response(
            content=("🗑️ Drop removido." if ok else "Drop não encontrado.") + suffix,
            view=None,
        )


class LuckyBot(commands.Bot):
    def __init__(self, storage: Storage, apelidos: dict[str, int], **kwargs) -> None:
        kwargs.setdefault("allowed_mentions", discord.AllowedMentions.none())
        super().__init__(command_prefix=commands.when_mentioned, **kwargs)
        self.storage = storage
        self.apelidos = apelidos
        self.guild_id: int | None = None

    async def setup_hook(self) -> None:
        if self.guild_id:
            guild = discord.Object(id=self.guild_id)
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        else:
            await self.tree.sync()

    async def unpin_board(self, league: League) -> None:
        """Unpin a league's board message (kept, not deleted); errors ignored."""
        if not league.board_channel_id or not league.board_message_id:
            return
        msg = self.get_partial_messageable(league.board_channel_id).get_partial_message(
            league.board_message_id
        )
        try:
            await msg.unpin()
        except Exception as e:  # NotFound / Forbidden / anything: best effort
            log.info("não consegui desafixar o placar antigo: %s", e)

    async def post_board(self, channel: discord.abc.Messageable) -> bool:
        """Post (and pin) the board. Raises if the send fails; returns pinned."""
        await self.unpin_board(self.storage.active_league())
        msg = await channel.send(embed=_board_embed(self.storage))
        self.storage.set_board(msg.channel.id, msg.id)
        try:
            await msg.pin()
        except discord.HTTPException as e:  # Forbidden included
            log.warning(
                "placar postado mas não fixado (falta a permissão Fixar Mensagens?): %s",
                e,
            )
            return False
        return True

    async def update_board(self) -> None:
        league = self.storage.active_league()
        if not league.board_channel_id or not league.board_message_id:
            return
        channel = self.get_channel(league.board_channel_id)
        if channel is None:
            try:
                channel = await self.fetch_channel(league.board_channel_id)
            except discord.NotFound:
                return
        try:
            msg = await channel.fetch_message(league.board_message_id)
            await msg.edit(embed=_board_embed(self.storage))
        except discord.NotFound:
            await self.post_board(channel)

    async def safe_update_board(self) -> str:
        """update_board that never raises; returns a reply suffix on failure."""
        try:
            await self.update_board()
        except Exception:
            log.exception("falha ao atualizar o placar")
            return BOARD_FAILED
        return ""


def create_bot(
    storage: Storage,
    apelidos: dict[str, int],
    intents: discord.Intents | None = None,
    guild_id: int | None = None,
) -> LuckyBot:
    bot = LuckyBot(storage, apelidos, intents=intents or discord.Intents.default())
    bot.guild_id = guild_id
    tree = bot.tree

    def player_for(member: discord.abc.User) -> int:
        return resolve_player(
            storage, apelidos, member.id, member.display_name, member.name
        )

    @tree.error
    async def on_app_command_error(
        interaction: discord.Interaction, error: app_commands.AppCommandError
    ) -> None:
        log.error("erro no comando %s", getattr(interaction.command, "name", "?"),
                  exc_info=error)
        try:
            if interaction.response.is_done():
                await interaction.followup.send(GENERIC_ERROR, ephemeral=True)
            else:
                await interaction.response.send_message(GENERIC_ERROR, ephemeral=True)
        except discord.HTTPException:
            log.exception("não consegui avisar o usuário do erro")

    @tree.command(name="drop", description="Registrar um drop")
    @app_commands.describe(item="Nome do item", valor="Valor em div (ex: 4,5)",
                           pessoa="Quem dropou (padrão: você)")
    async def drop(interaction: discord.Interaction,
                   item: app_commands.Range[str, 1, 100], valor: str,
                   pessoa: discord.Member | None = None) -> None:
        try:
            v = parse_valor(valor)
        except ValueError:
            await interaction.response.send_message(
                "Valor inválido. Use um número maior que zero (ex: 4,5).",
                ephemeral=True)
            return
        await interaction.response.defer()
        target = pessoa or interaction.user
        pid = player_for(target)
        storage.add_drop(pid, item, v, interaction.user.id)
        suffix = await bot.safe_update_board()
        await interaction.followup.send(
            f"✅ {esc(item)} ({fmt_div(v)} div) para "
            f"{esc(_player_name(storage, pid))}{suffix}")

    @tree.command(name="desfazer", description="Desfazer o seu último drop registrado")
    async def desfazer(interaction: discord.Interaction) -> None:
        await interaction.response.defer()
        d = storage.undo_last(interaction.user.id)
        if d is None:
            await interaction.followup.send("Nada para desfazer.", ephemeral=True)
            return
        suffix = await bot.safe_update_board()
        await interaction.followup.send(
            f"↩️ Removido: {esc(d.item)} ({fmt_div(d.value)} div){suffix}")

    @tree.command(name="remover", description="Remover um dos seus drops")
    async def remover(interaction: discord.Interaction) -> None:
        u = interaction.user
        pid = lookup_player(storage, apelidos, u.id, u.display_name)
        drops = (
            list(reversed(storage.drops_for_player(pid)))[:25] if pid is not None
            else []
        )
        if not drops:
            await interaction.response.send_message(
                "Você não tem drops registrados.", ephemeral=True)
            return
        view = discord.ui.View(timeout=120)
        view.add_item(_RemoveSelect(bot, interaction.user.id, drops))
        await interaction.response.send_message(
            "Qual drop remover?", view=view, ephemeral=True)

    @tree.command(name="placar", description="Postar e fixar o placar neste canal")
    async def placar(interaction: discord.Interaction) -> None:
        await interaction.response.defer(ephemeral=True)
        try:
            pinned = await bot.post_board(interaction.channel)
        except Exception:
            log.exception("falha ao postar o placar")
            await interaction.followup.send(
                "Não consegui postar o placar neste canal — confira as permissões "
                "do bot (Ver Canal, Enviar Mensagens, Inserir Links).",
                ephemeral=True)
            return
        await interaction.followup.send(
            "Placar postado." if pinned else PIN_FAILED, ephemeral=True)

    @tree.command(name="novaliga", description="Arquivar a liga atual e começar uma nova")
    @app_commands.describe(nome="Nome da nova liga")
    @app_commands.default_permissions(manage_guild=True)
    async def novaliga(interaction: discord.Interaction, nome: str) -> None:
        await interaction.response.defer(ephemeral=True)
        old = storage.active_league()
        head = f"📦 Arquivo da liga {esc(old.name)}\n"
        # plain messages are capped at 2000 chars
        text = render_board(board_title(old.name), storage.standings(),
                            2000 - len(head), escape=esc)
        await interaction.channel.send(head + text)
        storage.new_league(nome)
        await bot.unpin_board(old)  # the old league's live board
        reply = f"Nova liga iniciada: {esc(nome)}"
        try:
            if not await bot.post_board(interaction.channel):
                reply += ". " + PIN_FAILED
        except Exception:
            log.exception("falha ao postar o placar da nova liga")
            reply += BOARD_FAILED
        await interaction.followup.send(reply, ephemeral=True)

    return bot
