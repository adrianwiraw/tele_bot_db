# Panduan Instalasi dan Penggunaan

Panduan ini menjelaskan cara menyiapkan Telegram AI Database Bot menggunakan
Docker Compose atau Python langsung di Windows. Bot menggunakan Telegram,
Google Gemini, dan MySQL untuk mengelola data pada tabel `pelanggan`.

## Daftar Isi

- [Prasyarat](#prasyarat)
- [Siapkan kredensial](#siapkan-kredensial)
- [Konfigurasi `.env`](#konfigurasi-env)
- [Instalasi dengan Docker Compose](#instalasi-dengan-docker-compose)
- [Instalasi Python langsung di Windows](#instalasi-python-langsung-di-windows)
- [Cara menggunakan bot](#cara-menggunakan-bot)
- [Rotasi Gemini API key](#rotasi-gemini-api-key)
- [Menghentikan dan menjalankan kembali](#menghentikan-dan-menjalankan-kembali)
- [Pemecahan masalah](#pemecahan-masalah)
- [Keamanan dan data](#keamanan-dan-data)

## Prasyarat

Siapkan hal-hal berikut:

1. **Telegram bot** yang dibuat melalui [@BotFather](https://t.me/BotFather).
   Simpan token yang diberikan BotFather.
2. **Gemini API key** dari [Google AI Studio](https://aistudio.google.com/apikey).
   Bisa menggunakan satu key atau beberapa key, hingga lima.
3. **Telegram User ID** setiap orang yang boleh menggunakan bot. ID bisa
   diperiksa melalui bot pencari ID Telegram, misalnya `@userinfobot`.
4. Pilih salah satu cara menjalankan:
   - **Docker:** Docker Desktop dengan Docker Compose tersedia.
   - **Python langsung:** Python 3.12 dan server MySQL 8.0 yang dapat
     diakses dari komputer ini.

## Siapkan kredensial

### Buat bot Telegram

1. Buka `@BotFather` di Telegram.
2. Kirim `/newbot`, lalu ikuti instruksi untuk mengatur nama dan username bot.
3. Salin token bot dan simpan sebagai `TELEGRAM_BOT_TOKEN` pada `.env`.
4. Cari bot yang baru dibuat dan kirim `/start` setelah aplikasi dijalankan.

Jangan membagikan token bot. Siapa pun yang memilikinya dapat mengendalikan bot.

### Dapatkan Gemini API key

1. Buka Google AI Studio dan buat API key.
2. Simpan key sebagai `GEMINI_API_KEY_1` pada `.env`.
3. Jika memiliki key tambahan, masukkan ke `GEMINI_API_KEY_2` hingga
   `GEMINI_API_KEY_5`.

Jangan menuliskan key dalam percakapan Telegram, dokumentasi publik, atau
repository Git.

## Konfigurasi `.env`

Di PowerShell, dari direktori utama proyek, salin template:

```powershell
Copy-Item .env_example .env
```

Edit `.env` dan ganti semua placeholder dengan kredensial/konfigurasi milik
sendiri. `.env_example` hanyalah template; Docker Compose dan aplikasi membaca
file `.env`, bukan `.env_example`.

`ALLOWED_USER_IDS` wajib memuat setidaknya satu ID yang valid. Jika kosong,
semua pengguna akan ditolak. Untuk mengizinkan beberapa pengguna, contoh:

```env
ALLOWED_USER_IDS=123456789,987654321
```

Untuk pemakaian **Docker Compose**, biarkan `DB_HOST=localhost` di `.env`.
Compose akan mengubah host tersebut menjadi `mysql` hanya di dalam container
bot. Untuk Python langsung, `DB_HOST` harus menunjuk ke host MySQL lokal,
umumnya `localhost`.

> **Penting:** Jangan memakai placeholder contoh sebagai kredensial sungguhan.
> Jangan commit file `.env` ke Git atau menyalin nilainya ke log dan tangkapan
> layar.

## Instalasi dengan Docker Compose

Jalankan perintah berikut dari direktori proyek di PowerShell:

```powershell
docker compose up -d --build mysql
```

Perintah ini mengunduh/menjalankan MySQL 8.0 dan membuat database dari
`DB_NAME`. **Tabel `pelanggan` belum dibuat otomatis**, jadi buat tabelnya
sebelum menjalankan bot.

### Buat tabel `pelanggan`

Jalankan klien MySQL di container. Masukkan nilai `DB_PASSWORD` saat diminta:

```powershell
docker compose exec mysql mysql -uroot -p
```

Setelah masuk ke prompt MySQL, jalankan:

```sql
USE db_bot;

CREATE TABLE IF NOT EXISTS pelanggan (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    nama VARCHAR(255) NOT NULL,
    alamat TEXT NOT NULL,
    no_hp VARCHAR(50) NOT NULL DEFAULT '-',
    keterangan VARCHAR(255) NOT NULL DEFAULT 'Aktif'
);
```

Jika nilai `DB_NAME` bukan `db_bot`, ganti nama database di perintah `USE`.
Keluar dari prompt MySQL dengan:

```sql
EXIT;
```

Lalu build dan jalankan bot:

```powershell
docker compose up -d --build
```

Periksa status container dan log:

```powershell
docker compose ps
docker compose logs -f bot
```

Tekan `Ctrl+C` untuk berhenti mengikuti log; ini tidak menghentikan container.

## Instalasi Python langsung di Windows

Cara ini membutuhkan server MySQL terpasang dan berjalan di komputer atau
server yang dapat dijangkau. Buat database dan tabel `pelanggan` menggunakan
akun MySQL, dengan skema SQL yang sama seperti bagian [Buat tabel
`pelanggan`](#buat-tabel-pelanggan).

Dari direktori proyek di PowerShell:

```powershell
py -3.12 -m venv .venv
```

Aktifkan virtual environment:

```powershell
.\.venv\Scripts\Activate.ps1
```

Jika PowerShell menolak aktivasi karena kebijakan skrip, izinkan hanya untuk
jendela PowerShell saat ini, lalu aktifkan ulang:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Pasang dependensi dan jalankan bot:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

Pastikan `.env` berisi konfigurasi MySQL yang benar untuk koneksi langsung.
Biarkan proses berjalan agar bot dapat menerima pesan. Untuk menghentikannya,
tekan `Ctrl+C`.

## Cara menggunakan bot

1. Buka bot di Telegram berdasarkan username yang dibuat melalui BotFather.
2. Kirim `/start`. Bot akan membuat sesi Gemini baru jika Telegram User ID
   Anda ada di `ALLOWED_USER_IDS`.
3. Kirim permintaan dalam bahasa sehari-hari. Contoh:

   ```text
   Cari pelanggan bernama Rina
   Cari pelanggan yang alamatnya di Jalan Sudirman
   Tambah data Rina, alamat Jl. Sudirman No. 5, HP 08123456789, keterangan VIP
   Ubah keterangan pelanggan ID 3 menjadi Lunas
   Hapus data pelanggan ID 3
   Export data ke Excel
   ```

### Perintah bot

- `/start` — memulai atau mengganti sesi percakapan AI dan menampilkan contoh.
- `/reset` — membuat sesi percakapan AI baru.

### Operasi data

- **Cari:** bot dapat mencari berdasarkan nama, alamat, atau keterangan, termasuk
  pencocokan sebagian.
- **Tambah:** nama dan alamat diperlukan. Jika nomor HP atau keterangan tidak
  diberikan, aplikasi menggunakan nilai default.
- **Ubah:** sebutkan ID pelanggan dan field yang ingin diubah. Field yang tidak
  disebutkan semestinya dibiarkan seperti sebelumnya.
- **Hapus:** periksa detail data yang ditampilkan bot, lalu berikan konfirmasi
  eksplisit dengan ID yang benar, misalnya `Ya, konfirmasi hapus ID 3`. Hapus
  data bersifat permanen.
- **Ekspor:** minta bot mengekspor data pelanggan. Bot membuat file Excel dan
  mengirimkannya ke chat; file sementara lokal akan dibersihkan setelah
  pengiriman berhasil.

## Rotasi Gemini API key

Aplikasi membaca hingga lima variabel `GEMINI_API_KEY_1` sampai
`GEMINI_API_KEY_5`. Key kosong diabaikan. Untuk beberapa key, isi satu key per
variabel—jangan gabungkan key dengan koma.

Key dipilih bergiliran saat sesi Telegram baru dibuat, termasuk saat `/start`
atau `/reset`. Sesi yang sedang berjalan tetap menggunakan client/key yang
dipilih ketika sesi tersebut dibuat. Rotasi ini **bukan** mekanisme failover:
apabila request gagal atau kuota sebuah key habis, aplikasi tidak otomatis
mencoba ulang request menggunakan key berikutnya.

Konfigurasi lama dengan satu variabel `GEMINI_API_KEY` masih didukung sebagai
fallback apabila tidak ada key bernomor yang terisi.

## Menghentikan dan menjalankan kembali

Untuk menghentikan layanan Docker:

```powershell
docker compose down
```

Database disimpan dalam volume Docker `mysql_data`, sehingga tetap ada setelah
container dihentikan dengan `docker compose down`. Untuk menjalankan lagi:

```powershell
docker compose up -d
```

Jangan menambahkan `-v` pada `docker compose down` jika ingin mempertahankan
database. Opsi tersebut dapat menghapus volume data.

## Pemecahan masalah

- **Bot membalas akses ditolak:** periksa bahwa Telegram User ID Anda ada di
  `ALLOWED_USER_IDS`, formatnya angka dipisahkan koma, kemudian mulai ulang bot.
- **Token atau API key belum diatur:** periksa nama variabel dan lokasi `.env`.
  Pastikan file berada di direktori utama proyek.
- **Gagal konek MySQL:**
  - Docker: gunakan `docker compose ps` dan `docker compose logs mysql`; bot
    harus memakai host `mysql` di dalam Compose.
  - Python langsung: pastikan MySQL aktif, `DB_HOST` benar, dan user/password
    memiliki akses ke `DB_NAME`.
- **Tabel atau kolom tidak ditemukan:** pastikan `pelanggan` sudah dibuat dengan
  kolom `id`, `nama`, `alamat`, `no_hp`, dan `keterangan`.
- **Gemini menolak request:** periksa validitas key, akses model, kuota, serta
  nama model pada `GEMINI_MODEL` bila variabel itu diatur.
- **Lihat log Docker:** jalankan `docker compose logs -f bot` dan
  `docker compose logs -f mysql`.

## Keamanan dan data

- Batasi `ALLOWED_USER_IDS` hanya untuk pengguna yang dipercaya.
- Jangan membagikan atau mengunggah `.env`. Bila token atau API key pernah
  terpublikasi, cabut/revoke kredensial tersebut dan buat yang baru.
- Buat backup database secara berkala. Volume Docker menjaga data dari
  penghentian container biasa, tetapi bukan pengganti backup.
- Konfirmasi hapus pada alur bot adalah perlindungan percakapan; tetap periksa
  detail dan ID sebelum menyetujui penghapusan.
