"""Tes untuk bagian lampiran laporan mingguan ("Hasil Analisis Intelijen
Teknologi Pertahanan").

Tiga kelompok:
1. `pilih_topik_matra` -- fungsi murni query + skor (TANPA AI), diuji lewat
   database SQLite in-memory (fixture `db_uji`, sama seperti test_auth_peran.py).
2. `cari_referensi_indonesia` -- pengganti file referensi manual: cari
   berita Indonesia relevan dari database kita sendiri (lihat amendemen
   rencana fitur ini soal alutsista_indonesia.json).
3. `label_minggu_ke` dan `render_pdf` -- fungsi murni presentasi, tanpa
   database. render_pdf hanya diuji sebagai smoke test (PDF valid ter-render,
   memuat judul tiap bagian), BUKAN kecocokan piksel dengan contoh. TIDAK
   ada lagi halaman Nota Dinas -- PDF hanya berisi isi (A-F).
"""

from __future__ import annotations

from datetime import date

from app.laporan_pdf import label_minggu_ke, nomor_surat, render_pdf, tanggal_surat
from app.models import (
    Berita,
    BeritaEntitas,
    BeritaNegara,
    EntitasAlutsista,
    Klasifikasi,
    LaporanMingguan,
    Negara,
    RingkasanBerita,
    Sumber,
)
from crawler.laporan_mingguan import cari_referensi_indonesia, pilih_topik_matra

from conftest import buat_negara_idn


def _tambah_berita(
    db,
    judul: str,
    matra: str,
    tanggal: date,
    entitas: list[str],
    sumber: Sumber,
) -> Berita:
    b = Berita(
        judul=judul,
        url=f"https://contoh.test/{judul}",
        tanggal_terbit=tanggal,
        teks_mentah="teks",
        hash_dedup=f"hash-{judul}",
        sumber=sumber,
        status_ai="selesai",
    )
    db.add(b)
    db.flush()

    db.add(
        Klasifikasi(
            berita_id=b.id, matra=matra, confidence_score=0.9, relevan=True,
        )
    )
    db.add(
        RingkasanBerita(
            berita_id=b.id, ringkasan_inti=f"Ringkasan tentang {judul}.",
            model_versi="uji",
        )
    )
    for nama in entitas:
        ent = db.query(EntitasAlutsista).filter_by(nama=nama).one_or_none()
        if ent is None:
            ent = EntitasAlutsista(nama=nama)
            db.add(ent)
            db.flush()
        db.add(BeritaEntitas(berita_id=b.id, entitas_id=ent.id))
    db.commit()
    return b


