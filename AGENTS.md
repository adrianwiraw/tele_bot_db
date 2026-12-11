# AGENTS.md

Panduan kerja bagi AI agent dan asisten kode saat memelihara serta
mengembangkan repository **Telegram AI Database Bot**:
Python, Google Gemini, MySQL, dan Docker.

## Versi Saat Ini

- **Versi aktif:** `v1.6.6`
- **Status:** Patch
- **Tanggal pembaruan:** `2026-12-11`
- **Ringkasan:** CRUD dan pembaruan batch MySQL melalui Gemini/Excel, whitelist
  Telegram User ID, audit aktivitas MySQL terpisah dari Docker logs,
  shortcut riwayat terbaru/terlama, konfirmasi hapus per ID, CRUD 23 kolom
  Excel, impor dan ekspor `.xlsx`, dan Docker Compose di WSL.

## Aturan Pembaruan Versi

Setiap perubahan kode, konfigurasi, atau skema yang mengubah perilaku atau
struktur aplikasi wajib memperbarui bagian **Versi Saat Ini** dan menambahkan
entri baru pada **Riwayat Pembaruan** di bawah versi sebelumnya.

Gunakan Semantic Versioning:

- **MAJOR (`vX.0.0`)** — Perubahan yang memecah kompatibilitas, misalnya
  perubahan struktur `.env`, skema database tanpa migrasi otomatis, atau
  rombakan arsitektur/alur perintah.
- **MINOR (`v0.X.0`)** — Penambahan fitur yang tetap kompatibel ke belakang,
  misalnya impor Excel, filter pencarian, notifikasi, atau dukungan multi-tabel.
- **PATCH (`v0.0.X`)** — Perbaikan bug, penyesuaian prompt, peningkatan logging
  atau error handling, pembaruan dokumentasi, serta optimasi kecil tanpa
  mengubah fitur utama.

## Format Catatan Pembaruan

Gunakan **Conventional Commits** dengan format ringkas berikut:

- `feat:` — penambahan fitur baru
- `fix:` — perbaikan bug
- `refactor:` — perubahan struktur kode tanpa mengubah perilaku eksternal
- `docs:` — pembaruan dokumentasi
- `chore:` — perubahan dependensi, Docker, konfigurasi, atau skrip utilitas

### Template Entri Versi

```markdown
### `vX.Y.Z` — YYYY-MM-DD

- `feat|fix|refactor|docs|chore(<scope>):` ringkasan perubahan dalam kalimat aktif.
- Jelaskan dampak atau file utama yang diubah jika diperlukan.
```

## Riwayat Pembaruan (Changelog)

### `v1.6.6` — 2026-12-11

- `fix(prompt):` gunakan bahasa pelanggan yang hangat dan profesional untuk
  instruksi ekspor, impor, hasil operasi, serta pesan lampiran Excel.

### `v1.6.5` — 2026-12-11

- `fix(import):` tambahkan baris baru jika kolom `id` pada workbook belum
  ditemukan di database, bukan membatalkan seluruh impor.

### `v1.6.4` — 2026-12-11

- `fix(prompt):` tampilkan instruksi impor Excel yang ramah saat pengguna
  belum melampirkan workbook, tanpa balasan teknis atau pesan sistem.
- `fix(import):` gunakan pesan pengguna yang jelas untuk format dan ukuran
  lampiran `.xlsx` yang tidak sesuai.

### `v1.6.3` — 2026-12-11

- `fix(prompt):` bedakan instruksi ekspor dan impor agar mudah dipahami:
  ekspor memerintahkan bot membuat serta mengirim file Excel, sedangkan impor
  memerintahkan pengguna mengirim workbook `.xlsx` sebagai lampiran.

### `v1.6.2` — 2026-12-11

- `fix(docker):` hilangkan pemetaan host port MySQL `3306` agar tidak
  berbenturan dengan container MySQL lain, karena bot mengakses MySQL
  melalui jaringan internal Compose.

### `v1.6.1` — 2026-12-11

- `feat(import):` dukung pembaruan baris Excel berbasis kolom `id` tanpa
  menimpa field kosong, dengan penambahan baris tanpa `id` dalam satu transaksi atomik.

### `v1.6.0` — 2026-12-10

- `feat(import):` tambahkan impor workbook `.xlsx` melalui Telegram sebagai
  baris baru tanpa menimpa atau memeriksa duplikat.

### `v1.5.1` — 2026-12-10

- `feat(audit):` catat metadata pesan biasa sebagai aktivitas `message` tanpa
  menyimpan isi percakapan.

### `v1.5.0` — 2026-12-10

- `feat(cli):` ikuti aktivitas audit baru secara langsung melalui opsi
  `riwayat.py --follow`.

