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
    # pengambilan berulang / gempa tercatat ganda -> buang duplikat
    df = df.drop_duplicates(subset="id_gempa")
    df = df.drop_duplicates(subset=["event_time_utc", "magnitudo"])
    df = df[df["latitude"].between(-15, 10) & df["longitude"].between(90, 145)]  # sekitar Indonesia
    return df.sort_values("event_time_utc").reset_index(drop=True)


# ---------- 2. Fitur tambahan ----------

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
    # kolom "potensi" berisi 'Berpotensi tsunami' bila bendera tsunami USGS aktif, selain itu '-'
    df["status_tsunami"] = df["potensi"].eq("Berpotensi tsunami").map(
        {True: "Berpotensi tsunami", False: "Tidak ada bendera tsunami"})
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


# ---------- 4. Deteksi anomali (IQR) ----------

def _iqr_outlier(s: pd.Series) -> pd.Series:
    q1, q3 = s.quantile(0.25), s.quantile(0.75)
    iqr = q3 - q1
    return (s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)


def flag_anomalies(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["anom_magnitudo"] = _iqr_outlier(df["magnitudo"])
    df["anom_kedalaman"] = _iqr_outlier(df["kedalaman_km"])
    df["anomali"] = df["anom_magnitudo"] | df["anom_kedalaman"]
    return df


# ---------- 4b. Deteksi lonjakan aktivitas harian per zona ----------

JENDELA_HARI = 90      # baseline: rata-rata 90 hari SEBELUM hari yang diuji
MIN_KEJADIAN = 5       # di bawah ini tidak dianggap lonjakan
PELUANG_BATAS = 0.001  # peluang Poisson maksimum agar disebut lonjakan


def _peluang_poisson(k: int, rata2: float) -> float:
    """P(X >= k) untuk X ~ Poisson(rata2)."""
    suku = math.exp(-rata2)
    kumulatif = 0.0
    for i in range(k):
        kumulatif += suku
        suku *= rata2 / (i + 1)
    return max(0.0, 1.0 - kumulatif)


def detect_spikes(df: pd.DataFrame) -> pd.DataFrame:
    """Hari ketika jumlah gempa di suatu zona jauh di atas kebiasaan zona itu.
    90 hari pertama data tidak diuji karena belum punya baseline penuh."""
    tanggal = pd.to_datetime(df["tanggal_wib"])
    semua_hari = pd.date_range(tanggal.min(), tanggal.max(), freq="D")
    hasil = []
    for zona, g in df.groupby("zona"):
        # hari tanpa gempa harus dihitung 0, kalau tidak baseline jadi terlalu tinggi
        harian = pd.to_datetime(g["tanggal_wib"]).value_counts().reindex(semua_hari, fill_value=0)
        baseline = harian.rolling(JENDELA_HARI).mean().shift(1)
        for hari, jumlah, rata2 in zip(semua_hari, harian, baseline):
            if pd.isna(rata2) or jumlah < MIN_KEJADIAN:
                continue
            peluang = _peluang_poisson(int(jumlah), rata2)
            if peluang < PELUANG_BATAS:
                hasil.append({"tanggal_wib": hari.date(), "zona": zona, "jumlah": int(jumlah),
                              "rata2_90hari": round(rata2, 2),
                              "mag_maks": g.loc[pd.to_datetime(g["tanggal_wib"]) == hari, "magnitudo"].max()})
    kolom = ["tanggal_wib", "zona", "jumlah", "rata2_90hari", "mag_maks"]
    return pd.DataFrame(hasil, columns=kolom).sort_values(["tanggal_wib", "zona"]).reset_index(drop=True)


def daily_counts(df: pd.DataFrame) -> pd.DataFrame:
    d = df.groupby(["tanggal_wib", "sumber_endpoint"]).size().rename("jumlah").reset_index()
    return d


def monthly_counts(df: pd.DataFrame) -> pd.DataFrame:
    """Jumlah gempa per bulan (teks 'YYYY-MM' agar urut benar di Power BI) + magnitudo maksimum."""
    b = df["waktu_wib"].dt.strftime("%Y-%m")
    return (df.groupby(b).agg(jumlah=("magnitudo", "size"), mag_maks=("magnitudo", "max"))
              .reset_index().rename(columns={"waktu_wib": "bulan"}))


# ---------- 5. Jalankan semua & ekspor ----------

def run(raw: pd.DataFrame, out_dir: str = ".") -> pd.DataFrame:
    df = flag_anomalies(add_features(clean(raw)))
    df.drop(columns=["event_time_utc"]).to_csv(f"{out_dir}/gempa_bersih.csv", index=False)
    zone_stats(df).to_csv(f"{out_dir}/statistik_zona.csv", index=False)
    daily_counts(df).to_csv(f"{out_dir}/jumlah_harian.csv", index=False)
    monthly_counts(df).to_csv(f"{out_dir}/jumlah_bulanan.csv", index=False)
    detect_spikes(df).to_csv(f"{out_dir}/lonjakan_harian.csv", index=False)
    return df


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "dataset_gempa_usgs.csv"
    out = sys.argv[2] if len(sys.argv) > 2 else "."
    result = run(load(src), out)
    print(f"{len(result)} baris bersih dari {src}")
    print(zone_stats(result).to_string(index=False))
    print(f"Anomali (IQR 1.5x): {int(result['anomali'].sum())} gempa; 10 magnitudo terbesar:")
    print(result[result["anomali"]].nlargest(10, "magnitudo")[["waktu_wib", "magnitudo", "kedalaman_km", "wilayah"]].to_string(index=False))
    lonjakan = detect_spikes(result)
    print(f"Lonjakan harian per zona: {len(lonjakan)} hari-zona; 10 terbesar:")
    print(lonjakan.nlargest(10, "jumlah").to_string(index=False))