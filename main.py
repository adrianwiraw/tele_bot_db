import os
import logging
import itertools
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
)
from google import genai
from google.genai import types

# Import fungsi CRUD & export Excel dari database.py
from database import (
    cari_data,
    tambah_data,
    update_data,
    hapus_data,
    export_ke_excel,
)

load_dotenv()

# Konfigurasi logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# Konfigurasi model Gemini
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()

# Inisialisasi beberapa Gemini Client. Fallback GEMINI_API_KEY dipertahankan
# agar konfigurasi lama tetap kompatibel.
gemini_api_keys = [os.getenv(f"GEMINI_API_KEY_{index}") for index in range(1, 6)]
gemini_api_keys = [key.strip() for key in gemini_api_keys if key and key.strip()]

if not gemini_api_keys:
    legacy_key = os.getenv("GEMINI_API_KEY")
    if legacy_key and legacy_key.strip():
        gemini_api_keys = [legacy_key.strip()]

if not gemini_api_keys:
    raise ValueError(
        "Minimal satu GEMINI_API_KEY_1 atau GEMINI_API_KEY harus diatur "
        "di environment / file .env"
    )

gemini_clients = [genai.Client(api_key=api_key) for api_key in gemini_api_keys]
gemini_client_cycle = itertools.cycle(gemini_clients)

# Daftar Telegram User ID yang diizinkan
ALLOWED_USERS = [
    int(uid.strip())
    for uid in os.getenv("ALLOWED_USER_IDS", "").split(",")
    if uid.strip().isdigit()
]

SYSTEM_INSTRUCTION = """
Kamu adalah asisten database pintar untuk mengelola data pelanggan di MySQL.
Tugasmu adalah membantu user mencari (Read), menambah (Create), mengubah (Update), menghapus (Delete), dan mengekspor data ke Excel menggunakan tools yang tersedia.

Aturan Penting:
1. Jika user ingin mencari data (misal: "cari yang alamatnya jalan example"), gunakan tool `cari_data`.
2. Jika user ingin menambah data, gunakan `tambah_data`. Jika ada field opsional seperti no_hp atau keterangan yang tidak disebut, isi nilai default yang wajar.
3. Jika user ingin mengubah atau menghapus data tapi belum menyebut ID-nya, panggil `cari_data` terlebih dahulu untuk menemukan ID yang sesuai.
4. KHUSUS UNTUK HAPUS DATA (`hapus_data`): Jangan langsung panggil `hapus_data` saat user pertama kali meminta hapus! Tampilkan dulu detail data yang akan dihapus (ID, Nama, Alamat) dan minta user mengetik "Ya, konfirmasi hapus ID [angka]". Baru jalankan `hapus_data` setelah user mengonfirmasi.
5. Jika user meminta file Excel / rekap / export data, panggil `export_ke_excel`. Setelah tool berhasil, beri tahu user bahwa file Excel sedang dikirim.
6. Sajikan hasil pencarian atau status operasi dengan rapi menggunakan format poin atau tebal agar mudah dibaca di Telegram.
"""

gemini_config = types.GenerateContentConfig(
    system_instruction=SYSTEM_INSTRUCTION,
    tools=[cari_data, tambah_data, update_data, hapus_data, export_ke_excel],
    temperature=0.1,
)

# Menyimpan sesi chat per user Telegram
user_chats = {}


def is_authorized(user_id: int | None) -> bool:
    if user_id is None or not ALLOWED_USERS:
        return False
    return user_id in ALLOWED_USERS


def create_new_chat():
    client = next(gemini_client_cycle)
    return client.chats.create(
        model=GEMINI_MODEL,
        config=gemini_config,
    )


def get_or_create_chat(user_id: int):
    if user_id not in user_chats:
        user_chats[user_id] = create_new_chat()
    return user_chats[user_id]


def extract_called_tools(response) -> list[str]:
    """Mengambil nama function/tool yang dipanggil Gemini pada turn ini."""
    called = []
    candidates = getattr(response, "candidates", None) or []
    for candidate in candidates:
        content = getattr(candidate, "content", None)
        parts = getattr(content, "parts", None) or []
        for part in parts:
            fn_call = getattr(part, "function_call", None)
            if fn_call and getattr(fn_call, "name", None):
                called.append(fn_call.name)
    return called


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not is_authorized(user.id if user else None):
        if update.message:
            await update.message.reply_text(
                "⛔ Akses ditolak. ID Anda tidak terdaftar."
            )
        return

    user_chats[user.id] = create_new_chat()

    help_text = (
        "Halo! Saya asisten database pelanggan Anda.\n\n"
        "Contoh perintah yang bisa kamu gunakan:\n"
        "- *Cari pelanggan yang alamatnya di Jalan Example*\n"
        "- *Tambah data Rina, alamat Jl. Sudirman No 5, HP 08112233, keterangan VIP*\n"
        "- *Ubah keterangan Budi Santoso jadi Lunas*\n"
        "- *Hapus data Andi Wijaya*\n"
        "- *Export data ke Excel*\n\n"
        "Perintah utilitas:\n"
        "- `/reset` — Mulai ulang sesi percakapan AI"
    )
    await update.message.reply_text(help_text, parse_mode="Markdown")


async def reset_chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not is_authorized(user.id if user else None):
        if update.message:
            await update.message.reply_text("⛔ Akses ditolak.")
        return

    user_chats[user.id] = create_new_chat()
    await update.message.reply_text("🔄 Sesi percakapan telah direset.")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not is_authorized(user.id if user else None):
        if update.message:
            await update.message.reply_text("⛔ Akses ditolak.")
        return

    if not update.message or not update.message.text:
        return

    user_text = update.message.text.strip()
    chat_session = get_or_create_chat(user.id)

    await context.bot.send_chat_action(
        chat_id=update.effective_chat.id,
        action="typing",
    )

    excel_file = "laporan_pelanggan.xlsx"

    try:
        response = chat_session.send_message(user_text)
        called_tools = extract_called_tools(response)
        reply_text = response.text or "Perintah telah diproses."

        try:
            await update.message.reply_text(reply_text, parse_mode="Markdown")
        except Exception:
            # Fallback jika karakter pada teks memicu error parse Markdown Telegram
            await update.message.reply_text(reply_text)

        # Jika tool export_ke_excel dipanggil dan file berhasil dibuat, kirim ke Telegram
        if "export_ke_excel" in called_tools and os.path.exists(excel_file):
            await context.bot.send_chat_action(
                chat_id=update.effective_chat.id,
                action="upload_document",
            )
            with open(excel_file, "rb") as doc:
                await update.message.reply_document(
                    document=doc,
                    filename=excel_file,
                    caption="📊 Berikut file export data pelanggan.",
                )
            os.remove(excel_file)

    except Exception as e:
        logger.exception("Gagal memproses pesan user")
        await update.message.reply_text(f"⚠️ Terjadi kesalahan sistem: {str(e)}")


def main():
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise ValueError("TELEGRAM_BOT_TOKEN belum diatur di environment / file .env")

    app = Application.builder().token(token).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("reset", reset_chat))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("Bot Telegram sedang berjalan dengan model %s...", GEMINI_MODEL)
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
