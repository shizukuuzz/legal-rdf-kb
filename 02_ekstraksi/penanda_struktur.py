"""Penanda ulang struktur: teks peraturan (bermarkup atau tidak, berderau atau tidak) -> MD bentuk baku parser.

Lapisan ini dipasang di depan `parser_md`. Ia hanya memakai pola umum tata naskah peraturan (Lampiran II UU 12/2011:
judul, Pembukaan, BAB/Bagian/Paragraf/Pasal, ayat, rincian, Penutup, Penjelasan) dan aturan ejaan label. Tidak ada
nama, nomor, atau tahun dokumen tertentu.

Yang dikerjakan:
1. Spasi: spasi ganda di dalam baris dirapatkan, spasi akhir baris dibuang (indentasi awal baris dipertahankan).
2. Label berderau: angka label yang tercampur huruf mirip angka ("Pasal I5", "Pasal 1O", "(l2)") dikembalikan ke
   angka bila tokennya memuat angka; spasi di dalam label dirapatkan ("( 1 )", "Pasal5", "Pasal   5");
   kata label huruf kapital ("PASAL 5", "BAGIAN KEDUA") ditulis dalam bentuk baku.
3. Markup yang hilang ditambahkan dari teks labelnya:
   judul `#`, BUKU `#`, BAB `##`, Bagian `###`, Paragraf `####`, Pasal `#####`, PENJELASAN `#`,
   seksi Penjelasan (UMUM, PASAL DEMI PASAL) `##`, label Pembukaan (`**Menimbang:**`, `**Mengingat:**`,
   `**MEMUTUSKAN:**`, `**Menetapkan:**`, `**DENGAN RAHMAT TUHAN YANG MAHA ESA**`), sub-label Penjelasan
   (`**Ayat (1)**`, `**Huruf a**`, `**Angka 1**`), dan butir rincian (`- a.`, `- 1.`, `- a)`, `- 1)`).

Batas kutipan perubahan (`>`) tidak ditebak: di naskah sumber batas itu ditandai indentasi, dan sebagian besar
naskah tidak membatasinya dengan tanda kutip. Penanda `>` yang ada dipertahankan dan isinya ikut diproses.
Baris yang sudah bermarkup hanya dirapikan labelnya; markupnya tidak diubah. Untuk MD yang sudah baku, keluaran
sama dengan masukan.
"""
import re

RX_PREFIKS = re.compile(r'^((?:>\s?)*)(.*)$')
RX_MARKUP = re.compile(r'^(#{1,6}\s|\*\*|-\s|\||<!--)')
RX_JUDUL_DOK = re.compile(r'^(UNDANG-UNDANG|PERATURAN|KEPUTUSAN|PENETAPAN|INSTRUKSI|KETETAPAN)\b', re.I)

# token angka berderau: memuat sedikitnya satu angka dan selebihnya angka atau huruf mirip angka
MIRIP_ANGKA = str.maketrans({'l': '1', 'I': '1', '|': '1', 'O': '0', 'o': '0'})
RX_TOKEN_ANGKA = r'(?=[0-9lI|Oo]*\d)[0-9lI|Oo]+'


def angka_bersih(tok):
    """Huruf mirip angka diganti angka bila masih diikuti angka ("I5" -> "15", "1O2" -> "102") atau berhuruf kecil
    ("1o" -> "10"). Huruf kapital di ujung token dibiarkan karena itu sisipan pasal ("Pasal 18I", "Pasal 44O")."""
    out = []
    for i, c in enumerate(tok):
        if c in 'lIO|o' and (c in 'lo|' or any(d.isdigit() for d in tok[i + 1:])):
            c = c.translate(MIRIP_ANGKA)
        out.append(c)
    return ''.join(out)


