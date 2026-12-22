"""Menilai jawaban chatbot SPARQL terhadap kunci jawaban CQ dari GT.

Setiap pertanyaan di kunci_cq.csv diajukan ke chatbot (tanpa LLM). Jawaban teks chatbot diurai menjadi butir,
lalu dibandingkan dengan kunci:
  himpunan : precision, recall, F1 atas himpunan butir
  isian    : setiap isian (nama=nilai) diperlakukan sebagai butir himpunan
  teks     : F1 tingkat token (bag of words) dan exact match (EM) atas urutan token
Konvensi: kunci kosong dan jawaban kosong dihitung benar (P = R = F1 = 1).

Pemakaian: python nilai_cq.py [folder kunci] [folder run ekstraksi] [folder keluaran]
"""
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

AKAR_CQ = Path(__file__).resolve().parent
sys.path.insert(0, str(AKAR_CQ.parent))
sys.path.insert(0, str(AKAR_CQ.parent / '04_chatbot'))
from konfigurasi import HASIL_EKSTRAKSI, cap_waktu, run_terakhir  # noqa: E402
import chatbot  # noqa: E402

KUNCI = AKAR_CQ / 'kunci'
HASIL = AKAR_CQ / 'hasil'

TEMPLAT_HARAPAN = {'CQ1': 'Q1', 'CQ2': 'Q3', 'CQ3': 'Q4', 'CQ4': 'Q5', 'CQ5': 'Q6', 'CQ6': 'Q7', 'CQ7': 'Q21',
                   'CQ8': 'Q9', 'CQ9': 'Q10', 'CQ10a': 'Q15', 'CQ10b': 'Q16', 'CQ11a': 'Q18', 'CQ11b': 'Q19',
                   'CQ12': 'Q17', 'CQ13': 'Q20'}

# Jenis peraturan dari awal label peraturan target (pola umum nama jenis, bukan nama dokumen).
JENIS_LABEL = [(r'undang-undang dasar', 'UUD1945'), (r'ketetapan (?:mpr|majelis)', 'KetetapanMPR'),
               (r'peraturan pemerintah pengganti', 'Perppu'), (r'undang-undang', 'UndangUndang'),
               (r'peraturan pemerintah', 'PeraturanPemerintah'), (r'peraturan presiden', 'PeraturanPresiden'),
               (r'keputusan presiden', 'KeputusanPresiden'), (r'peraturan menteri', 'PeraturanMenteri'),
               (r'keputusan menteri', 'KeputusanMenteri'), (r'peraturan mahkamah agung', 'PeraturanMA'),
               (r'peraturan daerah', 'PeraturanDaerah'), (r'qanun', 'Qanun')]


def norm(s):
    return ' '.join(re.findall(r'\w+', str(s or '').lower()))


def token(s):
    return re.findall(r'\w+', str(s or '').lower())


def kunci_target(label):
    lb = label.strip().lower()
    jenis = next((k for p, k in JENIS_LABEL if re.match(p, lb)), 'Lainnya')
    no = re.search(r'nomor\s+(\d*)', lb)
    th = re.search(r'tahun\s+(\d{4})', lb) or re.search(r'(\d{4})', lb)
    return f"{jenis}|{no.group(1) if no else ''}|{th.group(1) if th else ''}"


