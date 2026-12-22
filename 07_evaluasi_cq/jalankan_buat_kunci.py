"""Rebuild the CQ answer key from the ground truth included in this repository.

buat_kunci.py is frozen and reads the ground truth from the path layout of the original project.
This wrapper points it to 01_ground_truth/json (structure trees) and 01_ground_truth/fakta (fact tables)
without editing the frozen file.

    python 07_evaluasi_cq/jalankan_buat_kunci.py <output_folder>
"""
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R), str(R / '07_evaluasi_cq')]
import buat_kunci  # noqa: E402

buat_kunci.GT_JSON = R / '01_ground_truth' / 'json'
buat_kunci.GT_FAKTA = R / '01_ground_truth' / 'fakta'

if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    buat_kunci.main(sys.argv[1])