# label struktur batang tubuh: regex hanya menangkap kata label dan nomornya; sisa baris disalin apa adanya
RX_BUKU = re.compile(r'^(BUKU)\s+(KE\w+|[IVXLC]+|\d+)\b')
KUTIP = r'([“”"]?)'                                               # heading di dalam kutipan perubahan diawali tanda kutip
RX_BAB = re.compile(r'^' + KUTIP + r'(BAB|Bab)\s*([IVXLC]+[A-Z]?|' + RX_TOKEN_ANGKA + r'[A-Z]?)\b')
RX_BAGIAN = re.compile(r'^' + KUTIP + r'(Bagian|BAGIAN)\s+((?:Ke|KE)\w+(?:\s+(?:Belas|BELAS))?|Pertama|PERTAMA|' + RX_TOKEN_ANGKA + r')\b')
RX_PARAGRAF = re.compile(r'^' + KUTIP + r'(Paragraf|PARAGRAF)\s*(' + RX_TOKEN_ANGKA + r')\b')
RX_PASAL = re.compile(r'^([“”"]?)(Pasal|PASAL)\s*(' + RX_TOKEN_ANGKA + r'[A-Z]?|[IVXLC]+)(?![\w])')
RX_SISA_PASAL = re.compile(r'^\s*[.:]?\s*$')                     # Pasal berdiri sendiri di barisnya
RX_PASAL_PENJ = re.compile(r'^([“”"]?)(Pasal|PASAL)\s*(' + RX_TOKEN_ANGKA + r'[A-Z]?|[IVXLC]+)'
                           r'(\s*(?:sampai\s+dengan|s/d|s\.d\.?|dan|-)\s*(?:[Pp]asal\s+)?(?:\d+[A-Z]?|[IVXLC]+))?\s*([.:]?)\s*$')
RX_PENJELASAN = re.compile(r'^PENJELASAN\b[^a-z]*$')          # judul Penjelasan ditulis huruf kapital
RX_SEKSI_PENJ = re.compile(r'^((?:[IVX]+|\d+|[A-Z])\.\s*)?(PENJELASAN\s+)?(UMUM|PASAL\s+DEMI\s+PASAL)\s*[.:]?$', re.I)
RX_SUB_PENJ = re.compile(r'^((?i:Ayat|Huruf|Hurur|Angka))\s*\(?[0-9A-Za-z]{1,4}\)?'
                         r'(\s*(?:,|dan|sampai\s+dengan|s/d)\s*(?:(?:Ayat|Huruf|Angka)\s*)?\(?[0-9A-Za-z]{1,4}\)?)*\s*[.:;]?$')
RX_LABEL_PEMBUKAAN = re.compile(r'^((?:Menimbang|Mengingat|MEMUTUSKAN|Memutuskan|Menetapkan|MENETAPKAN|MENIMBANG|MENGINGAT)\b\s*(:?))\s*(.*)$')
RX_KAPITAL = re.compile(r'^[^a-z]*[A-Z][^a-z]*$')               # baris tanpa huruf kecil
RX_RAHMAT = re.compile(r'^DENGAN\s+RAHMAT\s+TUHAN\s+YANG\s+MAHA\s+ESA\s*$', re.I)
RX_RINCIAN = re.compile(r'^(\((?:[a-z]{1,2}|\d+)\)|(?:[a-z]{1,2}|\d+)[.)])\s+\S')
RX_AYAT_KURUNG = re.compile(r'^\(\s*(' + RX_TOKEN_ANGKA + r')\s*([a-z]?)\s*\)')
RX_AYAT_TUTUP = re.compile(r'^(\d+)\)\s')
RX_PENUTUP = re.compile(r'^Agar\b.*\bmengetahui', re.I)


def rapikan_spasi(badan):
    indent = len(badan) - len(badan.lstrip(' '))
    return ' ' * indent + re.sub(r'[ \t]{2,}', ' ', badan.strip())


def baku_kata(k):
    return k[0].upper() + k[1:].lower()


