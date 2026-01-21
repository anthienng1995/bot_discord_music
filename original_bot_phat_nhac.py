import discord
from discord.ext import commands
from discord import app_commands, FFmpegPCMAudio
import yt_dlp
import asyncio
from discord.ui import View, Select

TOKEN_FILE = "token_botphatnhac_discord.txt"

intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True

class SearchSelect(Select):
    def __init__(self, results, interaction):
        self.results = results
        self.owner = interaction.user

        options = [
            discord.SelectOption(
                label=v["title"][:100],
                value=str(i)
            )
            for i, v in enumerate(results)
        ]

        super().__init__(
            placeholder="🎵 Chọn bài hát",
            options=options,
            min_values=1,
            max_values=1
        )

    async def callback(self, interaction: discord.Interaction):
        if interaction.user != self.owner:
            await interaction.response.send_message(
                "❌ Không phải lựa chọn của bạn.",
                ephemeral=True
            )
            return

        await interaction.response.defer()

        gid = interaction.guild.id
        index = int(self.values[0])
        video = get_video_info(self.results[index]["webpage_url"])

        queues[gid].append(video)
        original_queues[gid].append(video)

        if interaction.guild.voice_client is None:
            if interaction.user.voice:
                await interaction.user.voice.channel.connect()
            else:
                await interaction.edit_original_response(
                    "❌ Bạn cần vào voice trước!",
                    view=None
                )
                return

        if not interaction.guild.voice_client.is_playing():
            await play_next(interaction.guild, interaction.channel)

        await interaction.edit_original_response(
            content=f"✅ Đã thêm **{video['title']}**",
            view=None
        )


class SearchView(View):
    def __init__(self, results, interaction):
        super().__init__(timeout=60)
        self.add_item(SearchSelect(results, interaction))

# ================= BOT SETUP =================
class MusicBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        await self.tree.sync()
        print("✅ Slash commands synced")


bot = MusicBot()

# ================= GLOBAL STATE =================
queues = {}
original_queues = {}
loop_enabled = {}
idle_tasks = {}
bass_enabled = {}
IDLE_TIMEOUT = 300  # 5 phút