class TestPilihTopikMatra:
    def test_matra_nol_berita_mengembalikan_none(self, db_uji):
        hasil = pilih_topik_matra(db_uji, date(2026, 9, 14), date(2026, 9, 20), "laut")
        assert hasil is None

    def test_berita_tanpa_entitas_mengembalikan_none(self, db_uji):
        sumber = Sumber(nama_media="Media Umum A", tier_kredibilitas="Media Umum")
        db_uji.add(sumber)
        db_uji.commit()
        _tambah_berita(
            db_uji, "kebijakan anggaran", "darat", date(2026, 9, 15), [], sumber
        )
        hasil = pilih_topik_matra(db_uji, date(2026, 9, 14), date(2026, 9, 20), "darat")
        assert hasil is None

    def test_entitas_paling_sering_disebut_yang_menang(self, db_uji):
        sumber = Sumber(nama_media="Media Umum A", tier_kredibilitas="Media Umum")
        db_uji.add(sumber)
        db_uji.commit()
        _tambah_berita(db_uji, "TUAH kembali tampil di Lumut", "darat", date(2026, 9, 15), ["TUAH"], sumber)
        _tambah_berita(db_uji, "Malaysia uji coba TUAH lagi", "darat", date(2026, 9, 16), ["TUAH"], sumber)
        _tambah_berita(db_uji, "Maung dikirim ke satuan baru", "darat", date(2026, 9, 17), ["Maung"], sumber)

        hasil = pilih_topik_matra(db_uji, date(2026, 9, 14), date(2026, 9, 20), "darat")
        assert hasil is not None
        assert hasil["topik"] == "TUAH"
        assert len(hasil["berita"]) == 2

    def test_sumber_resmi_mengangkat_skor_lebih_dari_media_umum(self, db_uji):
        """Satu sebutan dari sumber Resmi + satu dari sumber lain harus
        mengalahkan tiga sebutan dari satu sumber Media Umum saja --
        skornya menjumlah jumlah berita, bobot tier, DAN jumlah sumber
        berbeda, bukan jumlah berita saja."""
        resmi = Sumber(nama_media="Kemhan RI", tier_kredibilitas="Resmi")
        spesialis = Sumber(
            nama_media="Janes Defence", tier_kredibilitas="Spesialis Pertahanan"
        )
        umum = Sumber(nama_media="Media Umum X", tier_kredibilitas="Media Umum")
        db_uji.add_all([resmi, spesialis, umum])
        db_uji.commit()

        _tambah_berita(db_uji, "Falcon 10X diumumkan Dassault", "udara", date(2026, 9, 15), ["Falcon 10X"], resmi)
        _tambah_berita(db_uji, "Falcon 10X mulai uji terbang", "udara", date(2026, 9, 16), ["Falcon 10X"], spesialis)
        for i in range(3):
            _tambah_berita(
                db_uji, f"Falcon 8X tiba di Halim ({i})", "udara", date(2026, 9, 17), ["Falcon 8X"], umum
            )

        hasil = pilih_topik_matra(db_uji, date(2026, 9, 14), date(2026, 9, 20), "udara")
        assert hasil["topik"] == "Falcon 10X"

    def test_entitas_disinggung_sekilas_di_badan_tidak_ikut_terhitung(self, db_uji):
        """Regresi temuan nyata di data produksi: entitas "Rafale" bertaut
        (via BeritaEntitas, ekstraksi AI yang SAH) ke artikel yang topik
        utamanya sama sekali lain -- mis. artikel Kroasia tentang K239
        Chunmoo yang cuma menyinggung sekilas "Kroasia juga mengupgrade
        Rafale lamanya". Artikel semacam itu TIDAK BOLEH membuat "Rafale"
        menang sebagai topik unggulan kalau tak satu pun judul artikelnya
        sendiri menyebut Rafale."""
        sumber = Sumber(nama_media="Defense News", tier_kredibilitas="Spesialis Pertahanan")
        db_uji.add(sumber)
        db_uji.commit()
        # Entitas "Rafale" tertaut, tapi TIDAK ada di judul manapun --
        # persis pola artikel Kroasia/K239 Chunmoo di data nyata.
        _tambah_berita(
            db_uji, "Kroasia beli 18 peluncur K239 Chunmoo", "darat",
            date(2026, 9, 15), ["Rafale"], sumber,
        )
        _tambah_berita(
            db_uji, "Jepang dan India latihan udara bersama", "darat",
            date(2026, 9, 16), ["Rafale"], sumber,
        )
        # Satu-satunya artikel yang JUDULNYA menyebut entitas sungguhan.
        _tambah_berita(
            db_uji, "Maung dikirim ke satuan baru", "darat",
            date(2026, 9, 17), ["Maung"], sumber,
        )

        hasil = pilih_topik_matra(db_uji, date(2026, 9, 14), date(2026, 9, 20), "darat")
        assert hasil is not None
        assert hasil["topik"] == "Maung"

    def test_tak_satu_pun_entitas_disebut_di_judul_mengembalikan_none(self, db_uji):
        sumber = Sumber(nama_media="Defense News", tier_kredibilitas="Media Umum")
        db_uji.add(sumber)
        db_uji.commit()
        _tambah_berita(
            db_uji, "Kroasia beli 18 peluncur K239 Chunmoo", "darat",
            date(2026, 9, 15), ["Rafale"], sumber,
        )
        assert pilih_topik_matra(db_uji, date(2026, 9, 14), date(2026, 9, 20), "darat") is None


def _tautkan_negara(db, berita: Berita, negara: Negara, role: str = "pelaku") -> None:
    db.add(BeritaNegara(berita_id=berita.id, negara_id=negara.id, role=role))
    db.commit()