def label_batang(t, bermarkup=False):
    """Kenali label struktur batang tubuh; kembalikan (markup, label baku + sisa baris) atau None.
    bermarkup=True: baris sudah heading, jadi syarat "berdiri sendiri" tidak diperiksa."""
    m = RX_PASAL.match(t)
    if m and (bermarkup or RX_SISA_PASAL.match(t[m.end():])):
        no = m.group(3) if re.fullmatch(r'[IVXLC]+', m.group(3)) else angka_bersih(m.group(3))
        return '#####', f'{m.group(1)}Pasal {no}' + t[m.end():]
    m = RX_BAB.match(t)
    sisa = t[m.end():] if m else ''
    if m and (bermarkup or ((m.group(2) == 'BAB' or not re.search(r'[a-z]', sisa)) and not t.endswith((';', ',')))):
        no = m.group(3) if re.fullmatch(r'[IVXLC]+[A-Z]?', m.group(3)) else angka_bersih(m.group(3))
        return '##', f'{m.group(1)}BAB {no}' + sisa
    m = RX_BAGIAN.match(t)
    if m and (bermarkup or (len(t) <= 150 and not t.endswith((';', ',')))):
        no = m.group(3)
        no = angka_bersih(no) if re.search(r'\d', no) else ' '.join(baku_kata(w) for w in no.split())
        return '###', f'{m.group(1)}Bagian {no}' + t[m.end():]
    m = RX_PARAGRAF.match(t)
    if m and (bermarkup or (len(t) <= 150 and not t.endswith((';', ',')))):
        return '####', f'{m.group(1)}Paragraf {angka_bersih(m.group(3))}' + t[m.end():]
    m = RX_BUKU.match(t)
    if m and not bermarkup:
        return '#', t
    return None


def rapikan_heading(badan):
    """Baris heading yang sudah bermarkup: rapikan label saja; tingkat markup dan sisa baris tidak diubah."""
    mh = re.match(r'^(#{1,6})\s+(.*)$', badan)
    hb = label_batang(mh.group(2), bermarkup=True)
    return f'{mh.group(1)} {hb[1]}' if hb else badan


def rapikan_ayat(badan):
    """'( 1 )', '(l)2' dsb. di awal baris -> '(1)'."""
    indent = len(badan) - len(badan.lstrip(' '))
    t = badan.lstrip(' ')
    m = RX_AYAT_KURUNG.match(t)
    if m:
        return ' ' * indent + f'({angka_bersih(m.group(1))}{m.group(2)})' + t[m.end():]
    return badan


