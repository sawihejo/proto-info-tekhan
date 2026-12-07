"""Sintesis laporan mingguan, panel monitoring, terpisah dari pipeline harian.

BEDA MENDASAR dengan pipeline.py: fungsi di sini menerima `ringkasan_inti`
yang SUDAH ADA per artikel (dan statistik top alutsista yang sudah dihitung
di backend), bukan teks mentah artikel. Beda dengan pipeline.py yang
memanggil model per artikel (~63 detik masing-masing), di sini panggilan AI
dihitung per minggu, bukan per artikel.

DUA TAHAP, bukan satu: `buat_laporan_matra()` mensintesis satu matra
sekaligus (dipanggil sekali per matra yang punya berita minggu itu, sampai
5x), lalu `buat_rollup_mingguan()` mensintesis simpulan KESELURUHAN dari
ringkasan-ringkasan matra itu (1x). Total sampai 6 panggilan/minggu, bukan
lagi 1 — tetap murah karena frekuensinya tetap mingguan, bukan per artikel;
lihat docstring `buat_rollup_mingguan()` untuk alasan pemisahannya (cakupan
sampel yang timpang pada pendekatan satu-panggilan sebelumnya).

Modul ini TIDAK tahu penyedia mana yang dipakai, sama seperti pipeline.py.
Bagian `_minta_json()`/`_ulang_sampai_wajar()` dipakai ulang dari sana supaya
perpindahan penyedia tidak perlu disentuh dua kali.
"""

from __future__ import annotations

from datetime import date

from . import config, prompts, validasi
from .pipeline import _minta_json, _ulang_sampai_wajar
from .penyedia import Penyedia, buat_penyedia
from .schema import (
    HasilFaktaTopik,
    HasilKelebihanKekurangan,
    HasilKesimpulanSaranTopik,
    HasilLaporanMingguan,
    HasilPerbandinganBenefit,
    HasilReklasifikasiLintasMatra,
)
from .usage import PelacakUsage


def buat_client_mingguan() -> Penyedia:
    """Penyedia untuk sintesis mingguan, dengan context window lebih lapang.

    TIDAK memakai pipeline.buat_client(): jendela bawaannya dipilih untuk
    satu artikel per panggilan, sedangkan di sini puluhan ringkasan dimuat
    sekaligus. Lihat config.OLLAMA_NUM_CTX_MINGGUAN.
    """
    if config.PENYEDIA == "gemini":
        return buat_penyedia("gemini", api_key=config.get_api_key())
    return buat_penyedia(
        config.PENYEDIA,
        host=config.OLLAMA_HOST,
        num_ctx=config.OLLAMA_NUM_CTX_MINGGUAN,
        think=config.OLLAMA_THINK,
    )


def _format_top_alutsista(top_alutsista: list[tuple[str, int]]) -> str:
    if not top_alutsista:
        return "(tidak ada alutsista yang terdeteksi minggu ini)"
    return "\n".join(f"- {nama}: {jumlah} berita" for nama, jumlah in top_alutsista)


def _format_ringkasan(ringkasan_list: list[str]) -> str:
    if not ringkasan_list:
        return "(tidak ada berita relevan minggu ini)"
    return "\n\n".join(f"{i}. {teks}" for i, teks in enumerate(ringkasan_list, start=1))


def _format_ringkasan_matra(hasil_matra: list[tuple[str, HasilLaporanMingguan]]) -> str:
    """Susun bagian "ringkasan per kategori" untuk prompt roll-up.

    Menerima daftar (label, hasil) sudah terurut, bukan dict: urutan label
    (MATRA_VALID + KATEGORI_TAMBAHAN_VALID) adalah pengetahuan
    backend/app/models.py, dan modul AI ini sengaja tidak mengimpor apa pun
    dari backend/ (lihat docstring modul). `label` bisa berisi nama matra
    ATAU nama kategori tambahan — fungsi ini agnostik terhadap keduanya.
    """
    if not hasil_matra:
        return "(tidak ada ringkasan kategori yang tersedia minggu ini)"
    return "\n\n".join(
        f"=== {label} ===\n{hasil.ringkasan}" for label, hasil in hasil_matra
    )


