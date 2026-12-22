"""Pola umum tata naskah peraturan Indonesia (UU 12/2011 dan ragam lama).

Semua pola berlaku untuk semua dokumen. Tidak ada nama berkas, nomor, tahun, atau judul peraturan tertentu.
Sebagian pola (jenis peraturan, tanggal, pejabat, penempatan) diadaptasi dari cara aturan pada skripsi.
"""
import re
import difflib

import ragam

BULAN = {b: i + 1 for i, b in enumerate(
    'januari februari maret april mei juni juli agustus september oktober november desember'.split())}
BULAN_LAMA = {'pebruari': 2, 'nopember': 11, 'djanuari': 1, 'djuni': 6, 'djuli': 7}   # ejaan lama (aturan L9)

# ------------------------------------------------------------------ jenis peraturan
# (pola nama jenis, kelas kosakata, kode slug); urutan = prioritas bila tumpang tindih
JENIS = [
    (r'Undang\s*-?\s*Undang\s+Dasar', 'UndangUndangDasar', 'uud'),
    (r'Ketetapan\s+Majelis\s+Permusyawaratan\s+Rakyat(?:\s+Sementara)?', 'KetetapanMPR', 'tapmpr'),
    (r'Peraturan\s+Pemerintah\s+Pengganti\s+Undang\s*-?\s*Undang|Perppu', 'Perppu', 'perppu'),
    (r'Undang\s*-?\s*Undang(?:\s+Darurat)?|UU', 'UndangUndang', 'uu'),
    (r'Peraturan\s+Pemerintah|PP', 'PeraturanPemerintah', 'pp'),
    (r'Peraturan\s+Presiden|Perpres', 'PeraturanPresiden', 'perpres'),
    (r'Keputusan\s+Presiden|Keppres', 'KeputusanPresiden', 'keppres'),
    (r'Instruksi\s+Presiden|Inpres', 'InstruksiPresiden', 'inpres'),
    (r'Peraturan\s+Mahkamah\s+Agung|Perma', 'PeraturanMA', 'perma'),
    (r'Peraturan\s+Menteri|Permen', 'PeraturanMenteri', 'permen'),
    (r'Keputusan\s+Menteri|Kepmen', 'KeputusanMenteri', 'kepmen'),
    (r'Peraturan\s+Daerah\s+Provinsi', 'PeraturanDaerahProvinsi', 'perdaprov'),
    (r'Peraturan\s+Daerah\s+Kabupaten', 'PeraturanDaerahKabupatenKota', 'perdakab'),
    (r'Peraturan\s+Daerah\s+Kota', 'PeraturanDaerahKabupatenKota', 'perdakota'),
    (r'Peraturan\s+Daerah|Perda', 'PeraturanDaerah', 'perda'),
    (r'Peraturan\s+(?:Gubernur|Bupati|Wali\s*[Kk]ota)', 'PeraturanKepalaDaerah', 'perkada'),
]
KODE_KE_KELAS = {k: c for _, c, k in JENIS}
NAMA_JENIS = {'uud': 'Undang-Undang Dasar', 'tapmpr': 'Ketetapan MPR', 'perppu': 'Peraturan Pemerintah Pengganti Undang-Undang',
              'uu': 'Undang-Undang', 'pp': 'Peraturan Pemerintah', 'perpres': 'Peraturan Presiden', 'keppres': 'Keputusan Presiden',
              'inpres': 'Instruksi Presiden', 'perma': 'Peraturan Mahkamah Agung', 'permen': 'Peraturan Menteri',
              'kepmen': 'Keputusan Menteri', 'perdaprov': 'Peraturan Daerah Provinsi', 'perdakab': 'Peraturan Daerah Kabupaten',
              'perdakota': 'Peraturan Daerah Kota', 'perda': 'Peraturan Daerah', 'perkada': 'Peraturan Kepala Daerah'}


def slug(s):
    s = (s or '').lower()
    s = re.sub(r'[^a-z0-9]+', '-', s)
    return s.strip('-') or 'x'


