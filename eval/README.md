# Benchmark model (eval/)

Membandingkan `qwen3:4b` (klasifikasi) dan `qwen3:8b` (ringkasan) dengan model
Ollama lain, memakai prompt, skema, dan validasi pipeline asli di `AI/summarizer`.
Folder ini terpisah: tidak mengubah apa pun di `AI/` maupun `backend/`.

## Menjalankan

```
ollama pull qwen3:4b qwen3:8b llama3.1:8b gemma3:4b gemma3:12b
cd eval
python benchmark.py
```

Opsi: `--models`, `--judge`, `--ulangi N` (ulang tiap artikel N kali agar rata-rata
kecepatan lebih stabil), `--host`. Python minimal punya `httpx`, `pydantic`,
`python-dotenv` (lihat `AI/requirements.txt`).

Keluaran di `eval/hasil/`:
- `ringkasan_<waktu>.csv`  : satu baris per model, untuk tabel laporan.
- `detail_<waktu>.csv`     : satu baris per model x artikel, termasuk alasan penolakan.
- `mentah_<waktu>.json`    : semuanya beserta metadata (judge, artikel, num_ctx).

## Metrik

| Metrik | Cara ukur |
|---|---|
| Akurasi klasifikasi | `klasifikasi_operasi` dibanding label acuan |
| Kecepatan | detik per tahap dan total per artikel, setelah warm-up model |
| Kepatuhan skema | % keluaran lolos skema Pydantic dan pemeriksaan kewarasan pada percobaan pertama (tanpa retry) |
| Kualitas ringkasan | skor rubrik `AI/data/eval/rubrik.md` oleh LLM-judge |

## Keterbatasan (cantumkan di laporan)

- **Label acuan bukan label manusia.** Diambil dari kolom `matra_ai` baseline Gemini
  (`hasil_evaluasi_baseline_gemini.csv`). Angka akurasi berarti "kesesuaian dengan
  Gemini", bukan kebenaran mutlak.
- **Sampel kecil.** Hanya artikel yang punya label acuan (5 dari 6 berkas di
  `AI/data/input`). Selisih beberapa poin persen tidak bermakna secara statistik.
- **Judge juga model lokal.** Default `gemma3:12b`, yang ikut diuji, sehingga bisa
  condong menilai tinggi keluarannya sendiri. Skor ringkasan paling andal dibaca
  sebagai urutan kasar, bukan angka absolut. Ganti dengan `--judge`, atau cocokkan
  sebagian dengan penilaian manual.
- **Kecepatan bergantung perangkat keras.** Sebutkan GPU/RAM mesin pengujian.
- **Percobaan pertama saja.** Produksi memakai hingga 3 percobaan, jadi kepatuhan
  efektif di produksi lebih tinggi daripada angka di sini.
- `OLLAMA_THINK` mengikuti `AI/.env` (default mati, sama seperti produksi).
