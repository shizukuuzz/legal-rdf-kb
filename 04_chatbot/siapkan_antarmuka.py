"""Prepare the graph and question list used by the CQ query interface for the sample in this repository.

  graph     : the 20 sample regulations (00_masukan/md) and the 5 test regulations (00_dataset_uji/md),
              extracted together with the frozen program  -> 02_ekstraksi/hasil/sampel_25_antarmuka
  questions : the answer key of the 20 sample regulations followed by the key of the 5 test regulations,
              renumbered                                   -> 07_evaluasi_cq/kunci/sampel_25_antarmuka/kunci_cq.csv

The repository already contains both outputs; run this only to rebuild them:

    python 04_chatbot/siapkan_antarmuka.py <graph_folder> <key_folder>
"""
import csv
import shutil
import sys
import tempfile
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R), str(R / '02_ekstraksi')]
csv.field_size_limit(10 ** 9)

KUNCI_SAMPEL = R / '07_evaluasi_cq' / 'kunci' / 'sampel_20' / 'kunci_cq.csv'
KUNCI_UJI = R / '00_dataset_uji' / 'hasil' / '20261221_140445' / 'kunci' / 'kunci_cq.csv'


def main(folder_graf, folder_kunci):
    folder_graf, folder_kunci = Path(folder_graf).resolve(), Path(folder_kunci).resolve()
    if folder_graf.exists() or folder_kunci.exists():
        sys.exit('output folder already exists')
    import ekstrak_rdf
    with tempfile.TemporaryDirectory() as tmp:
        for f in list((R / '00_masukan' / 'md').glob('*.md')) + list((R / '00_dataset_uji' / 'md').glob('*.md')):
            shutil.copy2(f, Path(tmp) / f.name)
        ekstrak_rdf.MASUKAN_MD = Path(tmp)
        ekstrak_rdf.main(folder_graf)
    folder_kunci.mkdir(parents=True)
    baris = []
    for p in (KUNCI_SAMPEL, KUNCI_UJI):
        with open(p, encoding='utf-8', newline='') as f:
            r = csv.DictReader(f)
            kolom = r.fieldnames
            baris += list(r)
    for i, b in enumerate(baris, 1):
        b['no'] = str(i)
    with open(folder_kunci / 'kunci_cq.csv', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=kolom)
        w.writeheader()
        w.writerows(baris)
    print('questions:', len(baris), '| graph:', folder_graf)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
