"""Dua himpunan aturan: aturan umum (pedoman Lampiran II UU 12/2011) dan aturan ragam lama.

Aturan umum mengenali rumusan baku menurut teknik penyusunan peraturan perundang-undangan pada Lampiran II
UU Nomor 12 Tahun 2011 (rumusan yang sama sudah dipakai sejak Lampiran UU Nomor 10 Tahun 2004).
Aturan ragam lama mengenali rumusan di luar pedoman itu yang dijumpai pada naskah lama (dan sesekali pada naskah
baru yang mengutip peraturan lama). Setiap aturan ragam lama punya kode, uraian bentuk, dan alasan; setiap kali
aturan itu dipakai, pemakaiannya dicatat per dokumen sehingga sumbangannya dapat diukur (uji ablasi).

MODE:
- 'semua'        : aturan ragam lama aktif untuk semua dokumen (bawaan)
- 'mati'         : hanya aturan umum
- 'sebelum_uu12' : aturan ragam lama hanya untuk dokumen yang diundangkan/ditetapkan sebelum UU 12/2011 berlaku
"""
from collections import Counter

TANGGAL_UU12 = '2011-08-12'      # UU 12/2011 diundangkan dan mulai berlaku pada tanggal ini

ATURAN = {
    'L1': ('Nomor peraturan bertanda Prp/PRPS ("Undang-undang No. 4 Prp tahun 1959", "Nomor 48/Prp./1960")',
           'Perppu era 1959-1960-an dinomori sebagai Undang-undang dengan tanda "Prp"; Lampiran II UU 12/2011 menulisnya '
           '"Peraturan Pemerintah Pengganti Undang-Undang Nomor ... Tahun ...". Tanda ini melekat pada peraturan yang dirujuk, '
           'sehingga dapat muncul juga di naskah baru yang merujuk peraturan lama.'),
    'L2': ('Rujukan Staatsblad ("Staatsblad 1938 Nomor 86")',
           'Peraturan zaman Hindia Belanda dikenali dari nomor dan tahun Staatsblad, bukan dari jenis dan nomor peraturan '
           'Indonesia; bentuk ini tidak diatur dalam Lampiran II UU 12/2011.'),
    'L3': ('Rumusan pencabutan "ditarik kembali"',
           'Lampiran II UU 12/2011 memakai rumusan "dicabut dan dinyatakan tidak berlaku"; "ditarik kembali" dipakai naskah lama.'),
    'L4': ('Pencabutan bentuk aktif "Mencabut: ..." di diktum atau di Pasal',
           'Naskah lama menaruh pencabutan di diktum (MEMUTUSKAN: Mencabut ... dan Menetapkan) atau Pasal "Mencabut ..."; '
           'pedoman UU 12/2011 menaruhnya di Ketentuan Penutup dengan rumusan pasif.'),
    'L5': ('Diktum bernomor romawi atau bergabung ("II. Menetapkan:", "Mencabut ... dan Menetapkan:")',
           'Pedoman UU 12/2011 menulis diktum "MEMUTUSKAN:" lalu "Menetapkan:" tanpa nomor dan tanpa diktum lain.'),
    'L6': ('Rumusan mulai berlaku dengan sisipan atau tanpa kata "mulai" ("ini dapat disebut ... dan mulai berlaku pada hari '
           'diundangkan", "ini berlaku sejak tanggal ditetapkan")',
           'Rumusan baku UU 12/2011: "... ini mulai berlaku pada tanggal diundangkan." Naskah lama menyisipkan nama singkat, '
           'memakai "pada hari", atau menghilangkan "mulai".'),
    'L7': ('Heading penjelasan yang menggabung beberapa Pasal ("Pasal 2 sampai dengan pasal 10", "Pasal 4 dan 5")',
           'Pedoman UU 12/2011 menjelaskan pasal demi pasal satu per satu; penggabungan dijumpai pada naskah lama.'),
    'L8': ('Nomor ayat bertitik "(1)." dan rujukan ayat tanpa kurung ("dalam ayat 1")',
           'Pedoman menulis ayat "(1)" dan rujukan "ayat (1)"; bentuk lain adalah ragam tidak baku.'),
    'L10': ('Rumusan perubahan "dihapuskan dan diganti (hingga) berbunyi", "diganti (se)hingga berbunyi"',
            'Lampiran II UU 12/2011 merumuskan perubahan dengan "diubah sehingga berbunyi sebagai berikut"; naskah lama '
            'mengganti bunyi ketentuan peraturan lain dengan "dihapuskan dan diganti".'),
    'L9': ('Tanggal berejaan lama atau tanpa kata "tanggal" ("Djakarta, 1 Djuli 1960")',
           'Ejaan sebelum EYD (1972) dan blok tanda tangan lama tidak memakai frasa "pada tanggal".'),
    'L11': ('Judul pasal di bawah nomor pasal, ditulis huruf besar berakhiran titik atau sebagai heading tersendiri '
            '("Pasal 32." lalu "PERATURAN PERALIHAN.")',
            'Lampiran II UU 12/2011 tidak memberi judul pada pasal; ketentuan peralihan dan penutup ditaruh dalam BAB. '
            'Naskah lama memberi judul pada pasal, sehingga tanpa aturan ini judul terbaca sebagai bagian struktur baru '
            'atau sebagai teks pasal.'),
}

ATURAN = dict(sorted(ATURAN.items(), key=lambda kv: int(kv[0][1:])))   # urut L1..L11

MODE = 'semua'
_aktif = True
_dok = None
hitungan = Counter()          # (kode, dokumen) -> jumlah pemakaian


def mulai_dokumen(doc_id, tanggal_iso=None):
    """Panggil sebelum mengurai/membangun satu dokumen. `tanggal_iso`: tanggal pengundangan/penetapan bila diketahui."""
    global _aktif, _dok
    _dok = doc_id
    if MODE == 'mati':
        _aktif = False
    elif MODE == 'sebelum_uu12':
        _aktif = bool(tanggal_iso) and tanggal_iso < TANGGAL_UU12
    else:
        _aktif = True


def aktif():
    return _aktif


def pakai(kode):
    """True bila aturan ragam lama `kode` boleh dipakai; sekaligus mencatat pemakaiannya."""
    if _aktif:
        hitungan[(kode, _dok)] += 1
    return _aktif