def buat_laporan_matra(
    label: str,
    ringkasan_list: list[str],
    top_alutsista: list[tuple[str, int]],
    periode_mulai: date,
    periode_selesai: date,
    client: Penyedia | None = None,
    pelacak: PelacakUsage | None = None,
) -> HasilLaporanMingguan:
    """Sintesis laporan mingguan untuk SATU kategori dari bahan yang sudah
    diringkas.

    Nama fungsi dipertahankan `buat_laporan_matra` walau parameternya `label`
    (bukan `matra`): dipanggil identik untuk 3 matra (darat/laut/udara) MAUPUN
    3 kategori tambahan (siber/lintas-matra/kebijakan-umum), lihat
    backend/crawler/laporan_mingguan.py::buat_laporan() — fungsi ini sendiri
    agnostik terhadap taksonomi (string label bebas), pemanggil yang
    menentukan artinya. `ringkasan_list` adalah
    `RingkasanBerita.ringkasan_inti` seluruh berita kategori ini dalam
    periode, `top_alutsista` hasil hitung frekuensi yang SUDAH dilakukan
    backend. Memakai SYSTEM_LAPORAN_MINGGUAN apa adanya (tugasnya identik
    dengan sintesis keseluruhan yang dulu, cuma lingkupnya satu kategori),
    TEMPLATE-nya yang beda karena perlu label.
    """
    client = client or buat_client_mingguan()

    prompt = prompts.TEMPLATE_LAPORAN_MATRA.format(
        label=label,
        periode_mulai=periode_mulai.isoformat(),
        periode_selesai=periode_selesai.isoformat(),
        jumlah_berita=len(ringkasan_list),
        daftar_top_alutsista=_format_top_alutsista(top_alutsista),
        daftar_ringkasan=_format_ringkasan(ringkasan_list),
    )

    # Dibungkus _ulang_sampai_wajar seperti tahap ekstraksi & ringkasan di
    # pipeline.py. Alasannya sama persis, dan terbukti nyata di laporan
    # mingguan pertama: bentuk Pydantic-nya sah tapi isinya mendaftar ulang
    # tiap berita alih-alih menyimpulkan pola. Kegagalan semacam itu bersifat
    # acak, jadi percobaan ulang polos memang penanganan yang tepat.
    return _ulang_sampai_wajar(
        lambda: _minta_json(
            client,
            model=config.MODEL_RINGKASAN,
            system_instruction=prompts.SYSTEM_LAPORAN_MINGGUAN,
            prompt=prompt,
            schema=HasilLaporanMingguan,
            temperature=config.TEMPERATURE_RINGKASAN,
            pelacak=pelacak,
            file_artikel=f"mingguan_{periode_mulai.isoformat()}_{label}",
            tahap="laporan_matra",
        ),
        periksa=validasi.periksa_laporan_mingguan,
        tahap="laporan matra",
        judul=f"kategori {label}, periode {periode_mulai.isoformat()}",
    )


def buat_rollup_mingguan(
    hasil_matra: list[tuple[str, HasilLaporanMingguan]],
    top_alutsista: list[tuple[str, int]],
    jumlah_berita: int,
    periode_mulai: date,
    periode_selesai: date,
    client: Penyedia | None = None,
    pelacak: PelacakUsage | None = None,
) -> HasilLaporanMingguan:
    """Sintesis simpulan KESELURUHAN dari ringkasan per matra yang sudah jadi.

    `hasil_matra` adalah keluaran `buat_laporan_matra()` untuk tiap matra
    yang berhasil disintesis minggu ini (matra nol berita atau gagal
    disintesis dilewatkan oleh pemanggil, tidak masuk daftar ini). Ini
    menggantikan pendekatan lama yang mensintesis keseluruhan langsung dari
    sampel ~21-25 artikel terbaru: pada data nyata 17-24 Agustus 2026,
    sampel itu hanya mencakup ~20% berita minggu itu. Roll-up dari ringkasan
    matra (yang masing-masing sudah mencakup sebagian besar beritanya
    sendiri) membawa cakupan efektif jauh lebih tinggi tanpa memperbesar
    prompt roll-up ini sendiri (5 ringkasan pendek, bukan puluhan artikel).
    """
    client = client or buat_client_mingguan()

    prompt = prompts.TEMPLATE_LAPORAN_MINGGUAN_ROLLUP.format(
        periode_mulai=periode_mulai.isoformat(),
        periode_selesai=periode_selesai.isoformat(),
        jumlah_berita=jumlah_berita,
        daftar_top_alutsista=_format_top_alutsista(top_alutsista),
        daftar_ringkasan_matra=_format_ringkasan_matra(hasil_matra),
    )

    return _ulang_sampai_wajar(
        lambda: _minta_json(
            client,
            model=config.MODEL_RINGKASAN,
            system_instruction=prompts.SYSTEM_LAPORAN_MINGGUAN_ROLLUP,
            prompt=prompt,
            schema=HasilLaporanMingguan,
            temperature=config.TEMPERATURE_RINGKASAN,
            pelacak=pelacak,
            file_artikel=f"mingguan_{periode_mulai.isoformat()}_rollup",
            tahap="laporan_rollup",
        ),
        periksa=validasi.periksa_laporan_mingguan,
        tahap="laporan mingguan roll-up",
        judul=f"periode {periode_mulai.isoformat()}",
    )


