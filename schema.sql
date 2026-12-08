CREATE DATABASE IF NOT EXISTS db_gempa_usgs;
USE db_gempa_usgs;

CREATE TABLE `data_gempa` (
  `id_gempa` varchar(50) NOT NULL,
  `tanggal` varchar(30) DEFAULT NULL,
  `jam` varchar(30) DEFAULT NULL,
  `datetime_utc` datetime DEFAULT NULL,
  `latitude` float DEFAULT NULL,
  `longitude` float DEFAULT NULL,
  `magnitudo` float DEFAULT NULL,
  `kedalaman_km` float DEFAULT NULL,
  `wilayah` varchar(255) DEFAULT NULL,
  `potensi` varchar(255) DEFAULT NULL,
  `sumber_endpoint` varchar(50) DEFAULT NULL,
  `waktu_ambil` timestamp NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`id_gempa`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;