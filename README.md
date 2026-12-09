# Telegram AI Database Bot (Gemini + MySQL + Docker)

Chatbot Telegram berbasis **Python**, **Google Gemini (`google-genai`)**, dan **MySQL** untuk mengelola data pelanggan secara interaktif menggunakan bahasa alami (**CRUD**: Create, Read, Update, Delete), pencarian filter (misalnya berdasarkan alamat), konfirmasi sebelum hapus data, serta *export* data ke file Excel (`.xlsx`) yang dikirim langsung ke chat Telegram.

---

## Fitur Utama

- **Pencarian & Filter Cerdas (`cari_data`):** Mencari data berdasarkan `nama`, `alamat`, atau `keterangan` menggunakan pencocokan parsial (`LIKE`).
- **Operasi CRUD (`tambah_data`, `update_data`, `hapus_data`):** Menambah data baru, mengubah data berdasarkan ID, dan menghapus data dengan alur konfirmasi sebelum eksekusi.
- **Export ke Excel (`export_ke_excel`):** Mengekspor tabel `pelanggan` menjadi file `.xlsx`, mengirimkannya sebagai dokumen Telegram, lalu menghapus file sementara dari disk.
- **Kontrol Akses Whitelist:** Membatasi penggunaan bot hanya untuk Telegram User ID yang terdaftar di `ALLOWED_USER_IDS`.
- **Siap Jalan di Docker:** Terorkestrasi bersama layanan MySQL 8.0 menggunakan `docker-compose.yml` dengan volume data persisten (`mysql_data`).

---

## Alur Cara Kerja Aplikasi

### 1. Alur Pesan & Function Calling (End-to-End)

1. **Penerimaan Pesan (`main.py`):** User mengirim pesan teks ke bot Telegram. `python-telegram-bot` meneruskan event ke handler `handle_message`.
2. **Validasi Akses:** `is_authorized()` memeriksa apakah `user.id` pengirim ada di `ALLOWED_USER_IDS`. Jika tidak terdaftar, bot menolak akses.
3. **Sesi Chat & Indikator Status:** Bot mengambil atau membuat sesi chat per user (`client.chats.create(model="gemini-2.5-flash", config=gemini_config)`) dan mengirim status `typing` ke chat Telegram.
4. **Keputusan AI (`google-genai`):** Gemini membaca pesan user bersama `SYSTEM_INSTRUCTION` dan daftar fungsi (`cari_data`, `tambah_data`, `update_data`, `hapus_data`, `export_ke_excel`).
   - Jika butuh data/aksi database, Gemini memanggil fungsi yang sesuai dengan argumen terstruktur.
   - Jika butuh konfirmasi hapus data (sesuai aturan sistem), AI menampilkan detail data terlebih dahulu dan meminta konfirmasi eksplisit sebelum memanggil `hapus_data`.
5. **Eksekusi Layer Database (`database.py`):** Fungsi Python membuka koneksi MySQL (`get_connection()`), menjalankan query berparameter (`%s`) untuk mencegah SQL Injection, melakukan `commit()` untuk perubahan data, dan menutup koneksi.
6. **Penyusunan Jawaban & Export Excel (`main.py`):**
   - Hasil fungsi dikembalikan ke sesi Gemini untuk dirangkum menjadi balasan yang rapi.
   - Bot mengirim balasan teks ke Telegram (dengan *fallback* tanpa `parse_mode="Markdown"` jika karakter tertentu memicu error *parsing* Markdown).
   - Jika `export_ke_excel` terpanggil dan `laporan_pelanggan.xlsx` tersedia, bot mengirim status `upload_document`, mengunggah file `.xlsx` ke chat, lalu menghapus file lokal (`os.remove`) setelah terkirim.

### 2. Alur Konfirmasi Hapus Data

```text
[User: "Hapus data Andi Wijaya"]
       │
       ▼
[Gemini memanggil cari_data(nama="Andi Wijaya")] ──► [MySQL mengembalikan data ID]
       │
       ▼
[AI menahan hapus_data & menampilkan detail ID, Nama, Alamat]
       │
       ▼
[User: "Ya, konfirmasi hapus ID 3"]
       │
       ▼
[Gemini memanggil hapus_data(id_pelanggan=3)] ──► [DELETE di MySQL] ──► [Balasan sukses]
