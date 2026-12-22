"""Parser GT MD -> pohon bagian dokumen (dict), berbasis aturan.

Mengikuti penanda di `01_ground_truth/STANDAR_STRUKTUR_MD.md`:
judul `#`, Buku `#`, Bab `##`, Bagian `###`, Paragraf `####`, Pasal `#####`, ayat `(1) teks`,
rincian `- a. teks` (+2 spasi per tingkat), kutipan perubahan `> `, label tebal Pembukaan,
blok Penutup sesudah "Agar ... mengetahuinya", dan Penjelasan sesudah `# PENJELASAN`.

Tidak ada perlakuan khusus untuk dokumen tertentu.
"""
import re
from pathlib import Path

import ragam
import penanda_struktur
from pola import rapat, identitas_judul, tanggal_dari, tempat_dari, pejabat_dari, penempatan_dari, RX_AWAL_PENEMPATAN, RX_TTD

# True: baris isi dilewatkan dulu ke penanda_struktur.tandai (teks tanpa markup atau berderau -> MD baku).
# Bawaan False agar keluaran resmi tetap sama; uji ketahanan (06_ketahanan) menyalakannya.
PENANDA_ULANG = False

RX_HALAMAN = re.compile(r'^<!--\s*halaman:\s*\S*?_p(\d+)\s*-->\s*$')
RX_FM_KUNCI = re.compile(r'^(\w+):\s*"?([^"]*)"?\s*$')
RX_HEADING = re.compile(r'^(#{1,6})\s+(.*?)\s*$')
RX_BOLD = re.compile(r'^\*\*(.+?)\*\*\s*(.*)$')
RX_ITEM = re.compile(r'^(\s*)-\s+(.*)$')
RX_LABEL_ITEM = re.compile(r'^(?:\(([a-z]{1,2}|\d+[a-z]?)\)|([a-z]{1,2}|\d+[a-z]?|[IVX]+)[.)])\s*(.*)$', re.S)
RX_AYAT = re.compile(r'^\((\d+[a-z]?)\)\.?\s*(.*)$|^(\d+[a-z]?)\)\.?\s+(.*)$', re.S)
RX_PENUTUP_AWAL = re.compile(r'^Agar\b.*\bmengetahui', re.I)
RX_PERISTIWA = re.compile(r'^(Ditetapkan|Disahkan|Diundangkan)(?=\s+di\b|\s*[,:]|\s*$)')
RX_PENJELASAN = re.compile(r'^#\s+PENJELASAN\b', re.I)
RX_LAMPIRAN = re.compile(r'^#{1,2}\s+LAMPIRAN\b', re.I)


def simpul(jenis, nomor=None, label=None, judul=None, halaman=None, dikutip=False):
    return {'jenis': jenis, 'nomor': nomor, 'label': label, 'judul': judul, 'teks': [], 'teks_penutup': [],
            'anak': [], 'dikutip': dikutip, 'halaman': halaman}


def tambah(induk, anak):
    induk['anak'].append(anak)
    return anak


# ------------------------------------------------------------------ baca berkas
def baca_md(path):
    teks = Path(path).read_text(encoding='utf-8')
    baris = teks.splitlines()
    meta, mulai = {}, 0
    if baris and baris[0].strip() == '---':
        for i in range(1, len(baris)):
            if baris[i].strip() == '---':
                mulai = i + 1
                break
            m = RX_FM_KUNCI.match(baris[i])
            if m:
                meta[m.group(1)] = m.group(2)
    badan = baris[mulai:]
    if PENANDA_ULANG:
        badan = penanda_struktur.tandai(badan)      # jumlah baris tetap, nomor baris sumber tidak bergeser
    isi, hal = [], 1
    for no, b in enumerate(badan, start=mulai + 1):
        m = RX_HALAMAN.match(b.strip())
        if m:
            hal = int(m.group(1))
            continue
        isi.append((b.rstrip(), hal, no))
    return meta, isi


