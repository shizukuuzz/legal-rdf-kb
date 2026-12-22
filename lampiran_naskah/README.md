# Items that the manuscript refers to the repository for

| File | Content | Source |
|---|---|---|
| A1_glosarium_kosakata.md | English glosses of all 34 properties and the main classes | `01_kosakata/kosakata_odh.ttl` |
| A2_jawaban_cq_uu15_2006.md | the answers of the 15 CQ queries for UU 15/2006 | CQ evaluation run 20261213_202656 |
| A8_cuplikan_23_triple.ttl | the 23-triple snippet (Article 10, clause (3), item a of UU 15/2006) | online W3C run 20261214_062707 |
| A9_graf_w3c_graphviz.png/.svg | graph of the snippet drawn by the W3C RDF Validator (GraphViz) | online W3C run 20261214_062707 |
| A10_presisi_recall_per_cq.csv | macro and micro precision, recall, F1, and exact matches per CQ (columns: cq, questions, correct template, p/r/f1 macro, p/r/f1 micro, em, perfect F1) | `07_evaluasi_cq/hasil/20261213_202656/ringkasan_cq.csv` |
| A13_kode_basis_aturan.md | map from rules R1.1–R3.6 and L1–L11 to the source files, and Python excerpts of the three levels | `02_ekstraksi/` |
| A14_hierarki_aturan.png | full hierarchy of the 27 rules (R1.1–R1.5, R2.1–R2.16, R3.1–R3.6) with the legacy-style forms L1–L11, including the level-2 rules of the preamble, closing part, and elucidation | `02_ekstraksi/` |

The response pages and logs of the online W3C validation (one response page, PNG, and log per file) are in
`08_validasi_w3c_online/hasil/20261214_062707/bukti/` (index.html, png/, pdf/, per_peraturan/<file>/log.txt).

The CQ query interface (Figure 4) is `04_chatbot/kueri_cq_pilih_v2.py`; see the main README for the command.
It uses the same SPARQL templates as the CQ evaluation, so its answers equal those scored in A10.