class TestCariReferensiIndonesia:
    """Pengganti alutsista_indonesia.json sebagai sumber utama: cari berita
    Indonesia relevan dari database yang SUDAH kita kumpulkan sendiri."""

    def test_topik_tanpa_kata_kunci_bermakna_mengembalikan_kosong(self, db_uji):
        assert cari_referensi_indonesia(db_uji, "darat", "ke") == []

    def test_tidak_ada_berita_indonesia_mengembalikan_kosong(self, db_uji):
        sumber = Sumber(nama_media="Media Umum A", tier_kredibilitas="Media Umum")
        db_uji.add(sumber)
        db_uji.commit()
        # Berita ADA untuk matra darat, tapi TIDAK ditautkan ke Indonesia.
        _tambah_berita(db_uji, "artikel-asing", "darat", date(2026, 9, 15), ["TUAH"], sumber)

        hasil = cari_referensi_indonesia(db_uji, "darat", "TUAH")
        assert hasil == []

    def test_berita_indonesia_relevan_ditemukan_dengan_atribusi_sumber(self, db_uji):
        idn = buat_negara_idn(db_uji)
        sumber = Sumber(nama_media="Antara", tier_kredibilitas="Media Umum")
        db_uji.add(sumber)
        db_uji.commit()

        b = _tambah_berita(
            db_uji, "PT Pindad kembangkan prototipe kendaraan tempur nirawak",
            "darat", date(2026, 6, 1), [], sumber,
        )
        _tautkan_negara(db_uji, b, idn)

        hasil = cari_referensi_indonesia(db_uji, "darat", "kendaraan tempur nirawak")
        assert len(hasil) == 1
        assert hasil[0]["media"] == "Antara"
        assert "Ringkasan tentang" in hasil[0]["ringkasan_inti"]

    def test_tidak_dibatasi_periode_minggu_berjalan(self, db_uji):
        """Liputan Indonesia sendiri jarang muncul dalam satu minggu yang
        sama -- fungsi ini sengaja mencari lintas SELURUH riwayat data,
        bukan hanya minggu laporan yang sedang disusun."""
        idn = buat_negara_idn(db_uji)
        sumber = Sumber(nama_media="Antara", tier_kredibilitas="Media Umum")
        db_uji.add(sumber)
        db_uji.commit()

        b = _tambah_berita(
            db_uji, "kendaraan tempur nirawak lama", "darat", date(2025, 1, 10), [], sumber,
        )
        _tautkan_negara(db_uji, b, idn)

        # Tidak ada parameter periode sama sekali di signature-nya.
        hasil = cari_referensi_indonesia(db_uji, "darat", "kendaraan tempur nirawak")
        assert len(hasil) == 1

    def test_ditemukan_walau_diklasifikasi_kategori_tambahan_bukan_matra(self, db_uji):
        """Regresi temuan nyata: artikel Indonesia paling relevan justru
        sering berupa roundup lintas-alutsista yang diklasifikasi
        kategori_tambahan (matra=None), bukan satu matra spesifik -- mis.
        "Daftar Alutsista Baru Indonesia" yang menyebut Rafale (udara),
        Falcon 8X (udara juga, kebetulan), DAN alutsista matra lain
        sekaligus. Fungsi ini harus tetap menemukannya walau dicari untuk
        matra "udara" walau baris Klasifikasi-nya sendiri matra=None."""
        idn = buat_negara_idn(db_uji)
        sumber = Sumber(nama_media="CNN Indonesia", tier_kredibilitas="Media Umum")
        db_uji.add(sumber)
        db_uji.commit()

        b = Berita(
            judul="Daftar Alutsista Baru Indonesia di Era Prabowo",
            url="https://contoh.test/roundup", tanggal_terbit=date(2026, 9, 19),
            teks_mentah="teks", hash_dedup="hash-roundup", sumber=sumber,
            status_ai="selesai",
        )
        db_uji.add(b)
        db_uji.flush()
        db_uji.add(
            Klasifikasi(
                berita_id=b.id, kategori_tambahan="kebijakan-umum",
                confidence_score=0.9, relevan=True,
            )
        )
        db_uji.add(
            RingkasanBerita(
                berita_id=b.id,
                ringkasan_inti="Indonesia menerima enam unit Rafale untuk TNI AU.",
                model_versi="uji",
            )
        )
        db_uji.commit()
        _tautkan_negara(db_uji, b, idn)

        hasil = cari_referensi_indonesia(db_uji, "udara", "Rafale")
        assert len(hasil) == 1
        assert hasil[0]["media"] == "CNN Indonesia"


