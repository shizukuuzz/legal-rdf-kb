# A13. Source code of the hierarchical rule base (excerpts from paper v6)

Paper v7 gives the rules as IF–THEN pseudocode (Algorithms 1–3). The Python excerpts below were Listings 1–3 of v6; the full files are in `revisi_ijodas_rdf/02_ekstraksi/`. Identifiers are in Indonesian and follow the names of the document parts.

## Rule to source map

| Rule (paper v7) | Source file | Function or pattern |
|---|---|---|
| R1.1–R1.5 | `parser_md.py` | `bagi_zona`, `RX_PENJELASAN`, `RX_PENUTUP_AWAL`, `RX_PERISTIWA` |
| R2.1–R2.4 | `parser_md.py` | `urai_pembukaan` (L5 in the "Menetapkan" branch) |
| R2.5–R2.10 | `parser_md.py` | `PenguraiBatang.urai`, `TINGKAT_HEADING`, `RX_ITEM`, `RX_AYAT` (L8, L11) |
| R2.11–R2.13 | `parser_md.py`, `pola.py` | `urai_penutup`, `tanggal_dari` (L9), `penempatan_dari` |
| R2.14–R2.16 | `parser_md.py` | `urai_penjelasan`, `RX_PENJ_PASAL` (L7), `RX_PENJ_LABEL` |
| R3.1 | `pola.py` | `rujukan_peraturan` (L1, L2), `RX_STAATSBLAD` |
| R3.2 | `rujukan.py`, `ekstrak_rdf.py` | `RX_SEQ`, `temukan` (L8), `Pembangun.rujukan` |
| R3.3–R3.6 | `ekstrak_rdf.py`, `pola.py` | `Pembangun.bangun`: legal basis, repeal (L3, L4), amendment (L10), entry into force (L6) |
| L1–L11 | `ragam.py` | `ATURAN`, `pakai`, `MODE` (ablation switch) |

## Listing 1. Level 1: splitting a document into zones (parser_md.py)

```python
RX_HEADING = re.compile(r'^(#{1,6})\s+(.*?)\s*$')
# closing formula, enactment block, elucidation and attachment headings
RX_PENUTUP_AWAL = re.compile(r'^Agar\b.*\bmengetahui', re.I)
RX_PERISTIWA = re.compile(
    r'^(Ditetapkan|Disahkan|Diundangkan)(?=\s+di\b|\s*[,:]|\s*$)')
RX_PENJELASAN = re.compile(r'^#\s+PENJELASAN\b', re.I)
RX_LAMPIRAN = re.compile(r'^#{1,2}\s+LAMPIRAN\b', re.I)

def bagi_zona(isi):
    """Start index of each zone: title, body, closing part, elucidation,
    attachment."""
    ...                    # cari(mulai, akhir, uji): first line that passes
    n = len(isi)
    i_judul = cari(0, n, lambda t: t.startswith('# '))
    i_penj = cari(i_judul + 1, n, lambda t: bool(RX_PENJELASAN.match(t)))
    i_lamp = cari(i_judul + 1, n, lambda t: bool(RX_LAMPIRAN.match(t)))
    batas = min(x for x in (i_penj, i_lamp, n) if x is not None)
    i_bt = cari(i_judul + 1, batas, lambda t: bool(RX_HEADING.match(t)))
    mulai_put = i_bt if i_bt is not None else i_judul + 1
    i_put = cari(mulai_put, batas,
                 lambda t: bool(RX_PENUTUP_AWAL.match(t)))
    if i_put is None:            # no closing formula: first enactment block
        i_put = cari(mulai_put, batas,
                     lambda t: bool(RX_PERISTIWA.match(t)))
    return {'judul': i_judul, 'batang': i_bt, 'penutup': i_put,
            'penjelasan': i_penj, 'lampiran': i_lamp, 'akhir': n}
```

## Listing 2. Level 2: building the unit tree of the body (parser_md.py)