def reklasifikasi_lintas_matra(
    judul: str,
    alasan_klasifikasi: str,
    client: Penyedia | None = None,
    pelacak: PelacakUsage | None = None,
) -> HasilReklasifikasiLintasMatra:
    """Pilah SATU baris lama berkategori "lintas-matra" ke makna yang benar
    (lintas-matra genuin, atau kebijakan-umum) — lihat docstring
    HasilReklasifikasiLintasMatra untuk latar belakangnya.

    Bahannya HANYA judul + alasan klasifikasi asli yang sudah tersimpan,
    BUKAN teks berita utuh (baris ini sudah pernah diklasifikasi penuh),
    jadi memakai `buat_client()` biasa (pipeline.buat_client), bukan
    `buat_client_mingguan()` — konteksnya jauh lebih pendek dari sintesis
    mingguan, tidak perlu jendela context yang lebih lapang.
    """
    from .pipeline import buat_client

    client = client or buat_client()

    prompt = prompts.TEMPLATE_REKLASIFIKASI_LINTAS_MATRA.format(
        judul=judul, alasan_klasifikasi=alasan_klasifikasi
    )

    return _minta_json(
        client,
        model=config.MODEL_KLASIFIKASI,
        system_instruction=prompts.SYSTEM_REKLASIFIKASI_LINTAS_MATRA,
        prompt=prompt,
        schema=HasilReklasifikasiLintasMatra,
        temperature=config.TEMPERATURE_FAKTUAL,
        pelacak=pelacak,
        file_artikel=f"reklasifikasi_{judul[:40]}",
        tahap="reklasifikasi_lintas_matra",
    )


# ---------------------------------------------------------------------------
# Lampiran laporan mingguan format Nota Dinas ("Hasil Analisis Intelijen
# Teknologi Pertahanan"). Topik unggulan per matra sudah DIPILIH backend
# (crawler/laporan_mingguan.py::pilih_topik_matra(), murni query + skor,
# TANPA AI) -- modul ini hanya mengisi teksnya, empat panggilan kecil per
# topik, mengikuti alasan yang sama dengan pemisahan buat_laporan_matra():
# model 8B menghasilkan tulisan lebih baik dari tugas kecil bertahap
# daripada satu tugas besar sekaligus.
# ---------------------------------------------------------------------------


def _format_ringkasan_bersumber(butir: list[tuple[str, str]]) -> str:
    """`butir`: daftar (nama_media, ringkasan_inti)."""
    if not butir:
        return "(tidak ada ringkasan artikel untuk topik ini)"
    return "\n\n".join(
        f"{i}. [{media}] {teks}" for i, (media, teks) in enumerate(butir, start=1)
    )


def _format_daftar(butir: list[str]) -> str:
    if not butir:
        return "(tidak ada)"
    return "\n".join(f"- {b}" for b in butir)


def buat_fakta_topik(
    label: str,
    topik: str,
    ringkasan_bersumber: list[tuple[str, str]],
    client: Penyedia | None = None,
    pelacak: PelacakUsage | None = None,
) -> HasilFaktaTopik:
    """Tahap 1 lampiran: butir Fakta untuk satu topik unggulan matra `label`.

    `ringkasan_bersumber`: daftar (nama_media, ringkasan_inti) artikel topik
    ini -- backend yang memilih artikel mana (lihat pilih_topik_matra()).
    """
    client = client or buat_client_mingguan()
    prompt = prompts.TEMPLATE_LAMPIRAN_FAKTA.format(
        label=label,
        topik=topik,
        daftar_ringkasan_bersumber=_format_ringkasan_bersumber(ringkasan_bersumber),
    )
    return _ulang_sampai_wajar(
        lambda: _minta_json(
            client,
            model=config.MODEL_LAPORAN,
            system_instruction=prompts.SYSTEM_LAMPIRAN_FAKTA,
            prompt=prompt,
            schema=HasilFaktaTopik,
            temperature=config.TEMPERATURE_FAKTUAL,
            pelacak=pelacak,
            file_artikel=f"lampiran_{label}_fakta",
            tahap="lampiran_fakta",
        ),
        periksa=validasi.periksa_fakta_topik,
        tahap="lampiran fakta",
        judul=f"{label}: {topik}",
    )


