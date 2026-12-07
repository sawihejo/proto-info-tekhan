"""Penjaga topik: apakah entri ini soal pertahanan, atau berita umum biasa?

KENAPA MODUL INI ADA
Sampai Siklus 4 seluruh sumber crawler adalah media khusus pertahanan, jadi
pertanyaan "apakah ini berita pertahanan" tidak pernah perlu diajukan —
jawabannya selalu ya. Siklus 5 menambah dua sumber berita umum, dan asumsi
itu langsung runtuh. Tiga entri teratas feed CNN Indonesia saat diuji:
korban gempa NTT, penahanan pejabat pajak oleh KPK, dan modifikasi cuaca
Jakarta. Korea Herald: BTS, dan pendanaan studio gim.

Tanpa penjaga ini akibatnya berlipat, bukan sekadar berisik:

1. Filter negara justru MELOLOSKAN berita semacam itu. "Gempa NTT" jelas
   menyebut Indonesia, dan "indonesia"/"jakarta" memang kata kunci IDN.
   Penjaga negara tidak dirancang untuk menolaknya, dan tidak seharusnya.
2. Setiap entri yang lolos memicu satu unduhan halaman artikel lalu satu
   inferensi AI ~40 detik, yang berakhir sebagai 'dilewati'. Feed CNN
   Indonesia berisi 100 entri; sehari penuh pemrosesan untuk nol berita.

Karena itu penjaga dipasang SEBELUM pengambilan halaman, dan hanya untuk
sumber yang ditandai `berita_umum` di sumber_pilot.py. Media khusus
pertahanan tidak disaring di sini: di sana ongkos salah-buang lebih besar
daripada ongkos salah-terima, dan penilaian relevansi tetap dikerjakan AI
seperti biasa.

BATASNYA JELAS, DAN ITU DISENGAJA
Ini bukan penilai relevansi. Tugasnya hanya memisahkan "mungkin pertahanan"
dari "jelas bukan", memakai judul dan kutipan RSS — dua sinyal terpendek yang
tersedia sebelum halaman diunduh. Keputusan relevansi yang sesungguhnya tetap
milik klasifikasi AI di hilir.
"""

from __future__ import annotations

import re

# Kata kunci dwibahasa. Indonesia karena satu-satunya media Indonesia yang
# mengizinkan crawler ini berbahasa Indonesia; Inggris karena Korea Herald dan
# kemungkinan sumber umum berikutnya.
#
# Isinya sengaja condong ke ALUTSISTA DAN PENGADAAN, bukan ke keamanan secara
# umum. Kata seperti "keamanan", "perbatasan", atau "prajurit" sempat
# dipertimbangkan lalu dibuang: ketiganya lebih sering muncul di berita
# kriminal dan politik daripada di berita teknologi pertahanan, dan penjaga
# yang meloloskan keduanya sama saja dengan tidak ada penjaga.
KATA_TOPIK: tuple[str, ...] = (
    # --- lembaga & satuan
    #
    # "mabes" sempat masuk sendirian lalu DIBUANG setelah diukur: ia menyalakan
    # "Mabes Polri" pada berita penetapan tersangka, yang urusan kepolisian,
    # bukan pertahanan. Diganti "mabes tni" yang tidak bisa salah alamat.
    "tni", "kemhan", "kementerian pertahanan", "menteri pertahanan", "menhan",
    "panglima tni", "mabes tni",
    "angkatan darat", "angkatan laut", "angkatan udara", "kodam", "koarmada",
    "defence ministry", "defense ministry", "defence minister",
    "defense minister", "armed forces", "air force",
    "navy", "army", "military", "pentagon", "nato",
    # --- alutsista & platform
    "alutsista", "kapal perang", "kapal selam", "jet tempur", "pesawat tempur",
    "helikopter serang", "rudal", "peluru kendali", "radar", "drone",
    "artileri", "tank", "ranpur", "fregat", "korvet", "destroyer",
    "warship", "submarine", "fighter jet", "missile", "frigate", "corvette",
    "artillery", "howitzer", "uav", "unmanned", "aircraft carrier",
    "air defence", "air defense", "munition", "amunisi",
    # --- industri & pengadaan
    "industri pertahanan", "pindad", "pt pal", "ptdi", "dirgantara indonesia",
    "belanja pertahanan", "anggaran pertahanan", "pengadaan alutsista",
    "defence industry", "defense industry", "defence exports",
    "defense exports", "arms deal", "procurement", "defence budget",
    "defense budget", "defence contract", "defense contract",
    # --- kerja sama & latihan
    "latihan militer", "latihan bersama", "kerja sama pertahanan",
    "joint exercise", "military exercise", "defence cooperation",
    "defense cooperation", "defence pact", "arms transfer",
    # --- nuklir militer
    #
    # Dibatasi frasa lengkap, tidak sekadar "nuklir"/"nuclear": kata itu
    # sendirian lebih sering soal energi. Judul yang memicu penambahan ini
    # ("Why Gates' visit matters for Korea's SMR ambitions") justru contoh
    # yang HARUS tetap ditolak.
    "senjata nuklir", "nuclear weapon", "nuclear arsenal", "hulu ledak",
    "warhead",
    # --- siber & antariksa militer
    "perang siber", "keamanan siber", "cyber warfare", "cyber defence",
    "cyber defense", "satelit militer", "military satellite",
)

