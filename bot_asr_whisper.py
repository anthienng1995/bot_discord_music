import discord
from discord.ext import commands
import asyncio
import sounddevice as sd
import numpy as np
import scipy.io.wavfile as wav
import whisper

TOKEN = "YOUR_DISCORD_BOT_TOKEN"

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

model = whisper.load_model("base")  # bạn có thể đổi tiny/base/small

async def transcribe_audio(channel):
    fs = 16000
    duration = 5

    while True:
        print("Đang ghi âm...")
        audio = sd.rec(int(duration * fs), samplerate=fs, channels=1, dtype='float32')
        sd.wait()

        wav.write("temp.wav", fs, audio)

        print("Đang nhận dạng...")
        result = model.transcribe("temp.wav", language="vi")

        text = result["text"].strip()
        if text:
            await channel.send(f"🎤 **Bạn nói:** {text}")

        await asyncio.sleep(0.1)


@bot.command()
async def join(ctx):
    if ctx.author.voice is None:
        await ctx.send("Bạn chưa join voice channel!")
        return

    channel = ctx.author.voice.channel
    await channel.connect()
    await ctx.send("Đã kết nối voice! Bắt đầu nghe...")

    asyncio.create_task(transcribe_audio(ctx.channel))


@bot.command()
async def leave(ctx):
    if ctx.voice_client:
        await ctx.voice_client.disconnect()
        await ctx.send("Đã thoát voice!")
    else:
        await ctx.send("Bot không ở trong voice.")

bot.run(TOKEN)
