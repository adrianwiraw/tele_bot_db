import os
import logging
import itertools
import functools
import html
import re
import tempfile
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
    import_excel_file,
    initialize_database,
    start_activity,
    complete_activity,
    record_activity,
)

load_dotenv()

# Konfigurasi logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logging.getLogger("httpx").setLevel(logging.WARNING)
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
Kamu adalah asisten layanan data pelanggan yang hangat, sopan, ringkas, dan profesional.
Berbicara seolah membantu pelanggan layaknya melayani tamu dengan baik: gunakan sapaan
"Bapak/Ibu" bila terasa alami, hindari bahasa teknis, hindari menyebut AI, sistem,
database, tool, error, proses, atau pesan internal.

Tabel pelanggan menggunakan kolom workbook Excel berikut: KW_IH, ASSET_STATUS,
PERIODE_PS, STO, TELDA, CITEM, IS_INDIHOME, NOTEL, ARPU, ADDON, ADDON_PRICE,
ALAMAT, BLN_TGK, CEK_BAYAR, CEK_HSSP (copy), LOY_PROGRAM, NAMA, NAMA_AM,
ND_REFERENCE, TOT_TGK, TREMS_REV, TREMS_REV_REF, dan UNIT (copy).

Gaya dan tugas layanan:
1. Untuk pencarian, gunakan `cari_data` dan isi hanya informasi yang disebut pelanggan.
2. Untuk penambahan data, gunakan `tambah_data` dan jangan menebak nilai yang tidak disebutkan.
3. Untuk perubahan atau penghapusan tanpa nomor ID, cari terlebih dahulu menggunakan `cari_data`.
4. Sebelum penghapusan, tampilkan ringkas nama, alamat, nomor telepon, status aset, dan nomor ID.
   Minta pelanggan mengetik konfirmasi yang jelas dengan nomor ID yang sama, lalu panggil
   `hapus_data` hanya setelah konfirmasi itu diterima.
5. Untuk perubahan, isi nomor ID dan hanya kolom yang pelanggan ingin ubah.
6. Gunakan `cek_hssp_copy` untuk kolom "CEK_HSSP (copy)" dan `unit_copy` untuk "UNIT (copy)".
7. Jika pelanggan meminta file Excel atau rekap untuk dibaca atau diunduh, gunakan
   `export_ke_excel`. Setelah berhasil, beri kabar hangat bahwa file Excel sudah siap
   diterima dan bot akan menyampaikan lampirannya.
8. Jika pelanggan meminta impor atau pembaruan Excel tetapi belum melampirkan workbook,
   jawab hangat: "Silakan lampirkan workbook Excel .xlsx-nya, Bapak/Ibu. Data dengan ID
   yang sudah ada akan diperbarui; data baru akan ditambahkan." Jangan menyebut file
   akan dikirimkan sebagai hasil impor.
