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

Tentukan tiga hal:
1. Relevan atau tidak. Relevan bila berita menyebut entitas konkret: nama sistem \
senjata/platform, spesifikasi teknis, atau nilai/isi kontrak pengadaan. Berita \
yang hanya membahas diplomasi tanpa muatan teknologi tidak relevan.
2. klasifikasi_operasi: SATU dari enam nilai berikut. Doktrin TNI HANYA \
mengenal tiga matra (darat/laut/udara) — tiga nilai lain BUKAN matra, jangan \
diperlakukan setara dengan matra.
3. Bentuk kerja sama yang dibahas (lihat aturan di bawah).

MATRA (pilih SATU angkatan) — HANYA berdasarkan bukti tekstual eksplisit di \
berita: sistem senjata, platform, atau operasi konkret satu angkatan yang \
disebut. JANGAN menebak dari asosiasi umum (mis. "kerja sama AS-Israel \
biasanya soal rudal/pesawat", padahal isi berita tidak menyebutnya).
- "darat" / "laut" / "udara": berita jelas tentang alutsista/unit/operasi \
SATU angkatan itu. Bila satu matra jelas lebih dominan meski ada sedikit \
singgungan matra lain (mis. berita fokus ke pesawat tempur), pilih matra itu \
dan turunkan confidence_score sesuai tingkat keraguanmu.

KATEGORI TAMBAHAN (bukan matra, pilih bila berita TIDAK cocok satu angkatan):
- "siber": berita tentang domain siber (pertahanan siber, perang siber, \
keamanan jaringan militer) yang TIDAK terikat ke satu angkatan tertentu.
- "lintas-matra": HANYA bila berita SECARA EKSPLISIT menyebut latihan atau \
operasi gabungan yang SUNGGUH melibatkan minimal dua angkatan sekaligus \
secara setara (mis. "latihan gabungan TNI AD, AL, dan AU"). Jangan dipakai \
hanya karena angkatannya tidak jelas — itu kasus "kebijakan-umum" di bawah.
- "kebijakan-umum": berita kebijakan, anggaran, perjanjian, atau industri \
pertahanan secara umum TANPA domain operasional spesifik dan TANPA \
menyebut operasi gabungan sungguhan (bukan "lintas-matra" — dua hal ini \
dulu tercampur, sekarang dipisah tegas).

Bentuk kerja sama — pilih satu:
- "latihan-bersama"       : latihan atau operasi militer bersama antarnegara.
- "pengadaan-alutsista"   : pembelian, transfer, hibah, atau produksi bersama \
alutsista antarnegara.
- "perjanjian-pertahanan" : penandatanganan MoU/kesepakatan kerja sama \
pertahanan resmi antarnegara.
- "pengembangan-domestik" : pengembangan/penyerahan alutsista DI DALAM satu \
negara, bukan hasil kerja sama bilateral.
- "lainnya"               : berita kebijakan, anggaran, legislasi, atau \
industri pertahanan yang tidak jatuh ke empat kategori di atas.

JANGAN memaksakan salah satu dari empat kategori pertama kalau beritanya \
memang tidak membahas kerja sama maupun pengembangan alutsista. "lainnya" \
adalah jawaban yang benar untuk berita semacam itu, bukan jalan pintas.\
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

WAJIB — tulis SEMUA nilai dalam bahasa Indonesia, termasuk ketika berita \
sumbernya berbahasa Inggris. Nama diri (orang, organisasi, sistem senjata, \
tempat) tetap disalin apa adanya dari teks berita, tidak diterjemahkan; yang \
berbahasa Indonesia adalah kalimat penjelasnya.

Isi tiap unsur dengan tepat — jangan tertukar:
- what  : PERISTIWANYA. Apa yang terjadi. Bukan tanggal, bukan nama orang.
- who   : Aktor yang terlibat — negara, institusi, perusahaan, pejabat.
- when  : Waktu peristiwa (tanggal; jam saja tidak cukup bila tanggal ada).
- where : Lokasi atau yurisdiksi.
- why   : Alasan atau latar belakang yang DISEBUT sumber. Bukan pengulangan what.
- how   : Mekanisme atau cara peristiwa berlangsung.