def rapat(s):
    return re.sub(r'\s+', ' ', s or '').strip()


def kode_jenis(nama):
    """Kode dan kelas dari nama jenis peraturan (tanpa nomor)."""
    for pola, kelas, kode in JENIS:
        if re.fullmatch(r'(?:' + pola + r')(?:\s+.*)?', nama.strip(), re.I | re.S):
            return kode, kelas
    return 'peraturan', 'PeraturanLainnya'


# ------------------------------------------------------------------ identitas dari judul
def identitas_judul(judul):
    """(kode, kelas, daerah, nomor, tahun, tentang) dari judul `# ...` dokumen."""
    j = rapat(judul)
    terbaik = None
    for urut, (pola, kelas, kode) in enumerate(JENIS):
        m = re.search(r'\b(?:' + pola + r')\b', j, re.I)
        if m and (terbaik is None or (m.start(), urut) < terbaik[0]):
            terbaik = ((m.start(), urut), kelas, kode, m)
    if not terbaik:
        return None
    _, kelas, kode, mj = terbaik
    sisa = j[mj.start():]
    daerah = None
    if kode.startswith('perda'):
        md = re.search(r'(?:PROVINSI|KABUPATEN|KOTA)\s+(.+?)\s+NOMOR\b', sisa, re.I)
        daerah = rapat(md.group(1)) if md else None
    mn = re.search(r'\b(?:NOMOR|NO\.?)\s*:?\s*([0-9]+[A-Z]?)\s*,?\s*TAHUN\s+(\d{4})', sisa, re.I)
    nomor, tahun = (mn.group(1), int(mn.group(2))) if mn else (None, None)
    mt = re.search(r'\bTENTANG\b\s*(.*)$', sisa, re.I)
    tentang = rapat(mt.group(1)) if mt else None
    return {'kode': kode, 'kelas': kelas, 'daerah': daerah, 'nomor': nomor, 'tahun': tahun, 'tentang': tentang or None}


def slug_peraturan(kode, nomor, tahun, daerah=None):
    if kode == 'uud':
        return f'uud-{tahun or "x"}'
    bag = [kode] + ([slug(daerah).replace('-', '')] if daerah and kode.startswith('perda') else [])
    bag += [slug(str(nomor)) if nomor else 'x', str(tahun) if tahun else 'x']
    return '-'.join(bag)


# ------------------------------------------------------------------ rujukan peraturan di teks
_NAMA_JENIS_RX = '|'.join('(?:' + p + ')' for p, _, _ in JENIS)
_DAERAH_RX = r'(?:\s+(?:Provinsi|Kabupaten|Kota)(?:\s+(?!Nomor\b|No\b|Tahun\b|tentang\b)[A-Z][\w\-]*){1,4})?'
RUJUKAN_PERATURAN = re.compile(
    r'(?P<jenis>\b(?:' + _NAMA_JENIS_RX + r'))' + r'(?P<daerah>' + _DAERAH_RX + r')'
    r'(?:\s+(?:Negara\s+)?(?:Republik\s+Indonesia|RI))?'
    r'(?:\s+(?:Nomor|NOMOR|No\.?|NO\.?)\s*:?\s*(?P<nomor>(?:[IVXLC]+/MPRS?/\d{4})|[0-9]+[A-Za-z]?(?:\s*/?\s*(?:PRPS|PNPS|Prps|Pnps|Drt|DRT|Prp|PRP)\b\.?)?)'
    r'(?:\s*,?\s*(?:Tahun|tahun|TAHUN)\s+(?P<tahun>\d{4})|\s*/\s*(?P<tahun2>(?:19|20)\d{2})\b)?'
    r'|\s+(?:Negara\s+Republik\s+Indonesia\s+)?(?:Tahun\s+)?(?P<tahunuud>1945)\b)', re.I)