def tandai(baris):
    """Masukan: baris isi dokumen (sesudah front matter, termasuk penanda halaman). Keluaran: baris bentuk baku."""
    ada_judul = any(re.match(r'^#\s', b) for b in baris)
    zona = 'awal'
    sebelum = None                       # jenis baris bermakna terakhir: 'pasal', 'ayat', 'rincian', 'lain'
    ayat_tutup = {}                      # per tingkat kutipan: Pasal aktif memakai ayat bentuk "1)" (ragam lama)
    lewat_konsiderans = False            # label Menimbang sudah lewat
    out = []
    for b in baris:
        if b.lstrip().startswith('<!--'):
            out.append(b)
            continue
        m = RX_PREFIKS.match(b)
        pre, badan = m.group(1), m.group(2)
        if not badan.strip():
            out.append(b.rstrip() if pre else '')
            continue
        if badan.lstrip().startswith('|'):
            out.append(b.rstrip())
            continue
        badan = rapikan_spasi(badan)
        t = badan.strip()
        indent = len(badan) - len(badan.lstrip(' '))

        # --- zona (hanya di luar kutipan)
        if not pre:
            if zona == 'awal':
                if not ada_judul and not RX_MARKUP.match(t):
                    out.append('# ' + t)
                    zona, sebelum = 'pembukaan', 'lain'
                    continue
                if re.match(r'^#\s', t):
                    out.append(t)
                    zona = 'pembukaan'
                    continue
            if re.match(r'^#\s+PENJELASAN\b', t, re.I) or (zona not in ('awal', 'penjelasan') and RX_PENJELASAN.match(t)):
                out.append(t if t.startswith('#') else '# ' + t)
                zona, sebelum = 'penjelasan', 'lain'
                continue
            if zona in ('pembukaan', 'batang') and RX_PENUTUP.match(t):
                zona = 'penutup'

        if re.match(r'^(\*\*)?(Menimbang|MENIMBANG)\b', t):
            lewat_konsiderans = True
        if RX_MARKUP.match(t):
            if t.startswith('#'):
                t2 = rapikan_heading(t)
                if not pre and zona == 'pembukaan' and re.match(r'^#{1,5}\s', t2):
                    zona = 'batang'
                sebelum = 'pasal' if re.match(r'^#####\s+[“”"]?Pasal\b', t2) else 'lain'
                ayat_tutup[pre.count('>')] = False
                out.append(pre + ' ' * indent + t2 if pre else ' ' * indent + t2)
                continue
            if t.startswith('- '):
                sebelum = 'rincian'
            out.append(pre + badan if pre else badan)
            continue

        zona_efektif = 'batang' if pre and zona != 'penjelasan' else zona
        hasil = None
        if zona_efektif in ('pembukaan', 'batang'):
            hb = label_batang(t) if indent == 0 else None
            if hb:
                if not pre and zona == 'pembukaan':
                    zona = 'batang'
                sebelum = 'pasal' if hb[0] == '#####' else 'lain'
                ayat_tutup[pre.count('>')] = False
                out.append(pre + hb[0] + ' ' + hb[1])
                continue
        if zona_efektif == 'pembukaan' and indent == 0:
            if RX_RAHMAT.match(t):
                hasil = f'**{t}**'
            elif not lewat_konsiderans and not pre and RX_KAPITAL.match(t) and len(t) <= 80:
                hasil = f'**{t}**'                       # jabatan pembentuk: "PRESIDEN REPUBLIK INDONESIA,"
            else:
                ml = RX_LABEL_PEMBUKAAN.match(t)
                if ml and (ml.group(2) or not ml.group(3)):      # label diikuti titik dua, atau berdiri sendiri
                    hasil = f'**{ml.group(1)}**' + (f' {ml.group(3)}' if ml.group(3) else '')
        if zona_efektif == 'penjelasan' and indent == 0 and hasil is None:
            if RX_SEKSI_PENJ.match(t) and not pre:
                hasil = '## ' + t
            else:
                mp = RX_PASAL_PENJ.match(t)
                if mp:
                    no = mp.group(3) if re.fullmatch(r'[IVXLC]+', mp.group(3)) else angka_bersih(mp.group(3))
                    hasil = f'##### {mp.group(1)}Pasal {no}{mp.group(4) or ""}{mp.group(5)}'
                    sebelum = 'pasal'
                elif RX_SUB_PENJ.match(t) and len(t) <= 80:
                    hasil = f'**{t}**'
        if hasil is not None:
            out.append(pre + hasil)
            if not hasil.startswith('#####'):
                sebelum = 'lain'
            continue

        # ayat dan rincian
        badan = rapikan_ayat(badan)
        t = badan.strip()
        if zona_efektif in ('pembukaan', 'batang', 'penjelasan'):
            if RX_AYAT_KURUNG.match(t) and indent == 0:
                sebelum = 'ayat'
                out.append(pre + badan)
                continue
            mr = RX_RINCIAN.match(t)
            if mr:
                # "1)" tepat di awal Pasal menandai ayat bentuk lama; "n)" tak berindentasi berikutnya di Pasal itu juga ayat
                tk = pre.count('>')
                if indent == 0 and RX_AYAT_TUTUP.match(t) and zona_efektif == 'batang' \
                        and (ayat_tutup.get(tk) or (sebelum == 'pasal' and t.startswith('1)'))):
                    ayat_tutup[tk] = True
                    sebelum = 'ayat'
                    out.append(pre + badan)
                    continue
                sebelum = 'rincian'
                out.append(pre + ' ' * indent + '- ' + t)
                continue
        sebelum = 'lain' if zona_efektif != 'penjelasan' or sebelum != 'pasal' else sebelum
        out.append(pre + badan if pre else badan)
    return out
