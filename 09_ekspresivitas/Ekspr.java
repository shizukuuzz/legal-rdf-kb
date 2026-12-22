import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.*;
import org.semanticweb.owlapi.util.DLExpressivityChecker;
import java.io.File;
import java.util.*;
public class Ekspr {
  public static void main(String[] a) throws Exception {
    OWLOntologyManager m = OWLManager.createOWLOntologyManager();
    Set<OWLOntology> semua = new HashSet<OWLOntology>();
    for (String f : a) semua.add(m.loadOntologyFromOntologyDocument(new File(f)));
    DLExpressivityChecker c = new DLExpressivityChecker(semua);
    System.out.println("DL expressivity = " + c.getDescriptionLogicName());
    System.out.println("constructs = " + c.getConstructs());
    for (OWLOntology o : semua) {
      System.out.println("axioms=" + o.getAxiomCount() + " logical=" + o.getLogicalAxiomCount()
        + " classes=" + o.getClassesInSignature().size() + " objProp=" + o.getObjectPropertiesInSignature().size()
        + " dataProp=" + o.getDataPropertiesInSignature().size() + " annProp=" + o.getAnnotationPropertiesInSignature().size()
        + " individuals=" + o.getIndividualsInSignature().size());
      Map<String,Integer> n = new TreeMap<String,Integer>();
      for (OWLAxiom ax : o.getAxioms()) { String k = ax.getAxiomType().getName(); n.put(k, n.containsKey(k)? n.get(k)+1 : 1); }
      System.out.println(n);
    }
  }
}