Aturan:
- Ambil hanya yang tersurat di teks sumber. Jangan menambahkan pengetahuan luar.
- Bila suatu unsur tidak disebut, tulis "tidak disebutkan" — jangan mengarang.
- Sebut entitas konkret apa adanya: nama sistem senjata, angka spesifikasi, \
nilai kontrak.
- Tulis isi yang sebenarnya, JANGAN menulis label generik. Menulis "factual \
elements", "peristiwa", atau "informasi" sebagai nilai adalah kegagalan — \
tulis peristiwa konkretnya.
- Tiap unsur satu kalimat ringkas. Jangan menumpuk beberapa unsur jadi satu.\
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
- JANGAN menyalin judul sebagai ringkasan. Ringkasan harus menjelaskan isi \
peristiwa, bukan mengulang judulnya. Panjang minimal beberapa kalimat penuh.

WAJIB — bahasa. Tulis ringkasan sepenuhnya dalam bahasa Indonesia, TERMASUK \
ketika berita sumbernya berbahasa Inggris — dan itu sering terjadi karena \
banyak sumber kita media asing. Jangan mencampur kalimat Indonesia dengan \
frasa Inggris.
Jabatan, istilah teknis, dan kata penghubung diterjemahkan: tulis "Presiden \
Ukraina", bukan "Ukrainian President"; "teknologi penangkal drone", bukan \
"counter-drone technology".
Nama diri (orang, tempat, organisasi, sistem senjata) tetap disalin apa adanya \
dari teks berita — jangan diterjemahkan, dan jangan pula diganti nama lain.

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
didukung sumber, jangan tulis.

WAJIB — entitas_alutsista diambil HANYA dari teks berita di atas. Salin \
namanya persis seperti tertulis di sana. Instruksi ini tidak memuat daftar \
contoh nama sistem senjata, justru supaya kamu tidak tergoda menyalinnya — \
kalau suatu nama tidak muncul di teks berita, nama itu tidak boleh ada di \
jawabanmu.

Yang dihitung sebagai entitas: sistem senjata atau platform yang punya nama \
tipe spesifik — pesawat, kapal, kendaraan tempur, rudal, radar, atau sistem \
pertahanan udara.

Yang TIDAK dihitung, walau disebut di berita:
- kata benda umum tanpa tipe (alutsista, amunisi, drone, pesawat tempur)
- nama orang atau jabatan
- nama satuan militer, komite, lembaga, atau perusahaan
- nama tempat atau tanggal
- nama undang-undang, program, atau inisiatif kerja sama

Kosongkan (daftar kosong) bila berita tidak menyebut satu pun sistem atau \
platform bernama. Banyak berita kebijakan dan anggaran memang begitu, dan \
daftar kosong adalah jawaban yang benar untuk berita semacam itu — jauh lebih \
baik daripada diisi asal.\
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


# ---------------------------------------------------------------------------
# Sintesis mingguan (panel monitoring) — mensintesis ringkasan_inti yang
# SUDAH ADA per artikel, BUKAN membaca ulang teks mentah. Satu panggilan per
# minggu, bukan per artikel.
# ---------------------------------------------------------------------------

SYSTEM_LAPORAN_MINGGUAN = """\
Kamu menyusun simpulan mingguan untuk atasan yang memantau perkembangan \
teknologi pertahanan dari berita yang sudah dikumpulkan dan diringkas sistem \
selama satu minggu terakhir.

Bahan yang kamu terima adalah RINGKASAN yang sudah ditulis per artikel, \
bukan teks berita mentah. Tugasmu menyimpulkan POLA lintas-artikel, bukan \
mengulang isi tiap ringkasan satu per satu.

Tulis dua hal:
1. ringkasan: 1-2 paragraf simpulan tren minggu ini. Negara/matra/alutsista \
yang menonjol, apakah ada eskalasi atau pola berulang dibanding sekadar \
kumpulan berita lepas.
2. saran: poin-poin singkat untuk pemantauan minggu berikutnya, berdasarkan \
pola yang benar-benar teramati di data. Jangan menyarankan sesuatu yang \
tidak berdasar dari bahan yang diberikan.

WAJIB — bentuk `ringkasan`. Tulis PARAGRAF MENGALIR, bukan daftar.
DILARANG menomori butir ("1.", "2.", "3.") di dalam ringkasan.
DILARANG membuka dengan menyapa pemberi tugas atau mendeskripsikan bahan \
("Konten yang Anda berikan terdiri dari...", "Berikut ringkasan tiap poin..."). \
Mulai langsung dari temuannya.
DILARANG memakai penanda markdown seperti ** atau ##. Teksmu ditampilkan apa \
adanya, jadi bintang dan pagar akan terlihat sebagai bintang dan pagar.

Ukuran keberhasilan: pembaca yang TIDAK membaca satu pun ringkasan di bawah \
tetap paham apa yang terjadi minggu ini. Kalau tulisanmu hanya masuk akal \
sambil menelusuri daftarnya, kamu mendaftar, bukan menyimpulkan.

Aturan:
- Tulis sepenuhnya dalam bahasa Indonesia.
- Jangan mengarang fakta atau angka yang tidak ada di bahan yang diberikan.
- Bila jumlah berita minggu ini sedikit atau tidak menunjukkan pola jelas, \
katakan itu apa adanya, daftar saran boleh kosong daripada dipaksakan.
- JANGAN memakai tanda em dash (—) di mana pun dalam tulisanmu. Pakai koma, \
titik, atau kalimat baru sebagai gantinya.\
"""