# Frasa yang MEMBATALKAN kecocokan, diperiksa lebih dulu.
#
# Perlu karena beberapa kata di atas bermakna ganda dalam bahasa Indonesia dan
# Inggris. "Drone" muncul di berita gawai konsumen, "navy" di "navy blue",
# "army" di "Salvation Army", dan "tank" di "tank air" — yang terakhir justru
# lumrah persis pada jenis berita yang paling ingin dibuang: bencana dan
# infrastruktur.
FRASA_BATAL: tuple[str, ...] = (
    "tank air", "tangki air", "navy blue", "salvation army", "army of fans",
    "drone kamera", "drone selfie", "fashion", "sepak bola", "e-sports",
    "girl group", "boy band",
    # Ditemukan 21 Agustus 2026: wajib militer idola K-pop adalah topik
    # reguler di media Korea Selatan (mis. Korea Herald), dan "military"
    # sendirian meloloskannya lewat "military enlistment". Bukan berita
    # pertahanan — tidak menyebut alutsista, satuan, atau operasi apa pun.
    "military enlistment", "military service", "enlists for military",
    "mandatory military",
)

# Kata dari KATA_TOPIK yang cukup pendek/umum sehingga harus dicocokkan
# sebagai kata utuh, bukan potongan. Tanpa ini "army" cocok di "armyworm",
# "navy" di "navygation" (salah eja yang nyata di judul), dan "tni" di "artni".
_PERLU_KATA_UTUH = frozenset(
    {"tni", "navy", "army", "military", "tank", "drone", "radar", "rudal",
     "uav", "nato", "missile", "munition", "warhead"}
)


def _ada(teks: str, kata: str) -> bool:
    if kata in _PERLU_KATA_UTUH:
        return re.search(rf"\b{re.escape(kata)}\b", teks) is not None
    return kata in teks


def pemicu_topik(judul: str, kutipan: str = "") -> list[str]:
    """Kata kunci pertahanan yang muncul. Kosong berarti tidak lolos."""
    teks = f"{judul}\n{kutipan}".lower()

    for batal in FRASA_BATAL:
        if batal in teks:
            teks = teks.replace(batal, " ")

    return [k for k in KATA_TOPIK if _ada(teks, k)]


def bertopik_pertahanan(judul: str, kutipan: str = "") -> bool:
    """Apakah entri ini layak diteruskan ke pengambilan halaman artikel?"""
    return bool(pemicu_topik(judul, kutipan))
