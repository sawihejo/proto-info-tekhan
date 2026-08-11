"""Ambil berita dari GDELT Project API (agregator berita global, ada
geotagging otomatis per negara — cocok untuk filter cakupan negara pilot).

TODO (Opus): fungsi `ambil_dari_gdelt(negara: str, kata_kunci: list[str],
sejak: date) -> list[dict]`. Cek dokumentasi GDELT DOC API 2.0 untuk parameter
query yang benar (jangan asumsi dari ingatan lama — verifikasi ke docs resmi
seperti yang dilakukan untuk Gemini API kemarin, endpoint/parameter API sering
berubah).
"""
