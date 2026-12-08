# Project UAS Mata Kuliah BIG DATA

**Analisis Sebaran Anomali Aktivitas Gempa Bumi Multi-Zona Indonesia Berbasis Data Terbuka USGS**

Project ini mengambil data gempa bumi dari API terbuka USGS, menyimpannya ke database MySQL, mengelompokkannya ke dalam beberapa zona wilayah Indonesia, mendeteksi anomali aktivitas gempa dengan pandas, lalu menampilkan hasilnya pada dashboard Power BI.

## Anggota (Kelas C)

| Nama | NIM |
|---|---|
| Sicilia Gloria Duma Dien | 250211060048 |
| Syaloom Joy Keintjem | 250211060027 |
| Faldo Makay | 250211060056 |

Video presentasi dikerjakan bersama oleh seluruh anggota.

## Sumber Data

Data diambil dari API terbuka [USGS Earthquake Catalog](https://earthquake.usgs.gov/fdsnws/event/1/) tanpa API key, dalam format GeoJSON:

- Periode: 1 Januari 2024 sampai tanggal pengambilan
- Magnitudo: 4.0 ke atas
- Area: lintang -11 sampai 6, bujur 95 sampai 141
- Permintaan dipecah per 3 bulan agar tidak melewati batas 20.000 data

## Alur Pipeline

```
API USGS -> akuisisi_usgs.py -> MySQL -> dataset_gempa_usgs.csv
         -> analisis/analisis_gempa.py (pandas) -> analisis/*.csv
         -> Dashboard Power BI
```

## Struktur Project

| File / Folder | Fungsi |
|---|---|
| `akuisisi_usgs.py` | Mengambil data dari API USGS, menyimpan ke MySQL, dan mengekspor CSV |
| `dataset_gempa_usgs.csv` | Data mentah hasil akuisisi |
| `analisis/analisis_gempa.py` | Pembersihan data, pembagian zona, deteksi anomali dan lonjakan |
| `analisis/gempa_bersih.csv` | Data yang sudah dibersihkan, termasuk penanda anomali |
| `analisis/statistik_zona.csv` | Statistik gempa per zona |
| `analisis/jumlah_harian.csv` | Jumlah gempa per hari |
| `analisis/jumlah_bulanan.csv` | Jumlah gempa per bulan |
| `analisis/lonjakan_harian.csv` | Hari dengan lonjakan aktivitas per zona |
| `Dashboard/` | File dashboard Power BI (.pbix) |

## Cara Menjalankan

1. Pasang library:
   ```
   pip install requests mysql-connector-python pandas
   ```
2. Nyalakan MySQL (XAMPP/MariaDB). Konfigurasi bawaan project memakai port 3307, sesuaikan di `akuisisi_usgs.py` jika berbeda.
3. Jalankan berurutan dari folder root:
   ```
   python akuisisi_usgs.py
   python analisis/analisis_gempa.py dataset_gempa_usgs.csv analisis
   ```
4. Buka file `.pbix` di folder `Dashboard/` dengan Power BI Desktop (Windows), lalu klik Refresh.

## Cakupan dan Batasan

- Cakupan data mengikuti kotak koordinat di atas, sehingga sebagian gempa berada di negara tetangga dan ditandai "Luar Indonesia".
- Pembagian zona memakai kotak koordinat sebagai pendekatan, bukan batas tektonik yang presisi.
- Anomali per gempa memakai IQR 1,5x pada magnitudo dan kedalaman.
- Lonjakan harian: minimal 5 gempa per zona dengan peluang Poisson di bawah 0,1% terhadap rata-rata 90 hari sebelumnya. 90 hari pertama tidak diuji.
- Poisson menganggap kejadian saling bebas, padahal gempa susulan saling berkaitan. Hasilnya penanda aktivitas tidak biasa, bukan prediksi.
- Dashboard di-refresh manual melalui Power BI Desktop.

## Status Pengerjaan

- [x] Akuisisi data USGS
- [x] Penyimpanan ke MySQL
- [x] Analisis (zona, tren harian, anomali, lonjakan)
- [x] Dashboard Power BI (versi awal)
- [x] Penambahan volume data dan pembaruan analisis
- [ ] Laporan
- [ ] Video presentasi