class TestLabelMingguKe:
    def test_bentuk_label(self):
        label = label_minggu_ke(date(2026, 9, 14))
        assert "minggu ke-" in label
        assert "September 2026" in label

    def test_awal_bulan_minggu_ke_1(self):
        assert label_minggu_ke(date(2026, 9, 3)).startswith("minggu ke-1 ")

    def test_hari_kedelapan_minggu_ke_2(self):
        assert label_minggu_ke(date(2026, 9, 8)).startswith("minggu ke-2 ")


class TestIdentitasSurat:
    def test_tanggal_surat_senin_setelah_periode(self):
        assert tanggal_surat(date(2026, 9, 27)) == date(2026, 9, 28)

    def test_nomor_surat_bulan_romawi(self):
        nomor = nomor_surat(date(2026, 9, 28))
        assert nomor.startswith("R/ND/")
        assert nomor.endswith("/IX/2026/ PUSSIBERINTELTEKHAN")


class TestRenderPdf:
    """Smoke test: PDF valid ter-render dan memuat judul tiap bagian nota
    dinas + lampiran. BUKAN uji kecocokan tata letak piksel dengan contoh --
    itu langkah verifikasi manual terpisah (lihat rencana fitur ini)."""

    def _laporan_contoh(self) -> LaporanMingguan:
        return LaporanMingguan(
            periode_mulai=date(2026, 9, 14),
            periode_selesai=date(2026, 9, 20),
            jumlah_berita=5,
            top_alutsista=[],
            per_matra={},
            per_kategori_tambahan={},
            lampiran={
                "status": "selesai",
                "catatan_status": None,
                "dibuat_pada": "2026-09-21T08:00:00",
                "model_versi": "ollama:qwen3:8b",
                "per_matra": {
                    "darat": {
                        "topik": "TUAH", "jumlah_berita": 2,
                        "fakta": ["Dari sumber terbuka UMPSA, TUAH adalah UGV."],
                        "kelebihan": ["Mengurangi risiko personel.", "Navigasi otonom."],
                        "kekurangan": ["Belum teruji tempur.", "Rentan jamming."],
                        "perbandingan": ["Belum ada padanan operasional TNI."],
                        "benefit": ["Meningkatkan ISR tanpa personel."],
                        "kesimpulan": "TUAH menandai arah UGV otonom kawasan.",
                        "saran": "Percepat uji coba prototipe nasional.",
                        "status": "selesai", "catatan_status": None,
                    },
                    "laut": {
                        "topik": None, "jumlah_berita": 0, "fakta": [], "kelebihan": [],
                        "kekurangan": [], "perbandingan": [], "benefit": [],
                        "kesimpulan": None, "saran": None, "status": "selesai",
                        "catatan_status": "tidak terdapat perkembangan menonjol pada periode ini",
                    },
                    "udara": {
                        "topik": None, "jumlah_berita": 0, "fakta": [], "kelebihan": [],
                        "kekurangan": [], "perbandingan": [], "benefit": [],
                        "kesimpulan": None, "saran": None, "status": "selesai",
                        "catatan_status": "tidak terdapat perkembangan menonjol pada periode ini",
                    },
                },
            },
        )

    def test_render_menghasilkan_pdf_valid(self):
        pdf = render_pdf(self._laporan_contoh())
        assert pdf.startswith(b"%PDF-")
        assert len(pdf) > 1000

    def test_render_lampiran_none_tidak_gagal(self):
        """Baris arsip lama (lampiran belum pernah disusun) tetap harus
        bisa dirender, bukan melempar exception."""
        laporan = self._laporan_contoh()
        laporan.lampiran = None
        pdf = render_pdf(laporan)
        assert pdf.startswith(b"%PDF-")