# --- pengurai jawaban chatbot -> butir yang dibandingkan
def urai(cq, j):
    if cq == 'CQ1':
        d = dict(re.match(r'^(\w+):\s*(.*)$', b).groups() for b in j if re.match(r'^(Jenis|Nomor|Tahun|Tentang):', b))
        return {'jenis': d.get('Jenis', ''), 'nomor': d.get('Nomor', ''), 'tahun': d.get('Tahun', ''),
                'tentang': d.get('Tentang', '')}
    if cq == 'CQ2':
        n = {k: int(v) for v, k in re.findall(r'(\d+) (Bab|Pasal|Ayat)\b', j[0])} if j else {}
        return {k: n.get(k, 0) for k in ('Bab', 'Pasal', 'Ayat')}
    if cq == 'CQ3':
        return [f'{m.group(1)}|{m.group(2) or ""}' for b in j for m in [re.match(r'^BAB\s+(\S+)(?:\s+-\s+(.*))?$', b)] if m]
    if cq == 'CQ4':
        return re.findall(r'Pasal\s+(\S+?)(?:,|$)', j[1]) if len(j) > 1 else []
    if cq in ('CQ5', 'CQ6', 'CQ7'):
        return ' '.join(j[1:]) if len(j) > 1 else ''
    if cq == 'CQ8':
        return list(j)
    if cq == 'CQ9':
        for b in j:
            if b.startswith('Peraturan dasar hukum (odh:berdasarkan):'):
                return [kunci_target(x) for x in b.split('):', 1)[1].split(';') if x.strip()]
        return []
    if cq in ('CQ10a', 'CQ10b'):
        kata = 'mencabut' if cq == 'CQ10a' else 'mengubah'
        return [kunci_target(m.group(1)) for b in j for m in [re.search(rf'\s{kata}\s+(.+)$', b)]
                if m and not b.startswith('Ketentuan sumber')]
    if cq in ('CQ11a', 'CQ11b'):
        d = {}
        for b in j:
            m = re.search(r'\bdi\s+(.*?)\s+pada tanggal\s+(\S+)$', b)
            if m and 'tanggal' not in d:
                d['tempat'], d['tanggal'] = m.group(1), m.group(2)
            if b.startswith('Oleh:') and 'pejabat' not in d:
                d['pejabat'] = b[len('Oleh:'):].replace(',', ' ')
        return {k: ('' if v.strip() == '-' else v) for k, v in d.items()}
    if cq == 'CQ12':
        for b in j:
            m = re.search(r'mulai berlaku pada\s+(\d{4}-\d{2}-\d{2})', b)
            if m:
                return {'tanggal': m.group(1)}
        return {'tanggal': ''}
    if cq == 'CQ13':
        out = []
        for b in j:
            m = re.match(r'^([^:]+):', b)
            if not m:
                continue
            th = re.search(r'\(tahun\s+(\d+)', b)
            no = re.search(r'nomor\s+([^)\s]+)\)', b)
            out.append(f"{m.group(1).replace(' ', '')}|{th.group(1) if th else ''}|{no.group(1) if no else ''}")
        return out
    raise ValueError(cq)


def butir(nilai, isian):
    """Himpunan butir yang dibandingkan. Isian menjadi 'nama=nilai'; nilai kosong tidak ikut."""
    if isian:
        return {f'{k}={norm(v)}' for k, v in nilai.items() if norm(v)}
    return {norm(x) for x in nilai if norm(x)}


def prf(tp, np_, ng):
    if np_ == 0 and ng == 0:
        return 1.0, 1.0, 1.0
    p = tp / np_ if np_ else 0.0
    r = tp / ng if ng else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def banding(cara, gt, pred, opsional=()):
    """Butir opsional (target terkait di GT) tidak dihitung benar maupun salah."""
    if cara == 'teks':
        tg, tp_ = token(gt), token(pred)
        sama = sum((Counter(tg) & Counter(tp_)).values())
        p, r, f = prf(sama, len(tp_), len(tg))
        return {'tp': sama, 'n_pred': len(tp_), 'n_gt': len(tg), 'p': p, 'r': r, 'f1': f, 'em': int(tg == tp_)}
    g, h = butir(gt, cara == 'isian'), butir(pred, cara == 'isian')
    h = h - (butir(opsional, False) - g)
    p, r, f = prf(len(g & h), len(h), len(g))
    return {'tp': len(g & h), 'n_pred': len(h), 'n_gt': len(g), 'p': p, 'r': r, 'f1': f, 'em': int(g == h),
            'lebih': sorted(h - g), 'kurang': sorted(g - h)}


