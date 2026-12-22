# Data and code: RDF knowledge base of Indonesian statutory regulations (sample)

This repository contains the rules, program, and a sample of the data behind the manuscript "Construction of an
RDF Knowledge Base of Indonesian Statutory Regulations Using a Hierarchical Rule Base with Competency Question
Queries". The sample consists of 20 of the 50 regulations of the development corpus and the 5 regulations of the
additional test. For the 50 regulations, the repository gives the scores of all 4,506 questions and the
per-document statistics. Folder and file names follow the Indonesian names used in the code.

## Sample

| Group | Regulations |
|---|---|
| Laws (UU) | UU 22/1961, UU 32/1964, UU 5/1973, UU 2/1989, UU 16/1997, UU 6/1999, UU 20/2003, UU 13/2006, UU 15/2006, UU 9/2006, UU 39/2008, UU 9/2011, UU 31/2014, UU 61/2024 |
| Government and Presidential Regulations | PP 35/2020, Perpres 117/2016 |
| Supreme Court Regulations | PERMA 4/2012, PERMA 6/2019 |
| Regional Regulations | Regulation of North Buton Regency 6/2016 and 6/2022 |
| Additional test (`00_dataset_uji`) | PP 29/1980, PP 135/2000, PP 4/2022, Perpres 178/2024, UU 3/2025 |

The sample covers the older and current drafting styles (1961–2024), laws, government, presidential, Supreme Court,
and regional regulations, the
15 documents of the unit-boundary check, and the regulations used as examples in the manuscript.

## Quick start: CQ query interface

```
git clone <this repository>
cd <repository folder>
pip install -r requirements.txt
python jalankan_antarmuka.py
```

Open http://127.0.0.1:5002, choose a competency question and a regulation, and run the query. The interface loads
the graph of the 25 sample regulations (`02_ekstraksi/hasil/sampel_25_antarmuka`, 49,986 triples with the
vocabulary) and lists their 2,471 questions (`07_evaluasi_cq/kunci/sampel_25_antarmuka/kunci_cq.csv`). Another
port can be given with `--port 5003`. Example: CQ10b with Law 61/2024 answers that it amends Law 39/2008, with
Article I as the source provision, as in Figure 4 of the manuscript.

## Contents

| Folder | Content |
|---|---|
| `00_masukan/pdf`, `00_masukan/md` | Source PDF files and the Markdown documents of the 20 sample regulations, converted from the PDF files and corrected manually against them; `manifest_masukan.csv` lists each file with its SHA-256 hash |
| `01_ground_truth/json` | Structure trees of the 20 sample regulations (units, labels, parents, text) |
| `01_ground_truth/fakta` | Fact tables annotated manually for the sample: `relasi.csv` (relations between regulations), `peristiwa.csv` (events), `penempatan.csv` (placement in the gazette); each row has its source line and quotation; `ANNOTATION_RULES.md` gives the annotation rules |
| `01_kosakata` | The `odh:` RDFS vocabulary (`kosakata_odh.ttl`) |
| `02_ekstraksi` | Rule base and program (Markdown to RDF): `parser_md.py`, `pola.py`, `ragam.py`, `rujukan.py`, `penanda_struktur.py`, `ekstrak_rdf.py`; ablation script `ablasi_ragam.py`; outputs in `hasil/` |
| `03_validasi_w3c` | Local checks V1–V6 (`validasi_w3c.py`) and the negative test of V2 (`uji_negatif_v2.py`), with outputs |
| `04_chatbot` | SPARQL query interface: `chatbot.py` (question templates), `kueri_cq_pilih_v2.py` (CQ selection pages), `siapkan_antarmuka.py` (graph and question list of the interface) |
| `07_evaluasi_cq` | Answer-key builder (`buat_kunci.py`), scorer (`nilai_cq.py`), keys (`kunci/`), and scores (`hasil/`) |
| `08_validasi_w3c_online` | Submission to the online W3C RDF Validator: results and logs of all 51 files (`per_berkas.csv`, `log_*.txt`) and the response pages of the sample regulations |
| `09_ekspresivitas` | DL expressivity check with the OWL API |
| `10_uji_reviewer` | Check of unit boundaries against the PDF files (`r15_batas`), per-question comparison of the two rule configurations (`r21_ablasi`), and Markdown marker statistics (`r10_penanda`) |
| `00_dataset_uji` | Test on five regulations outside the development corpus: PDF, Markdown, facts, frozen-code hashes (`BEKU_KODE.txt`), outputs, and the runner `ulang_uji.py` |
| `lampiran_naskah` | Material that the manuscript refers to the repository for (full rules, glossary, snippets, figures) |
| `log_run` | Run logs of the 50-regulation run |

Outputs of the 50-regulation run of the manuscript:

