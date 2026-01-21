import discord
from discord.ext import commands
from discord import app_commands
from discord.ui import View, Button
import pandas as pd

# =======================
# CONFIG
# =======================
EXCEL_FILE = "aoe2_counters.xlsx"  # file Excel chứa unit và weak_vs
TOKEN_FILE = "token_botcounteraoe2_discord.txt"

# =======================
# LOAD TOKEN
# =======================
def load_file(path: str) -> str:
    try:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read().strip()
        if not content:
            raise ValueError(f"{path} rỗng")
        return content
    except FileNotFoundError:
        raise RuntimeError(f"❌ Không tìm thấy file {path}")

TOKEN = load_file(TOKEN_FILE)

# =======================
# LOAD DATA
# =======================
def load_units(path: str) -> dict:
    df = pd.read_excel(path)
    df["unit"] = df["unit"].astype(str).str.lower().str.strip().str.replace(" ", "")
    df["weak_vs"] = df["weak_vs"].astype(str).str.strip()

    units = {}
    for _, r in df.iterrows():
        units[r["unit"]] = r["weak_vs"]

    print(f"[INFO] Loaded {len(units)} units.")
    return units

units = load_units(EXCEL_FILE)

# =======================
# DISCORD BOT
# =======================
intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

# =======================
# AUTOCOMPLETE
# =======================
async def unit_autocomplete(interaction: discord.Interaction, current: str):
    current = current.lower().strip()
    starts = [u for u in units if u.startswith(current)]
    contains = [u for u in units if current in u]
    matches = starts if starts else contains
    return [app_commands.Choice(name=u.title(), value=u) for u in matches[:25]]

# =======================
# VIEW + BUTTONS
# =======================
class CounterView(View):
    def __init__(self, counters: list):
        super().__init__(timeout=None)  # không timeout
        for unit_name in counters:
            btn = Button(label=unit_name.title(), style=discord.ButtonStyle.primary, custom_id=f"counter_{unit_name.lower()}")
            self.add_item(btn)

# =======================
# GỬI EMBED COUNTER
# =======================
async def send_counter_embed(interaction, unit_name: str):
    unit_name = unit_name.lower().strip()
    if unit_name not in units:
        await interaction.response.send_message(f"❌ Không tìm thấy đơn vị **{unit_name}**.", ephemeral=True)
        return

    weak_vs_str = units[unit_name]
    counters_list = [c.strip() for c in weak_vs_str.split(",")]

    counters_text = "\n".join(f"• {c}" for c in counters_list)

    embed = discord.Embed(
        title=f"{unit_name.title()}",
        description=f"❌ **Bị khắc chế bởi:**\n{counters_text}",
        color=0x00ff00
    )

    view = CounterView(counters_list)
    await interaction.response.send_message(embed=embed, view=view)

# =======================
# SLASH COMMAND
# =======================
@bot.tree.command(name="counter", description="Tra counter AOE2 cực nhanh trong trận")
@app_commands.autocomplete(unit=unit_autocomplete)
async def counter(interaction: discord.Interaction, unit: str):
    await send_counter_embed(interaction, unit)

# =======================
# HANDLE BUTTON CLICK
# =======================
@bot.event
async def on_interaction(interaction: discord.Interaction):
    if interaction.type == discord.InteractionType.component:
        custom_id = interaction.data.get("custom_id")
        if custom_id and custom_id.startswith("counter_"):
            unit_clicked = custom_id.replace("counter_", "")
            unit_clicked = unit_clicked.lower().replace(" ", "")
            await send_counter_embed(interaction, unit_clicked)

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