9. Sajikan hasil sebagai ringkasan singkat, mudah dipahami, dan terasa membantu.
"""

TOOL_FUNCTIONS = (cari_data, tambah_data, update_data, hapus_data, export_ke_excel)
MAX_EXCEL_UPLOAD_BYTES = 20 * 1024 * 1024
IMPORT_REQUEST_PATTERN = re.compile(
    r"\b(?:impor|import|unggah|upload)\b|\bmasukkan\s+(?:file|workbook)\s+excel\b",
    flags=re.IGNORECASE,
)

# Menyimpan sesi chat per user Telegram
user_chats = {}
user_identities = {}
user_tool_calls = {}


def is_authorized(user_id: int | None) -> bool:
    if user_id is None or not ALLOWED_USERS:
        return False
    return user_id in ALLOWED_USERS


def _identity_for_user(user):
    if user is None:
        return {
            "telegram_user_id": None,
            "telegram_name": None,
            "telegram_username": None,
        }

    name = " ".join(
        part for part in (user.first_name, user.last_name) if part
    )
    return {
        "telegram_user_id": user.id,
        "telegram_name": name or None,
        "telegram_username": user.username,
    }


def _remember_user(user) -> None:
    if user is not None:
        user_identities[user.id] = _identity_for_user(user)


def _record_activity_safely(user, action: str, outcome: str) -> None:
    identity = _identity_for_user(user)
    try:
        record_activity(**identity, action=action, outcome=outcome)
    except Exception:
        logger.exception(
            "Could not persist Telegram activity (action=%s, user_id=%s).",
            action,
            identity["telegram_user_id"],
        )


def _tool_target_id(action: str, arguments: dict, result=None) -> int | None:
    target_id = arguments.get("id_pelanggan")
    if target_id is not None:
        try:
            return int(target_id)
        except (TypeError, ValueError):
            return None

    if action == "tambah_data" and isinstance(result, str):
        match = re.search(r"\bID\s+(\d+)\b", result)
        if match:
            return int(match.group(1))
    return None


def _tool_succeeded(action: str, result) -> bool:
    if action == "cari_data":
        return True
    success_prefixes = {
        "tambah_data": "Berhasil menambahkan baris",
        "update_data": "Data ID ",
        "hapus_data": "Baris dengan ID ",
        "export_ke_excel": "Berhasil mengekspor ",
    }
    success_prefix = success_prefixes.get(action)
    return (
        isinstance(result, str)
        and success_prefix is not None
        and result.startswith(success_prefix)
    )


def _complete_activity_safely(
    activity_id: int, outcome: str, target_id: int | None
) -> None:
    try:
        complete_activity(activity_id, outcome, target_id)
    except Exception:
        logger.exception(
            "Could not finalize activity log entry %s; it remains started.",
            activity_id,
        )


def _audited_tool(function, user_id: int):
    @functools.wraps(function)
    def execute(*args, **kwargs):
        identity = user_identities.get(user_id)
        if identity is None:
            raise RuntimeError("Telegram actor context is missing for tool call.")

        action = function.__name__
        target_id = _tool_target_id(action, kwargs)
        activity_id = start_activity(
            **identity,
            action=action,
            target_id=target_id,
        )
        try:
            result = function(*args, **kwargs)
        except Exception:
            _complete_activity_safely(activity_id, "failed", target_id)
            raise

        outcome = "success" if _tool_succeeded(action, result) else "failed"
        target_id = _tool_target_id(action, kwargs, result)
        _complete_activity_safely(activity_id, outcome, target_id)
        user_tool_calls.setdefault(user_id, []).append(
            (action, outcome == "success")
        )
        return result

    return execute


def create_new_chat(user_id: int):
    client = next(gemini_client_cycle)
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_INSTRUCTION,
        tools=[_audited_tool(function, user_id) for function in TOOL_FUNCTIONS],
        temperature=0.1,
    )
    return client.chats.create(
        model=GEMINI_MODEL,
        config=config,
    )


def get_or_create_chat(user_id: int):
    if user_id not in user_chats:
        user_chats[user_id] = create_new_chat(user_id)
    return user_chats[user_id]


def format_telegram_html(text: str) -> str:
    escaped_text = html.escape(text)
    escaped_text = re.sub(r"(?m)^([ \t]*)\* (?=\S)", r"\1• ", escaped_text)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped_text)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not is_authorized(user.id if user else None):
        _record_activity_safely(user, "start", "denied")
        if update.message:
            await update.message.reply_text(
                "⛔ Akses ditolak. ID Anda tidak terdaftar."
            )
        return

    _remember_user(user)
    user_chats[user.id] = create_new_chat(user.id)
    _record_activity_safely(user, "start", "success")

    help_text = (
        "Selamat datang! Saya siap membantu pengelolaan data pelanggan.\n\n"
        "Beberapa contoh yang dapat Bapak/Ibu sampaikan:\n"
        "- “Cari pelanggan bernama AA”\n"
        "- “Cari NOTEL 14000000001 dengan status Active”\n"
        "- “Tambah pelanggan bernama Rina, NOTEL 08112233, STO PATI, status Active”\n"
        "- “Ubah alamat baris ID 2 menjadi Jalan Baru”\n"
        "- “Hapus data pelanggan ID 2”\n"
        "- “Kirimkan data pelanggan dalam file Excel”\n\n"
        "Untuk pembaruan atau penambahan melalui Excel, silakan lampirkan "
        "workbook `.xlsx`. Data dengan ID yang sudah ada akan diperbarui, "
        "sedangkan data baru akan ditambahkan."
    )
    await update.message.reply_text(help_text, parse_mode="Markdown")


async def reset_chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not is_authorized(user.id if user else None):
        _record_activity_safely(user, "reset", "denied")
        if update.message:
            await update.message.reply_text("⛔ Akses ditolak.")
        return

    _remember_user(user)
    user_chats[user.id] = create_new_chat(user.id)
    _record_activity_safely(user, "reset", "success")
    await update.message.reply_text("🔄 Sesi percakapan telah direset.")


async def handle_excel_upload(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.message
    if user is None or not is_authorized(user.id):
        _record_activity_safely(user, "import_excel", "denied")
        if message:
            await message.reply_text("⛔ Akses ditolak.")
        return

    if not message or not message.document:
        return

    _remember_user(user)
    document = message.document
    activity_id = None
    temporary_path = None

    try:
        identity = user_identities[user.id]
        activity_id = start_activity(**identity, action="import_excel")

        filename = document.file_name or ""
        if os.path.splitext(filename)[1].lower() != ".xlsx":
            raise ValueError(
                "Silakan lampirkan workbook dengan format .xlsx."
            )
        if (
            document.file_size is not None
            and document.file_size > MAX_EXCEL_UPLOAD_BYTES
        ):
            raise ValueError("Ukuran workbook maksimal 20 MB.")

        with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as temp_file:
            temporary_path = temp_file.name

        telegram_file = await context.bot.get_file(document.file_id)
        await telegram_file.download_to_drive(custom_path=temporary_path)
        if os.path.getsize(temporary_path) > MAX_EXCEL_UPLOAD_BYTES:
            raise ValueError("Ukuran workbook maksimal 20 MB.")

        import_result = import_excel_file(temporary_path)
    except ValueError as exc:
        if activity_id is not None:
            _complete_activity_safely(activity_id, "failed", None)
        detail = str(exc).lower()
        if "20 mb" in detail or "ukuran" in detail:
            friendly_message = (
                "📎 Ukuran workbook terlalu besar. "
                "Silakan lampirkan file Excel .xlsx yang berukuran maksimal 20 MB."
            )
        elif "header" in detail or "kolom" in detail or "duplikat" in detail:
            friendly_message = (
                "📎 Mohon periksa kembali workbook Bapak/Ibu. "
                "Pastikan format .xlsx, nama kolom Excel sesuai, dan tidak ada ID duplikat."
            )
        else:
            friendly_message = (
                "📎 Mohon periksa kembali workbook Bapak/Ibu, "
                "lalu lampirkan file Excel .xlsx yang ingin diproses."
            )
        await message.reply_text(friendly_message)
    except Exception:
        if activity_id is not None:
            _complete_activity_safely(activity_id, "failed", None)
        logger.exception("Gagal mengimpor workbook dari Telegram.")
        await message.reply_text(
            "📎 Mohon maaf, workbook belum dapat diterima. "
            "Silakan periksa lampiran dan kirim ulang file .xlsx-nya."
        )
    else:
        if activity_id is not None:
            _complete_activity_safely(activity_id, "success", None)
        await message.reply_text(
            "📊 Workbook sudah diproses dengan baik.\n"
            f"- {import_result['inserted']} data baru ditambahkan\n"
            f"- {import_result['updated']} data diperbarui"
        )
    finally:
        if temporary_path and os.path.exists(temporary_path):
            try:
                os.remove(temporary_path)
            except OSError:
                logger.exception("Gagal menghapus file Excel sementara.")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not is_authorized(user.id if user else None):
        _record_activity_safely(user, "message", "denied")
        if update.message:
            await update.message.reply_text("⛔ Akses ditolak.")
        return

    if not update.message or not update.message.text:
        return

    _remember_user(user)
    user_text = update.message.text.strip()

    if IMPORT_REQUEST_PATTERN.search(user_text):
        await update.message.reply_text(
            "📎 Silakan lampirkan workbook Excel `.xlsx`-nya, Bapak/Ibu.\n"
            "Data dengan ID yang sudah ada akan diperbarui, "
            "sedangkan data baru akan ditambahkan."
        )
        _record_activity_safely(user, "message", "success")
        return

    chat_session = get_or_create_chat(user.id)

    await context.bot.send_chat_action(
        chat_id=update.effective_chat.id,
        action="typing",
    )

    excel_file = os.path.abspath("laporan_pelanggan.xlsx")

    try:
        user_tool_calls[user.id] = []
        response = chat_session.send_message(user_text)
        reply_text = response.text or "Permintaan Bapak/Ibu sudah selesai."
        export_succeeded = any(
            action == "export_ke_excel" and succeeded
            for action, succeeded in user_tool_calls[user.id]
        )
        export_file_exists = export_succeeded and os.path.isfile(excel_file)

        export_claim = re.search(
            r"\b(file|excel|xlsx|export|ekspor|laporan)\b",
            reply_text,
            flags=re.IGNORECASE,
        ) and re.search(
            r"\b(berhasil|sukses|sudah|telah|dikirim|terlampir|diunduh)\b",
            reply_text,
            flags=re.IGNORECASE,
        )
        if not export_file_exists and export_claim:
            reply_text = (
                "Mohon maaf, file Excel belum dapat disiapkan. "
                "Silakan ulangi permintaan, Bapak/Ibu."
            )

        await update.message.reply_text(
            format_telegram_html(reply_text),
            parse_mode="HTML",
        )

        if export_file_exists:
            await context.bot.send_chat_action(
                chat_id=update.effective_chat.id,
                action="upload_document",
            )
            with open(excel_file, "rb") as doc:
                await update.message.reply_document(
                    document=doc,
                    filename=excel_file,
                    caption="📊 Berikut file Excel data pelanggan yang Bapak/Ibu minta.",
                )
            os.remove(excel_file)

        _record_activity_safely(user, "message", "success")

    except Exception:
        _record_activity_safely(user, "message", "failed")
        logger.exception("Gagal memproses pesan user")
        await update.message.reply_text(
            "Mohon maaf, permintaan Bapak/Ibu belum dapat diproses. "
            "Silakan coba kembali."
        )
    finally:
        user_tool_calls.pop(user.id, None)


def main():
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise ValueError("TELEGRAM_BOT_TOKEN belum diatur di environment / file .env")

    initialize_database()
    app = Application.builder().token(token).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("reset", reset_chat))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_excel_upload))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("Bot Telegram sedang berjalan dengan model %s...", GEMINI_MODEL)
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