def buat_kelebihan_kekurangan(
    label: str,
    topik: str,
    fakta: list[str],
    client: Penyedia | None = None,
    pelacak: PelacakUsage | None = None,
) -> HasilKelebihanKekurangan:
    """Tahap 2 lampiran: Kelebihan dan Kekurangan/Keterbatasan, dari fakta
    yang sudah disusun tahap 1."""
    client = client or buat_client_mingguan()
    prompt = prompts.TEMPLATE_LAMPIRAN_ANALISIS.format(
        label=label, topik=topik, daftar_fakta=_format_daftar(fakta)
    )
    return _ulang_sampai_wajar(
        lambda: _minta_json(
            client,
            model=config.MODEL_LAPORAN,
            system_instruction=prompts.SYSTEM_LAMPIRAN_ANALISIS,
            prompt=prompt,
            schema=HasilKelebihanKekurangan,
            temperature=config.TEMPERATURE_RINGKASAN,
            pelacak=pelacak,
            file_artikel=f"lampiran_{label}_analisis",
            tahap="lampiran_analisis",
        ),
        periksa=validasi.periksa_kelebihan_kekurangan,
        tahap="lampiran analisis",
        judul=f"{label}: {topik}",
    )


def buat_perbandingan_benefit(
    label: str,
    topik: str,
    fakta: list[str],
    referensi_teks: str,
    client: Penyedia | None = None,
    pelacak: PelacakUsage | None = None,
) -> HasilPerbandinganBenefit:
    """Tahap 3 lampiran: Perbandingan dengan alutsista Indonesia dan Benefit.

    `referensi_teks` sudah jadi teks siap pakai, DIBANGUN BACKEND (lihat
    backend/crawler/laporan_mingguan.py::cari_referensi_indonesia()) --
    modul AI ini sengaja tidak membaca database maupun berkas referensi
    sendiri, sama seperti modul ini sengaja tidak mengimpor apa pun dari
    backend/. Sumber utamanya berita Indonesia yang SUDAH kita kumpulkan,
    ditambah catatan manual opsional bila ada -- prompt dibatasi ketat ke
    teks ini, jangan menambah nama alutsista Indonesia dari luar itu.
    """
    client = client or buat_client_mingguan()
    prompt = prompts.TEMPLATE_LAMPIRAN_PERBANDINGAN.format(
        label=label,
        topik=topik,
        daftar_fakta=_format_daftar(fakta),
        daftar_referensi_indonesia=referensi_teks,
    )
    return _ulang_sampai_wajar(
        lambda: _minta_json(
            client,
            model=config.MODEL_LAPORAN,
            system_instruction=prompts.SYSTEM_LAMPIRAN_PERBANDINGAN,
            prompt=prompt,
            schema=HasilPerbandinganBenefit,
            temperature=config.TEMPERATURE_FAKTUAL,
            pelacak=pelacak,
            file_artikel=f"lampiran_{label}_perbandingan",
            tahap="lampiran_perbandingan",
        ),
        periksa=validasi.periksa_perbandingan_benefit,
        tahap="lampiran perbandingan",
        judul=f"{label}: {topik}",
    )


def buat_kesimpulan_saran_topik(
    label: str,
    topik: str,
    fakta: list[str],
    kelebihan: list[str],
    kekurangan: list[str],
    client: Penyedia | None = None,
    pelacak: PelacakUsage | None = None,
) -> HasilKesimpulanSaranTopik:
    """Tahap 4 lampiran: Kesimpulan (bagian E) dan Saran (bagian F) untuk
    satu topik. Dipanggil sekali per topik (sampai 3x/minggu); pemanggil
    menggabungkan hasil tiap topik jadi daftar E/F laporan penuh."""
    client = client or buat_client_mingguan()
    prompt = prompts.TEMPLATE_LAMPIRAN_KESIMPULAN.format(
        label=label,
        topik=topik,
        daftar_fakta=_format_daftar(fakta),
        daftar_kelebihan=_format_daftar(kelebihan),
        daftar_kekurangan=_format_daftar(kekurangan),
    )
    return _ulang_sampai_wajar(
        lambda: _minta_json(
            client,
            model=config.MODEL_LAPORAN,
            system_instruction=prompts.SYSTEM_LAMPIRAN_KESIMPULAN,
            prompt=prompt,
            schema=HasilKesimpulanSaranTopik,
            temperature=config.TEMPERATURE_RINGKASAN,
            pelacak=pelacak,
            file_artikel=f"lampiran_{label}_kesimpulan",
            tahap="lampiran_kesimpulan",
        ),
        periksa=validasi.periksa_kesimpulan_saran_topik,
        tahap="lampiran kesimpulan",
        judul=f"{label}: {topik}",
    )
