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
   - **Docker:** Docker Engine/CLI dan plugin Docker Compose tersedia. Di
     Windows, Docker Engine native di WSL dapat digunakan; Docker Desktop
     tidak diperlukan.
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

Jalankan perintah berikut dari direktori proyek pada terminal Linux WSL yang
memiliki Docker Engine dan plugin Compose:

```bash
docker compose up -d --build mysql
```

Perintah ini mengunduh/menjalankan MySQL 8.0 dan membuat database dari
`DB_NAME`. Saat bot dijalankan, tabel `pelanggan` dibuat atau dimigrasikan
otomatis mengikuti 23 kolom workbook Excel.

### Skema dan migrasi tabel

Urutan kolom data mengikuti workbook:
`KW_IH`, `ASSET_STATUS`, `PERIODE_PS`, `STO`, `TELDA`, `CITEM`,
`IS_INDIHOME`, `NOTEL`, `ARPU`, `ADDON`, `ADDON_PRICE`, `ALAMAT`,
`BLN_TGK`, `CEK_BAYAR`, `CEK_HSSP (copy)`, `LOY_PROGRAM`, `NAMA`,
`NAMA_AM`, `ND_REFERENCE`, `TOT_TGK`, `TREMS_REV`, `TREMS_REV_REF`,
dan `UNIT (copy)`, ditambah kolom `id` otomatis.

Jika ada tabel `data_excel` dengan skema workbook tersebut, bot memindahkannya
menjadi `pelanggan` tanpa mengubah baris. Jika tabel `pelanggan` lama memiliki
skema berbeda, bot menyimpannya sebagai `pelanggan_backup_<timestamp>` sebelum
mengganti skema. Data tabel lama dipertahankan dalam backup dan tidak dipetakan
otomatis ke kolom Excel.

Build dan jalankan layanan:

```bash
docker compose up -d --build
```

Periksa status container dan log:

```bash
docker compose ps
docker compose logs -f --tail=5 bot
```

Tekan `Ctrl+C` untuk berhenti mengikuti log; ini tidak menghentikan container.
Opsi `--tail=5` menampilkan lima baris terakhir sebelum mengikuti log baru.

## Instalasi Python langsung di Windows

