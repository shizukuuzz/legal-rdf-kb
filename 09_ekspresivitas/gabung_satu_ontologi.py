"""Gabungkan kosakata bertipe (keluaran ketik.py) dan graf gabungan ABox ke satu berkas Turtle, agar deklarasi
properti objek/data berlaku juga untuk triple ABox saat ekspresivitas dihitung (Ekspr.java).

python gabung_satu_ontologi.py <kosakata_bertipe.ttl> <gabungan.ttl> <keluaran.ttl>
"""
import sys
from rdflib import Graph

g = Graph()
g.parse(sys.argv[1])
g.parse(sys.argv[2])
g.serialize(sys.argv[3], format='turtle')
print(len(g), 'triple ->', sys.argv[3])
