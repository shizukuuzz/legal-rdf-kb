"""Re-run the test on the five regulations outside the development corpus with the frozen code.

Steps (each in its own process, because the frozen modules read their paths at import time):
  ekstraksi_5   extract the 5 test documents                       -> <out>/ekstraksi_5
  kunci         build the answer key of the 5 documents            -> <out>/kunci
                (structure trees: hasil/20261221_140445/kunci_struktur/json; facts: fakta/)
  nilai_5       score ekstraksi_5 against the key                  -> <out>/nilai_5

Before and after the run, the SHA-256 hashes in BEKU_KODE.txt are checked.

    python 00_dataset_uji/ulang_uji.py <output_folder>
"""
import hashlib
import subprocess
import sys
from pathlib import Path

U = Path(__file__).resolve().parent
R = U.parent
STRUKTUR = U / 'hasil' / '20261221_140445' / 'kunci_struktur' / 'json'


def cek_beku():
    for baris in (U / 'BEKU_KODE.txt').read_text(encoding='utf-8').splitlines():
        h, _, rel = baris.partition(' *')
        if len(h) == 64 and rel:
            if hashlib.sha256((R / rel).read_bytes()).hexdigest() != h:
                sys.exit(f'changed since freezing: {rel}')


def langkah(nama, out):
    sys.path[:0] = [str(R), str(R / '02_ekstraksi'), str(R / '07_evaluasi_cq')]
    if nama.startswith('ekstraksi'):
        import ekstrak_rdf
        ekstrak_rdf.MASUKAN_MD = U / 'md'
        ekstrak_rdf.main(out / nama)
    elif nama == 'kunci':
        import buat_kunci
        buat_kunci.GT_JSON = STRUKTUR
        buat_kunci.GT_FAKTA = U / 'fakta'
        buat_kunci.main(out / 'kunci')
    else:
        import nilai_cq
        nilai_cq.main(out / 'kunci', out / nama.replace('nilai', 'ekstraksi'), out / nama)


def main(out):
    out = Path(out).resolve()
    if out.exists() and any(out.iterdir()):
        sys.exit(f'output folder is not empty: {out}')
    out.mkdir(parents=True, exist_ok=True)
    cek_beku()
    for nama in ('ekstraksi_5', 'kunci', 'nilai_5'):
        print(f'== {nama}', flush=True)
        if subprocess.run([sys.executable, __file__, nama, str(out)]).returncode:
            sys.exit(f'step {nama} failed')
    cek_beku()
    print('hashes unchanged; output:', out)


if __name__ == '__main__':
    if len(sys.argv) == 3:
        langkah(sys.argv[1], Path(sys.argv[2]))
    elif len(sys.argv) == 2:
        main(sys.argv[1])
    else:
        sys.exit(__doc__)