def bagi_zona(isi):
    """Indeks awal zona: judul, batang tubuh, penutup, penjelasan, lampiran."""
    def cari(mulai, akhir, uji):
        for i in range(mulai, akhir):
            if uji(isi[i][0]):
                return i
        return None
    n = len(isi)
    i_judul = cari(0, n, lambda t: t.startswith('# '))
    i_penj = cari(i_judul + 1, n, lambda t: bool(RX_PENJELASAN.match(t)))
    i_lamp = cari(i_judul + 1, n, lambda t: bool(RX_LAMPIRAN.match(t)))
    batas = min(x for x in (i_penj, i_lamp, n) if x is not None)
    i_bt = cari(i_judul + 1, batas, lambda t: bool(RX_HEADING.match(t)))
    mulai_put = i_bt if i_bt is not None else i_judul + 1
    i_put = cari(mulai_put, batas, lambda t: bool(RX_PENUTUP_AWAL.match(t)))      # rumusan "Agar ... mengetahuinya"
    if i_put is None:                                                              # tanpa rumusan: blok penetapan pertama
        i_put = cari(mulai_put, batas, lambda t: bool(RX_PERISTIWA.match(t)))
    return {'judul': i_judul, 'batang': i_bt, 'penutup': i_put, 'penjelasan': i_penj, 'lampiran': i_lamp, 'akhir': n}


# ------------------------------------------------------------------ batang tubuh
TINGKAT_HEADING = {1: ('Buku', r'^BUKU\s+(\S+)\s*(.*)$'), 2: ('Bab', r'^BAB\s+([IVXLCDM]+[A-Z]?|\d+[A-Z]?)\b\.?\s*(.*)$'),
                   3: ('Bagian', r'^Bagian\s+(\S+)\s*(.*)$'), 4: ('Paragraf', r'^Paragraf\s+(\S+)\s*(.*)$'),
                   5: ('Pasal', r'^Pasal\s+(\d+[A-Za-z]?|[IVXLC]+)\b\s*[.:]?\s*(.*)$')}


RX_KUTIP_AWAL = re.compile(r'^[“”"‘’\']+\s*')     # rumusan perubahan diletakkan di antara tanda kutip


def urai_heading(level, teks):
    teks = RX_KUTIP_AWAL.sub('', teks)
    jenis, pola = TINGKAT_HEADING.get(min(level, 5))
    m = re.match(pola, teks, re.I)
    if not m:
        return ('BagianKhusus', None, None) if level <= 2 else (jenis, None, rapat(teks))
    nomor = m.group(1).strip('.:,')
    judul = rapat(m.group(2)).strip(' -—–.') or None
    return jenis, nomor, judul


def huruf_besar(t):
    huruf = [c for c in t if c.isalpha()]
    return bool(huruf) and all(c.isupper() for c in huruf)


def blok_kutipan(isi, i):
    """Kumpulkan baris kutipan '>' mulai i; kembalikan (baris tanpa satu tingkat '>', indeks sesudah blok)."""
    out, j = [], i
    while j < len(isi):
        t = isi[j][0]
        if t.startswith('>'):
            out.append((re.sub(r'^>\s?', '', t), isi[j][1], isi[j][2]))
            j += 1
            continue
        if not t.strip():
            k = j
            while k < len(isi) and not isi[k][0].strip():
                k += 1
            if k < len(isi) and isi[k][0].startswith('>'):
                j = k
                continue
        break
    return out, j


