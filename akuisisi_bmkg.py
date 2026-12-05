import requests
import mysql.connector
from datetime import datetime
import pandas as pd

# 1. Konfigurasi Database MySQL / MariaDB (Sudah disesuaikan ke Port 3307)
DB_CONFIG = {
    "host": "localhost",
    "port": 3307,
    "user": "root",
    "password": "",
    "database": "db_gempa_bmkg"
}

# 2. Daftar Endpoint API Terbuka BMKG
ENDPOINTS = {
    "gempaterkini": "https://data.bmkg.go.id/DataMKG/TEWS/gempaterkini.json",
    "gempadirasakan": "https://data.bmkg.go.id/DataMKG/TEWS/gempadirasakan.json",
    "autogempa": "https://data.bmkg.go.id/DataMKG/TEWS/autogempa.json"
}

# Header User-Agent agar request tidak diblokir server BMKG
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) ProyekKelompokUnsrat/1.0"
}

def bersihkan_koordinat(lintang_str, bujur_str):
    """Mengubah format '1.25 LU' atau '2.50 LS' menjadi angka float (-2.50)."""
    lat = float(lintang_str.split()[0])
    if "LS" in lintang_str:
        lat = -lat
        
    lon = float(bujur_str.split()[0])
    if "BB" in bujur_str:
        lon = -lon
        
    return lat, lon

def bersihkan_kedalaman(kedalaman_str):
    """Mengubah teks '10 km' menjadi angka float 10.0."""
    return float(kedalaman_str.lower().replace("km", "").strip())

def ambil_dan_simpan_data():
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        print("Berhasil terhubung ke database MySQL (Port 3307)...")
    except mysql.connector.Error as err:
        print(f"Gagal terhubung ke database: {err}")
        return

    sql_insert = """
    INSERT IGNORE INTO data_gempa 
    (id_gempa, tanggal, jam, datetime_utc, latitude, longitude, magnitudo, kedalaman_km, wilayah, potensi, sumber_endpoint)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """

    total_baru = 0

    for nama_endpoint, url in ENDPOINTS.items():
        print(f"\nMengambil data dari: {nama_endpoint}...")
        response = requests.get(url, headers=HEADERS, timeout=10)
        
        if response.status_code != 200:
            print(f"Gagal mengambil data {nama_endpoint}. Status code: {response.status_code}")
            continue

        data_json = response.json()
        
        if nama_endpoint == "autogempa":
            daftar_gempa = [data_json["Infogempa"]["gempa"]]
        else:
            daftar_gempa = data_json["Infogempa"]["gempa"]

        for g in daftar_gempa:
            dt_raw = g.get("DateTime", "")
            id_gempa = f"{dt_raw}_{g.get('Magnitude')}"
            
            try:
                dt_obj = datetime.fromisoformat(dt_raw)
                dt_mysql = dt_obj.strftime("%Y-%m-%d %H:%M:%S")
            except ValueError:
                dt_mysql = None

            lat, lon = bersihkan_koordinat(g.get("Lintang", "0 LU"), g.get("Bujur", "0 BT"))
            kedalaman = bersihkan_kedalaman(g.get("Kedalaman", "0 km"))
            magnitudo = float(g.get("Magnitude", 0))
            potensi = g.get("Potensi", g.get("Dirasakan", "-"))

            values = (
                id_gempa,
                g.get("Tanggal"),
                g.get("Jam"),
                dt_mysql,
                lat,
                lon,
                magnitudo,
                kedalaman,
                g.get("Wilayah"),
                potensi,
                nama_endpoint
            )

            cursor.execute(sql_insert, values)
            if cursor.rowcount > 0:
                total_baru += 1

    conn.commit()
    print(f"\nSelesai! {total_baru} data gempa baru berhasil ditambahkan ke database.")

    # Otomatis ekspor seluruh isi database ke CSV
    df = pd.read_sql("SELECT * FROM data_gempa ORDER BY datetime_utc DESC", conn)
    df.to_csv("dataset_gempa_bmkg.csv", index=False)
    print(f"File 'dataset_gempa_bmkg.csv' berhasil diperbarui (Total data tersimpan: {len(df)} baris).")

    cursor.close()
    conn.close()

if __name__ == "__main__":
    ambil_dan_simpan_data()