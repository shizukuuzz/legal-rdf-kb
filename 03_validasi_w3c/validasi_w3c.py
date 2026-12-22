"""Tahap 3: validasi triple RDF terhadap standar W3C, dijalankan lokal (tanpa validator daring).

V1 sintaks Turtle (RDF 1.1 Turtle)               : Apache Jena RIOT --validate + parser rdflib
V2 bolak-balik N-Triples (RDF 1.1 N-Triples)     : Turtle -> N-Triples (rdflib) -> RIOT --validate, jumlah dan isi triple sama
V3 IRI absolut dan sah (RDF 1.1 Concepts, RFC 3987): pemeriksa IRI RIOT + pemeriksaan skrip
V4 bentuk leksikal literal bertipe (XSD 1.1)      : RIOT + pemeriksaan skrip (xsd:integer, xsd:date, xsd:boolean, xsd:string)
V5 tag bahasa (BCP 47)                          : RIOT + pemeriksaan skrip
V6 kesesuaian kosakata (RDF Schema 1.1)           : predikat/kelas terdefinisi, rdfs:domain dan rdfs:range terpenuhi
                                                   (dengan penutupan rdfs:subClassOf/rdfs:subPropertyOf)

Sebelum menilai data, validator diuji dengan berkas kontrol berisi kesalahan sengaja (uji kepekaan): setiap
pemeriksaan harus menandai kesalahan jenisnya. Keluaran ke folder run baru `03_validasi_w3c/hasil/<waktu>/`.
python validasi_w3c.py <folder run ekstraksi>
"""
import calendar
import csv
import datetime
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rdflib import Graph, Literal, URIRef, BNode  # noqa: E402
from rdflib.namespace import RDF, RDFS, XSD  # noqa: E402

from konfigurasi import KOSAKATA, HASIL_VALIDASI, FUSEKI_JAR, cap_waktu  # noqa: E402

RX_INFO_FILE = re.compile(r'INFO\s+riot\s+::\s+File:\s+(.*)$')
RX_PESAN = re.compile(r'(ERROR|WARN)\s+riot\s+::\s+(?:\[line:\s*(\d+),\s*col:\s*(\d+)\s*\])?\s*(.*)$')
RX_IRI_TERLARANG = re.compile(r'[\x00-\x20<>"{}|\\^`]')
RX_PERSEN = re.compile(r'%(?![0-9A-Fa-f]{2})')
RX_SKEMA = re.compile(r'^[A-Za-z][A-Za-z0-9+.\-]*:')
RX_BCP47 = re.compile(r'^[A-Za-z]{2,3}(?:-[A-Za-z]{4})?(?:-(?:[A-Za-z]{2}|\d{3}))?(?:-[A-Za-z0-9]{5,8}|-\d[A-Za-z0-9]{3})*$|^[A-Za-z]{4,8}$')
RX_INTEGER = re.compile(r'^[+-]?\d+$')
RX_DATE = re.compile(r'^(-?\d{4,})-(\d{2})-(\d{2})(Z|[+-]\d{2}:\d{2})?$')


# ------------------------------------------------------------------ RIOT
def riot(berkas):
    """Jalankan RIOT --validate --count pada banyak berkas; kembalikan {berkas: {'triple': n, 'galat': [...], 'peringatan': [...]}}."""
    cmd = ['java', '-cp', str(FUSEKI_JAR), 'riotcmd.riot', '--validate', '--count'] + [str(b) for b in berkas]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    hasil, kini = {}, None
    nama_ke_path = {Path(b).name: str(b) for b in berkas}
    for baris in (p.stdout + '\n' + p.stderr).splitlines():
        m = RX_INFO_FILE.search(baris)
        if m:
            kini = str(Path(m.group(1).strip()))
            kini = nama_ke_path.get(Path(kini).name, kini)
            hasil.setdefault(kini, {'triple': None, 'galat': [], 'peringatan': []})
            continue
        m = RX_PESAN.search(baris)
        if m and kini:
            (hasil[kini]['galat'] if m.group(1) == 'ERROR' else hasil[kini]['peringatan']).append(m.group(4).strip())
            continue
        m = re.match(r'^(\S.*?)\s+:\s+Triples\s+=\s+([\d,.]+)', baris)       # RIOT memakai pemisah ribuan
        if m and not baris.startswith('Total'):
            k = nama_ke_path.get(Path(m.group(1).strip()).name)
            if k:
                hasil.setdefault(k, {'triple': None, 'galat': [], 'peringatan': []})['triple'] = int(re.sub(r'\D', '', m.group(2)))
    return hasil, p.returncode


