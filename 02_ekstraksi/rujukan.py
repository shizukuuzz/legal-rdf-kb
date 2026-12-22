"""Deteksi rujukan unit (Pasal/ayat/huruf/angka) di teks dan pengikatannya ke peraturan, berbasis aturan.

Bentuk yang dikenali (pola umum tata naskah, berlaku untuk semua dokumen):
- "Pasal 5", "Pasal 5 ayat (1)", "Pasal 5 ayat (1) huruf a", "Pasal-Pasal 23 dan 35"
- deret dan rentang: "Pasal 5, Pasal 6, dan Pasal 7", "Pasal 5 sampai dengan Pasal 9", "ayat (1) dan ayat (2)"
- rantai deret yang diikuti nama peraturan: "Pasal 4 ayat (1) dan Pasal 17 Undang-Undang Dasar ..."
- relatif: "ayat (2)" tanpa Pasal (ke Pasal yang sama), "huruf a" tanpa Pasal/ayat (ke wadah yang sama)
- eksplisit internal: "Pasal 5 Undang-Undang ini"
"""
import re

import ragam

N = r'\d+[A-Za-z]?'
SEP = r'(?:\s*,\s*(?:dan\s+|atau\s+|serta\s+)?|\s+(?:dan|atau|serta)\s+|\s+(?:sampai\s+dengan|s\.?\s?/?\s?d\.?)\s+|\s*-\s*)'
RENTANG = re.compile(r'sampai\s+dengan|s\.?\s?/?\s?d\.?|-', re.I)

RX_SEQ = re.compile(
    r'\b[Pp]asal(?:-[Pp]asal)?\s+(?P<p>' + N + r'(?:' + SEP + r'(?:[Pp]asal\s+)?' + N + r'(?![\w)]))*)'
    r'(?P<ayat>(?:\s*,?\s*)[Aa]yat\s*\(?\s*' + N + r'\s*\)?(?:' + SEP + r'(?:[Aa]yat\s*)?\(\s*' + N + r'\s*\))*)?'
    r'(?P<huruf>\s*,?\s*huruf\s+[a-z]{1,2}\b(?:' + SEP + r'(?:huruf\s+)?[a-z]{1,2}\b)*)?'
    r'(?P<angka>\s*,?\s*angka\s+' + N + r'(?:' + SEP + r'(?:angka\s+)?' + N + r')*)?')
RX_AYAT_SAJA = re.compile(
    r'\b[Aa]yat\s*(?:\(\s*(?P<a>' + N + r')\s*\)|(?:(?<=dalam ayat )|(?<=pada ayat ))(?P<a2>\d+)\b)(?P<lain>(?:' + SEP + r'(?:[Aa]yat\s*)?\(\s*' + N + r'\s*\))*)'
    r'(?P<huruf>\s*,?\s*huruf\s+[a-z]{1,2}\b(?:' + SEP + r'(?:huruf\s+)?[a-z]{1,2}\b)*)?')
RX_HURUF_SAJA = re.compile(r'\bhuruf\s+(?P<h>[a-z]{1,2}\b(?:' + SEP + r'(?:huruf\s+)?[a-z]{1,2}\b)*)')
RX_INI = re.compile(r'^\s*,?\s*(?:Undang\s*-?\s*[Uu]ndang|Peraturan|Keputusan|Qanun)\b[^,.;()]{0,60}?\s+ini\b')
RX_SAMBUNG = re.compile(r'^\s*(?:,\s*)?(?:(?:dalam|pada|dari|di)\s+)?')
RX_SEP_PENUH = re.compile(r'^' + SEP + r'$', re.I)


def _deret(teks, pola_isi):
    """Nilai dalam deret "a, b, dan c" / rentang "1 sampai dengan 4" (angka atau huruf)."""
    nilai = [(m.group(0), m.start(), m.end()) for m in re.finditer(pola_isi, teks)]
    out = []
    for i, (v, a, b) in enumerate(nilai):
        if i and RENTANG.search(teks[nilai[i - 1][2]:a]) and not re.search(r'[,;]', teks[nilai[i - 1][2]:a]):
            u = out[-1]
            if u.isdigit() and v.isdigit() and int(u) < int(v) <= int(u) + 200:
                out += [str(x) for x in range(int(u) + 1, int(v) + 1)]
                continue
            if len(u) == 1 and len(v) == 1 and u.isalpha() and v.isalpha() and u < v:
                out += [chr(c) for c in range(ord(u) + 1, ord(v) + 1)]
                continue
        out.append(v)
    return out


