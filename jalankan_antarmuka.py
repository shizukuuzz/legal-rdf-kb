"""Start the CQ query interface on the sample in this repository (20 regulations + 5 test regulations).

    pip install -r requirements.txt
    python jalankan_antarmuka.py            # then open http://127.0.0.1:5002
    python jalankan_antarmuka.py --port 5003
"""
import subprocess
import sys
from pathlib import Path

R = Path(__file__).resolve().parent
port = sys.argv[sys.argv.index('--port') + 1] if '--port' in sys.argv else '5002'
sys.exit(subprocess.call([
    sys.executable, str(R / '04_chatbot' / 'kueri_cq_pilih_v2.py'),
    '--run', str(R / '02_ekstraksi' / 'hasil' / 'sampel_25_antarmuka'),
    '--kunci', str(R / '07_evaluasi_cq' / 'kunci' / 'sampel_25_antarmuka' / 'kunci_cq.csv'),
    '--port', port]))