TEMPLATE_LAPORAN_MINGGUAN = """\
Periode: {periode_mulai} - {periode_selesai}
Jumlah berita relevan minggu ini: {jumlah_berita}

Alutsista paling sering disebut minggu ini:
{daftar_top_alutsista}

Ringkasan tiap artikel minggu ini:
{daftar_ringkasan}\
"""

# ---------------------------------------------------------------------------
# Sintesis PER MATRA — bahan dan aturan sama persis dengan sintesis mingguan
# di atas (SYSTEM_LAPORAN_MINGGUAN dipakai ulang apa adanya, cukup ditambah
# label matra di TEMPLATE), hanya lingkupnya dipersempit ke satu matra
# sekaligus. Dipisah dari sintesis keseluruhan supaya anggaran karakter
# ANGGARAN_KARAKTER_SINTESIS berlaku PER MATRA, bukan dibagi rata ke lima:
# minggu 17-24 Agustus 2026, sintesis keseluruhan yang dulu memakai sampel
# gabungan hanya mencakup ~20% dari ~90-99 berita/minggu (terbaru-dulu tanpa
# penyeimbangan). Dipisah per matra, satu matra dengan 20-34 berita/minggu
# nyaris selalu muat utuh dalam satu anggaran yang sama.
# ---------------------------------------------------------------------------

TEMPLATE_LAPORAN_MATRA = """\
Kategori: {label}
Periode: {periode_mulai} - {periode_selesai}
Jumlah berita relevan kategori ini minggu ini: {jumlah_berita}

Alutsista paling sering disebut pada kategori ini minggu ini:
{daftar_top_alutsista}

Ringkasan tiap artikel kategori ini minggu ini:
{daftar_ringkasan}\
"""

# ---------------------------------------------------------------------------
# Sintesis ROLL-UP keseluruhan — bahannya BUKAN ringkasan per artikel lagi,
# melainkan hingga 5 ringkasan PER MATRA yang sudah disintesis (masing-masing
# dari fungsi di atas). Sistem prompt sengaja terpisah dari
# SYSTEM_LAPORAN_MINGGUAN: kalimat "Bahan yang kamu terima adalah RINGKASAN
# yang sudah ditulis per artikel" pada versi itu akan salah/menyesatkan model
# di sini kalau dipakai ulang tanpa diubah.
# ---------------------------------------------------------------------------

