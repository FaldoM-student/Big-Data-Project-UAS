"""
Analisis data gempa USGS - bagian Jo (analisis dan visualisasi).

Input : dataset_gempa_usgs.csv (hasil ekspor akuisisi_usgs.py milik Sil), kolom:
        id_gempa, tanggal, jam, datetime_utc, latitude, longitude, magnitudo,
        kedalaman_km, wilayah, potensi, sumber_endpoint, waktu_ambil
        (data USGS 2024-2026, magnitudo >= 4.0, sekitar Indonesia; waktu dalam UTC)
Output: gempa_bersih.csv, statistik_zona.csv, jumlah_harian.csv, jumlah_bulanan.csv,
        lonjakan_harian.csv
        (untuk Power BI)

Jalankan:  python analisis_gempa.py [dataset_gempa_usgs.csv] [folder_output]
"""
import math
import re
import sys
import pandas as pd

# ---------- 1. Muat & bersihkan ----------

def load(path: str) -> pd.DataFrame:
    return pd.read_csv(path)


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.copy()
    df["event_time_utc"] = pd.to_datetime(df["datetime_utc"], utc=True, errors="coerce")
    for col in ["latitude", "longitude", "magnitudo", "kedalaman_km"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["event_time_utc", "latitude", "longitude", "magnitudo", "kedalaman_km"])
    # polling berulang / gempa sama di beberapa feed -> buang duplikat
    df = df.drop_duplicates(subset="id_gempa")
    df = df.drop_duplicates(subset=["event_time_utc", "magnitudo"])
    df = df[df["latitude"].between(-15, 10) & df["longitude"].between(90, 145)]  # sekitar Indonesia
    return df.sort_values("event_time_utc").reset_index(drop=True)


# ---------- 2. Fitur tambahan ----------

# Kolom "potensi" dari akuisisi berisi:
#  - USGS                          : 'Berpotensi tsunami' bila bendera tsunami USGS aktif, selain itu '-'
#  - (BMKG) gempaterkini           : status tsunami
#  - (BMKG) gempadirasakan         : daftar wilayah yang merasakan (skala MMI)
def _status_tsunami(row):
    if row["sumber_endpoint"] == "gempadirasakan":
        return "Tidak ada info"
    t = str(row["potensi"]).lower()
    if row["sumber_endpoint"] == "usgs":
        return "Berpotensi tsunami" if "berpotensi" in t else "Tidak ada bendera tsunami"
    if "tidak berpotensi" in t:
        return "Tidak berpotensi tsunami"
    return "Berpotensi tsunami" if "berpotensi" in t else "Tidak ada info"


def _negara(wilayah):
    """USGS menulis wilayah seperti '92 km SW of Modisi, Indonesia'. Ambil bagian setelah koma terakhir.
    Nama perairan tanpa negara (misal 'Banda Sea') ditandai 'Perairan (tanpa negara)'."""
    w = str(wilayah).strip()
    return w.rsplit(",", 1)[1].strip() if "," in w else "Perairan (tanpa negara)"


# Negara yang bukan Indonesia (diambil dari kolom "negara" hasil _negara()).
# Gempa dengan negara ini TIDAK dimasukkan ke zona Indonesia, karena kotak koordinat
# di bawah kasar dan tumpang tindih dengan Filipina selatan, Timor Leste, dll.
LUAR_INDONESIA = {"Philippines", "Timor Leste", "Palau", "Papua New Guinea", "Malaysia"}

# Zona perkiraan dari koordinat (kotak kasar, bukan batas administratif resmi).
# Urutan aturan penting: aturan pertama yang cocok dipakai.
ZONA = [
    ("Sulawesi Utara dan sekitarnya", lambda la, lo: 0 <= la <= 5.5 and 122.5 <= lo <= 127.8),
    ("Sumatera",         lambda la, lo: lo < 106),
    ("Jawa",             lambda la, lo: 106 <= lo < 114.4 and la < -5.5),
    ("Kalimantan",       lambda la, lo: lo < 119 and la > -4.5),
    ("Bali",             lambda la, lo: 114.4 <= lo < 115.8 and la < -7.5),
    ("Nusa Tenggara",    lambda la, lo: 115.8 <= lo < 125 and la < -6.5),
    ("Sulawesi (lainnya)", lambda la, lo: 118 <= lo < 125.5 and -6.5 <= la < 2),
    ("Papua",            lambda la, lo: lo >= 130 and la > -9),
    ("Maluku",           lambda la, lo: 125 <= lo < 130),
]


def _zona(lat, lon, negara=""):
    if negara in LUAR_INDONESIA:
        return "Luar Indonesia"
    for nama, aturan in ZONA:
        if aturan(lat, lon):
            return nama
    return "Lainnya"


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["waktu_wib"] = df["event_time_utc"].dt.tz_convert("Asia/Jakarta").dt.tz_localize(None)
    df["tanggal_wib"] = df["waktu_wib"].dt.date
    df["kelas_kedalaman"] = pd.cut(df["kedalaman_km"], [-1, 60, 300, 1000],
                                   labels=["Dangkal (<60 km)", "Menengah (60-300 km)", "Dalam (>300 km)"])
    df["kelas_magnitudo"] = pd.cut(df["magnitudo"], [0, 3, 4, 5, 6, 10],
                                   labels=["<3", "3-4", "4-5", "5-6", ">=6"], right=False)
    df["status_tsunami"] = df.apply(_status_tsunami, axis=1)
    df["negara"] = df["wilayah"].map(_negara)
    df["zona"] = [_zona(la, lo, ng) for la, lo, ng in zip(df["latitude"], df["longitude"], df["negara"])]
    return df