def jenis_pesan(pesan):
    t = pesan.lower()
    if 'iri' in t or 'uri' in t:
        return 'V3'
    if 'lexical form' in t:
        return 'V4'
    if 'language' in t:
        return 'V5'
    return 'V1'


# ------------------------------------------------------------------ pemeriksaan skrip (V3-V5)
def cek_iri(u):
    s = str(u)
    if not RX_SKEMA.match(s):
        return 'IRI relatif (tanpa skema)'
    if s.startswith('file:'):
        return 'IRI berskema file: (hasil resolusi IRI relatif)'
    if RX_IRI_TERLARANG.search(s):
        return 'karakter terlarang di IRI'
    if RX_PERSEN.search(s):
        return 'persen-encoding tidak sah'
    return None


def cek_literal(o):
    if o.language is not None:
        return None if RX_BCP47.match(o.language) else ('V5', f'tag bahasa tidak sah: {o.language}')
    dt, lx = o.datatype, str(o)
    if dt is None or dt == XSD.string:
        return ('V4', 'karakter kendali di xsd:string') if re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', lx) else None
    if dt == XSD.integer:
        return None if RX_INTEGER.match(lx) else ('V4', f'xsd:integer tidak sah: {lx!r}')
    if dt == XSD.boolean:
        return None if lx in ('true', 'false', '1', '0') else ('V4', f'xsd:boolean tidak sah: {lx!r}')
    if dt == XSD.date:
        m = RX_DATE.match(lx)
        if not m:
            return ('V4', f'xsd:date tidak sah: {lx!r}')
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if not (1 <= mo <= 12 and 1 <= d <= calendar.monthrange(y if y > 0 else 2000, mo)[1]):
            return ('V4', f'xsd:date di luar kalender: {lx!r}')
        return None
    return ('V4', f'tipe data tidak dikenal pemeriksa: {dt}')


def cek_terms(g):
    """Pelanggaran V3/V4/V5 per triple."""
    pel = []
    for s, p, o in g:
        for t in (s, p, o):
            if isinstance(t, URIRef):
                e = cek_iri(t)
                if e:
                    pel.append(('V3', (s, p, o), e))
            elif isinstance(t, BNode) and t is not s:
                pass
        if isinstance(o, Literal):
            e = cek_literal(o)
            if e:
                pel.append((e[0], (s, p, o), e[1]))
    return pel


# ------------------------------------------------------------------ V6: kesesuaian RDFS
class Kosakata:
    def __init__(self, g):
        self.g = g
        self.kelas = set(g.subjects(RDF.type, RDFS.Class))
        self.properti = set(g.subjects(RDF.type, RDF.Property))
        self.super_kelas = {c: self._tutup(c, RDFS.subClassOf) for c in self.kelas}
        self.super_prop = {p: self._tutup(p, RDFS.subPropertyOf) for p in self.properti}
        self.domain = {p: set(g.objects(p, RDFS.domain)) for p in self.properti}
        self.range = {p: set(g.objects(p, RDFS.range)) for p in self.properti}

    def _tutup(self, x, rel):
        out, antre = {x}, [x]
        while antre:
            for y in self.g.objects(antre.pop(), rel):
                if y not in out:
                    out.add(y)
                    antre.append(y)
        return out

    def domain_efektif(self, p):          # aturan rdfs7 + rdfs2: domain superproperti ikut berlaku
        return set().union(*[self.domain.get(q, set()) for q in self.super_prop.get(p, {p})])

    def range_efektif(self, p):
        return set().union(*[self.range.get(q, set()) for q in self.super_prop.get(p, {p})])


BAWAAN = {RDF.type, RDFS.label}
TIPE_DATA = {XSD.integer, XSD.string, XSD.date, XSD.boolean, RDF.langString}


def cek_rdfs(g, ks):
    tipe = defaultdict(set)
    for s, o in g.subject_objects(RDF.type):
        tipe[s] |= ks.super_kelas.get(o, {o})
    pel = []
    for s, p, o in g:
        if p in BAWAAN:
            if p == RDF.type and o not in ks.kelas:
                pel.append(('V6', (s, p, o), 'kelas tidak terdefinisi di kosakata'))
            if p == RDFS.label and not isinstance(o, Literal):
                pel.append(('V6', (s, p, o), 'rdfs:label harus literal (range rdfs:Literal)'))
            continue
        if p not in ks.properti:
            pel.append(('V6', (s, p, o), 'predikat tidak terdefinisi di kosakata'))
            continue
        for d in ks.domain_efektif(p):
            if d in ks.kelas and d not in tipe.get(s, set()):
                pel.append(('V6', (s, p, o), f'domain tidak terpenuhi: subjek bukan {d.n3(g.namespace_manager)}'))
        for r in ks.range_efektif(p):
            if r in TIPE_DATA:
                if not isinstance(o, Literal):
                    pel.append(('V6', (s, p, o), f'range {r.n3(g.namespace_manager)}: objek bukan literal'))
                elif r == RDF.langString and o.language is None:
                    pel.append(('V6', (s, p, o), 'range rdf:langString: literal tanpa tag bahasa'))
                elif r != RDF.langString and (o.language is not None or (o.datatype or XSD.string) != r):
                    pel.append(('V6', (s, p, o), f'range {r.n3(g.namespace_manager)}: tipe literal {o.datatype}'))
            elif r in ks.kelas:
                if isinstance(o, Literal) or r not in tipe.get(o, set()):
                    pel.append(('V6', (s, p, o), f'range tidak terpenuhi: objek bukan {r.n3(g.namespace_manager)}'))
    return pel