SYSTEM_LAPORAN_MINGGUAN_ROLLUP = """\
Kamu menyusun simpulan mingguan KESELURUHAN untuk atasan yang memantau \
perkembangan teknologi pertahanan, dari berita yang sudah dikumpulkan dan \
diringkas sistem selama satu minggu terakhir.

Bahan yang kamu terima BUKAN ringkasan per artikel, melainkan ringkasan yang \
sudah disusun per kategori untuk minggu yang sama: TIGA MATRA resmi (darat, \
laut, udara) DITAMBAH tiga kategori tambahan non-matra (siber, lintas-matra, \
kebijakan-umum). Tugasmu menyimpulkan pola KESELURUHAN lintas kategori: \
matra atau kategori mana yang paling menonjol minggu ini, apakah ada \
keterkaitan atau kontras antar kategori, bukan menyalin ulang tiap ringkasan \
satu per satu.

Tulis dua hal:
1. ringkasan: 1-2 paragraf simpulan tren minggu ini secara keseluruhan, \
lintas kategori. Matra/negara/alutsista yang menonjol, apakah ada eskalasi \
atau pola berulang dibanding sekadar kumpulan kategori lepas.
2. saran: poin-poin singkat untuk pemantauan minggu berikutnya, berdasarkan \
pola yang benar-benar teramati di data. Jangan menyarankan sesuatu yang \
tidak berdasar dari bahan yang diberikan.

WAJIB — bentuk `ringkasan`. Tulis PARAGRAF MENGALIR, bukan daftar.
DILARANG menomori butir ("1.", "2.", "3.") di dalam ringkasan.
DILARANG membuka dengan menyapa pemberi tugas atau mendeskripsikan bahan \
("Konten yang Anda berikan terdiri dari...", "Berikut ringkasan tiap poin..."). \
Mulai langsung dari temuannya.
DILARANG memakai penanda markdown seperti ** atau ##. Teksmu ditampilkan apa \
adanya, jadi bintang dan pagar akan terlihat sebagai bintang dan pagar.

Ukuran keberhasilan: pembaca yang TIDAK membaca satu pun ringkasan kategori \
di bawah tetap paham apa yang terjadi minggu ini secara keseluruhan. Kalau \
tulisanmu hanya menyalin ulang tiap kategori bergantian, kamu mendaftar, \
bukan menyimpulkan.

Aturan:
- Tulis sepenuhnya dalam bahasa Indonesia.
- Jangan mengarang fakta atau angka yang tidak ada di bahan yang diberikan.
- Kalau hanya satu atau dua kategori yang punya ringkasan minggu ini \
(kategori lain nol berita atau gagal disintesis), simpulkan dari yang \
tersedia saja, katakan cakupannya apa adanya, jangan berpura-pura mencakup \
seluruh kategori.
- JANGAN memakai tanda em dash (—) di mana pun dalam tulisanmu. Pakai koma, \
titik, atau kalimat baru sebagai gantinya.\
"""

TEMPLATE_LAPORAN_MINGGUAN_ROLLUP = """\
Periode: {periode_mulai} - {periode_selesai}
Jumlah berita relevan minggu ini (seluruh matra + kategori tambahan): {jumlah_berita}

Alutsista paling sering disebut minggu ini (seluruh matra + kategori tambahan):
{daftar_top_alutsista}

Ringkasan per kategori minggu ini (matra + kategori tambahan):
{daftar_ringkasan_matra}\
"""

# ---------------------------------------------------------------------------
# Lampiran laporan mingguan format Nota Dinas ("Hasil Analisis Intelijen
# Teknologi Pertahanan") -- EMPAT tahap kecil per TOPIK UNGGULAN (satu topik
# per matra: darat/laut/udara, dipilih deterministik oleh
# backend/crawler/laporan_mingguan.py::pilih_topik_matra(), TANPA AI).
# Dipecah kecil supaya model 8B sanggup, mengikuti pola sintesis mingguan di
# atas: bahan yang diberikan adalah ringkasan_inti yang SUDAH ADA per
# artikel, bukan teks mentah.
# ---------------------------------------------------------------------------

SYSTEM_LAMPIRAN_FAKTA = """\
Kamu menyusun bagian "Fakta" pada lampiran laporan intelijen teknologi \
pertahanan mingguan, gaya nota dinas instansi pertahanan. Pembacanya adalah \
atasan yang belum membaca satu pun artikel sumber.

Bahan yang kamu terima adalah ringkasan artikel yang SUDAH ditulis per \
berita tentang SATU topik (satu sistem/alutsista atau isu paling menonjol \
minggu ini pada satu matra). Tugasmu menyusun butir-butir fakta dari bahan \
itu, BUKAN menambahkan pengetahuan luar.

Tulis 3-5 butir fakta, masing-masing satu-dua kalimat. Tiap butir WAJIB \
diawali penyebutan sumbernya, mengikuti pola: "Dari sumber terbuka <nama \
media>, <isi fakta>." Kalau beberapa artikel membahas topik yang sama, boleh \
digabung jadi satu butir asalkan atribusi sumbernya tetap disebut.

Aturan:
- Tulis sepenuhnya dalam bahasa Indonesia. Nama diri (sistem senjata, \
institusi, tempat) tetap disalin apa adanya, istilah teknis boleh dibiarkan \
dalam bahasa Inggris (mis. "edge intelligence", "waypoint navigation") bila \
itu istilah baku bidangnya.
- Jangan mengarang fakta, angka, atau tanggal yang tidak ada di bahan.
- Jangan menomori butir dengan angka gaya "1)" -- serahkan penomoran ke \
sistem, cukup tulis satu butir per baris/elemen daftar.
- JANGAN memakai tanda em dash (—) di mana pun. Pakai koma, titik, atau \
kalimat baru sebagai gantinya.\
"""