class PenguraiBatang:
    def __init__(self, akar, dikutip=False):
        self.akar, self.dikutip = akar, dikutip
        self.tumpuk = []          # (level, simpul) Buku..Pasal
        self.ayat = None
        self.rincian = []         # tumpukan rincian per tingkat
        self.awal_pasal = False   # baris isi pertama sesudah heading Pasal (calon judul pasal)

    def pasal(self):
        return self.tumpuk[-1][1] if self.tumpuk and self.tumpuk[-1][1]['jenis'] == 'Pasal' else None

    def wadah(self):
        p = self.pasal()
        if p:
            return p
        return self.tumpuk[-1][1] if self.tumpuk else self.akar

    def terdalam(self):
        return self.rincian[-1] if self.rincian else (self.ayat or self.wadah())

    def boleh_ayat(self):
        w = self.wadah()
        return w['jenis'] in ('Pasal', 'KutipanPerubahan')

    def urai(self, isi):
        i = 0
        while i < len(isi):
            t, hal, _ = isi[i]
            if t.startswith('>'):
                baris, i = blok_kutipan(isi, i)
                k = tambah(self.terdalam(), simpul('KutipanPerubahan', halaman=hal, dikutip=True))
                PenguraiBatang(k, dikutip=True).urai(baris)
                self.awal_pasal = False
                continue
            i += 1
            if not t.strip():
                continue
            mh = RX_HEADING.match(t)
            if mh:
                level = len(mh.group(1))
                jenis, nomor, judul = urai_heading(level, mh.group(2))
                p = self.pasal()
                if jenis == 'BagianKhusus' and self.awal_pasal and p is not None and not p['teks'] and not p['anak'] \
                        and ragam.pakai('L11'):                # judul pasal gaya lama ditulis sebagai heading
                    p['judul'] = rapat(mh.group(2)).strip(' .')
                    self.awal_pasal = False
                    continue
                if jenis == 'BagianKhusus':
                    level = 2
                while self.tumpuk and self.tumpuk[-1][0] >= level:
                    self.tumpuk.pop()
                induk = self.tumpuk[-1][1] if self.tumpuk else self.akar
                lbl = rapat(mh.group(2))
                s = tambah(induk, simpul(jenis, nomor, lbl, judul, hal, self.dikutip))
                self.tumpuk.append((level, s))
                self.ayat, self.rincian, self.awal_pasal = None, [], jenis == 'Pasal'
                continue
            calon_judul = self.awal_pasal
            self.awal_pasal = False
            if t.startswith('|'):
                self.terdalam()['teks'].append(t.strip())
                continue
            mi = RX_ITEM.match(t)
            if mi:
                tingkat = len(mi.group(1).replace('\t', '  ')) // 2
                isi_item = mi.group(2).strip()
                ml = RX_LABEL_ITEM.match(isi_item)
                nomor, teks_item = (ml.group(1) or ml.group(2), ml.group(3)) if ml else (None, isi_item)
                self.rincian = self.rincian[:tingkat]
                induk = self.rincian[-1] if self.rincian else (self.ayat or self.wadah())
                r = tambah(induk, simpul('Rincian', nomor, isi_item.split(' ')[0] if nomor else None, None, hal, self.dikutip))
                if teks_item.strip():
                    r['teks'].append(teks_item.strip())
                self.rincian.append(r)
                continue
            indent = len(t) - len(t.lstrip(' '))
            t0 = t.strip()
            ma = RX_AYAT.match(t0) if indent == 0 else None
            if ma and (ma.group(3) or re.match(r'^\(\d+[a-z]?\)\.', t0)) and not ragam.pakai('L8'):   # aturan L8: "(1)." / "1)"
                ma = None
            if ma and self.boleh_ayat():
                nomor = ma.group(1) or ma.group(3)
                teks_ayat = (ma.group(2) if ma.group(1) else ma.group(4)) or ''
                self.ayat = tambah(self.wadah(), simpul('Ayat', nomor, f'({nomor})', None, hal, self.dikutip))
                if teks_ayat.strip():
                    self.ayat['teks'].append(teks_ayat.strip())
                self.rincian = []
                continue
            p = self.pasal()
            if calon_judul and p is not None and not p['teks'] and not p['anak'] and huruf_besar(t0) and len(t0) <= 150 \
                    and not t0.endswith((';', ':', ',')) and (not t0.endswith('.') or ragam.pakai('L11')):
                p['judul'] = t0.rstrip(' .') if t0.endswith('.') else t0
                continue
            if indent >= 2 and self.rincian:
                tingkat = indent // 2
                tujuan = self.rincian[min(tingkat, len(self.rincian)) - 1]
                tujuan['teks_penutup'].append(t0)
                self.rincian = self.rincian[:tingkat]
                continue
            if self.rincian:          # paragraf tanpa indentasi sesudah rincian: teks penutup wadahnya
                (self.ayat or self.wadah())['teks_penutup'].append(t0)
                self.rincian = []
                continue
            w = self.ayat or self.wadah()
            (w['teks_penutup'] if w['anak'] else w['teks']).append(t0)