```python
TINGKAT_HEADING = {
    1: ('Buku', r'^BUKU\s+(\S+)\s*(.*)$'),                         # book
    2: ('Bab', r'^BAB\s+([IVXLCDM]+[A-Z]?|\d+[A-Z]?)\b\.?\s*(.*)$'), # chapter
    3: ('Bagian', r'^Bagian\s+(\S+)\s*(.*)$'),                     # section
    4: ('Paragraf', r'^Paragraf\s+(\S+)\s*(.*)$'),              # subsection
    5: ('Pasal', r'^Pasal\s+(\d+[A-Za-z]?|[IVXLC]+)\b\s*[.:]?\s*(.*)$')}
RX_AYAT = re.compile(r'^\((\d+[a-z]?)\)\.?\s*(.*)$'        # clause "(2) ..."
                     r'|^(\d+[a-z]?)\)\.?\s+(.*)$', re.S)

class PenguraiBatang:                                         # body parser
    def urai(self, isi):
        ...
            mh = RX_HEADING.match(t)
            if mh:                          # heading: unit type from level
                level = len(mh.group(1))
                jenis, nomor, judul = urai_heading(level, mh.group(2))
                ...
                # close open units of the same or a deeper level
                while self.tumpuk and self.tumpuk[-1][0] >= level:
                    self.tumpuk.pop()
                induk = self.tumpuk[-1][1] if self.tumpuk else self.akar
                ...
                self.tumpuk.append((level, s))
                continue
            ...                    # items: attached by their indentation
            ma = RX_AYAT.match(t0) if indent == 0 else None
            # "(1)." and "1)" are legacy forms (rule L8)
            if ma and (ma.group(3) or re.match(r'^\(\d+[a-z]?\)\.', t0)) \
                    and not ragam.pakai('L8'):
                ma = None
            if ma and self.boleh_ayat():  # clause: child of current article
                nomor = ma.group(1) or ma.group(3)
                ...
                self.ayat = tambah(self.wadah(), simpul(
                    'Ayat', nomor, f'({nomor})', None, hal, self.dikutip))
```

## Listing 3. Level 3: recognizing and resolving references (rujukan.py, ekstrak_rdf.py)

```python
N = r'\d+[A-Za-z]?'
# "Pasal 5 ayat (1) huruf a", "Pasal 5 sampai dengan Pasal 9"
RX_SEQ = re.compile(
    r'\b[Pp]asal(?:-[Pp]asal)?\s+(?P<p>' + N + r'(?:' + SEP
    + r'(?:[Pp]asal\s+)?' + N + r'(?![\w)]))*)'
    r'(?P<ayat>(?:\s*,?\s*)[Aa]yat\s*\(?\s*' + N + r'\s*\)?(?:' + SEP
    + r'(?:[Aa]yat\s*)?\(\s*' + N + r'\s*\))*)?'
    r'(?P<huruf>\s*,?\s*huruf\s+[a-z]{1,2}\b(?:' + SEP
    + r'(?:huruf\s+)?[a-z]{1,2}\b)*)?'
    r'(?P<angka>\s*,?\s*angka\s+' + N + r'(?:' + SEP
    + r'(?:angka\s+)?' + N + r')*)?')

# every target (p = article, a = clause, hf = letter, ak = number)
# of a reference h found in the text of unit u:
if h['relatif']:            # "ayat (1)" without an article: same article
    t = self.cari_relatif(n, a, hf, ak)
    tujuan, status = ((t['iri'], 'dalam') if t is not None
                      else (None, 'tak_terselesaikan'))
elif h['peraturan'] not in (None, 'ini') \
        and self.bukan_diri(h['peraturan']):
    ...                     # another regulation, in or outside the corpus
else:
    ...                     # same regulation, then the amended regulation
if tujuan is not None and tujuan != u:
    self.t(u, ODH.merujuk, tujuan)          # resolved: unit refers to unit
elif tujuan is None:                        # unresolved: the text is kept
    self.t(u, ODH.teksRujukan, Literal(h['teks'], datatype=XSD.string))
```
