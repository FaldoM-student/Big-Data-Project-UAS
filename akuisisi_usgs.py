import requests
import mysql.connector
from datetime import datetime, timezone
import pandas as pd

# 1. Konfigurasi Database
DB_CONFIG = {
    "host": "localhost",
    "port": 3307,
    "user": "root",
    "password": "",
    "database": "db_gempa_bmkg"
}

# 2. Konfigurasi API USGS
URL_USGS = "https://earthquake.usgs.gov/fdsnws/event/1/query"
BBOX = {"minlatitude": -11, "maxlatitude": 6,
        "minlongitude": 95, "maxlongitude": 141}  # Wilayah Indonesia
MIN_MAG = 4.0
TANGGAL_MULAI = datetime(2024, 1, 1)
TANGGAL_AKHIR = datetime.now(timezone.utc).replace(tzinfo=None)  # Otomatis sampai hari ini

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) ProyekKelompokUnsrat/1.0"
}


def buat_rentang(mulai, akhir, bulan=3):
    """Memecah periode jadi potongan 3 bulan (batas USGS 20.000 data/permintaan)."""
    cur = mulai
    while cur < akhir:
        m = cur.month - 1 + bulan
        nxt = datetime(cur.year + m // 12, m % 12 + 1, 1)
        yield cur, min(nxt, akhir)
        cur = nxt


def ambil_dan_simpan_data():
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        print("Berhasil terhubung ke database MySQL (Port 3307)...")
    except mysql.connector.Error as err:
        print(f"Gagal terhubung ke database: {err}")
        return

    # Kosongkan data lama BMKG agar dataset murni dari USGS (hapus baris ini jika ingin digabung)
    cursor.execute("DELETE FROM data_gempa WHERE sumber_endpoint != 'usgs'")
    conn.commit()

    sql_insert = """
    INSERT IGNORE INTO data_gempa
    (id_gempa, tanggal, jam, datetime_utc, latitude, longitude, magnitudo, kedalaman_km, wilayah, potensi, sumber_endpoint)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """

    total_baru = 0

    for awal, akhir in buat_rentang(TANGGAL_MULAI, TANGGAL_AKHIR):
        params = {
            "format": "geojson",
            "eventtype": "earthquake",
            "starttime": awal.strftime("%Y-%m-%d"),
            "endtime": akhir.strftime("%Y-%m-%d"),
            "minmagnitude": MIN_MAG,
            "orderby": "time",
            **BBOX,
        }
        try:
            response = requests.get(URL_USGS, params=params, headers=HEADERS, timeout=60)
            response.raise_for_status()
            fitur = response.json()["features"]
        except Exception as e:
            print(f"Gagal mengambil {awal:%Y-%m-%d} s/d {akhir:%Y-%m-%d}: {e}")
            continue

        if len(fitur) >= 20000:
            print("PERINGATAN: mencapai batas 20.000 data, perkecil rentang waktu!")

        baru_rentang = 0
        for f in fitur:
            p = f["properties"]
            lon, lat, kedalaman = f["geometry"]["coordinates"][:3]
            if p.get("mag") is None or kedalaman is None:
                continue

            dt = datetime.fromtimestamp(p["time"] / 1000, tz=timezone.utc)
            potensi = "Berpotensi tsunami" if p.get("tsunami") == 1 else "-"

            values = (
                f["id"],
                dt.strftime("%d %b %Y"),
                dt.strftime("%H:%M:%S UTC"),
                dt.strftime("%Y-%m-%d %H:%M:%S"),
                lat,
                lon,
                p["mag"],
                kedalaman,
                p.get("place"),
                potensi,
                "usgs",
            )
            cursor.execute(sql_insert, values)
            if cursor.rowcount > 0:
                baru_rentang += 1

        conn.commit()
        total_baru += baru_rentang
        print(f"{awal:%Y-%m-%d} s/d {akhir:%Y-%m-%d}: {len(fitur)} diterima, {baru_rentang} baru")

    print(f"\nSelesai! {total_baru} data gempa baru berhasil ditambahkan ke database.")

    # Ekspor khusus data USGS ke CSV
    df = pd.read_sql("SELECT * FROM data_gempa WHERE sumber_endpoint = 'usgs' ORDER BY datetime_utc DESC", conn)
    df.to_csv("dataset_gempa_usgs.csv", index=False)
    print(f"File 'dataset_gempa_usgs.csv' berhasil diperbarui (Total data tersimpan: {len(df)} baris).")

    cursor.close()
    conn.close()


if __name__ == "__main__":
    ambil_dan_simpan_data()