# ------------------------------------------------------------------ uji kepekaan
KONTROL = """@prefix odh: <http://www.semanticweb.org/odh/ontologi-dokumen-hukum#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
<http://contoh.org/uji/peraturan a> odh:nomor "1" .
<http://contoh.org/uji/p1> a odh:Pasal ; odh:tahun "12x"^^xsd:integer ; odh:teks "abc"@id-123456789 ;
    odh:termasukPeraturan <http://contoh.org/uji/p2> .
<http://contoh.org/uji/e1> a odh:PeristiwaPenetapan ; odh:tanggal "2020-02-30"^^xsd:date .
<http://contoh.org/uji/p2> a odh:KelasTakAda ; odh:predikatTakAda "x" .
"""
KONTROL_SINTAKS = '<http://contoh.org/uji/a> <http://contoh.org/uji/b> .\n'


def uji_kepekaan(folder, ks):
    import logging
    logging.getLogger('rdflib').setLevel(logging.CRITICAL)   # peringatan rdflib atas literal rusak memang disengaja di sini
    f = folder / 'kontrol_rusak.ttl'
    f.write_text(KONTROL, encoding='utf-8')
    f2 = folder / 'kontrol_sintaks_rusak.nt'
    f2.write_text(KONTROL_SINTAKS, encoding='utf-8')
    r, _ = riot([f, f2])
    pesan = r.get(str(f), {'galat': [], 'peringatan': []})
    jenis_riot = Counter(jenis_pesan(m) for m in pesan['galat'] + pesan['peringatan'])
    g = Graph().parse(f, format='turtle')
    skrip = Counter(k for k, _, _ in cek_terms(g))
    v6 = len(cek_rdfs(g, ks))
    hasil = {
        'V1 (berkas N-Triples rusak ditolak RIOT)': bool(r.get(str(f2), {}).get('galat')),
        'V3 (IRI berspasi ditandai)': jenis_riot['V3'] > 0 and skrip['V3'] > 0,
        'V4 (12x sebagai xsd:integer dan 2020-02-30 ditandai)': jenis_riot['V4'] >= 2 and skrip['V4'] >= 2,
        'V5 (tag bahasa id-123456789 ditandai)': jenis_riot['V5'] > 0 and skrip['V5'] > 0,
        'V6 (kelas/predikat tak terdefinisi, domain/range dilanggar)': v6 >= 3,
    }
    return hasil, {'riot': dict(jenis_riot), 'skrip': dict(skrip), 'v6': v6}


