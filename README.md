# Project UAS Mata Kuliah BIG DATA

**Pemantauan dan Analisis Sebaran Gempa Indonesia Berbasis Integrasi Data USGS dan BMKG**

Project ini mengumpulkan data gempa dari dua sumber (BMKG dan USGS), menyatukannya dalam satu skema, menganalisis pola sebaran, tren waktu, dan anomali, lalu menampilkannya pada dashboard Power BI.

## Anggota (Kelas C)

| Nama | NIM | Tugas |
|---|---|---|
| Sicilia Gloria Duma Dien | 250211060048 | Akuisisi dan penyimpanan data |
| Syaloom Joy Keintjem | 250211060027 | Analisis data |
| Faldo Makay | 250211060056 | Dashboard, arsitektur, dan laporan |

Video presentasi dikerjakan bersama oleh seluruh anggota.

## Sumber Data

| Sumber | Isi | Akses |
|---|---|---|
| BMKG | Gempa M 5.0+, gempa dirasakan, gempa terbaru | JSON di data.bmkg.go.id |
| USGS | Data historis gempa, difilter wilayah Indonesia | earthquake.usgs.gov/fdsnws/event/1/query |

## Alur Pipeline

```
BMKG API + USGS API -> Python -> MySQL -> integrasi -> data/gempa_gabungan.csv
                                                              |
                          Dashboard Power BI <- hasil analisis (pandas)
```

## Struktur Project

```
Big-Data-Project-UAS/
├── README.md
├── requirements.txt
├── .gitignore
├── 1_akuisisi/        (Sicilia)
│   ├── config.py
│   ├── schema.sql
│   ├── akuisisi_bmkg.py
│   ├── akuisisi_usgs.py
│   └── integrasi.py
├── 2_analisis/        (Syaloom)
│   ├── analisis_gempa.py
│   └── hasil/
├── 3_dashboard/       (Faldo)
│   └── dashboard_gempa.pbix
├── data/              (CSV hasil akuisisi)
│   ├── dataset_gempa_bmkg.csv
│   └── gempa_gabungan.csv
└── dokumen/           (Faldo)
    ├── diagram_arsitektur.png
    ├── laporan.pdf
    └── link_video.txt
```

| Folder | Pemilik | Fungsi | Output |
|---|---|---|---|
| `1_akuisisi/` | Sicilia | Ambil data BMKG dan USGS, simpan ke MySQL, gabungkan | `data/gempa_gabungan.csv` |
| `2_analisis/` | Syaloom | Analisis zona, tren, dan anomali | `2_analisis/hasil/*.csv` |
| `3_dashboard/` | Faldo | Dashboard Power BI | File `.pbix` |
| `dokumen/` | Faldo | Diagram arsitektur, laporan, link video | PDF laporan |

## Cara Menjalankan

1. Clone repo dan pasang library:
   ```
   pip install -r requirements.txt
   ```
2. Nyalakan MySQL (XAMPP, port 3307), lalu jalankan `1_akuisisi/schema.sql` di phpMyAdmin.
3. Sesuaikan `1_akuisisi/config.py` jika port atau password berbeda.
4. Jalankan dari folder root, berurutan:
   ```
   python 1_akuisisi/akuisisi_bmkg.py
   python 1_akuisisi/akuisisi_usgs.py
   python 1_akuisisi/integrasi.py
   python 2_analisis/analisis_gempa.py
   ```
5. Buka `3_dashboard/dashboard_gempa.pbix` di Power BI Desktop (Windows), lalu klik Refresh.

## Cakupan dan Batasan

- Wilayah: kotak koordinat Indonesia (lintang -11 sampai 6, bujur 95 sampai 141).
- BMKG hanya menyediakan gempa terbaru (tanpa arsip). USGS memakai ambang magnitudo yang ditetapkan.
- Kejadian kembar antar sumber ditandai dengan aturan selisih waktu 2 menit atau kurang dan jarak 150 km atau kurang.
- Zona gempa memakai kotak koordinat sebagai pendekatan.

## Status Pengerjaan

- [x] Akuisisi BMKG
- [ ] Akuisisi USGS
- [ ] Integrasi dan deduplikasi
- [x] Analisis awal dan dashboard (data BMKG saja)
- [ ] Analisis dan dashboard pada data gabungan
- [ ] Laporan
- [ ] Video presentasi