| File | Content |
|---|---|
| `07_evaluasi_cq/hasil/20261213_202656/ringkasan_cq.csv` | Table X: scores per CQ form, 4,506 questions, macro F1 0.995 |
| `07_evaluasi_cq/hasil/20261213_202656/skor_per_pertanyaan.csv` | Precision, recall, F1, and exact match of each of the 4,506 questions |
| `07_evaluasi_cq/hasil/20261221_144001_ablasi_A_mati/`, `..._B_semua/` | The same for configuration A (general rules only, macro F1 0.975) and B (all rules, 0.995) |
| `02_ekstraksi/hasil/20261213_154926/log/` | Per-document statistics (`dokumen.csv`, `statistik_triple_per_dokumen.csv`, `era_dokumen.csv`) and rule use (`aturan_ragam_lama.csv`) |
| `02_ekstraksi/hasil/20261213_154926_ablasi_ragam/ablasi_ragam_lama.md` | Table IX: triple differences between A and B |
| `03_validasi_w3c/hasil/20261213_201823/`, `08_validasi_w3c_online/hasil/` | Results of the local and online checks per file |
| `10_uji_reviewer/r21_ablasi/hasil_banding.json` | Per-CQ changes between A and B |

In these folders, the files that contain the text of a regulation (graphs, answer key, answers) are given for the
sample regulations; `rincian_cq.csv` holds the answers of the sample questions.

`SHA256SUMS.txt` lists the hash of every file.

## Requirements

- Python 3.13 with `rdflib` 7.6.0 and `Flask` 3.1.3 (`pip install -r requirements.txt`).
- For the local checks V1–V5 only: Java and `fuseki-server.jar` of Apache Jena Fuseki 3.17.0, which provides RIOT.
  `konfigurasi.py` sets its path in `FUSEKI_JAR`.

All commands below are run from the root of this repository. Each run writes to a new output folder; the included
outputs are not overwritten.

## Reproducing the results on the sample

```
# 1. Markdown -> RDF for the 20 sample regulations
python 02_ekstraksi/ekstrak_rdf.py 02_ekstraksi/hasil/rerun semua

# 2. Answer key from the ground truth
python 07_evaluasi_cq/jalankan_buat_kunci.py 07_evaluasi_cq/kunci/rerun

# 3. CQ scores against the key
python 07_evaluasi_cq/nilai_cq.py 07_evaluasi_cq/kunci/sampel_20 02_ekstraksi/hasil/sampel_20 07_evaluasi_cq/hasil/rerun

# 4. Ablation of the legacy-style rules (A = general rules only, B = all rules)
python 02_ekstraksi/ablasi_ragam.py 02_ekstraksi/hasil/rerun_ablation

# 5. Scores of A and B against the same key, and the questions whose score changes
python 07_evaluasi_cq/nilai_cq.py 07_evaluasi_cq/kunci/sampel_20 02_ekstraksi/hasil/sampel_20_ablasi_ragam/A_mati 07_evaluasi_cq/hasil/rerun_A
python 07_evaluasi_cq/nilai_cq.py 07_evaluasi_cq/kunci/sampel_20 02_ekstraksi/hasil/sampel_20_ablasi_ragam/B_semua 07_evaluasi_cq/hasil/rerun_B
python 10_uji_reviewer/r21_ablasi/banding_ablasi.py 07_evaluasi_cq/hasil/rerun_A 07_evaluasi_cq/hasil/rerun_B 10_uji_reviewer/r21_ablasi/rerun.json

# 6. Test on the five regulations outside the development corpus
python 00_dataset_uji/ulang_uji.py 00_dataset_uji/hasil/rerun
```

Expected results:

- Step 1 gives per-document Turtle and JSON files identical to `02_ekstraksi/hasil/sampel_20`, and `gabungan.nt`
  with 41,349 triples (line order may differ).
- Step 2 gives a `kunci_cq.csv` identical to `07_evaluasi_cq/kunci/sampel_20/kunci_cq.csv`: 2,170 questions. These
  are the same questions and answers as the rows of the sample regulations in the 50-regulation key.
- Step 3 gives `ringkasan_cq.csv` and `rincian_cq.csv` identical to `07_evaluasi_cq/hasil/sampel_20`: 2,170
  questions, macro F1 0.995. Each question has the same score as in the 50-regulation run
  (`07_evaluasi_cq/hasil/20261213_202656/skor_per_pertanyaan.csv`).
- Step 4 gives the triple differences between A and B for the sample (`ablasi_ragam_lama.md`).
- Step 5 gives macro F1 0.964 (A) and 0.995 (B) on the sample.
- Step 6 checks the frozen-code hashes before and after the run and gives 301 questions with macro F1 0.997.

## Other checks

```
# Local W3C checks V1–V6 on an extraction run
python 03_validasi_w3c/validasi_w3c.py 02_ekstraksi/hasil/sampel_20

# Negative test of V2
python 03_validasi_w3c/uji_negatif_v2.py 02_ekstraksi/hasil/sampel_20

# Unit boundaries against the annotated sample of PDF pages
python 10_uji_reviewer/r15_batas/bandingkan_batas.py

# Rebuild the graph and question list of the query interface
python 04_chatbot/siapkan_antarmuka.py 02_ekstraksi/hasil/rerun_interface 07_evaluasi_cq/kunci/rerun_interface
```

The boundary check covers 263 annotated units on 20 pages of 15 documents, and all 263 are matched
(`10_uji_reviewer/r15_batas/hasil_ringkas.json`).
