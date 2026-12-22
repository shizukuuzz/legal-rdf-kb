"""Kunci jawaban 13 CQ dari ground truth (GT). Tidak membaca graf hasil ekstraksi.

Sumber kunci:
  GT JSON  (01_ground_truth/json)  : struktur dan teks unit (CQ1-CQ8)
  GT fakta (01_ground_truth/fakta) : dasar hukum, pencabutan/perubahan, peristiwa, penempatan (CQ9-CQ13)

Keluaran: 07_evaluasi_cq/kunci/<waktu>/kunci_cq.csv (satu baris = satu pertanyaan) dan ringkasan_kunci.md.
Pemakaian: python buat_kunci.py [folder keluaran]
"""
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from konfigurasi import SUMBER_GT_MD, AKAR, cap_waktu  # noqa: E402

GT = SUMBER_GT_MD.parent
GT_JSON = GT / 'json'
GT_FAKTA = GT / 'fakta'
KUNCI = AKAR / '07_evaluasi_cq' / 'kunci'

TEMPLAT = {
    'CQ1': ('Identitas', 'Apa judul, jenis, nomor, dan tahun {X}?'),
    'CQ2': ('Struktur', 'Berapa jumlah Bab, Pasal, dan ayat {X}?'),
    'CQ3': ('Struktur', 'Apa saja Bab di {X} beserta judulnya?'),
    'CQ4': ('Struktur', 'Pasal apa saja di Bab {B} {X}?'),
    'CQ5': ('Isi', 'Apa bunyi Pasal {Y} {X}?'),
    'CQ6': ('Isi', 'Apa bunyi Pasal {Y} ayat ({Z}) {X}?'),
    'CQ7': ('Isi', 'Apa penjelasan Pasal {Y} {X}?'),
    'CQ8': ('Pembukaan', 'Apa pertimbangan (Menimbang) {X}?'),
    'CQ9': ('Pembukaan', 'Apa dasar hukum (Mengingat) {X}?'),
    'CQ10a': ('Relasi', 'Peraturan apa yang dicabut oleh {X}?'),
    'CQ10b': ('Relasi', 'Peraturan apa yang diubah oleh {X}?'),
    'CQ11a': ('Penutup', 'Kapan, di mana, dan oleh siapa {X} ditetapkan?'),
    'CQ11b': ('Penutup', 'Kapan, di mana, dan oleh siapa {X} diundangkan?'),
    'CQ12': ('Penutup', 'Kapan {X} mulai berlaku?'),
    'CQ13': ('Penutup', 'Di Lembaran Negara atau Berita Negara/Daerah mana {X} ditempatkan?'),
}

# Nama jenis peraturan dari kode jenis GT (bagian sebelum tanda hubung). Perda memakai nama dari judul.
NAMA_JENIS = {'UU': 'Undang-Undang', 'PP': 'Peraturan Pemerintah', 'PERPRES': 'Peraturan Presiden',
              'PERMA': 'Peraturan Mahkamah Agung', 'PERDAKAB': 'Peraturan Daerah Kabupaten/Kota',
              'PERDAKOTA': 'Peraturan Daerah Kabupaten/Kota', 'PERDAPROV': 'Peraturan Daerah Provinsi'}


def nama_peraturan(d):
    """Nama yang ditulis dalam pertanyaan: judul sebelum kata TENTANG, tanpa sisipan dalam kurung."""
    nama = re.split(r'\s+TENTANG\s+', d['judul'], maxsplit=1)[0]
    return re.sub(r'\s+', ' ', re.sub(r'\s*\([^)]*\)', '', nama)).strip()


def tentang(d):
    bag = re.split(r'\s+TENTANG\s+', d['judul'], maxsplit=1)
    return bag[1].strip() if len(bag) > 1 else ''


def jalan(n):
    """Simpul dan seluruh turunannya (anak lalu kutipan), sesuai urutan di GT JSON."""
    yield n
    for k in ('anak', 'kutipan'):
        for c in n.get(k) or []:
            if isinstance(c, dict):
                yield from jalan(c)


def teks_unit(n):
    """Teks unit beserta seluruh turunannya: label, judul, dan teks setiap simpul. Label simpul akar tidak ikut."""
    bag = []
    for i, x in enumerate(jalan(n)):
        for k in (('teks',) if i == 0 else ('label', 'judul', 'teks')):
            if x.get(k):
                bag.append(str(x[k]))
    return ' '.join(bag)


def nomor_label(label, kata):
    m = re.match(rf'^\s*{kata}\s+(\S+?)\.?\s*$', label or '', re.I)
    return m.group(1) if m else None


