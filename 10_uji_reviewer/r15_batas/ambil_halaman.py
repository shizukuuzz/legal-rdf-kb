"""Sampel halaman PDF untuk cek batas pasal, ayat, dan penjelasan pasal langsung terhadap PDF (komentar reviewer #15).
Populasi: semua halaman 55 berkas PDF resmi korpus (00_data/pdf). Pilihan acak, seed 2026, tanpa melihat MD atau parser.
Halaman dirender ke hal/<berkas>_pNNN.png (pypdfium2, skala 1.6).
"""
import csv, random, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])          # folder pustaka pypdfium2
import pypdfium2 as pdfium

PDF = Path(__file__).resolve().parents[3] / 'paket_pipeline_final' / '00_data' / 'pdf'
halaman = []
for f in sorted(PDF.glob('*/*.pdf')):
    n = len(pdfium.PdfDocument(str(f)))
    halaman += [(f, i) for i in range(1, n + 1)]
rnd = random.Random(2026)
pilih = sorted(rnd.sample(halaman, 20), key=lambda x: (x[0].name, x[1]))
with open('sampel_halaman.csv', 'w', encoding='utf-8', newline='') as g:
    w = csv.writer(g, lineterminator='\n')
    w.writerow(['no', 'berkas', 'halaman'])
    for k, (f, i) in enumerate(pilih, 1):
        doc = pdfium.PdfDocument(str(f))
        doc[i - 1].render(scale=1.6).to_pil().save(f'hal/{f.stem}_p{i:03d}.png')
        w.writerow([k, f.stem, i])
print('populasi', len(halaman), 'halaman dari', len(list(PDF.glob('*/*.pdf'))), 'berkas')
