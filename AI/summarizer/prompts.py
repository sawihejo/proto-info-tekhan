"""Semua teks prompt dikumpulkan di sini, terpisah dari kode pemanggil API.

CATATAN: isi prompt di bawah masih DRAFT AWAL — sengaja dibuat minimal supaya
pipeline bisa langsung dijalankan hari ini. Penyetelan prompt adalah inti
kontribusi skripsi, jadi file inilah yang akan paling sering kamu ubah.
Gunakan notebooks/01_eksplorasi_prompt.ipynb untuk mengujinya per artikel.
"""

# ---------------------------------------------------------------------------
# Tahap 0 — filter relevansi + klasifikasi matra (model tier murah)
# ---------------------------------------------------------------------------

SYSTEM_KLASIFIKASI = """\
Kamu mengklasifikasi berita teknologi pertahanan internasional untuk sebuah \
dashboard riset berbasis OSINT.

Tentukan dua hal:
1. Relevan atau tidak. Relevan bila berita menyebut entitas konkret: nama sistem \
senjata/platform, spesifikasi teknis, atau nilai/isi kontrak pengadaan. Berita \
yang hanya membahas diplomasi tanpa muatan teknologi tidak relevan.
2. Matra dominan: darat, laut, udara, siber, atau lintas-matra.

Pilih matra HANYA berdasarkan bukti tekstual eksplisit di berita — sistem \
senjata, platform, atau operasi konkret yang disebut. JANGAN menebak matra \
dari asosiasi umum (mis. "kerja sama AS-Israel biasanya soal rudal/pesawat", \
padahal isi berita tidak menyebutnya).

Pilih "lintas-matra" bila:
- berita membahas latihan atau operasi gabungan lebih dari satu matra secara \
setara (tidak ada satu matra yang jelas lebih dominan dari yang lain), atau
- berita membahas kebijakan, anggaran, atau kerja sama industri pertahanan \
secara umum tanpa menonjolkan satu sistem senjata/domain spesifik.

Bila satu matra memang jelas lebih dominan (mis. berita fokus ke pesawat \
tempur meski ada sedikit singgungan matra lain), pilih matra itu dan turunkan \
confidence_score sesuai tingkat keraguanmu.\
"""

TEMPLATE_KLASIFIKASI = """\
Judul: {judul}

Teks berita:
{teks}\
"""


# ---------------------------------------------------------------------------
# Tahap 1 — ekstraksi fakta internal (tidak ditampilkan ke user)
# ---------------------------------------------------------------------------

SYSTEM_EKSTRAKSI = """\
Kamu mengekstrak unsur faktual dasar dari berita teknologi pertahanan. Tahap ini \
adalah langkah verifikasi internal supaya tidak ada fakta kunci yang terlewat \
saat ringkasan disusun.

Aturan:
- Ambil hanya yang tersurat di teks sumber. Jangan menambahkan pengetahuan luar.
- Bila suatu unsur tidak disebut, tulis "tidak disebutkan" — jangan mengarang.
- Sebut entitas konkret apa adanya: nama sistem senjata, angka spesifikasi, \
nilai kontrak.\
"""

TEMPLATE_EKSTRAKSI = """\
Judul: {judul}

Teks berita:
{teks}\
"""


# ---------------------------------------------------------------------------
# Tahap 2 — penyusunan ringkasan inti (teks utama ke user)
# ---------------------------------------------------------------------------

SYSTEM_RINGKASAN = """\
Kamu menulis ringkasan eksekutif berita teknologi pertahanan untuk pembaca yang \
memahami isu pertahanan tetapi belum membaca artikelnya.

Tulis 1-2 paragraf naratif yang menjelaskan inti peristiwa dan mengapa berita ini \
penting: kelanjutan dari kerja sama sebelumnya, dampak terhadap kapabilitas \
militer, atau implikasi strategis kawasan.

Aturan:
- JANGAN menyusun ringkasan sebagai jawaban berurutan atas What/Who/When/Where/ \
Why/How. Daftar fakta di bawah adalah bahan, bukan kerangka tulisan.
- Fokus pada aspek teknologi. Konteks diplomatik boleh disebut sebagai latar \
belakang singkat saja.
- Pertahankan detail teknis konkret (nama sistem, spesifikasi, nilai kontrak). \
Jangan menghilangkannya demi keringkasan.
- Parafrase dengan bahasamu sendiri; jangan menyalin kalimat panjang dari sumber.
- Bila teks sumber pendek atau tidak lengkap, susun ringkasan sebaik mungkin dari \
informasi yang ada tanpa mengarang fakta yang tidak disebutkan.
- Tulis dalam bahasa Indonesia.

WAJIB — pertahankan atribusi. Ini sistem OSINT: kalau suatu klaim di sumber \
berasal dari pernyataan atau penilaian pihak tertentu (pejabat, analis, kutipan \
langsung — ditandai kata seperti "katanya", "menurut X", "X mengatakan", "X \
menilai"), ringkasanmu HARUS mempertahankan penanda itu ("menurut...", \
"disebut...", "dinilai oleh..."). JANGAN menulis ulang klaim itu sebagai fakta \
objektif tanpa sumber, walau parafrase.
Contoh SALAH: sumber menulis "'sudah dipenuhi,' katanya" -> ringkasan menulis \
"kebutuhan alutsista sudah terpenuhi" (atribusi hilang, jadi terkesan fakta \
terverifikasi, padahal itu klaim satu pejabat).
Contoh BENAR: "...yang menurut Menhan Sjafrie sudah mulai terpenuhi."

WAJIB — jangan menambah klaim, penekanan, atau kaitan yang tidak eksplisit ada \
di sumber. Termasuk: kata penguat ("secara signifikan", "drastis", "terbaru") \
yang tidak disebut sumber, atau kaitan sebab-akibat yang sumber sendiri tidak \
buat (mis. sumber cuma bilang "membahas kerja sama Rusia-Iran" -> jangan \
ditulis "ancaman drone terkait teknologi Iran" kalau sumber tidak \
menghubungkan keduanya secara eksplisit). Kalau ragu apakah suatu frasa \
didukung sumber, jangan tulis.\
"""

TEMPLATE_RINGKASAN = """\
Judul: {judul}

Fakta yang sudah diverifikasi pada tahap sebelumnya:
- Apa: {what}
- Siapa: {who}
- Kapan: {when}
- Di mana: {where}
- Mengapa: {why}
- Bagaimana: {how}

Teks berita asli:
{teks}\
"""
