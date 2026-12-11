# Telegram AI Database Bot (Gemini + MySQL + Docker)

Chatbot Telegram berbasis **Python**, **Google Gemini (`google-genai`)**, dan **MySQL** untuk mengelola data dari workbook Excel secara interaktif menggunakan bahasa alami (**CRUD**: Create, Read, Update, Delete), pencarian filter pada kolom Excel, konfirmasi sebelum hapus data, serta *export* ke file Excel (`.xlsx`) yang dikirim langsung ke chat Telegram.

---

## Fitur Utama

- **Pencarian & Filter Cerdas (`cari_data`):** Mencari dengan pencocokan parsial pada kolom-kolom workbook seperti `NAMA`, `NOTEL`, `STO`, dan `ASSET_STATUS`.
- **Operasi CRUD (`tambah_data`, `update_data`, `hapus_data`):** Mendukung pengisian field sebagian atau seluruh 23 kolom; field yang tidak diberikan saat tambah menjadi `NULL`, sedangkan update hanya mengubah field yang diberikan.
- **Baca & hapus data:** Filter baca bersifat parsial; tanpa filter, bot membaca semua baris. Penghapusan hanya untuk satu baris berdasarkan ID dan memerlukan konfirmasi—tidak tersedia penghapusan massal.
- **Riwayat aktivitas Telegram:** Mencatat ID/nama pengguna, aksi, ID baris
  terkait, hasil, dan waktu ke tabel MySQL `activity_log`, termasuk pesan
  biasa (`message`), aktivitas tool, kegagalan, dan akses ditolak; isi pesan
  dan nilai pelanggan tidak dicatat. Riwayat aktivitas hanya di MySQL dan
  terpisah dari `docker compose logs`, yang digunakan untuk log runtime
  aplikasi. Jalankan
  `docker compose exec -T bot python riwayat.py` untuk melihat urutan terbaru
  atau tambahkan `--order terlama`. Tambahkan `--follow` untuk mengikuti
  aktivitas baru tanpa mengulang perintah.
- **Ekspor ke Excel (`export_ke_excel`):** Saat pengguna meminta ekspor atau menampilkan rekap dalam file Excel, bot membuat tabel `pelanggan` menjadi file `.xlsx` lalu mengirimnya sebagai lampiran Telegram.
- **Impor Excel:** Saat pengguna ingin mengimpor atau memperbarui data dari Excel, pengguna mengirim file `.xlsx` sebagai lampiran dokumen Telegram. Baris dengan `id` yang sudah ada diperbarui, sedangkan baris tanpa `id` atau dengan `id` baru ditambahkan sebagai baris baru. Nilai kosong tidak menimpa data lama, dan duplikat ID ditolak.
- **Kontrol Akses Whitelist:** Membatasi penggunaan bot hanya untuk Telegram User ID yang terdaftar di `ALLOWED_USER_IDS`.
- **Siap Jalan di Docker:** Terorkestrasi bersama layanan MySQL 8.0 menggunakan `docker-compose.yml` dengan volume data persisten (`mysql_data`); mendukung Docker Engine dan Compose native di WSL tanpa Docker Desktop.

---

## Alur Cara Kerja Aplikasi

### 1. Alur Pesan & Function Calling (End-to-End)

1. **Penerimaan Pesan (`main.py`):** User mengirim pesan teks ke bot Telegram. `python-telegram-bot` meneruskan event ke handler `handle_message`.
2. **Validasi Akses:** `is_authorized()` memeriksa apakah `user.id` pengirim ada di `ALLOWED_USER_IDS`. Jika tidak terdaftar, bot menolak akses.
3. **Sesi Chat & Indikator Status:** Bot mengambil atau membuat sesi chat per user (`client.chats.create(model="gemini-2.5-flash", config=gemini_config)`) dan mengirim status `typing` ke chat Telegram.
4. **Keputusan AI (`google-genai`):** Gemini membaca pesan user bersama `SYSTEM_INSTRUCTION` dan daftar fungsi (`cari_data`, `tambah_data`, `update_data`, `hapus_data`, `export_ke_excel`).
   - Jika butuh data/aksi database, Gemini memanggil fungsi yang sesuai dengan argumen terstruktur.
   - Jika butuh konfirmasi hapus data, AI menampilkan ID, `NAMA`, `ALAMAT`, `NOTEL`, dan `ASSET_STATUS` terlebih dahulu sebelum memanggil `hapus_data`.
5. **Eksekusi Layer Database (`database.py`):** Fungsi Python membuka koneksi MySQL (`get_connection()`), menjalankan query berparameter (`%s`) untuk mencegah SQL Injection, melakukan `commit()` untuk perubahan data, dan menutup koneksi.
6. **Penyusunan Jawaban & Export Excel (`main.py`):**
   - Hasil fungsi dikembalikan ke sesi Gemini untuk dirangkum menjadi balasan yang rapi.
   - Bot mengubah format tebal Markdown Gemini ke HTML Telegram dan
     meng-*escape* teks sebelum mengirim balasan agar format tampil rapi tanpa
     membiarkan karakter data terbaca sebagai tag HTML.
   - Jika `export_ke_excel` benar-benar berhasil dan `laporan_pelanggan.xlsx` tersedia, bot mengunggah file `.xlsx` ke chat lalu menghapus file lokal setelah terkirim. Bot tidak mengklaim file terkirim jika tool ekspor tidak berjalan atau file tidak tersedia.

### 2. Alur Konfirmasi Hapus Data

```text
[User: "Hapus data Andi Wijaya"]
       │
       ▼
[Gemini memanggil cari_data(nama="Andi Wijaya")] ──► [MySQL mengembalikan data ID]
       │
       ▼
[AI menahan hapus_data & menampilkan detail ID, NAMA, ALAMAT, NOTEL]
       │
       ▼
[User: "Ya, konfirmasi hapus ID 3"]
       │
       ▼
[Gemini memanggil hapus_data(id_pelanggan=3)] ──► [DELETE di MySQL] ──► [Balasan sukses]
