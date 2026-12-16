"""Entry point: load .env + config.toml, open storage, run the bot."""
import os
import tomllib

import discord
from dotenv import load_dotenv

from lucky.bot import create_bot
from lucky.storage import Storage


def load_apelidos(path: str = "config.toml") -> dict[str, int]:
    if not os.path.exists(path):
        return {}
    with open(path, "rb") as f:
        data = tomllib.loads(f.read().decode("utf-8-sig"))
    return {str(k): int(v) for k, v in data.get("apelidos", {}).items()}


def main() -> None:
    load_dotenv()
    token = os.environ["DISCORD_TOKEN"]
    guild = os.environ.get("GUILD_ID")
    storage = Storage(os.environ.get("DB_PATH", "data/drops.db"))
    bot = create_bot(
        storage,
        load_apelidos(),
        intents=discord.Intents.default(),
        guild_id=int(guild) if guild else None,
    )
    bot.run(token)


if __name__ == "__main__":
    main()