def kunci_json(d):
    """Baris kunci CQ1-CQ8 untuk satu dokumen."""
    X, idp, baris = nama_peraturan(d), d['id'], []
    akar = list(d.get('batang_tubuh') or [])
    semua = [x for a in akar for x in jalan(a)]
    asli = [x for x in semua if not x.get('dikutip')]

    def tambah(cq, slot, jawaban, sumber, banding):
        q = TEMPLAT[cq][1].format(X=X, **slot)
        baris.append({'cq': cq, 'kelompok': TEMPLAT[cq][0], 'id_peraturan': idp, 'pertanyaan': q,
                      'slot': json.dumps(slot, ensure_ascii=False), 'cara_banding': banding,
                      'jawaban_gt': json.dumps(jawaban, ensure_ascii=False), 'jawaban_opsional': '[]',
                      'sumber_gt': sumber})

    kode = d['jenis'].split('-')[0]
    tambah('CQ1', {}, {'jenis': NAMA_JENIS.get(kode, kode), 'nomor': str(d['nomor']), 'tahun': str(d['tahun']),
                       'tentang': tentang(d)}, f'json/{idp}.json: jenis, nomor, tahun, judul', 'isian')

    hit = Counter(x['jenis'] for x in asli)
    tambah('CQ2', {}, {'Bab': hit['bab'], 'Pasal': hit['pasal'], 'Ayat': hit['ayat']},
           f'json/{idp}.json: hitung bab/pasal/ayat di luar kutipan', 'isian')

    bab = [x for x in asli if x['jenis'] == 'bab']
    tambah('CQ3', {}, [f"{nomor_label(b.get('label'), 'BAB')}|{b.get('judul', '')}" for b in bab],
           f'json/{idp}.json: simpul bab', 'himpunan')

    nomor_bab = Counter(nomor_label(b.get('label'), 'BAB') for b in bab)
    for b in bab:
        nb = nomor_label(b.get('label'), 'BAB')
        if nb and nomor_bab[nb] == 1:
            pasal = [nomor_label(x.get('label'), 'Pasal') for x in jalan(b) if x['jenis'] == 'pasal' and not x.get('dikutip')]
            tambah('CQ4', {'B': nb}, pasal, f"json/{idp}.json: {b['id']}", 'himpunan')

    pasal = [x for x in asli if x['jenis'] == 'pasal']
    nomor_pasal = Counter(nomor_label(p.get('label'), 'Pasal') for p in pasal)
    unik = {nomor_label(p.get('label'), 'Pasal'): p for p in pasal if nomor_pasal[nomor_label(p.get('label'), 'Pasal')] == 1}
    for y, p in unik.items():
        if not y:
            continue
        tambah('CQ5', {'Y': y}, teks_unit(p), f"json/{idp}.json: {p['id']}", 'teks')
        ayat = [a for a in p.get('anak') or [] if a.get('jenis') == 'ayat']
        nomor_ayat = Counter(re.sub(r'\D', '', a.get('label') or '') for a in ayat)
        for a in ayat:
            z = re.sub(r'\D', '', a.get('label') or '')
            if z and nomor_ayat[z] == 1:
                tambah('CQ6', {'Y': y, 'Z': z}, teks_unit(a), f"json/{idp}.json: {a['id']}", 'teks')

    id_ke_nomor = {p['id']: y for y, p in unik.items()}
    penj = defaultdict(list)      # satu Pasal bisa dijelaskan oleh lebih dari satu simpul penjelasan: digabung
    for pj in (x for a in ((d.get('penjelasan') or {}).get('isi') or []) for x in jalan(a)):
        if pj.get('jenis') != 'penjelasan_pasal':
            continue
        target = pj.get('rujukan_semua') or ([pj['rujukan']] if pj.get('rujukan') else [])
        for t in target:
            if t in id_ke_nomor:
                penj[id_ke_nomor[t]].append(pj)
    for y, daftar in penj.items():
        tambah('CQ7', {'Y': y}, ' '.join(teks_unit(pj) for pj in daftar),
               f"json/{idp}.json: " + ', '.join(pj['id'] for pj in daftar), 'teks')

    butir = [x for x in ((d.get('pembukaan') or {}).get('konsiderans') or []) if x.get('teks')]
    tambah('CQ8', {}, [' '.join(str(x[k]) for k in ('label', 'teks') if x.get(k)) for x in butir],
           f'json/{idp}.json: pembukaan.konsiderans', 'himpunan')
    return baris


def baca_csv(nama):
    with open(GT_FAKTA / nama, encoding='utf-8') as f:
        return list(csv.DictReader(f))