# ------------------------------------------------------------------ pembukaan
def urai_pembukaan(isi, akar):
    bagian = None          # 'konsiderans' | 'dasar' | 'persetujuan' | 'diktum'
    wadah = {}
    rincian = []
    ada_butir = False

    def baru(jenis, hal, label=None):
        return tambah(akar, simpul(jenis, label=label, halaman=hal))

    for t, hal, _ in isi:
        if not t.strip():
            continue
        t0 = t.strip()
        mb = RX_BOLD.match(t0)
        if mb:
            lbl, sisa = mb.group(1).strip(), mb.group(2).strip()
            kunci = lbl.rstrip(':').strip().lower()
            if kunci.startswith('menimbang'):
                bagian, ada_butir, rincian = 'konsiderans', False, []
                wadah['konsiderans'] = baru('Konsiderans', hal, lbl)
                t0 = sisa
            elif kunci.startswith('mengingat'):
                bagian, ada_butir, rincian = 'dasar', False, []
                wadah['dasar'] = baru('DasarHukum', hal, lbl)
                t0 = sisa
            elif kunci.startswith('memutuskan'):
                bagian = 'diktum'
                baru('Memutuskan', hal, lbl)['teks'].append(lbl)
                continue
            elif kunci.startswith('menetapkan'):
                bagian = 'diktum'
                wadah['menetapkan'] = baru('Menetapkan', hal, lbl)
                if sisa:
                    wadah['menetapkan']['teks'].append(sisa)
                continue
            elif re.search(r'RAHMAT|TUHAN', lbl, re.I):
                baru('FrasaPembuka', hal)['teks'].append(lbl)
                continue
            elif bagian is None:
                baru('JabatanPembentuk', hal)['teks'].append(lbl.rstrip(' ,'))
                continue
            else:
                t0 = rapat(lbl + ' ' + sisa)
            if not t0:
                continue
        if re.match(r'^Dengan\s+Persetujuan', t0, re.I):
            bagian = 'persetujuan'
            wadah['persetujuan'] = baru('Persetujuan', hal)
            wadah['persetujuan']['teks'].append(t0)
            continue
        if bagian in ('konsiderans', 'dasar'):
            w = wadah['konsiderans' if bagian == 'konsiderans' else 'dasar']
            jenis_butir = 'ButirKonsiderans' if bagian == 'konsiderans' else 'ButirDasarHukum'
            mi = RX_ITEM.match(t)
            if mi:
                tingkat = len(mi.group(1)) // 2
                isi_item = mi.group(2).strip()
                ml = RX_LABEL_ITEM.match(isi_item)
                nomor, teks_item = (ml.group(1) or ml.group(2), ml.group(3)) if ml else (None, isi_item)
                if tingkat == 0:
                    b = tambah(w, simpul(jenis_butir, nomor, isi_item.split(' ')[0] if nomor else None, None, hal))
                    b['teks'].append(teks_item.strip())
                    rincian, ada_butir = [b], True
                else:
                    rincian = rincian[:tingkat] or rincian[:1]
                    r = tambah(rincian[-1], simpul('Rincian', nomor, isi_item.split(' ')[0] if nomor else None, None, hal))
                    r['teks'].append(teks_item.strip())
                    rincian.append(r)
                continue
            if ada_butir and rincian:
                rincian[0]['teks_penutup'].append(t0)
            else:
                b = tambah(w, simpul(jenis_butir, None, None, None, hal))
                b['teks'].append(t0)
            continue
        if bagian == 'persetujuan':
            wadah['persetujuan']['teks'].append(t0)
            continue
        if bagian == 'diktum':
            mt = re.match(r'^Menetapkan\b\s*:?\s*(.*)$', t0, re.I)
            if not mt:                               # aturan L5: diktum bernomor romawi atau bergabung dengan "Mencabut"
                ml = re.match(r'^[IVX]+\.\s*Menetapkan\b\s*:?\s*(.*)$', t0, re.I) or re.match(r'^(.*?\S)\s+(?:dan\s+)?Menetapkan\s*:\s*(.*)$', t0)
                mt = ml if ml and ragam.pakai('L5') else None
            if mt:
                if mt.re.groups == 2:                    # "Mencabut ... dan Menetapkan:" -> bagian depan ke Memutuskan
                    (akar['anak'][-1] if akar['anak'] else akar)['teks'].append(mt.group(1))
                wadah['menetapkan'] = baru('Menetapkan', hal, 'Menetapkan')
                sisa = mt.group(mt.re.groups)
                if sisa:
                    wadah['menetapkan']['teks'].append(sisa)
            elif 'menetapkan' in wadah:
                wadah['menetapkan']['teks'].append(t0)
            else:
                (akar['anak'][-1] if akar['anak'] else akar)['teks'].append(t0)
            continue
        # sebelum Menimbang: baris tanpa tebal
        if re.search(r'RAHMAT\s+TUHAN', t0, re.I):
            baru('FrasaPembuka', hal)['teks'].append(t0)
        elif huruf_besar(t0):
            baru('JabatanPembentuk', hal)['teks'].append(t0.rstrip(' ,'))
        else:
            akar['teks'].append(t0)


