# Ekspresivitas DL kosakata dan basis pengetahuan

Alat: OWL API 3.4.3 (`DLExpressivityChecker`), jar dari paket owlready2 di `.venv_rdf`.

1. `ketik.py <kosakata_odh.ttl> <gabungan.ttl> <kosakata_bertipe.ttl>` — salinan kosakata RDFS; tiap `rdf:Property`
   diberi tipe `owl:ObjectProperty`/`owl:DatatypeProperty` menurut `rdfs:range` (tanpa range: menurut nilai di ABox).
   Berkas kosakata resmi tidak diubah.
2. `javac -cp <owlapi.jar> Ekspr.java` lalu `java -cp "<owlapi.jar>;." Ekspr <berkas.ttl> [...]`.
3. `gabung_satu_ontologi.py` — kosakata bertipe + ABox dalam satu berkas (baris d di ekspresivitas.txt).

Hasil 14 Des 2026 (`hasil/20261214_062140/ekspresivitas.txt`): a) RDFS apa adanya AL(D); b) bertipe ALH(D);
c) b + ABox sebagai ontologi terpisah ALH(D); d) b + ABox dalam satu ontologi ALH(D), 71.046 aksioma logis.
