"""Discord bot layer: slash commands wired to the pure core."""
from __future__ import annotations

import math

import discord
from discord import app_commands
from discord.ext import commands

from lucky.render import fmt_div, render_board
from lucky.storage import Storage

TITLE_FMT = "Lucky Drop da rapaziada (de qualquer fonte acima de 5 div) POE 2 {}"


def board_title(league_name: str) -> str:
    return TITLE_FMT.format(league_name)


def parse_valor(text: str) -> float:
    """Parse a div value; accepts decimal comma. Raises ValueError if invalid."""
    value = float(text.strip().replace(",", "."))
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"valor inválido: {text!r}")
    return value


def resolve_player(
    storage: Storage, apelidos: dict[str, int], user_id: int, display_name: str
) -> int:
    pid = storage.find_player_by_discord_id(user_id)
    if pid is not None:
        return pid
    for nick, did in apelidos.items():
        if did == user_id:
            return storage.get_or_create_player(nick, user_id)
    return storage.get_or_create_player(display_name, user_id)


def _player_name(storage: Storage, player_id: int) -> str:
    row = storage._db.execute(
        "SELECT name FROM players WHERE id = ?", (player_id,)
    ).fetchone()
    return row["name"] if row else "?"


def _board_embed(storage: Storage) -> discord.Embed:
    title = board_title(storage.active_league().name)
    return discord.Embed(
        description=render_board(title, storage.standings(), 4096),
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
        ok = self.bot_.storage.remove_drop(int(self.values[0]))
        await interaction.response.edit_message(
            content="🗑️ Drop removido." if ok else "Drop não encontrado.", view=None
        )
        await self.bot_.update_board()


class LuckyBot(commands.Bot):
    def __init__(self, storage: Storage, apelidos: dict[str, int], **kwargs) -> None:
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

    async def post_board(self, channel: discord.abc.Messageable) -> None:
        msg = await channel.send(embed=_board_embed(self.storage))
        try:
            await msg.pin()
        except (discord.Forbidden, discord.HTTPException):
            pass
        self.storage.set_board(msg.channel.id, msg.id)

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
        return resolve_player(storage, apelidos, member.id, member.display_name)

    @tree.command(name="drop", description="Registrar um drop")
    @app_commands.describe(item="Nome do item", valor="Valor em div (ex: 4,5)",
                           pessoa="Quem dropou (padrão: você)")
    async def drop(interaction: discord.Interaction, item: str, valor: str,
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
        await bot.update_board()
        await interaction.followup.send(
            f"✅ {item} ({fmt_div(v)} div) para {_player_name(storage, pid)}")

    @tree.command(name="desfazer", description="Desfazer o seu último drop registrado")
    async def desfazer(interaction: discord.Interaction) -> None:
        await interaction.response.defer()
        d = storage.undo_last(interaction.user.id)
        if d is None:
            await interaction.followup.send("Nada para desfazer.", ephemeral=True)
            return
        await bot.update_board()
        await interaction.followup.send(
            f"↩️ Removido: {d.item} ({fmt_div(d.value)} div)")

    @tree.command(name="remover", description="Remover um dos seus drops")
    async def remover(interaction: discord.Interaction) -> None:
        pid = player_for(interaction.user)
        drops = list(reversed(storage.drops_for_player(pid)))[:25]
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
        await bot.post_board(interaction.channel)
        await interaction.followup.send("Placar postado.", ephemeral=True)

    @tree.command(name="novaliga", description="Arquivar a liga atual e começar uma nova")
    @app_commands.describe(nome="Nome da nova liga")
    @app_commands.default_permissions(manage_guild=True)
    async def novaliga(interaction: discord.Interaction, nome: str) -> None:
        await interaction.response.defer(ephemeral=True)
        old = storage.active_league()
        head = f"📦 Arquivo da liga {old.name}\n"
        # plain messages are capped at 2000 chars
        text = render_board(board_title(old.name), storage.standings(), 2000 - len(head))
        await interaction.channel.send(head + text)
        storage.new_league(nome)
        await bot.post_board(interaction.channel)
        await interaction.followup.send(f"Nova liga iniciada: {nome}", ephemeral=True)

    return bot
