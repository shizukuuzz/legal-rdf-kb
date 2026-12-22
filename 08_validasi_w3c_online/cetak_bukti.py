"""Cetak halaman respons W3C (bukti/respons/*.html, keluaran buat_bukti.py) menjadi gambar PNG per kiriman.

PNG = tangkapan layar bagian atas halaman respons asli W3C (judul "Validation Results", pesan hasil, awal tabel triple).
PDF halaman penuh dibuat hanya untuk kontrol dan contoh (PDF tiap kiriman besar, sekitar 3 MB). Tidak ada kiriman ke W3C.
Memakai Microsoft Edge headless dengan profil sementara terpisah. Lalu index.html diberi kolom tautan PNG/PDF.

python cetak_bukti.py hasil/<waktu> <folder profil sementara>
"""
import re
import subprocess
import sys
from pathlib import Path

EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
run = Path(sys.argv[1]).resolve()
profil = Path(sys.argv[2]).resolve()
bukti = run / 'bukti'
(bukti / 'png').mkdir(exist_ok=True)
(bukti / 'pdf').mkdir(exist_ok=True)


def edge(*arg):
    subprocess.run([EDGE, '--headless=new', '--disable-gpu', f'--user-data-dir={profil}', '--hide-scrollbars', *arg],
                   capture_output=True, timeout=120)


halaman = sorted((bukti / 'respons').glob('*.html'))
for i, h in enumerate(halaman, 1):
    url = h.as_uri()
    png = bukti / 'png' / f'{h.stem}.png'
    if not png.exists():
        edge('--window-size=1280,1000', f'--screenshot={png}', url)
    if h.stem.startswith(('kontrol', 'contoh')):
        pdf = bukti / 'pdf' / f'{h.stem}.pdf'
        if not pdf.exists():
            edge('--no-pdf-header-footer', f'--print-to-pdf={pdf}', url)
    print(f'{i}/{len(halaman)} {h.stem}: png={png.exists()}', flush=True)

# tautan PNG/PDF di index.html
idx = bukti / 'index.html'
s = idx.read_text(encoding='utf-8')


def tambah(m):
    nama = m.group(1)
    sisa = f' | <a href="png/{nama}.png">PNG</a>' if (bukti / 'png' / f'{nama}.png').exists() else ''
    sisa += f' | <a href="pdf/{nama}.pdf">PDF</a>' if (bukti / 'pdf' / f'{nama}.pdf').exists() else ''
    return m.group(0) + sisa


if '>PNG</a>' not in s:
    s = re.sub(r'<a href="respons/([^"]+)\.html">buka</a>', tambah, s)
    idx.write_text(s, encoding='utf-8')
print('PNG:', len(list((bukti / 'png').glob('*.png'))), '| PDF:', len(list((bukti / 'pdf').glob('*.pdf'))))