def kunci_fakta(d, relasi, peristiwa, penempatan):
    """Baris kunci CQ9-CQ13 untuk satu dokumen dari GT fakta."""
    X, idp, baris = nama_peraturan(d), d['id'], []

    def tambah(cq, jawaban, sumber, banding, opsional=()):
        baris.append({'cq': cq, 'kelompok': TEMPLAT[cq][0], 'id_peraturan': idp, 'pertanyaan': TEMPLAT[cq][1].format(X=X),
                      'slot': '{}', 'cara_banding': banding, 'jawaban_gt': json.dumps(jawaban, ensure_ascii=False),
                      'jawaban_opsional': json.dumps(sorted(set(opsional) - set(jawaban)), ensure_ascii=False),
                      'sumber_gt': sumber})

    def target(r):
        return f"{r['jenis_target']}|{re.match(r'[0-9]*', r['nomor_target']).group(0)}|{r['tahun_target']}"

    def terkait(rr):
        """Peraturan pengubah yang disebut GT di kolom target_terkait ("sebagaimana telah diubah dengan ...")."""
        return {f"{j}|{re.match(r'[0-9]*', n).group(0)}|{t}" for r in rr for x in r['target_terkait'].split(';')
                if x.strip() for j, n, t in [(x.strip().split('|') + ['', '', ''])[:3]]}

    rel = relasi.get(idp, [])
    for cq, jenis in (('CQ9', 'dasar_hukum'), ('CQ10a', 'mencabut'), ('CQ10b', 'mengubah')):
        rr = [r for r in rel if r['relasi'] == jenis]
        tambah(cq, sorted({target(r) for r in rr}), f'fakta/relasi.csv: relasi={jenis}', 'himpunan', terkait(rr))
    pe = {r['peristiwa']: r for r in peristiwa.get(idp, [])}
    for cq, jenis in (('CQ11a', 'pengesahan'), ('CQ11b', 'pengundangan')):
        r = pe.get(jenis)
        jaw = {'tanggal': r['tanggal'], 'tempat': r['tempat'],
               'pejabat': f"{r['jabatan_pejabat']} {r['nama_pejabat']}".strip()} if r else {}
        tambah(cq, jaw, f'fakta/peristiwa.csv: peristiwa={jenis}', 'isian')
    r = pe.get('mulai_berlaku')
    tambah('CQ12', {'tanggal': r['tanggal'] if r else ''}, 'fakta/peristiwa.csv: peristiwa=mulai_berlaku', 'isian')
    # NomorRegister bukan penempatan (di kosakata ia unit penutup), sama dengan konvensi GT fakta.
    tambah('CQ13', sorted({f"{r['kelas']}|{r['tahun']}|{r['nomor']}" for r in penempatan.get(idp, [])
                           if r['kelas'] != 'NomorRegister'}), 'fakta/penempatan.csv', 'himpunan')
    return baris


def main(folder=None):
    out = Path(folder) if folder else KUNCI / cap_waktu()
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f'folder sudah berisi, tidak ditimpa: {out}')
    out.mkdir(parents=True, exist_ok=True)
    kel = {}
    for nama in ('relasi.csv', 'peristiwa.csv', 'penempatan.csv'):
        g = defaultdict(list)
        for r in baca_csv(nama):
            g[r['id_peraturan']].append(r)
        kel[nama] = g
    baris = []
    for f in sorted(GT_JSON.glob('*.json')):
        d = json.loads(f.read_text(encoding='utf-8'))
        baris += kunci_json(d)
        baris += kunci_fakta(d, kel['relasi.csv'], kel['peristiwa.csv'], kel['penempatan.csv'])
    kolom = ['no', 'cq', 'kelompok', 'id_peraturan', 'pertanyaan', 'slot', 'cara_banding', 'jawaban_gt',
             'jawaban_opsional', 'sumber_gt']
    with open(out / 'kunci_cq.csv', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=kolom)
        w.writeheader()
        for i, b in enumerate(baris, 1):
            w.writerow({'no': i, **b})
    n = Counter(b['cq'] for b in baris)
    teks = ['# Kunci jawaban CQ', '', f'Sumber: {GT_JSON} dan {GT_FAKTA}', '', '| CQ | Kelompok | Templat | Pertanyaan |',
            '|---|---|---|---:|']
    for cq, (kl, t) in TEMPLAT.items():
        teks.append(f'| {cq} | {kl} | {t} | {n[cq]} |')
    teks.append(f'| **Total** | | | **{len(baris)}** |')
    (out / 'ringkasan_kunci.md').write_text('\n'.join(teks) + '\n', encoding='utf-8')
    print('\n'.join(teks))
    print(f'keluaran: {out}')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else None)
