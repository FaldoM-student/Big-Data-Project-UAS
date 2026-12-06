# Project UAS Mata Kuliah BIG DATA

**Analisis Sebaran Anomali Aktivitas Gempa Bumi Multi-Zona Indonesia Berbasis Data Terbuka BMKG**

Project ini mengambil data gempa bumi dari API terbuka BMKG, menyimpannya ke database MySQL, mengelompokkannya ke dalam beberapa zona wilayah Indonesia, mendeteksi anomali aktivitas gempa dengan pandas, lalu menampilkan hasilnya pada dashboard Power BI.

## Anggota (Kelas C)

| Nama | NIM | Tugas |
|---|---|---|
| Sicilia Gloria Duma Dien | 250211060048 | Akuisisi dan penyimpanan data |
| Syaloom Joy Keintjem | 250211060027 | Analisis data |
| Faldo Makay | 250211060056 | Dashboard, arsitektur, dan laporan |

Video presentasi dikerjakan bersama oleh seluruh anggota.

## Sumber Data

Data diambil dari API terbuka BMKG (data.bmkg.go.id) tanpa API key, melalui tiga endpoint JSON:

| Endpoint | Isi |
|---|---|
| `gempaterkini` | Gempa terkini dengan magnitudo 5.0 ke atas |
| `gempadirasakan` | Gempa yang dirasakan masyarakat |
| `autogempa` | Gempa terbaru |

## Alur Pipeline

```
API BMKG -> akuisisi_bmkg.py -> MySQL -> dataset_gempa_bmkg.csv
         -> analisis_gempa.py (pandas) -> analisis/*.csv
         -> Dashboard Power BI
```

## Struktur Project

| File / Folder | Pemilik | Fungsi |
|---|---|---|
| `akuisisi_bmkg.py` | Mengambil data dari API BMKG, menyimpan ke MySQL, dan mengekspor CSV |
| `dataset_gempa_bmkg.csv` | Data mentah hasil akuisisi |
| `analisis/analisis_gempa.py` | Pembersihan data, pembagian zona, dan deteksi anomali |
| `analisis/gempa_bersih.csv` | Data yang sudah dibersihkan |
| `analisis/jumlah_harian.csv` | Jumlah gempa per hari |
| `analisis/statistik_zona.csv` | Statistik gempa per zona |
| `dashboard/` | File dashboard Power BI (.pbix) |

## Cara Menjalankan

1. Pasang library:
   ```
   pip install requests mysql-connector-python pandas
   ```
2. Nyalakan MySQL (XAMPP/MariaDB). Konfigurasi bawaan project memakai port 3307, sesuaikan di `akuisisi_bmkg.py` jika berbeda.
3. Jalankan berurutan dari folder root:
   ```
   python akuisisi_bmkg.py
   python analisis/analisis_gempa.py
   ```
4. Buka file `.pbix` di folder `dashboard/` dengan Power BI Desktop (Windows), lalu klik Refresh.

## Cakupan dan Batasan

- Cakupan data: gempa di wilayah Indonesia yang tersedia pada feed BMKG (magnitudo 5.0 ke atas dan gempa dirasakan).
- BMKG hanya menyediakan daftar gempa terbaru tanpa arsip, sehingga volume data bergantung pada waktu pengambilan.
- Pembagian zona memakai kotak koordinat sebagai pendekatan, bukan batas tektonik yang presisi.
- Deteksi anomali memakai metode statistik (IQR), sehingga hasilnya dipengaruhi jumlah data.
- Dashboard di-refresh manual melalui Power BI Desktop.

## Status Pengerjaan

- [x] Akuisisi data BMKG
- [x] Penyimpanan ke MySQL
- [x] Analisis awal (zona, tren harian, anomali)
- [x] Dashboard Power BI (versi awal)
- [ ] Penambahan volume data dan pembaruan analisis
- [ ] Laporan
- [ ] Video presentasi