### `docker compose up -d --build bot` — 2026-12-10

- `fix(export):` kirim lampiran Excel berdasarkan keberhasilan tool aktual,
  bukan deteksi function call pada respons Gemini.

### `v1.4.2` — 2026-12-10

- `fix(bot):` format Markdown Gemini ke HTML Telegram agar teks tebal tidak
  menampilkan tanda bintang mentah.

### `v1.4.1` — 2026-12-10

- `fix(audit):` pisahkan riwayat aktivitas permanen di MySQL dari log runtime
  aplikasi di Docker Compose.

### `v1.4.0` — 2026-12-10

- `feat(audit):` tampilkan metadata aktivitas baru di `docker compose logs`
  dan tetap simpan riwayat permanen di MySQL.

### `v1.3.1` — 2026-12-10

- `fix(cli):` tampilkan waktu audit dalam WIB dan bedakan label Telegram ID
  dari ID baris pelanggan.

### `v1.3.0` — 2026-12-10

- `feat(cli):` pilih urutan riwayat audit terbaru atau terlama dari MySQL.

### `v1.2.0` — 2026-12-10

- `feat(cli):` tampilkan riwayat audit terbaru melalui `riwayat.py` dengan
  opsi batas jumlah baris.

### `v1.1.0` — 2026-12-10

- `feat(audit):` simpan ID/nama Telegram, aksi, ID baris, hasil, dan waktu ke
  tabel `activity_log`, termasuk aktivitas gagal dan akses yang ditolak.
- `fix(privacy):` batasi audit ke metadata; isi pesan dan nilai field pelanggan
  tidak disimpan.

### `v1.0.1` — 2026-12-10

- `docs(crud):` jelaskan tambah dan ubah sebagian/seluruh field, pembacaan
  semua data tanpa filter, serta penghapusan satu baris berdasarkan ID.
- `docs(docker):` dokumentasikan Docker Engine dan Compose native di WSL tanpa
  mewajibkan Docker Desktop, termasuk opsi `--tail` untuk log.

### `v1.0.0` — 2026-12-10

- `feat(db):` gunakan 23 kolom workbook Excel pada tabel `pelanggan` dan
  migrasikan tabel `data_excel` saat startup tanpa menghilangkan baris.
- `feat(bot):` sesuaikan pencarian, tambah, ubah, hapus, dan instruksi Gemini
  dengan kolom Excel; tabel lama yang tidak kompatibel disimpan sebagai backup.
- `fix(logging):` sembunyikan URL request Telegram dari log rutin agar token bot
  tidak ikut tercatat.

### `v0.1.4` — 2026-12-09

- `chore(config):` tambahkan template `.env_example` dengan placeholder
  konfigurasi bot, Gemini, whitelist, dan MySQL.
- `docs(project):` perbarui `instalization.md` untuk menyalin template menjadi
  `.env` sebelum menjalankan aplikasi.

### `v0.1.3` — 2026-12-09

- `chore(security):` abaikan file environment, cache Python, hasil ekspor, dan
  file lokal melalui `.gitignore`.

### `v0.1.2` — 2026-12-09

- `fix(bot):` samakan nama file ekspor yang dikirim bot dengan file yang dibuat
  modul database.
- `docs(project):` tambahkan panduan instalasi dan penggunaan pada
  `instalization.md`.

### `v0.1.1` — 2026-12-09

- `feat(bot):` dukung rotasi hingga lima Gemini API key melalui variabel
  `GEMINI_API_KEY_1` sampai `GEMINI_API_KEY_5` per sesi Telegram.
- `feat(bot):` pertahankan fallback ke `GEMINI_API_KEY` agar konfigurasi lama
  tetap kompatibel.

### `v0.1.0` — 2026-12-09

- `feat(bot):` bangun bot Telegram menggunakan `python-telegram-bot` dan
  `google-genai` (`gemini-2.5-flash`) dengan Function Calling untuk
  `cari_data`, `tambah_data`, `update_data`, `hapus_data`, dan
  `export_ke_excel`.
- `feat(db):` tambahkan modul `database.py` untuk koneksi MySQL menggunakan
  query berparameter serta operasi CRUD dan ekspor tabel pelanggan ke file
  `.xlsx` melalui pandas dan openpyxl.
- `feat(security):` batasi akses berdasarkan `ALLOWED_USER_IDS` dan tambahkan
  aturan konfirmasi sebelum mengeksekusi penghapusan data.
- `chore(docker):` tambahkan Dockerfile, `.dockerignore`, dan `docker-compose.yml`
  untuk menjalankan bot dan MySQL 8.0 dengan volume persisten `mysql_data`.
- `docs(project):` dokumentasikan alur kerja pada `README.md` dan aturan
  versioning pada `AGENTS.md`.