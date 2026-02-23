import telebot
import instaloader
import os
import shutil
import uuid
import asyncio
import nest_asyncio
from telebot import types
from moviepy import VideoFileClip
from shazamio import Shazam

nest_asyncio.apply()

BOT_TOKEN = "8558837520:AAHwCjbwF0coOnaCv46ZiTkybYUiuwMNVHY"
bot = telebot.TeleBot(BOT_TOKEN)

loader = instaloader.Instaloader(
    download_comments=False,
    download_geotags=False,
    download_pictures=False,
    download_video_thumbnails=False,
    save_metadata=False
)

# Har bir user uchun vaqtinchalik ma'lumot
temp_data = {}


@bot.message_handler(commands=['start'])
def start(message):
    bot.send_message(message.chat.id, "Salom! Instagram video linkini yuboring.")


@bot.message_handler(func=lambda message: True)
def get_instagram_video(message):
    url = message.text.strip()
    chat_id = message.chat.id

    try:
        shortcode = url.split("/")[-2]
    except:
        bot.reply_to(message, "Link noto‘g‘ri.")
        return

    loading = bot.send_message(chat_id, "Video yuklanyapti...")

    try:
        post = instaloader.Post.from_shortcode(loader.context, shortcode)
        loader.download_post(post, target=shortcode)

        video_path = None
        for file in os.listdir(shortcode):
            if file.endswith(".mp4"):
                video_path = os.path.join(shortcode, file)
                break

        if not video_path:
            raise Exception("Video topilmadi")

        temp_data[chat_id] = {
            "video": video_path,
            "folder": shortcode
        }

        with open(video_path, "rb") as video:
            markup = types.InlineKeyboardMarkup()
            markup.add(
                types.InlineKeyboardButton("🎵 Audioni ajratish", callback_data="extract_audio"),
                types.InlineKeyboardButton("🔍 Shazam bilan topish", callback_data="shazam_audio")
            )
            bot.send_video(chat_id, video, reply_markup=markup)

        bot.delete_message(chat_id, loading.message_id)

    except Exception as e:
        bot.delete_message(chat_id, loading.message_id)
        bot.send_message(chat_id, f"Xatolik: {e}")
        if os.path.exists(shortcode):
            shutil.rmtree(shortcode, ignore_errors=True)


@bot.callback_query_handler(func=lambda call: True)
def callback(call):
    chat_id = call.message.chat.id

    if chat_id not in temp_data:
        bot.send_message(chat_id, "Avval video yuboring.")
        return

    video_path = temp_data[chat_id]["video"]
    folder = temp_data[chat_id]["folder"]

    try:
        audio_name = f"{uuid.uuid4()}.mp3"
        clip = VideoFileClip(video_path)
        clip.audio.write_audiofile(audio_name, logger=None)
        clip.close()

        if call.data == "extract_audio":
            with open(audio_name, "rb") as a:
                bot.send_audio(chat_id, a)

        elif call.data == "shazam_audio":
            async def shazam_task():
                shazam = Shazam()
                res = await shazam.recognize_song(audio_name)
                if res.get("track"):
                    t = res["track"]["title"]
                    a = res["track"]["subtitle"]
                    return f"🎶 Topildi: {t} - {a}"
                return "❌ Musiqa topilmadi"

            result = asyncio.get_event_loop().run_until_complete(shazam_task())

            with open(audio_name, "rb") as a:
                bot.send_audio(chat_id, a)
            bot.send_message(chat_id, result)

        os.remove(audio_name)

    except Exception as e:
        bot.send_message(chat_id, f"Xatolik: {e}")

    finally:
        # 🔥 ENG MUHIM JOY — TOZALASH
        if os.path.exists(folder):
            shutil.rmtree(folder, ignore_errors=True)
        temp_data.pop(chat_id, None)


bot.infinity_polling()