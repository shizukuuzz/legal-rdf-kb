"""Konfigurasi jalur dan namespace eksperimen revisi IJODAS (GT MD -> triple RDF).

Hanya jalur folder dan namespace. Tidak ada nama dokumen, nomor, atau tahun peraturan tertentu.
"""
import re
from pathlib import Path
from datetime import datetime

AKAR = Path(__file__).resolve().parent
PAKET = AKAR.parent.parent                      # folder "paket 50 peraturan fix"
SUMBER_GT_MD = PAKET / 'paket_pipeline_final' / '01_ground_truth' / 'md'

MASUKAN_MD = AKAR / '00_masukan' / 'md'
KOSAKATA = AKAR / '01_kosakata' / 'kosakata_odh.ttl'
HASIL_EKSTRAKSI = AKAR / '02_ekstraksi' / 'hasil'
HASIL_VALIDASI = AKAR / '03_validasi_w3c' / 'hasil'
HASIL_CHATBOT = AKAR / '04_chatbot' / 'hasil'
LOG_RUN = AKAR / 'log_run'

FUSEKI_JAR = PAKET / 'paket_paper_python' / 'alat' / 'fuseki' / 'apache-jena-fuseki-3.17.0' / 'fuseki-server.jar'

NS_ODH = 'http://www.semanticweb.org/odh/ontologi-dokumen-hukum#'
NS_DATA = 'http://www.semanticweb.org/odh/data/'


def cap_waktu():
    return datetime.now().strftime('%Y%m%d_%H%M%S')


def run_terakhir(folder):
    """Folder run terbaru (nama berformat waktu YYYYmmdd_HHMMSS) di bawah `folder`; folder uji tidak ikut."""
    calon = sorted(p for p in Path(folder).iterdir() if p.is_dir() and re.fullmatch(r'\d{8}_\d{6}', p.name)) \
        if Path(folder).exists() else []
    if not calon:
        raise FileNotFoundError(f'belum ada run di {folder}')
    return calon[-1]