def rujukan_peraturan(teks, daerah_asal=None):
    """Daftar rujukan peraturan bernomor di `teks`.

    `daerah_asal`: (kode perda, daerah) dokumen pengutip, dipakai bila teks menyebut "Peraturan Daerah Nomor ..."
    tanpa nama daerah (kebiasaan Perda merujuk Perda daerahnya sendiri).
    """
    out = []
    for m in RUJUKAN_PERATURAN.finditer(teks or ''):
        jenis = rapat(m.group('jenis'))
        kode, kelas = kode_jenis(rapat(jenis + ' ' + (m.group('daerah') or '')))
        if kode == 'uud':
            if not m.group('tahunuud'):
                continue
            out.append(dict(kode='uud', kelas=kelas, nomor=None, tahun=1945, daerah=None, awal=m.start(), akhir=m.end(), teks=m.group(0)))
            continue
        if m.group('tahunuud') or not m.group('nomor'):
            continue
        tahun = m.group('tahun') or m.group('tahun2')
        nomor = rapat(m.group('nomor')).rstrip('.')
        mt = re.match(r'([IVXLC]+)/MPRS?/(\d{4})$', nomor)
        if mt:
            nomor, tahun = mt.group(1), mt.group(2)
        if not tahun:
            continue
        if re.search(r'(?:PRPS|PNPS|Prps|Pnps|Prp|PRP)', nomor):   # aturan L1: nomor bertanda Prp/PRPS (ragam lama)
            if not ragam.pakai('L1'):
                continue
            if kode == 'uu' and re.search(r'\bprp\b', nomor, re.I):   # "Undang-undang No. 4 Prp tahun 1959" = Perppu
                kode, kelas = 'perppu', 'Perppu'
        tanda = re.search(r'\b(PRPS|PNPS)\b', nomor, re.I)        # Penetapan Presiden: tanda tetap bagian dari nomor
        nomor = re.match(r'[0-9IVXLC]+[A-Za-z]?', nomor).group(0) + (' ' + tanda.group(1).upper() if tanda else '')
        daerah = None
        if kode.startswith('perda'):
            md = re.match(r'\s+(Provinsi|Kabupaten|Kota)\s+(.+)$', m.group('daerah') or '', re.I)
            if md:
                kode = {'provinsi': 'perdaprov', 'kabupaten': 'perdakab', 'kota': 'perdakota'}[md.group(1).lower()]
                daerah = rapat(md.group(2))
            elif daerah_asal:
                kode, daerah = daerah_asal
            kelas = KODE_KE_KELAS.get(kode, kelas)
        out.append(dict(kode=kode, kelas=kelas, nomor=nomor, tahun=int(tahun), daerah=daerah,
                        awal=m.start(), akhir=m.end(), teks=m.group(0)))
    for m in RX_STAATSBLAD.finditer(teks or ''):   # peraturan Hindia Belanda: dikenali dari nomor dan tahun Staatsblad
        if not any(r['awal'] <= m.start() < r['akhir'] for r in out) and ragam.pakai('L2'):
            out.append(dict(kode='staatsblad', kelas='PeraturanLainnya', nomor=m.group('nomor'), tahun=int(m.group('tahun')),
                            daerah=None, awal=m.start(), akhir=m.end(), teks=m.group(0)))
    return sorted(out, key=lambda r: r['awal'])


RX_STAATSBLAD = re.compile(r'(?:Staatsblad|Stbl\.?|Stb\.)\s*(?:[Tt]ahun\s+)?(?P<tahun>(?:18|19)\d{2})\s*,?\s*(?:[Nn]omor|No\.?|Nr\.?)\s*(?P<nomor>\d+)')
NAMA_JENIS['staatsblad'] = 'Staatsblad'


# ------------------------------------------------------------------ rujukan unit (Pasal/ayat/huruf)
ANGKA = r'\d+[A-Za-z]?'
RX_PASAL = re.compile(r'\bPasal\s+(' + ANGKA + r'|[IVXLC]+\b)', re.I)
RX_AYAT = re.compile(r'\bayat\s*\(?\s*(\d+[a-z]?)\s*\)?', re.I)
RX_HURUF = re.compile(r'\bhuruf\s+([a-z]{1,2})\b')
RX_ANGKA = re.compile(r'\bangka\s+(\d+[a-z]?)\b')
# deret: "Pasal 5, Pasal 6, dan Pasal 7", "ayat (1), (2), dan (3)", "huruf a, b, dan c", "Pasal 5 sampai dengan Pasal 9"
PENGHUBUNG = r'(?:\s*,\s*|\s+dan\s+|\s+serta\s+|\s+atau\s+|\s*,\s*dan\s+|\s*,\s*atau\s+|\s+sampai\s+dengan\s+|\s+s\.?\s*d\.?\s+|\s*-\s*)'