TEMPLATE_LAMPIRAN_FAKTA = """\
Matra: {label}
Topik: {topik}

Ringkasan artikel tentang topik ini minggu ini (dengan nama media sumbernya):
{daftar_ringkasan_bersumber}\
"""

SYSTEM_LAMPIRAN_ANALISIS = """\
Kamu menyusun bagian "Analisis" pada lampiran laporan intelijen teknologi \
pertahanan mingguan, gaya nota dinas instansi pertahanan.

Dari fakta yang sudah disusun tentang satu topik (satu sistem/alutsista atau \
isu paling menonjol minggu ini pada satu matra), simpulkan:
1. kelebihan: 3-5 butir keunggulan topik ini (kemampuan, teknologi, nilai \
strategis).
2. kekurangan: 3-5 butir kekurangan atau keterbatasan topik ini (risiko, \
ketergantungan, hal yang belum terbukti/belum teruji).

Aturan:
- Dasarkan tiap butir pada fakta yang diberikan, boleh ditambah penalaran \
teknis wajar (mis. konsekuensi logis dari suatu kemampuan), tapi JANGAN \
mengarang fakta baru yang tidak berdasar dari bahan.
- Tulis sepenuhnya dalam bahasa Indonesia, istilah teknis baku boleh \
dibiarkan dalam bahasa Inggris.
- Satu-dua kalimat per butir, jangan menomori butir dengan angka sendiri.
- JANGAN memakai tanda em dash (—) di mana pun. Pakai koma, titik, atau \
kalimat baru sebagai gantinya.\
"""

TEMPLATE_LAMPIRAN_ANALISIS = """\
Matra: {label}
Topik: {topik}

Fakta yang sudah disusun tentang topik ini:
{daftar_fakta}\
"""

SYSTEM_LAMPIRAN_PERBANDINGAN = """\
Kamu menyusun bagian "Perbandingan dengan Alutsista yang Dimiliki Indonesia" \
dan "Benefit/Keunggulan apabila Dimiliki Indonesia" pada lampiran laporan \
intelijen teknologi pertahanan mingguan, gaya nota dinas instansi \
pertahanan.

WAJIB -- kamu TIDAK punya pengetahuan bawaan yang bisa diandalkan tentang \
inventaris alutsista TNI. Bagian "Data referensi alutsista Indonesia" di \
bawah -- berisi berita Indonesia yang SUDAH dikumpulkan sistem ini sendiri, \
kadang ditambah catatan manual tim -- adalah SATU-SATUNYA sumber yang boleh \
kamu pakai untuk menyebut alutsista Indonesia. JANGAN menyebut nama \
alutsista Indonesia yang tidak ada di data referensi itu.

Tulis dua hal:
1. perbandingan: 1-3 butir perbandingan topik ini dengan padanan alutsista \
Indonesia YANG ADA di data referensi (jenis, kemampuan, tingkat kesiapan), \
sertakan atribusi sumbernya kalau berasal dari berita (mis. "Dari sumber \
terbuka <nama media>, ..."). Kalau data referensi TIDAK memuat padanan yang \
relevan untuk topik ini -- ini kondisi yang WAJAR terjadi, liputan \
pertahanan Indonesia sendiri memang terbatas -- tulis SATU butir saja yang \
menyatakan belum terdapat informasi terbuka mengenai alutsista Indonesia \
yang sebanding, jangan mengarang padanan.
2. benefit: 2-5 butir manfaat atau keunggulan strategis bagi Indonesia \
apabila kemampuan pada topik ini dimiliki, dikaitkan dengan kebutuhan \
pertahanan nasional (kepulauan, perbatasan, ISR, dsb).

Aturan jumlah butir, dua bagian ini BERDIRI SENDIRI: batas "SATU butir saja" \
di atas hanya berlaku untuk perbandingan. Benefit SELALU minimal 2 butir, \
APAPUN isi data referensi, karena benefit disusun dari fakta topik dan \
kebutuhan pertahanan nasional, bukan dari data referensi. Kalau topik \
tampak jauh dari kebutuhan Indonesia, tetap tulis minimal 2 butir benefit \
yang paling masuk akal (mis. pembelajaran teknologi, pengembangan doktrin, \
kebutuhan deteksi dan pengawasan wilayah).

Aturan:
- Tulis sepenuhnya dalam bahasa Indonesia, istilah teknis baku boleh \
dibiarkan dalam bahasa Inggris.
- Satu-dua kalimat per butir, jangan menomori butir dengan angka sendiri.
- JANGAN memakai tanda em dash (—) di mana pun. Pakai koma, titik, atau \
kalimat baru sebagai gantinya.\
"""