def main(folder_kunci=None, run=None, folder=None):
    folder_kunci = Path(folder_kunci) if folder_kunci else run_terakhir(KUNCI)
    run = Path(run) if run else run_terakhir(HASIL_EKSTRAKSI)
    out = Path(folder) if folder else HASIL / cap_waktu()
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f'folder sudah berisi, tidak ditimpa: {out}')
    out.mkdir(parents=True, exist_ok=True)
    bot = chatbot.Chatbot(run)
    with open(folder_kunci / 'kunci_cq.csv', encoding='utf-8') as f:
        kunci = list(csv.DictReader(f))
    rinci, per = [], defaultdict(list)
    for i, k in enumerate(kunci, 1):
        o = bot.jawab(k['pertanyaan'])
        j = o['jawaban'] if not o.get('kosong') else []
        if o['niat'] is None or 'peraturan' not in o['slot']:
            j = []
        pred = urai(k['cq'], j) if j else ({} if k['cara_banding'] == 'isian' else ([] if k['cara_banding'] == 'himpunan' else ''))
        if k['cq'] == 'CQ12' and not j:
            pred = {'tanggal': ''}
        h = banding(k['cara_banding'], json.loads(k['jawaban_gt']), pred, json.loads(k.get('jawaban_opsional') or '[]'))
        h['templat_benar'] = int(o['niat'] == TEMPLAT_HARAPAN[k['cq']])
        per[k['cq']].append(h)
        rinci.append({'no': k['no'], 'cq': k['cq'], 'id_peraturan': k['id_peraturan'], 'pertanyaan': k['pertanyaan'],
                      'templat': o['niat'], 'templat_benar': h['templat_benar'], 'p': round(h['p'], 4),
                      'r': round(h['r'], 4), 'f1': round(h['f1'], 4), 'em': h['em'],
                      'jawaban_gt': k['jawaban_gt'], 'jawaban_chatbot': json.dumps(pred, ensure_ascii=False),
                      'lebih': json.dumps(h.get('lebih', []), ensure_ascii=False),
                      'kurang': json.dumps(h.get('kurang', []), ensure_ascii=False)})
        if i % 500 == 0:
            print(f'{i}/{len(kunci)}', flush=True)
    with open(out / 'rincian_cq.csv', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rinci[0]))
        w.writeheader()
        w.writerows(rinci)
    ringkas = []
    for cq in TEMPLAT_HARAPAN:
        hs = per.get(cq, [])
        if not hs:
            continue
        mp, mr, mf = prf(sum(h['tp'] for h in hs), sum(h['n_pred'] for h in hs), sum(h['n_gt'] for h in hs))
        ringkas.append({'cq': cq, 'pertanyaan': len(hs), 'templat_benar': sum(h['templat_benar'] for h in hs),
                        'p_makro': round(sum(h['p'] for h in hs) / len(hs), 4),
                        'r_makro': round(sum(h['r'] for h in hs) / len(hs), 4),
                        'f1_makro': round(sum(h['f1'] for h in hs) / len(hs), 4),
                        'p_mikro': round(mp, 4), 'r_mikro': round(mr, 4), 'f1_mikro': round(mf, 4),
                        'em': sum(h['em'] for h in hs), 'f1_sempurna': sum(h['f1'] == 1 for h in hs)})
    semua = [h for hs in per.values() for h in hs]
    ringkas.append({'cq': 'Semua', 'pertanyaan': len(semua), 'templat_benar': sum(h['templat_benar'] for h in semua),
                    'p_makro': round(sum(h['p'] for h in semua) / len(semua), 4),
                    'r_makro': round(sum(h['r'] for h in semua) / len(semua), 4),
                    'f1_makro': round(sum(h['f1'] for h in semua) / len(semua), 4),
                    'p_mikro': '', 'r_mikro': '', 'f1_mikro': '', 'em': sum(h['em'] for h in semua),
                    'f1_sempurna': sum(h['f1'] == 1 for h in semua)})
    with open(out / 'ringkasan_cq.csv', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(ringkas[0]))
        w.writeheader()
        w.writerows(ringkas)
    (out / 'info.json').write_text(json.dumps({'kunci': str(folder_kunci), 'run_ekstraksi': str(run),
                                               'pertanyaan': len(kunci)}, ensure_ascii=False, indent=1), encoding='utf-8')
    for r in ringkas:
        print(r)
    print(f'keluaran: {out}')


if __name__ == '__main__':
    a = sys.argv[1:] + [None] * 3
    main(a[0], a[1], a[2])