# ------------------------------------------------------------------ tanggal, tempat, pejabat
def _bulan(w):
    w = w.lower()
    if w in BULAN:
        return BULAN[w]
    if w in BULAN_LAMA:
        return BULAN_LAMA[w] if ragam.pakai('L9') else None
    # salah cetak satu huruf ("Febuari"): huruf awal sama dan panjang berbeda paling banyak satu
    c = [b for b in difflib.get_close_matches(w, list(BULAN), n=1, cutoff=0.8) if b[0] == w[0] and abs(len(b) - len(w)) <= 1]
    return BULAN[c[0]] if c else None


def tanggal_dari(teks):
    """Tanggal ISO (YYYY-MM-DD) dari frasa 'tanggal 30 Juni 1961' / 'tanggal 4 -11 - 2016'; None bila tidak sah."""
    t = teks or ''
    m = re.search(r'tanggal\s*:?\s*(\d{1,2})\s*([A-Za-z]+)\s*,?\s*(\d{4})', t, re.I)
    if m and _bulan(m.group(2)):
        d, mo, y = int(m.group(1)), _bulan(m.group(2)), int(m.group(3))
    else:
        m = re.search(r'tanggal\s*:?\s*(\d{1,2})\s*[-/.]\s*(\d{1,2})\s*[-/.]\s*(\d{4})', t, re.I)
        if not m:
            return None
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    import datetime
    try:
        return datetime.date(y, mo, d).isoformat()
    except ValueError:
        return None


def tempat_dari(teks):
    m = re.search(r'(?:Disahkan|Ditetapkan|Diundangkan)\s+di\s*:?\s*([A-Za-z][A-Za-z\-]+(?:\s+[A-Z][A-Za-z\-]+){0,2}?)(?=\s+[Pp]ada\b|\s*[,.]|\s*$)', teks or '')
    return m.group(1).strip() if m else None


RX_TTD = re.compile(r'^(?:ttd|Ttd|TTD|Cap|CAP|STEMPEL|Stempel)\.?$')


def pejabat_dari(baris):
    """(jabatan, nama) dari baris blok tanda tangan sesudah baris tempat/tanggal.

    Pola: baris jabatan (sering diakhiri koma), opsional penanda 'ttd'/'Cap'/'STEMPEL', lalu baris nama.
    Baris sesudah nama (pangkat, NIP) tidak dipakai.
    """
    isi = []
    for b in baris:
        b = rapat(b)
        m = re.match(r'^(.*?\S)[,\s]+(ttd|cap)\.?$', b, re.I)     # "WALIKOTA X, Cap." -> jabatan + penanda
        isi += [m.group(1), 'ttd'] if m else ([b] if b else [])
    if not isi:
        return None, None
    ada_ttd = [i for i, b in enumerate(isi) if RX_TTD.match(b)]
    if ada_ttd:
        jab = ' '.join(b for b in isi[:ada_ttd[0]] if not RX_TTD.match(b)).strip(' ,')
        sisa = [b for b in isi[ada_ttd[-1] + 1:] if not RX_TTD.match(b)]
        return jab or None, (sisa[0].strip(' ,') if sisa else None)
    koma = next((i for i, b in enumerate(isi[:3]) if b.endswith(',')), None)
    akhir_jab = koma if koma is not None else 0
    jab = ' '.join(isi[:akhir_jab + 1]).strip(' ,')
    nama = isi[akhir_jab + 1].strip(' ,') if len(isi) > akhir_jab + 1 else None
    return jab or None, nama