# ------------------------------------------------------------------ penutup
def urai_penutup(isi, akar, hasil):
    """Isi `akar` (Penutup) dengan unit; isi `hasil` dengan peristiwa, penempatan, nomor register."""
    blok = None
    i = 0
    baris = [(rapat(t.replace('**', '')), hal) for t, hal, _ in isi if t.strip() and not re.match(r'^\[.*\]$', t.strip())]
    while i < len(baris):
        t, hal = baris[i]
        i += 1
        if RX_PENUTUP_AWAL.match(t) and blok is None:
            r = tambah(akar, simpul('RumusanPenutup', halaman=hal))
            r['teks'].append(t)
            blok = ('rumusan', r)
            continue
        if RX_PERISTIWA.match(t):
            p = {'jenis': RX_PERISTIWA.match(t).group(1).capitalize(), 'baris': [t], 'halaman': hal}
            hasil['peristiwa'].append(p)
            blok = ('peristiwa', p)
            continue
        if RX_AWAL_PENEMPATAN.match(t):
            gab = t
            while not re.search(r'\bNOMOR\b|\bNo\.', gab, re.I) and i < len(baris) and re.search(r'\bNOMOR\b|\bTAHUN\b', baris[i][0], re.I):
                gab += ' ' + baris[i][0]
                i += 1
            pn = penempatan_dari(gab)
            if pn:
                pn['halaman'] = hal
                hasil['penempatan'].append(pn)
            blok = ('penempatan', None)
            continue
        if re.match(r'^NOREG\b', t, re.I):
            reg = t
            if i < len(baris) and baris[i][0].startswith(':'):
                reg += ' ' + baris[i][0]
                i += 1
            hasil['register'].append(rapat(reg))
            blok = ('register', None)
            continue
        if re.match(r'^Salinan\s+sesuai', t, re.I):
            a = tambah(akar, simpul('Autentikasi', halaman=hal))
            a['teks'].append(t)
            blok = ('autentikasi', a)
            continue
        if blok and blok[0] == 'peristiwa':
            blok[1]['baris'].append(t)
        elif blok and blok[0] in ('rumusan', 'autentikasi'):
            blok[1]['teks'].append(t)
        else:
            akar['teks'].append(t)
    for p in hasil['peristiwa']:
        b = p['baris']
        gab = ' '.join(b)
        p['tempat'] = tempat_dari(gab)
        p['tanggal'] = tanggal_dari(gab)
        if not p['tanggal']:               # aturan L9: "Djakarta, 1 Djuli 1960" tanpa kata "tanggal"
            m = re.search(r'(\d{1,2}\s+[A-Za-z]+\s+\d{4})', gab)
            p['tanggal'] = tanggal_dari('tanggal ' + m.group(1)) if m and ragam.pakai('L9') else None
        k = 0                              # baris tempat/tanggal di awal blok dilewati; sisanya pejabat
        while k < len(b) and (k == 0 or re.search(r'\btanggal\b|^\d{1,2}\s', b[k], re.I)):
            k += 1
        p['jabatan'], p['nama'] = pejabat_dari(b[k:])
    return hasil