# ------------------------------------------------------------------ utama
def main(run_ekstraksi, folder=None):
    run_e = Path(run_ekstraksi)
    out = Path(folder) if folder else HASIL_VALIDASI / cap_waktu()
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f'folder sudah berisi, tidak ditimpa: {out}')
    (out / 'nt').mkdir(parents=True, exist_ok=True)
    log = []

    def catat(s=''):
        print(s)
        log.append(s)

    catat(f'Validasi W3C lokal  ekstraksi={run_e}  mulai={datetime.datetime.now().isoformat(timespec="seconds")}')
    ks = Kosakata(Graph().parse(KOSAKATA, format='turtle'))

    # uji kepekaan validator
    kep, kep_rinci = uji_kepekaan(out, ks)
    catat('Uji kepekaan validator (berkas kontrol berisi kesalahan sengaja):')
    for k, v in kep.items():
        catat(f'  {"OK " if v else "GAGAL"} {k}')
    catat(f'  rincian: {kep_rinci}')

    # V1 + V2: Turtle per dokumen dan gabungan -> RIOT; Turtle -> N-Triples -> RIOT; bandingkan isi
    ttl = sorted((run_e / 'ttl').glob('*.ttl')) + [run_e / 'gabungan.ttl']
    graf, nt = {}, []
    for f in ttl:
        g = Graph().parse(f, format='turtle')
        graf[f.name] = g
        f_nt = out / 'nt' / (f.stem + '.ulang.nt')     # nama beda dari gabungan.nt hasil ekstraksi
        g.serialize(f_nt, format='nt', encoding='utf-8')
        nt.append(f_nt)
    r_ttl, kode_ttl = riot(ttl)
    r_nt, kode_nt = riot(nt + [run_e / 'gabungan.nt'])
    per_dok = []
    for f, f_nt in zip(ttl, nt):
        g = graf[f.name]
        g2 = Graph().parse(f_nt, format='nt')
        rt, rn = r_ttl.get(str(f), {}), r_nt.get(str(f_nt), {})
        pesan = rt.get('galat', []) + rt.get('peringatan', [])
        per_dok.append({'berkas': f.name, 'triple_rdflib': len(g), 'triple_riot_ttl': rt.get('triple'),
                        'V1_lolos': not rt.get('galat') and rt.get('triple') == len(g),
                        'V2_lolos': (not rn.get('galat')) and rn.get('triple') == len(g) and set(g) == set(g2),
                        'riot_V3': sum(jenis_pesan(m) == 'V3' for m in pesan), 'riot_V4': sum(jenis_pesan(m) == 'V4' for m in pesan),
                        'riot_V5': sum(jenis_pesan(m) == 'V5' for m in pesan),
                        'riot_pesan': ' | '.join(pesan[:5])})
    g_nt_e = r_nt.get(str(run_e / 'gabungan.nt'), {})
    gab = graf['gabungan.ttl']
    catat(f"V1/V2: {sum(d['V1_lolos'] for d in per_dok)}/{len(per_dok)} berkas Turtle lolos; "
          f"{sum(d['V2_lolos'] for d in per_dok)}/{len(per_dok)} lolos bolak-balik N-Triples; "
          f"gabungan.nt hasil ekstraksi: {g_nt_e.get('triple')} triple, galat RIOT {len(g_nt_e.get('galat', []))}")

    # V3-V5 skrip, V6 RDFS pada graf gabungan
    pel = cek_terms(gab)
    pel += cek_rdfs(gab, ks)
    jumlah_triple = len(gab)
    triple_langgar = defaultdict(set)
    jenis = Counter()
    for k, t, e in pel:
        triple_langgar[k].add(t)
        jenis[(k, re.sub(r"'.*?'|\".*?\"|: .*$", '', e) if k != 'V6' else e)] += 1

    ringkas = {'run_ekstraksi': str(run_e), 'triple_gabungan': jumlah_triple, 'berkas_turtle': len(per_dok),
               'V1_berkas_lolos': sum(d['V1_lolos'] for d in per_dok), 'V2_berkas_lolos': sum(d['V2_lolos'] for d in per_dok),
               'riot_exit_turtle': kode_ttl, 'riot_exit_ntriples': kode_nt,
               'riot_pesan_total': sum(len(v['galat']) + len(v['peringatan']) for v in list(r_ttl.values()) + list(r_nt.values())),
               'IRI_unik': len({t for tr in gab for t in tr if isinstance(t, URIRef)}),
               'literal': sum(isinstance(o, Literal) for o in gab.objects()),
               'literal_bertag_bahasa': sum(isinstance(o, Literal) and o.language is not None for o in gab.objects()),
               'literal_bertipe_xsd': sum(isinstance(o, Literal) and o.datatype is not None for o in gab.objects())}
    for k in ('V3', 'V4', 'V5', 'V6'):
        n = len(triple_langgar[k])
        ringkas[f'{k}_triple_melanggar'] = n
        ringkas[f'{k}_persen_lolos'] = round(100 * (jumlah_triple - n) / jumlah_triple, 4)
    ringkas['uji_kepekaan'] = kep
    catat(json.dumps(ringkas, ensure_ascii=False, indent=1))
    catat('Jenis pelanggaran V3-V6:')
    for (k, e), n in sorted(jenis.items()):
        catat(f'  {k} {n:>6}  {e}')

    with open(out / 'per_berkas.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(per_dok[0]))
        w.writeheader()
        w.writerows(per_dok)
    with open(out / 'pelanggaran_v3_v6.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['pemeriksaan', 'subjek', 'predikat', 'objek', 'keterangan'])
        for k, (s, p, o), e in pel:
            w.writerow([k, s, p, str(o)[:200], e])
    (out / 'ringkasan.json').write_text(json.dumps(ringkas, ensure_ascii=False, indent=1), encoding='utf-8')
    catat(f'selesai {datetime.datetime.now().isoformat(timespec="seconds")}  keluaran={out}')
    (out / 'validasi.log').write_text('\n'.join(log) + '\n', encoding='utf-8')
    return out


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