Cara ini membutuhkan server MySQL terpasang dan berjalan di komputer atau
server yang dapat dijangkau. Buat database dan pastikan akun yang digunakan
memiliki izin membuat serta mengganti tabel. Saat bot mulai, skema
`pelanggan` akan dibuat atau dimigrasikan seperti dijelaskan pada
[Skema dan migrasi tabel](#skema-dan-migrasi-tabel).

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
   Cari NOTEL 08123456789 di STO PATI
   Tambah data NAMA Rina, NOTEL 08123456789, STO PATI, ASSET_STATUS Active
   Ubah ALAMAT baris ID 3 menjadi Jalan Sudirman No. 5
   Hapus data ID 3
   Ekspor data ke Excel
   ```

### Perintah bot

- `/start` — memulai atau mengganti sesi percakapan AI dan menampilkan contoh.
- `/reset` — membuat sesi percakapan AI baru.

### Operasi data

- **Cari:** isi filter kolom Excel yang ingin dicari; pencocokan bersifat
  sebagian dan field kosong diabaikan.
- **Tambah:** sebutkan kolom Excel dan nilainya. Field yang tidak disebutkan
  dibiarkan `NULL`; nilai angka harus sesuai dengan tipe kolom. Anda dapat
  mengisi sebagian atau seluruh 23 kolom.
- **Ubah:** sebutkan ID baris dan field Excel yang ingin diubah. Field kosong
  tidak diubah, sehingga perubahan sebagian tidak menimpa field lain. Anda
  juga dapat mengubah seluruh field dalam satu operasi.
- **Hapus:** periksa detail data yang ditampilkan bot, lalu berikan konfirmasi
  eksplisit dengan ID yang benar, misalnya `Ya, konfirmasi hapus ID 3`. Hapus
  data bersifat permanen dan hanya menghapus satu baris berdasarkan ID. Bot
  tidak menyediakan penghapusan seluruh tabel.
- **Ekspor:** minta bot mengekspor data pelanggan. Bot membuat file Excel dan
  mengirimkannya ke chat; file sementara lokal akan dibersihkan setelah
  pengiriman berhasil.
- **Impor Excel:** kirim workbook `.xlsx` sebagai dokumen Telegram. Workbook
  harus memiliki seluruh 23 header kolom pelanggan; kolom `id` boleh ada.
  Baris berisi `id` yang sudah ada memperbarui hanya field yang tidak kosong
  pada baris tersebut. Baris tanpa `id` atau berisi `id` baru ditambahkan
  sebagai baris baru. Nilai kosong pada baris pembaruan tidak mengubah nilai
  lama. ID duplikat membatalkan seluruh impor agar tidak ada impor sebagian.
  File dibatasi
  maksimal 20 MB dan 50.000 baris; baris kosong dilewati.

### Riwayat aktivitas Telegram

Bot menyimpan aktivitas pada tabel MySQL `activity_log`: ID dan nama pengguna
Telegram, username (jika ada), jenis aksi, ID baris terkait, hasil (`success`,
`failed`, atau `denied`), serta waktu. Aksi yang sedang diproses dapat berstatus
`started`. Riwayat mencakup operasi data, perintah `/start` dan `/reset`, serta
pesan biasa dengan aksi `message` dan akses yang ditolak. Isi pesan Telegram
dan nilai field pelanggan tidak disimpan.
Shortcut menampilkan waktu dalam WIB dan membedakan `Telegram ID` pelaku dari
`target ID` baris pelanggan. Riwayat aktivitas hanya tersimpan di MySQL dan
dibaca melalui `riwayat.py`; `docker compose logs` tetap terpisah untuk log
runtime aplikasi.

Shortcut untuk menampilkan 20 aktivitas terbaru (default):

```bash
docker compose exec -T bot python riwayat.py
```

Untuk menampilkan aktivitas paling lama terlebih dahulu:

```bash
docker compose exec -T bot python riwayat.py --order terlama
```

Atur jumlah baris, misalnya 50:

```bash
docker compose exec -T bot python riwayat.py --order terbaru --limit 50
```

Untuk terus mengikuti aktivitas baru tanpa mengulang perintah, gunakan:

```bash
docker compose exec -T bot python riwayat.py --follow
```

Opsi `-f` juga bisa digunakan sebagai singkatan. Aktivitas baru diperiksa
setiap dua detik; tekan `Ctrl+C` untuk berhenti. `--follow` menampilkan
aktivitas terbaru terlebih dahulu dan tidak dapat digabung dengan
`--order terlama`.

Untuk melihat 100 aktivitas terbaru, buka klien MySQL di container:

```bash
docker compose exec mysql mysql -uroot -p
```

Masukkan password MySQL saat diminta, lalu jalankan query berikut. Ganti
`nama_database` dengan nilai `DB_NAME` dari `.env`:

```sql
USE nama_database;

SET time_zone = '+00:00';

SELECT CONVERT_TZ(created_at, '+00:00', '+07:00') AS created_at_wib,
       telegram_user_id, telegram_name, telegram_username,
       action, target_id, outcome
FROM activity_log
ORDER BY created_at DESC
LIMIT 100;
```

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

```bash
docker compose down
```

Database disimpan dalam volume Docker `mysql_data`, sehingga tetap ada setelah
container dihentikan dengan `docker compose down`. Untuk menjalankan lagi:

```bash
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
- **Tabel atau kolom tidak ditemukan:** periksa log startup bot. Bot perlu akses
  tulis ke database untuk membuat/memigrasikan tabel `pelanggan` dengan skema
  workbook Excel.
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