# ================= YOUTUBE =================
def get_video_info(query):
    ydl_opts = {
        "format": "bestaudio",
        "quiet": True,
        "noplaylist": True
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        if not query.startswith("http"):
            query = f"ytsearch1:{query}"

        info = ydl.extract_info(query, download=False)
        if "entries" in info:
            info = info["entries"][0]

        return {
            "url": info["url"],
            "title": info["title"],
            "webpage_url": info["webpage_url"]
        }


def search_youtube(query, limit=5):
    ydl_opts = {
        "quiet": True,
        "skip_download": True,
        "extract_flat": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(f"ytsearch{limit}:{query}", download=False)

        return [
            {"title": e["title"], "webpage_url": e["url"]}
            for e in info["entries"]
        ]

def load_token(path="token.txt"):
    try:
        with open(path, "r", encoding="utf-8") as f:
            token = f.read().strip()

        if not token:
            raise ValueError("Token rỗng")

        return token

    except FileNotFoundError:
        raise RuntimeError(f"❌ Không tìm thấy file {path}")
    

# ================= PLAYER CORE =================
async def play_next(guild: discord.Guild, channel: discord.TextChannel):
    gid = guild.id
    vc = guild.voice_client

    if not vc or vc.is_playing() or vc.is_paused():
        return

    if queues.get(gid):
        video = queues[gid].pop(0)

        filters = "loudnorm=I=-16:LRA=11:TP=-1.5"
        if bass_enabled.get(gid, False):
            filters += ",bass=g=6:f=110:w=0.6"

        source = FFmpegPCMAudio(
            video["url"],
            before_options="-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
            options=f"-vn -af {filters}"
        )

        def after_play(err):
            if err:
                print(f"FFmpeg error: {err}")

            fut = asyncio.run_coroutine_threadsafe(
                play_next(guild, channel),
                bot.loop
            )
            try:
                fut.result()
            except Exception as e:
                print(e)

        vc.play(source, after=after_play)

        await channel.send(
            f"🎶 **Đang phát:** {video['title']}\n<{video['webpage_url']}>"
        )

    else:
        if loop_enabled.get(gid, False):
            queues[gid] = original_queues.get(gid, []).copy()
            await play_next(guild, channel)
        else:
            if gid in idle_tasks:
                idle_tasks[gid].cancel()

            idle_tasks[gid] = bot.loop.create_task(
                idle_disconnect(guild, channel)
            )


async def idle_disconnect(guild: discord.Guild, channel: discord.TextChannel):
    gid = guild.id
    try:
        await asyncio.sleep(IDLE_TIMEOUT)

        vc = guild.voice_client
        if vc and not vc.is_playing() and not queues.get(gid):
            queues[gid].clear()
            original_queues[gid].clear()
            loop_enabled[gid] = False

            await vc.disconnect()
            await channel.send("⏱ Bot tự thoát do idle.")
    except asyncio.CancelledError:
        pass

TOKEN = load_token(TOKEN_FILE)

# ================= SLASH COMMANDS =================

@bot.tree.command(name="play", description="Phát nhạc từ YouTube")
@app_commands.describe(query="Link hoặc từ khóa")
async def play(interaction: discord.Interaction, query: str):
    await interaction.response.defer()

    guild = interaction.guild
    channel = interaction.channel
    gid = guild.id

    queues.setdefault(gid, [])
    original_queues.setdefault(gid, [])
    loop_enabled.setdefault(gid, False)

    video = get_video_info(query)
    queues[gid].append(video)
    original_queues[gid].append(video)

    if guild.voice_client is None:
        if interaction.user.voice:
            await interaction.user.voice.channel.connect()
        else:
            await interaction.edit_original_response(
                content="❌ Bạn phải vào voice trước."
            )
            return

    if gid in idle_tasks:
        idle_tasks[gid].cancel()

    if not guild.voice_client.is_playing():
        await play_next(guild, channel)  # ✅ FIX QUAN TRỌNG

    await interaction.edit_original_response(
        content=f"✅ Đã thêm: **{video['title']}**"
    )


@bot.tree.command(name="skip", description="Bỏ qua bài đang phát")
async def skip(interaction: discord.Interaction):
    vc = interaction.guild.voice_client
    if vc and vc.is_playing():
        vc.stop()
        await interaction.response.send_message("⏭ Đã skip.")
    else:
        await interaction.response.send_message("❌ Không có bài đang phát.")


@bot.tree.command(name="queue", description="Hiển thị queue")
async def queue(interaction: discord.Interaction):
    gid = interaction.guild.id
    q = original_queues[gid] if loop_enabled.get(gid) else queues.get(gid, [])

    if not q:
        await interaction.response.send_message("Queue trống.")
        return

    msg = ""
    for i, v in enumerate(q, 1):
        msg += f"{i}. {v['title']}\n"

    await interaction.response.send_message(msg)


@bot.tree.command(name="loop", description="Bật/tắt loop")
async def loop(interaction: discord.Interaction):
    gid = interaction.guild.id
    loop_enabled[gid] = not loop_enabled.get(gid, False)
    await interaction.response.send_message(
        f"🔁 Loop {'bật' if loop_enabled[gid] else 'tắt'}"
    )

@bot.tree.command(name="bass")
async def bass(interaction: discord.Interaction):
    gid = interaction.guild.id
    bass_enabled[gid] = not bass_enabled.get(gid, False)

    status = "BẬT 🔊" if bass_enabled[gid] else "TẮT 🔇"
    await interaction.response.send_message(
        f"🎛️ Bass Boost: **{status}**"
    )

@bot.tree.command(name="remove", description="Xóa bài khỏi queue")
@app_commands.describe(index="Vị trí trong queue")
async def remove(interaction: discord.Interaction, index: int):
    gid = interaction.guild.id
    i = index - 1

    if i < 0 or i >= len(original_queues.get(gid, [])):
        await interaction.response.send_message("❌ Vị trí không hợp lệ.")
        return

    removed = original_queues[gid].pop(i)
    queues[gid] = [
        v for v in queues[gid]
        if v["webpage_url"] != removed["webpage_url"]
    ]

    await interaction.response.send_message(f"🗑 Đã xóa **{removed['title']}**")


@bot.tree.command(name="jump", description="Nhảy tới bài trong queue")
@app_commands.describe(index="Vị trí bài")
async def jump(interaction: discord.Interaction, index: int):
    await interaction.response.defer()

    guild = interaction.guild
    channel = interaction.channel
    gid = guild.id
    i = index - 1

    playlist = original_queues.get(gid, [])

    if i < 0 or i >= len(playlist):
        await interaction.edit_original_response("❌ Sai vị trí.")
        return

    # Cắt queue từ bài được chọn
    queues[gid] = playlist[i:].copy()

    vc = guild.voice_client
    if vc and vc.is_playing():
        vc.stop()  # after_play -> play_next()
    else:
        await play_next(guild, channel)

    await interaction.edit_original_response(f"⏩ Đã jump tới bài **#{index}**")


@bot.tree.command(name="search", description="Tìm bài hát trên YouTube")
@app_commands.describe(query="Từ khóa")
async def search(interaction: discord.Interaction, query: str):
    await interaction.response.defer()

    gid = interaction.guild.id
    queues.setdefault(gid, [])
    original_queues.setdefault(gid, [])

    results = await asyncio.to_thread(search_youtube, query, 5)

    if not results:
        await interaction.followup.send("❌ Không tìm thấy.")
        return

    await interaction.followup.send(
        "🔍 **Chọn bài bạn muốn phát:**",
        view=SearchView(results, interaction)
    )


@bot.tree.command(name="leave", description="Bot rời voice")
async def leave(interaction: discord.Interaction):
    gid = interaction.guild.id

    if gid in idle_tasks:
        idle_tasks[gid].cancel()

    if interaction.guild.voice_client:
        await interaction.guild.voice_client.disconnect()

    queues[gid].clear()
    original_queues[gid].clear()
    loop_enabled[gid] = False

    await interaction.response.send_message("👋 Bot đã rời voice.")


# ================= READY =================
@bot.event
async def on_ready():
    print(f"🤖 Logged in as {bot.user}")


bot.run(TOKEN)