# ------------------------------------------------------------------ penjelasan
RX_PENJ_LABEL = re.compile(r'^\*\*(.+?)\*\*\s*:?\s*$')
RX_PENJ_PASAL = re.compile(r'^Pasal\s+(\d+[A-Z]?|[IVXLC]+)\s*[.:]?\s*(?:(sampai\s+dengan|s/d|s\.d\.?|dan|-)\s*(?:pasal\s+)?(\d+[A-Z]?|[IVXLC]+))?\s*[.:]?\s*$', re.I)


def cakupan_pasal(m):
    """Nomor Pasal yang dijelaskan oleh heading penjelasan: tunggal, 'A dan B', atau rentang 'A sampai dengan B'."""
    a, hub, b = m.group(1), m.group(2), m.group(3)
    if not b:
        return [a]
    if hub.lower() == 'dan':
        return [a, b]
    if a.isdigit() and b.isdigit() and int(a) <= int(b):
        return [str(x) for x in range(int(a), int(b) + 1)]
    return [a, b]


def urai_penjelasan(isi, akar, hasil, dikutip=False, wadah_awal=None):
    """Isi `akar` (Penjelasan) dengan unit penjelasan. Kutipan '>' diurai rekursif di bawah unit aktif."""
    umum = pdp = None
    kini = wadah_awal            # unit aktif penerima teks
    pasal_kini = None
    rincian = []
    i = 0
    while i < len(isi):
        t, hal, _ = isi[i]
        if t.startswith('>'):
            baris, i = blok_kutipan(isi, i)
            urai_penjelasan(baris, kini or akar, hasil, dikutip=True, wadah_awal=kini or akar)
            continue
        i += 1
        if not t.strip():
            continue
        t0 = t.strip()
        if RX_PENJELASAN.match(t0) and not dikutip:
            tambah(akar, simpul('JudulPenjelasan', halaman=hal))['teks'].append(re.sub(r'^#\s+', '', t0))
            continue
        if RX_AWAL_PENEMPATAN.match(t0) and not dikutip:
            pn = penempatan_dari(t0)
            if pn:
                pn['halaman'] = hal
                hasil['penempatan'].append(pn)
            continue
        mh = RX_HEADING.match(t0)
        if mh:
            level, isi_h = len(mh.group(1)), rapat(mh.group(2))
            mp = RX_PENJ_PASAL.match(isi_h)
            if mp and mp.group(3) and not ragam.pakai('L7'):   # aturan L7: heading penjelasan gabungan beberapa Pasal
                mp = None
            if mp:
                if not dikutip and pdp is None:
                    pdp = tambah(akar, simpul('PenjelasanPasalDemiPasal', label='PASAL DEMI PASAL', halaman=hal))
                induk = pdp if (pdp is not None and not dikutip) else (wadah_awal or akar)
                pasal_kini = tambah(induk, simpul('PenjelasanPasal', mp.group(1), isi_h, None, hal, dikutip))
                pasal_kini['cakupan'] = cakupan_pasal(mp)
                kini, rincian = pasal_kini, []
                continue
            if level == 2 and not dikutip:
                if re.search(r'PASAL\s+DEMI\s+PASAL', isi_h, re.I):
                    pdp = tambah(akar, simpul('PenjelasanPasalDemiPasal', label=isi_h, halaman=hal))
                    kini, pasal_kini = pdp, None
                elif re.search(r'\bUMUM\b', isi_h, re.I):
                    umum = tambah(akar, simpul('PenjelasanUmum', label=isi_h, halaman=hal))
                    kini, pasal_kini = umum, None
                else:
                    kini, pasal_kini = tambah(akar, simpul('PenjelasanLain', label=isi_h, halaman=hal)), None
                rincian = []
                continue
            if kini is None:
                kini = umum = tambah(akar, simpul('PenjelasanUmum', label='UMUM', halaman=hal))
            kini['teks'].append(isi_h)           # subjudul di dalam penjelasan umum
            continue
        ml = RX_PENJ_LABEL.match(t0)
        if ml and (pasal_kini is not None or (wadah_awal is not None and wadah_awal['jenis'] != 'Penjelasan')):
            induk = pasal_kini if pasal_kini is not None else wadah_awal
            kini = tambah(induk, simpul('PenjelasanUnit', None, ml.group(1).strip().rstrip(':'), None, hal, dikutip))
            rincian = []
            continue
        if kini is None:
            kini = umum = tambah(akar, simpul('PenjelasanUmum', label='UMUM', halaman=hal))
        mi = RX_ITEM.match(t)
        if mi:
            tingkat = len(mi.group(1)) // 2
            isi_item = mi.group(2).strip()
            mlb = RX_LABEL_ITEM.match(isi_item)
            nomor, teks_item = (mlb.group(1) or mlb.group(2), mlb.group(3)) if mlb else (None, isi_item)
            rincian = rincian[:tingkat]
            r = tambah(rincian[-1] if rincian else kini, simpul('Rincian', nomor, isi_item.split(' ')[0] if nomor else None, None, hal, dikutip))
            r['teks'].append(teks_item.strip())
            rincian.append(r)
            continue
        if rincian:
            kini['teks_penutup'].append(t0)
            rincian = []
            continue
        kini['teks'].append(t0)


