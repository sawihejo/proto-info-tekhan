"""Benchmark model: qwen3:4b dan qwen3:8b melawan model Ollama lain.

Mengukur empat hal pada artikel yang sama, memakai prompt, skema, dan
pemeriksaan kewarasan dari pipeline asli (AI/summarizer), jadi yang dibandingkan
benar-benar modelnya, bukan prompt yang berbeda:

1. Akurasi klasifikasi  : klasifikasi_operasi vs label acuan (baseline Gemini).
2. Kecepatan            : detik per tahap dan per artikel, setelah warm-up.
3. Kepatuhan skema      : persentase keluaran yang lolos skema Pydantic dan
                          pemeriksaan kewarasan pada PERCOBAAN PERTAMA
                          (tanpa percobaan ulang seperti di pipeline produksi).
4. Kualitas ringkasan   : skor rubrik (rubrik.md) oleh LLM-judge lokal.

Jalankan dari folder eval/:  python benchmark.py --help
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx
from pydantic import BaseModel, Field

EVAL_DIR = Path(__file__).resolve().parent
AI_DIR = EVAL_DIR.parent / "AI"
sys.path.insert(0, str(AI_DIR))

from summarizer import config, pipeline, prompts, validasi  # noqa: E402
from summarizer.penyedia import PenyediaOllama  # noqa: E402
from summarizer.schema import Fakta, HasilKlasifikasi, HasilRingkasan  # noqa: E402

MODEL_BAWAAN = ["qwen3:4b", "qwen3:8b", "llama3.1:8b", "gemma3:4b", "gemma3:12b"]
JUDGE_BAWAAN = "gemma3:12b"
LABEL_ACUAN = AI_DIR / "data" / "eval" / "hasil_evaluasi_baseline_gemini.csv"
INPUT_DIR = AI_DIR / "data" / "input"
HASIL_DIR = EVAL_DIR / "hasil"


class SkorJudge(BaseModel):
    """Skema keluaran LLM-judge, mengikuti AI/data/eval/rubrik.md."""

    akurasi_fakta: int = Field(ge=1, le=5, description="1-5, apakah semua klaim didukung sumber.")
    kelengkapan: int = Field(ge=1, le=5, description="1-5, apakah detail teknis penting masuk.")
    kejelasan_signifikansi: int = Field(
        ge=1, le=5, description="1-5, apakah dijelaskan kenapa berita ini penting."
    )
    atribusi_terjaga: bool = Field(
        description="True bila klaim pihak tertentu tetap ditulis sebagai klaim pihak itu."
    )
    catatan: str = Field(description="Satu kalimat alasan penilaian.")


SYSTEM_JUDGE = """Kamu penilai ringkasan berita pertahanan. Bandingkan ringkasan dengan \
teks sumber, lalu beri skor sesuai rubrik. Bersikap ketat: skor 5 hanya bila nyaris tanpa cacat.

Rubrik:
- akurasi_fakta (1-5): 5 = semua klaim didukung sumber; 4 = satu penyimpangan kecil; \
3 = 1-2 klaim dilebih-lebihkan; 2 = ada klaim tak didukung sumber atau atribusi hilang; \
1 = ada fakta dikarang atau salah total (angka, nama, tanggal).
- kelengkapan (1-5): 5 = semua detail teknis relevan tercakup; 3 = satu detail teknis \
penting terlewat; 1 = generik, nyaris tanpa detail teknis.
- kejelasan_signifikansi (1-5): 5 = signifikansi dijelaskan eksplisit dan masuk akal; \
3 = ada usaha tapi klise; 1 = hanya rangkaian fakta 5W1H.
- atribusi_terjaga (true/false): false bila pernyataan pihak tertentu ("menurut", "disebut") \
ditulis seolah fakta objektif.

Balas hanya dalam JSON sesuai skema."""

TEMPLATE_JUDGE = """Judul: {judul}

TEKS SUMBER:
{teks}

