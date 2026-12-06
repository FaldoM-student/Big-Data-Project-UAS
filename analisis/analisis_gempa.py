"""
Analisis data gempa BMKG - bagian Jo (analisis dan visualisasi).

Input : dataset_gempa_bmkg.csv (hasil ekspor akuisisi_bmkg.py milik Sil), kolom:
        id_gempa, tanggal, jam, datetime_utc, latitude, longitude, magnitudo,
        kedalaman_km, wilayah, potensi, sumber_endpoint, waktu_ambil
Output: gempa_bersih.csv, statistik_zona.csv, jumlah_harian.csv (untuk Power BI)

Jalankan:  python analisis_gempa.py [dataset_gempa_bmkg.csv] [folder_output]
"""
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

# Kolom "potensi" dari akuisisi berisi dua hal berbeda:
#  - feed autogempa / gempaterkini : status tsunami
#  - feed gempadirasakan           : daftar wilayah yang merasakan (skala MMI)
def _status_tsunami(row):
    if row["sumber_endpoint"] == "gempadirasakan":
        return "Tidak ada info"
    t = str(row["potensi"]).lower()
    if "tidak berpotensi" in t:
        return "Tidak berpotensi tsunami"
    return "Berpotensi tsunami" if "berpotensi" in t else "Tidak ada info"


def _kode_wilayah(wilayah):
    """Feed gempaterkini menulis wilayah seperti '108 km Tenggara MELONGUANE-SULUT';
    ambil bagian huruf besar di ujung -> 'SULUT'. Feed gempadirasakan tidak punya kode ini."""
    m = re.search(r"\s([A-Z][A-Z.\-]+)$", str(wilayah).strip())
    return m.group(1).split("-")[-1] if m else "-"


# Zona perkiraan dari koordinat (kotak kasar, bukan batas administratif resmi).
# Urutan aturan penting: aturan pertama yang cocok dipakai.
ZONA = [
    ("Sulawesi Utara dan sekitarnya", lambda la, lo: 0 <= la <= 5.5 and 122.5 <= lo <= 127.8),
    ("Sumatera",         lambda la, lo: lo < 106),
    ("Jawa",             lambda la, lo: 106 <= lo < 114.4 and la < -5.5),
    ("Kalimantan",       lambda la, lo: lo < 119 and la > -4.5),
    ("Bali",             lambda la, lo: 114.4 <= lo < 115.8 and la < -7.5),
    ("Nusa Tenggara",    lambda la, lo: 115.8 <= lo < 125 and la < -7.5),
    ("Sulawesi (lainnya)", lambda la, lo: 118 <= lo < 125.5 and -6.5 <= la < 2),
    ("Papua",            lambda la, lo: lo >= 130 and la > -9),
    ("Maluku",           lambda la, lo: 125 <= lo < 130),
]


def _zona(lat, lon):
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
    df["dirasakan"] = df["potensi"].where(df["sumber_endpoint"] == "gempadirasakan", "")
    df["kode_wilayah"] = df["wilayah"].map(_kode_wilayah)
    df["zona"] = [_zona(la, lo) for la, lo in zip(df["latitude"], df["longitude"])]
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


# ---------- 5. Jalankan semua & ekspor ----------

def run(raw: pd.DataFrame, out_dir: str = ".") -> pd.DataFrame:
    df = flag_anomalies(add_features(clean(raw)))
    df.drop(columns=["event_time_utc"]).to_csv(f"{out_dir}/gempa_bersih.csv", index=False)
    zone_stats(df).to_csv(f"{out_dir}/statistik_zona.csv", index=False)
    daily_counts(df).to_csv(f"{out_dir}/jumlah_harian.csv", index=False)
    return df


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "dataset_gempa_bmkg.csv"
    out = sys.argv[2] if len(sys.argv) > 2 else "."
    result = run(load(src), out)
    print(f"{len(result)} baris bersih dari {src}")
    print(zone_stats(result).to_string(index=False))
    print("Anomali:")
    print(result.loc[result["anomali"], ["waktu_wib", "magnitudo", "kedalaman_km", "wilayah"]].to_string(index=False))