# ------------------------------------------------------------------ dokumen
def urai_dokumen(path):
    meta, isi = baca_md(path)
    z = bagi_zona(isi)
    judul = re.sub(r'^#\s+', '', isi[z['judul']][0]).strip()
    ident = identitas_judul(judul)
    akhir_bt = next(x for x in (z['penutup'], z['penjelasan'], z['lampiran'], z['akhir']) if x is not None)
    akhir_put = next(x for x in (z['penjelasan'], z['lampiran'], z['akhir']) if x is not None)

    pembukaan = simpul('Pembukaan', halaman=isi[z['judul']][1])
    urai_pembukaan(isi[z['judul'] + 1:z['batang']], pembukaan)

    batang = simpul('BatangTubuh', halaman=isi[z['batang']][1])
    PenguraiBatang(batang).urai(isi[z['batang']:akhir_bt])

    hasil = {'peristiwa': [], 'penempatan': [], 'register': []}
    penutup = simpul('Penutup', halaman=isi[z['penutup']][1] if z['penutup'] is not None else None)
    if z['penutup'] is not None:
        urai_penutup(isi[z['penutup']:akhir_put], penutup, hasil)

    penjelasan = None
    if z['penjelasan'] is not None:
        penjelasan = simpul('Penjelasan', halaman=isi[z['penjelasan']][1])
        akhir_pj = z['lampiran'] if z['lampiran'] and z['lampiran'] > z['penjelasan'] else z['akhir']
        urai_penjelasan(isi[z['penjelasan']:akhir_pj], penjelasan, hasil)

    lampiran = None
    if z['lampiran'] is not None:
        lampiran = simpul('Lampiran', label=rapat(re.sub(r'^#+\s+', '', isi[z['lampiran']][0])), halaman=isi[z['lampiran']][1])
        akhir_l = z['penjelasan'] if z['penjelasan'] and z['penjelasan'] > z['lampiran'] else z['akhir']
        lampiran['teks'] = [t.strip() for t, _, _ in isi[z['lampiran'] + 1:akhir_l] if t.strip()]

    return {'id': meta.get('id') or Path(path).stem, 'meta': meta, 'judul': judul, 'identitas': ident,
            'pembukaan': pembukaan, 'batang': batang, 'penutup': penutup, 'penjelasan': penjelasan, 'lampiran': lampiran,
            'peristiwa': hasil['peristiwa'], 'penempatan': hasil['penempatan'], 'register': hasil['register'],
            'zona_baris': {k: (isi[v][2] if v is not None and v < len(isi) else None) for k, v in z.items()}}


def hitung(simpul_akar, jenis):
    n = int(simpul_akar['jenis'] == jenis)
    for a in simpul_akar['anak']:
        n += hitung(a, jenis)
    return n