RINGKASAN YANG DINILAI:
{ringkasan}"""


def baca_artikel(path: Path) -> tuple[str, str]:
    baris = path.read_text(encoding="utf-8").strip().splitlines()
    return baris[0].strip(), "\n".join(baris[1:]).strip()


def muat_label_acuan() -> dict[str, str]:
    with LABEL_ACUAN.open(encoding="utf-8", newline="") as f:
        return {r["file"]: r["matra_ai"] for r in csv.DictReader(f) if r["matra_ai"]}


def panaskan(host: str, model: str) -> None:
    """Muat model ke memori sebelum diukur, supaya waktu muat bobot tidak
    masuk hitungan kecepatan artikel pertama."""
    httpx.post(
        f"{host}/api/generate",
        json={"model": model, "keep_alive": "30m"},
        timeout=600,
    ).raise_for_status()


def jalankan_artikel(client: PenyediaOllama, model: str, nama: str, judul: str, teks: str) -> dict:
    """Satu artikel, tiga tahap, percobaan pertama saja."""
    config.MODEL_KLASIFIKASI = model
    config.MODEL_RINGKASAN = model
    baris: dict = {"model": model, "file": nama, "judul": judul}

    def tahap(kunci: str, panggil, periksa):
        mulai = time.perf_counter()
        try:
            hasil = panggil()
            baris[f"{kunci}_skema_ok"] = True
            alasan = periksa(hasil) if periksa else None
            baris[f"{kunci}_wajar_ok"] = alasan is None
            baris[f"{kunci}_alasan_tolak"] = alasan or ""
            return hasil
        except Exception as exc:  # skema gagal, HTTP error, timeout
            baris[f"{kunci}_skema_ok"] = False
            baris[f"{kunci}_wajar_ok"] = False
            baris[f"{kunci}_alasan_tolak"] = str(exc).splitlines()[0][:200]
            return None
        finally:
            baris[f"{kunci}_detik"] = round(time.perf_counter() - mulai, 2)

    klas = tahap(
        "klasifikasi",
        lambda: pipeline._minta_json(
            client, model, prompts.SYSTEM_KLASIFIKASI,
            prompts.TEMPLATE_KLASIFIKASI.format(judul=judul, teks=teks),
            HasilKlasifikasi, config.TEMPERATURE_FAKTUAL,
        ),
        None,
    )
    baris["klasifikasi_operasi"] = klas.klasifikasi_operasi if klas else ""
    baris["relevan"] = klas.relevan if klas else ""
    baris["confidence"] = klas.confidence_score if klas else ""

    fakta = tahap(
        "fakta",
        lambda: pipeline._minta_json(
            client, model, prompts.SYSTEM_EKSTRAKSI,
            prompts.TEMPLATE_EKSTRAKSI.format(judul=judul, teks=teks),
            Fakta, config.TEMPERATURE_FAKTUAL,
        ),
        validasi.periksa_fakta,
    )

    ringkasan = None
    if fakta:
        ringkasan = tahap(
            "ringkasan",
            lambda: pipeline._minta_json(
                client, model, prompts.SYSTEM_RINGKASAN,
                prompts.TEMPLATE_RINGKASAN.format(judul=judul, teks=teks, **fakta.model_dump()),
                HasilRingkasan, config.TEMPERATURE_RINGKASAN,
            ),
            lambda h: validasi.periksa_ringkasan(h, judul, teks),
        )
    else:
        baris.update(ringkasan_skema_ok=False, ringkasan_wajar_ok=False,
                     ringkasan_alasan_tolak="dilewati: tahap fakta gagal", ringkasan_detik=0)

    baris["ringkasan_inti"] = ringkasan.ringkasan_inti if ringkasan else ""
    baris["total_detik"] = round(
        baris["klasifikasi_detik"] + baris["fakta_detik"] + baris["ringkasan_detik"], 2
    )
    return baris


def nilai_judge(client: PenyediaOllama, judge: str, baris: dict, teks: str) -> None:
    kolom = ("akurasi_fakta", "kelengkapan", "kejelasan_signifikansi", "atribusi_terjaga", "catatan_judge")
    if not baris["ringkasan_inti"]:
        baris.update({k: "" for k in kolom})
        return
    try:
        skor = pipeline._minta_json(
            client, judge, SYSTEM_JUDGE,
            TEMPLATE_JUDGE.format(judul=baris["judul"], teks=teks, ringkasan=baris["ringkasan_inti"]),
            SkorJudge, 0.0,
        )
        baris.update(
            akurasi_fakta=skor.akurasi_fakta, kelengkapan=skor.kelengkapan,
            kejelasan_signifikansi=skor.kejelasan_signifikansi,
            atribusi_terjaga="Y" if skor.atribusi_terjaga else "N",
            catatan_judge=skor.catatan,
        )
    except Exception as exc:
        baris.update({k: "" for k in kolom})
        baris["catatan_judge"] = f"judge gagal: {str(exc).splitlines()[0][:150]}"


def rata(nilai: list) -> float | None:
    angka = [float(n) for n in nilai if n != ""]
    return round(statistics.mean(angka), 2) if angka else None


def persen(benar: int, total: int) -> float | None:
    return round(100 * benar / total, 1) if total else None


def rangkum(baris_model: list[dict], acuan: dict[str, str]) -> dict:
    n = len(baris_model)
    berlabel = [b for b in baris_model if b["file"] in acuan]
    benar = sum(1 for b in berlabel if b["klasifikasi_operasi"] == acuan[b["file"]])
    return {
        "model": baris_model[0]["model"],
        "n_artikel": n,
        "akurasi_klasifikasi_%": persen(benar, len(berlabel)),
        "skema_ok_klasifikasi_%": persen(sum(b["klasifikasi_skema_ok"] for b in baris_model), n),
        "skema_ok_fakta_%": persen(sum(b["fakta_skema_ok"] for b in baris_model), n),
        "skema_ok_ringkasan_%": persen(sum(b["ringkasan_skema_ok"] for b in baris_model), n),
        "lolos_wajar_ringkasan_%": persen(sum(b["ringkasan_wajar_ok"] for b in baris_model), n),
        "detik_klasifikasi": rata([b["klasifikasi_detik"] for b in baris_model]),
        "detik_fakta": rata([b["fakta_detik"] for b in baris_model]),
        "detik_ringkasan": rata([b["ringkasan_detik"] for b in baris_model]),
        "detik_total_per_artikel": rata([b["total_detik"] for b in baris_model]),
        "skor_akurasi_fakta": rata([b["akurasi_fakta"] for b in baris_model]),
        "skor_kelengkapan": rata([b["kelengkapan"] for b in baris_model]),
        "skor_signifikansi": rata([b["kejelasan_signifikansi"] for b in baris_model]),
        "atribusi_terjaga_%": persen(
            sum(1 for b in baris_model if b["atribusi_terjaga"] == "Y"),
            sum(1 for b in baris_model if b["atribusi_terjaga"] in ("Y", "N")),
        ),
    }


def tulis_csv(path: Path, baris: list[dict]) -> None:
    kolom = list(dict.fromkeys(k for b in baris for k in b))
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=kolom)
        w.writeheader()
        w.writerows(baris)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models", nargs="+", default=MODEL_BAWAAN, help="model Ollama yang diuji")
    ap.add_argument("--judge", default=JUDGE_BAWAAN, help="model penilai ringkasan")
    ap.add_argument("--host", default=config.OLLAMA_HOST)
    ap.add_argument("--ulangi", type=int, default=1, help="berapa kali tiap artikel dijalankan (rata-rata kecepatan lebih stabil)")
    args = ap.parse_args()

    acuan = muat_label_acuan()
    artikel = sorted(p for p in INPUT_DIR.glob("*.txt") if p.name in acuan)
    if not artikel:
        print("Tidak ada artikel yang punya label acuan.", file=sys.stderr)
        return 1

    client = PenyediaOllama(host=args.host, num_ctx=config.OLLAMA_NUM_CTX, think=config.OLLAMA_THINK)
    terpasang = set(client.daftar_model())
    perlu = set(args.models) | {args.judge}
    kurang = sorted(m for m in perlu if m not in terpasang and f"{m}:latest" not in terpasang)
    if kurang:
        print("Model belum diunduh. Jalankan:", file=sys.stderr)
        for m in kurang:
            print(f"  ollama pull {m}", file=sys.stderr)
        return 1

    HASIL_DIR.mkdir(exist_ok=True)
    cap = datetime.now().strftime("%Y%m%d-%H%M%S")
    semua: list[dict] = []
    teks_per_file = {p.name: baca_artikel(p) for p in artikel}

    # Semua keluaran dihasilkan dulu, penilaian baru sesudahnya. Dengan begitu
    # model penilai tidak perlu bergantian dimuat di sela pengukuran kecepatan
    # (memuat ulang model memakan waktu dan bisa mengusir model yang diuji).
    for model in args.models:
        print(f"== {model}: warm-up", file=sys.stderr)
        panaskan(args.host, model)
        for p in artikel:
            judul, teks = teks_per_file[p.name]
            for ke in range(1, args.ulangi + 1):
                print(f"   {p.name} (ulangan {ke}/{args.ulangi})", file=sys.stderr)
                b = jalankan_artikel(client, model, p.name, judul, teks)
                b["ulangan"] = ke
                semua.append(b)

    print(f"== penilaian ringkasan oleh {args.judge}", file=sys.stderr)
    panaskan(args.host, args.judge)
    for b in semua:
        nilai_judge(client, args.judge, b, teks_per_file[b["file"]][1])

    ringkasan = [
        rangkum([b for b in semua if b["model"] == m], acuan) for m in args.models
    ]
    meta = {
        "waktu": cap, "judge": args.judge, "n_artikel": len(artikel),
        "artikel": [p.name for p in artikel], "label_acuan": str(LABEL_ACUAN.name),
        "num_ctx": config.OLLAMA_NUM_CTX, "think": config.OLLAMA_THINK,
    }
    tulis_csv(HASIL_DIR / f"detail_{cap}.csv", semua)
    tulis_csv(HASIL_DIR / f"ringkasan_{cap}.csv", ringkasan)
    (HASIL_DIR / f"mentah_{cap}.json").write_text(
        json.dumps({"meta": meta, "ringkasan": ringkasan, "detail": semua}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"\nSelesai. Hasil di {HASIL_DIR}", file=sys.stderr)
    for r in ringkasan:
        print(json.dumps(r, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
