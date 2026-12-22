# Annotation rules for the fact tables

The fact tables in `fakta/` give the answer key for the relation and event CQs. They were annotated manually by the
authors from the verified Markdown files (`../00_masukan/md`), read in full line by line, and every row was checked
against the PDF files. The extraction output was not consulted during annotation.

Every row has `baris_sumber` (the line number in the Markdown file, one line `57` or a range `63-69`) and `kutipan`
(the exact text of that line), so each fact can be traced back to its source.

## Tables

### `peristiwa.csv` (events: CQ11a, CQ11b, CQ12)

| Column | Content |
|---|---|
| `peristiwa` | `pengesahan` (printed "Ditetapkan" or "Disahkan"), `pengundangan`, `mulai_berlaku` |
| `tanggal` | `YYYY-MM-DD` |
| `tempat`, `jabatan_pejabat`, `nama_pejabat` | as printed; a title printed over several lines is joined with spaces, and a trailing comma is removed |
| `cara_mulai_berlaku` | `diundangkan`, `ditetapkan`, `tanggal`, or `relatif` |

For `mulai_berlaku` with `diundangkan`, `tanggal` is the promulgation date.

### `penempatan.csv` (placement in the gazette: CQ13)

`kelas` is one of `LembaranNegara`, `TambahanLembaranNegara`, `BeritaNegara`, `LembaranDaerah`,
`TambahanLembaranDaerah`, `BeritaDaerah`, `NomorRegister`, with `tahun`, `nomor`, and `seri`. Only placement lines
printed with a number are recorded; the instruction "dengan penempatannya dalam Lembaran Negara" has no year or number
and is not recorded.

### `relasi.csv` (relations between regulations: CQ9, CQ10a, CQ10b)

| `relasi` | Source unit | Property |
|---|---|---|
| `dasar_hukum` | item of Mengingat | `odh:berdasarkan` |
| `dasar_pertimbangan` | item of Menimbang | `odh:merujuk` on the item |
| `mengubah` | amending article (Pasal I) | `odh:mengubah` |
| `mencabut` | repealing article | `odh:mencabut` |

- `unit_sumber` gives the source item or article (`Mengingat 2`, `Menimbang a`, `Pasal 47`).
- One row is one mention; a regulation named in two items gives two rows.
- The target is `jenis_target` + `nomor_target` + `tahun_target`; regional regulations add `tingkat` and `daerah`.
- `target_pasal` lists the articles named, or the articles amended, separated by `;`.
- `target_terkait` holds a regulation named through "sebagaimana telah diubah dengan …", as `Type|number|year`.

## Rules

1. Facts are taken only from the verified Markdown file and checked against the PDF.
2. A regulation named only inside the title of another regulation is not a target. In "Undang-Undang Nomor 31 Tahun
   2014 tentang Perubahan atas Undang-Undang Nomor 13 Tahun 2006", UU 13/2006 is part of the title and is not
   recorded. The last item of Menimbang that names the regulation's own title is not recorded either.
3. In "sebagaimana telah (beberapa kali) diubah (terakhir) dengan X", X goes into `target_terkait`, not into a row of
   its own.
4. Mentions without a number and year (for example "undang-undang perfilman", "Peraturan Gubernur") are not recorded.
5. References in the elucidation are not recorded.
6. The quoted new wording of an amended regulation (marked `>` in the Markdown) is not a relation of the amending
   document.
7. A delegation formula ("untuk melaksanakan ketentuan Pasal X …") is recorded as `dasar_pertimbangan`, with the
   article in `target_pasal`.

## Recording conventions

Relations:
- UUD 1945 named in Menimbang is recorded as `dasar_pertimbangan`; if an older text writes "Undang-Undang Dasar"
  without a year, `tahun_target` is left empty.
- `mengubah` lists every amended, inserted, or deleted article in `target_pasal`.
- "Dicabut", "dinyatakan tidak berlaku", "ditarik kembali", and "Membatalkan" are recorded as `mencabut`. When printed
  in the MEMUTUSKAN dictum of an older text, `unit_sumber` is `Memutuskan`.
- "… tetap berlaku" (implementing regulations remain in force) and regulations named in the body of an article are
  not relations.
- "Jo." (juncto) gives a separate row for each regulation.
- Older type names:

  | Printed | `jenis_target` |
  |---|---|
  | "Prp" | `Perppu` |
  | "Drt" (emergency law), "PRPS", "PNPS" | `UndangUndang`, with the marker kept in `nomor_target` |
  | Ketetapan MPR(S) | `KetetapanMPR`, number as printed (for example `I/MPRS`) |
  | Staatsblad, Keputusan Perdana Menteri | `Lainnya`, with the Staatsblad number and year |

Events and placement:
- A military rank printed under the official's name is not part of `nama_pejabat`.
- If the place of promulgation is not printed, `tempat` is empty; if there is no promulgation block, no promulgation
  row is made.
- A supplement to the gazette printed without a year has an empty `tahun`.
- If a document has no numbered gazette line, it has no placement row.

Printed values:
- Values are recorded as printed. The one exception is an impossible date (UU 9/2011 prints "8 Agustus 2911"), which
  is recorded with the correct year and the note "tanggal tercetak salah".
