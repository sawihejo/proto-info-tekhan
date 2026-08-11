"""Skema Pydantic untuk request/response API (BUKAN untuk dikirim ke Gemini —
itu urusan AI/summarizer/schema.py). Dua skema ini sengaja dipisah walau
sebagian field mirip, karena tujuannya beda: yang ini kontrak API publik,
yang di AI/ kontrak dengan LLM.

TODO (Opus): buat skema response untuk endpoint berita (join Berita +
RingkasanBerita + Klasifikasi + daftar entitas), skema list ringkas untuk
peta/heatmap, dan skema request form input manual admin (bagian 8 brief).
"""
