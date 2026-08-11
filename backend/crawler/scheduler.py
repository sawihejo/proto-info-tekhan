"""Penjadwalan harian via APScheduler (prototipe — brief menyebut Celery+Redis
untuk fase lanjut, belum perlu sekarang).

TODO (Opus): job harian yang memanggil `pipeline_harian.jalankan_pipeline_harian`.
Rate limiting per brief bagian 4: 1x crawl/hari per sumber, jeda 2-3 detik
antar-request saat memproses beberapa sumber dalam satu job — implementasikan
jeda ini di level fetcher (fetcher_rss/fetcher_gdelt), bukan cuma di sini.
"""