def urai_seq(m):
    """Daftar sasaran [(pasal, ayat|None, huruf|None, angka|None)] dari satu kecocokan RX_SEQ."""
    pasal = _deret(m.group('p'), N)
    ayat = _deret(re.sub(r'[Aa]yat', ' ', m.group('ayat')), N) if m.group('ayat') else []
    huruf = _deret(re.sub(r'huruf', ' ', m.group('huruf')), r'\b[a-z]{1,2}\b') if m.group('huruf') else []
    angka = _deret(re.sub(r'angka', ' ', m.group('angka')), N) if m.group('angka') else []
    out = [(p, None, None, None) for p in pasal[:-1]]
    akhir = pasal[-1]
    if ayat:
        out += [(akhir, a, None, None) for a in ayat[:-1]]
        ay = ayat[-1]
    else:
        ay = None
    if huruf:
        out += [(akhir, ay, h, None) for h in huruf]
    elif angka:
        out += [(akhir, ay, None, a) for a in angka]
    else:
        out.append((akhir, ay, None, None))
    return out


def temukan(teks, rujukan_per):
    """Rujukan unit di `teks`.

    `rujukan_per`: hasil pola.rujukan_peraturan(teks) (posisi rujukan peraturan bernomor).
    Kembalikan daftar dict: {'sasaran': [(pasal, ayat, huruf, angka)], 'peraturan': rujukan|None|'ini',
    'relatif': None|'ayat'|'huruf', 'teks': kutipan, 'awal', 'akhir'}.
    """
    teks = teks or ''
    hasil = []
    for m in RX_SEQ.finditer(teks):
        hasil.append({'sasaran': urai_seq(m), 'peraturan': None, 'relatif': None, 'teks': m.group(0).strip(),
                      'awal': m.start(), 'akhir': m.end()})
    # ikat ke peraturan sesudahnya; rantai yang hanya dipisah penghubung berbagi peraturan yang sama
    for i, h in enumerate(hasil):
        sisa = teks[h['akhir']:]
        if RX_INI.match(sisa):
            h['peraturan'] = 'ini'
            continue
        lompat = len(RX_SAMBUNG.match(sisa).group(0))
        h['peraturan'] = next((r for r in rujukan_per if r['awal'] == h['akhir'] + lompat), None)
    for i in range(len(hasil) - 2, -1, -1):
        h, b = hasil[i], hasil[i + 1]
        if h['peraturan'] is None and b['peraturan'] is not None and RX_SEP_PENUH.match(teks[h['akhir']:b['awal']] or ' '):
            h['peraturan'] = b['peraturan']
    terpakai = [(h['awal'], h['akhir']) for h in hasil]
    for m in RX_AYAT_SAJA.finditer(teks):
        if any(a <= m.start() < b for a, b in terpakai):
            continue
        if m.group('a2') and not ragam.pakai('L8'):          # aturan L8: "dalam ayat 1" tanpa kurung
            continue
        ayat = _deret((m.group('a') or m.group('a2')) + (m.group('lain') or ''), N)
        huruf = _deret(re.sub(r'huruf', ' ', m.group('huruf')), r'\b[a-z]{1,2}\b') if m.group('huruf') else []
        sas = [(None, a, None, None) for a in (ayat if not huruf else ayat[:-1])] + [(None, ayat[-1], h, None) for h in huruf]
        hasil.append({'sasaran': sas, 'peraturan': None, 'relatif': 'ayat', 'teks': m.group(0).strip(), 'awal': m.start(), 'akhir': m.end()})
        terpakai.append((m.start(), m.end()))
    for m in RX_HURUF_SAJA.finditer(teks):
        if any(a <= m.start() < b for a, b in terpakai):
            continue
        huruf = _deret(re.sub(r'huruf', ' ', m.group('h')), r'\b[a-z]{1,2}\b')
        hasil.append({'sasaran': [(None, None, h, None) for h in huruf], 'peraturan': None, 'relatif': 'huruf',
                      'teks': m.group(0).strip(), 'awal': m.start(), 'akhir': m.end()})
    return sorted(hasil, key=lambda h: h['awal'])