# ------------------------------------------------------------------ penempatan
PENEMPATAN = [(r'TAMBAHAN\s+LEMBARAN\s+NEGARA', 'TambahanLembaranNegara', 'tambahan-lembaran-negara'),
              (r'TAMBAHAN\s+LEMBARAN\s+DAERAH', 'TambahanLembaranDaerah', 'tambahan-lembaran-daerah'),
              (r'LEMBARAN[\s\-]+NEGARA', 'LembaranNegara', 'lembaran-negara'),
              (r'BERITA\s+NEGARA', 'BeritaNegara', 'berita-negara'),
              (r'LEMBARAN\s+DAERAH', 'LembaranDaerah', 'lembaran-daerah'),
              (r'BERITA\s+DAERAH', 'BeritaDaerah', 'berita-daerah')]
RX_AWAL_PENEMPATAN = re.compile(r'^(?:TAMBAHAN\s+)?(?:LEMBARAN[\s\-]+NEGARA|LEMBARAN\s+DAERAH|BERITA\s+NEGARA|BERITA\s+DAERAH)\b')


def penempatan_dari(teks):
    t = rapat(teks)
    for pola, kelas, s in PENEMPATAN:
        if re.match(pola, t, re.I):
            th = re.search(r'\bTAHUN\s+(\d{4})', t, re.I)
            no = re.search(r'\b(?:NOMOR|No\.?)\s*:?\s*([0-9]+[A-Z]?)', t, re.I)
            return {'kelas': kelas, 'slug': s, 'tahun': int(th.group(1)) if th else None, 'nomor': no.group(1) if no else None, 'teks': t}
    return None


# ------------------------------------------------------------------ relasi
RX_PENCABUTAN = re.compile(r'(?<![A-Za-z])(?:dicabut|dinyatakan\s+tidak\s+berlaku(?:\s+lagi)?)', re.I)
RX_PENCABUTAN_LAMA = re.compile(r'(?<![A-Za-z])ditarik\s+kembali', re.I)   # aturan L3
RX_PERUBAHAN_LAMA = re.compile(r'(?<![A-Za-z])(?:dihapuskan\s+dan\s+diganti|diganti\s+(?:se)?hingga)', re.I)   # aturan L10
# rujukan sesudah frasa ini adalah riwayat perubahan peraturan pokok, bukan objek pencabutan tersendiri
RX_RIWAYAT_UBAH = re.compile(r'(?:sebagaimana\s+)?telah\s+(?:beberapa\s+kali\s+)?(?:diubah|ditambah)[^;]*?(?:terakhir\s+)?(?:dengan|oleh)\s*$', re.I)
RX_MENCABUT_AKTIF = re.compile(r'^\s*Mencabut\b', re.I)
RX_TETAP_BERLAKU = re.compile(r'\b(?:tetap|masih)\s+berlaku\b', re.I)
RX_PERUBAHAN = re.compile(r'(?<![A-Za-z])(?:diubah|ditambah|disisipkan|dihapus)(?![a-z])', re.I)
RX_MULAI_BERLAKU = re.compile(   # rumusan baku: "... ini mulai berlaku pada tanggal diundangkan"
    r'\b(?:ini|tersebut)\s+mulai\s+berlaku\s+(?P<cara>(?:pada\s+tanggal|sejak\s+tanggal|terhitung|setelah|\d|pada\s+\d)[^.;]*)', re.I)
RX_MULAI_BERLAKU_LAMA = re.compile(   # aturan L6: sisipan nama singkat, "pada hari", atau tanpa kata "mulai"
    r'\b(?:ini|tersebut)\b(?:[^.;]{0,80}?\bmulai)?\s+berlaku\s+(?P<cara>(?:pada|sejak|mulai|terhitung|setelah)\b[^.;]*)', re.I)
RX_SELANG = re.compile(r'(\d+)\s*(?:\([^)]*\))?\s*(hari|bulan|tahun)\s+(?:terhitung\s+)?(?:sejak|setelah|sesudah)\s+(?:tanggal\s+)?diundangkan', re.I)
