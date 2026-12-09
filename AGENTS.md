# AGENTS.md

Panduan kerja bagi AI agent dan asisten kode saat memelihara serta
mengembangkan repository **Telegram AI Database Bot**:
Python, Google Gemini, MySQL, dan Docker.

## Versi Saat Ini

- **Versi aktif:** `v0.1.4`
- **Status:** Initial release
- **Tanggal pembaruan:** `2026-12-09`
- **Ringkasan:** CRUD MySQL melalui Gemini Function Calling, whitelist
  Telegram User ID, konfirmasi sebelum hapus data, ekspor Excel `.xlsx`,
  dan orkestrasi Docker Compose.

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