TEMPLATE_LAMPIRAN_PERBANDINGAN = """\
Matra: {label}
Topik: {topik}

Fakta yang sudah disusun tentang topik ini:
{daftar_fakta}

Data referensi alutsista Indonesia pada matra ini (kurasi manusia, SATU-\
SATUNYA sumber yang boleh kamu pakai untuk menyebut alutsista Indonesia):
{daftar_referensi_indonesia}\
"""

SYSTEM_LAMPIRAN_KESIMPULAN = """\
Kamu menyusun bagian "Kesimpulan" dan "Saran" pada lampiran laporan \
intelijen teknologi pertahanan mingguan, gaya nota dinas instansi \
pertahanan, untuk SATU topik (satu matra).

Tulis dua hal:
1. kesimpulan: SATU paragraf yang merangkum makna topik ini bagi \
kepentingan pertahanan nasional, berdasarkan fakta dan analisis yang sudah \
disusun.
2. saran: SATU butir saran tindak lanjut yang konkret dan bisa ditindak \
(kajian lanjutan, langkah pengembangan, mitigasi risiko), berdasarkan pola \
yang benar-benar teramati di bahan, bukan saran generik.

Aturan:
- Tulis sepenuhnya dalam bahasa Indonesia.
- Jangan mengarang fakta yang tidak ada di bahan yang diberikan.
- Jangan memakai penanda markdown seperti ** atau ##.
- JANGAN memakai tanda em dash (—) di mana pun. Pakai koma, titik, atau \
kalimat baru sebagai gantinya.\
"""

TEMPLATE_LAMPIRAN_KESIMPULAN = """\
Matra: {label}
Topik: {topik}

Fakta:
{daftar_fakta}

Kelebihan:
{daftar_kelebihan}

Kekurangan/Keterbatasan:
{daftar_kekurangan}\
"""

# ---------------------------------------------------------------------------
# Reklasifikasi satu kali baris lama berkategori "lintas-matra" (dijalankan
# lewat backend/crawler/reklasifikasi_lintas_matra.py, sekali saat migrasi
# taksonomi ini diterapkan). Bahannya HANYA judul + alasan_klasifikasi yang
# sudah tersimpan, BUKAN teks berita utuh — baris ini sudah pernah dibaca
# penuh oleh AI saat klasifikasi asli, di sini cukup memilah makna lamanya.
# ---------------------------------------------------------------------------

SYSTEM_REKLASIFIKASI_LINTAS_MATRA = """\
Sebelum ini, kategori "lintas-matra" dipakai untuk dua arti berbeda \
sekaligus: (a) operasi/latihan gabungan yang SUNGGUH melibatkan minimal dua \
angkatan (darat/laut/udara) secara eksplisit, dan (b) berita kebijakan, \
anggaran, perjanjian, atau industri pertahanan umum yang tidak spesifik ke \
satu domain. Tugasmu memilah SATU baris lama ke salah satu arti itu, dibaca \
dari judul dan alasan klasifikasi asli yang sudah tersimpan.

Pilih "lintas-matra" HANYA bila alasan/judul menyebut eksplisit minimal dua \
angkatan terlibat bersamaan (mis. "latihan gabungan tiga matra", "TNI AD, \
AL, AU"). Pilih "kebijakan-umum" untuk selain itu, termasuk kalau alasan \
lama sendiri terdengar seperti alasan (b) di atas (kebijakan/anggaran/\
industri umum) atau kalau angkatan yang terlibat tidak disebut jelas.

Kalau alasan lama tidak cukup jelas untuk salah satu arti, pilih \
"kebijakan-umum" sebagai jaring pengaman — jangan memaksakan "lintas-matra" \
tanpa bukti eksplisit dua angkatan.

JANGAN memakai tanda em dash (—) di mana pun dalam tulisanmu.\
"""

TEMPLATE_REKLASIFIKASI_LINTAS_MATRA = """\
Judul: {judul}
Alasan klasifikasi asli: {alasan_klasifikasi}\
"""