# ---------- 3. Statistik ----------

def zone_stats(df: pd.DataFrame) -> pd.DataFrame:
    return (df.groupby("zona")
              .agg(jumlah=("magnitudo", "size"),
                   mag_rata2=("magnitudo", "mean"),
                   mag_maks=("magnitudo", "max"),
                   kedalaman_rata2=("kedalaman_km", "mean"))
              .round(2).sort_values("jumlah", ascending=False).reset_index())


# ---------- 4. Deteksi anomali (IQR, dihitung per feed karena ambang magnitudonya beda) ----------

def _iqr_outlier(s: pd.Series) -> pd.Series:
    q1, q3 = s.quantile(0.25), s.quantile(0.75)
    iqr = q3 - q1
    return (s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)


def flag_anomalies(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["anom_magnitudo"] = df.groupby("sumber_endpoint")["magnitudo"].transform(_iqr_outlier)
    df["anom_kedalaman"] = df.groupby("sumber_endpoint")["kedalaman_km"].transform(_iqr_outlier)
    df["anomali"] = df["anom_magnitudo"] | df["anom_kedalaman"]
    return df


def daily_counts(df: pd.DataFrame) -> pd.DataFrame:
    d = df.groupby(["tanggal_wib", "sumber_endpoint"]).size().rename("jumlah").reset_index()
    return d


def monthly_counts(df: pd.DataFrame) -> pd.DataFrame:
    """Jumlah gempa per bulan (teks 'YYYY-MM' agar urut benar di Power BI) + magnitudo maksimum."""
    b = df["waktu_wib"].dt.strftime("%Y-%m")
    return (df.groupby(b).agg(jumlah=("magnitudo", "size"), mag_maks=("magnitudo", "max"))
              .reset_index().rename(columns={"waktu_wib": "bulan"}))


def lonjakan_harian(df: pd.DataFrame, jendela=90, min_jumlah=5, ambang=0.001) -> pd.DataFrame:
    """Hari dengan >= 5 gempa di satu zona dan peluang Poisson < 0,1%
    terhadap rata-rata 90 hari sebelumnya."""
    tgl = pd.to_datetime(df["tanggal_wib"])
    semua_hari = pd.date_range(tgl.min(), tgl.max())
    harian = pd.crosstab(tgl, df["zona"]).reindex(semua_hari, fill_value=0)
    maks = df.groupby([tgl, df["zona"]])["magnitudo"].max()
    rata2 = harian.rolling(jendela).mean().shift(1)  # hari ini tidak ikut dihitung
    hasil = []
    for zona in harian.columns:
        for hari, n, lam in zip(semua_hari, harian[zona], rata2[zona]):
            if n < min_jumlah or pd.isna(lam):
                continue
            # peluang muncul n gempa atau lebih = 1 - P(0 sampai n-1)
            suku = total = math.exp(-lam)
            for k in range(1, n):
                suku *= lam / k
                total += suku
            if 1 - total < ambang:
                hasil.append((hari.date(), zona, n, round(lam, 2), maks[(hari, zona)]))
    kolom = ["tanggal_wib", "zona", "jumlah", "rata2_90hari", "mag_maks"]
    return pd.DataFrame(hasil, columns=kolom).sort_values(["tanggal_wib", "zona"])


# ---------- 5. Jalankan semua & ekspor ----------

def run(raw: pd.DataFrame, out_dir: str = ".") -> pd.DataFrame:
    df = flag_anomalies(add_features(clean(raw)))
    df.drop(columns=["event_time_utc"]).to_csv(f"{out_dir}/gempa_bersih.csv", index=False)
    zone_stats(df).to_csv(f"{out_dir}/statistik_zona.csv", index=False)
    daily_counts(df).to_csv(f"{out_dir}/jumlah_harian.csv", index=False)
    monthly_counts(df).to_csv(f"{out_dir}/jumlah_bulanan.csv", index=False)
    lonjakan_harian(df).to_csv(f"{out_dir}/lonjakan_harian.csv", index=False)
    return df


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "dataset_gempa_usgs.csv"
    out = sys.argv[2] if len(sys.argv) > 2 else "."
    result = run(load(src), out)
    print(f"{len(result)} baris bersih dari {src}")
    print(zone_stats(result).to_string(index=False))
    print(f"Anomali (IQR 1.5x): {int(result['anomali'].sum())} gempa; 10 magnitudo terbesar:")
    print(result[result["anomali"]].nlargest(10, "magnitudo")[["waktu_wib", "magnitudo", "kedalaman_km", "wilayah"]].to_string(index=False))
