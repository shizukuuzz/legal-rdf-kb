"""Salinan kosakata RDFS dengan tipe OWL per properti (objek/data) menurut rdfs:range; tanpa range -> menurut nilai di ABox."""
import sys
from rdflib import Graph, RDF, RDFS, OWL, URIRef, Literal, XSD
k=Graph(); k.parse(sys.argv[1]); ab=Graph(); ab.parse(sys.argv[2])
out=Graph()
for t in k: out.add(t)
out.add((URIRef('http://www.semanticweb.org/odh/ontologi-dokumen-hukum'),RDF.type,OWL.Ontology))
def tipe_data(r): return str(r).startswith(str(XSD)) or r in (RDFS.Literal, RDF.langString, RDF.PlainLiteral)
tipe={}
for p in k.subjects(RDF.type,RDF.Property):
    rs=list(k.objects(p,RDFS.range))
    if rs: dat=all(tipe_data(r) for r in rs)
    else:
        vals=list(ab.objects(None,p)); dat=bool(vals) and all(isinstance(o,Literal) for o in vals)
    tipe[str(p).split('#')[1]]='data' if dat else 'objek'
    out.add((p,RDF.type,OWL.DatatypeProperty if dat else OWL.ObjectProperty))
for c in set(k.subjects(RDF.type,RDFS.Class))|set(k.objects(None,RDFS.subClassOf)): out.add((c,RDF.type,OWL.Class))
out.serialize(sys.argv[3],format='turtle')
from collections import Counter; print(Counter(tipe.values())); print('objek:',sorted(x for x,v in tipe.items() if v=='objek'))
