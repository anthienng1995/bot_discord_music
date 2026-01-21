import discord
from discord.ext import commands
from discord import app_commands
import pandas as pd

# =======================
# CONFIG
# =======================
EXCEL_FILE = "aoe2_counters.xlsx"
TOKEN_FILE = "token_botcounteraoe2_discord.txt"

# =======================
# LOAD TOKEN
# =======================
def load_token(path="token.txt"):
    try:
        with open(path, "r", encoding="utf-8") as f:
            token = f.read().strip()

        if not token:
            raise ValueError("Token rỗng")

        return token

    except FileNotFoundError:
        raise RuntimeError(f"❌ Không tìm thấy file {path}")

# =======================
# LOAD DATA
# =======================
def load_units(path: str) -> dict:
    df = pd.read_excel(path)

    df["unit"] = df["unit"].astype(str).str.lower().str.strip()
    df["weak_vs"] = df["weak_vs"].astype(str).str.strip()

    units = {}
    for _, r in df.iterrows():
        units[r["unit"]] = r["weak_vs"]

    print(f"[INFO] Loaded {len(units)} units.")
    return units


units = load_units(EXCEL_FILE)
TOKEN = load_token(TOKEN_FILE)

# =======================
# DISCORD BOT
# =======================
intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

# =======================
# AUTOCOMPLETE
# =======================
async def unit_autocomplete(
    interaction: discord.Interaction,
    current: str
):
    current = current.lower().strip()

    starts = [u for u in units if u.startswith(current)]
    contains = [u for u in units if current in u]

    matches = starts if starts else contains

    return [
        app_commands.Choice(name=u.title(), value=u)
        for u in matches[:25]
    ]

# =======================
# SLASH COMMAND
# =======================
@bot.tree.command(
    name="counter",
    description="Tra counter AOE2 cực nhanh trong trận"
)
@app_commands.autocomplete(unit=unit_autocomplete)
async def counter(
    interaction: discord.Interaction,
    unit: str
):
    unit = unit.lower().strip()

    if unit in units:
        await interaction.response.send_message(
            f"⚔️ **{unit.title()}**\n"
            f"❌ **Bị khắc chế bởi:** {units[unit]}"
        )
        return

    matches = [u for u in units if unit in u]

    if not matches:
        await interaction.response.send_message(
            f"❌ Không tìm thấy đơn vị chứa **{unit}**.",
            ephemeral=True
        )
        return

    if len(matches) == 1:
        u = matches[0]
        await interaction.response.send_message(
            f"⚔️ **{u.title()}**\n"
            f"❌ **Bị khắc chế bởi:** {units[u]}"
        )
        return

    await interaction.response.send_message(
        "🔍 **Tìm thấy nhiều đơn vị:**\n"
        + ", ".join(m.title() for m in matches[:10]),
        ephemeral=True
    )

# =======================
# READY
# =======================
@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"✅ Logged in as {bot.user}")

# =======================
# RUN
# =======================
bot.run(TOKEN)