# ClickGuard — Website Asesmen & Dashboard Real-time

Asesmen pengenalan phishing untuk penelitian Tugas Besar Teori Peluang (Telkom University).

## Fitur Utama
- **Pengisian Publik (`/`)**: Peserta mengisi nama, kategori (`Mahasiswa`, `Karyawan`, `Siswa`, `Umum`), dan asal instansi (Jurusan & Kampus / Divisi & PT / Kelas & Sekolah), lalu mengerjakan 5 soal stimulus nonaktif beserta tingkat keyakinan dan pencatatan waktu otomatis.
- **Privasi & Akses Terbatas Admin**: Daftar peserta yang sudah mengisi, detail identitas, statistik Teori Peluang (PMF, CDF, Binomial baseline, histogram waktu respons), serta ekspor CSV **hanya dapat diakses setelah login admin** (`/admin/login`).
- **Dashboard Real-time (`/admin` & `/admin/peserta`)**:
  - Auto-refresh live setiap 3 detik (`/admin/api/live`) dengan notifikasi toast dan penanda waktu relatif (`Baru saja`, `X mnt lalu`, WIB).
  - Data dummy awal (`data/dummy_100_respons.csv`) berisi 100 responden realistis Indonesia (500 respons: Mahasiswa, Karyawan PT, dan Siswa sekolah) lengkap dengan stempel waktu berjenjang.
  - Kontrol **Simulasikan 1 Peserta**, **Auto-Simulasi Demo**, dan **Reset Dummy** (hanya mereset `SYNTHETIC_DEMO` tanpa mengganggu pengisian nyata `FIELD_OBSERVATION`).
- **Dual Database Backend**: Mendukung PostgreSQL (Neon / Vercel via `DATABASE_URL` atau `POSTGRES_URL`) dan fallback otomatis ke SQLite (`data/clickguard.db`) untuk pengembangan lokal.

## Menjalankan Secara Lokal
```powershell
pip install -r requirements.txt
$env:ADMIN_USER="admin"
$env:ADMIN_PASSWORD="sandi-admin-anda"
python app.py
```
- Pengisian publik: `http://127.0.0.1:5000`
- Admin login: `http://127.0.0.1:5000/admin/login`

## Variabel Lingkungan (Produksi / Vercel)
- `ADMIN_USER`: nama pengguna admin
- `ADMIN_PASSWORD`: kata sandi admin
- `SECRET_KEY`: kunci sesi Flask acak
- `DATABASE_URL` / `POSTGRES_URL`: URL koneksi PostgreSQL (otomatis tersedia saat terhubung ke Neon Postgres di Vercel)
- `HTTPS_ONLY=1`: aktifkan cookie sesi aman (otomatis aktif di Vercel)
