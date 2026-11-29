# OOPS! scan of release 1.1.0

`HeritageGraph-1.1.0-oops-response.xml` is the unedited XML response of the
OOPS! pitfall scanner (all pitfalls requested) for the RDF/XML serialisation of
`ontology/HeritageGraph.ttl` at release 1.1.0.

The public service (https://oops.linkeddata.es/) returned HTTP 503 at the time,
so the scan used a local instance: the OOPS! authors' Docker image
`mpovedavillalon/oops:v2`, with the WordNet 3.0 dictionary (which the image
does not include) mounted at `/usr/local/tomcat/WordNet/WordNet-3.0`.

```bash
docker run -d --name oops -p 127.0.0.1:8080:8080 \
  -v /path/to/WordNet-3.0:/usr/local/tomcat/WordNet/WordNet-3.0:ro \
  mpovedavillalon/oops:v2
OOPS_URL=http://127.0.0.1:8080/OOPS/rest python3 evaluation/run_oops.py
```

## Result

No critical pitfall.

| Code | Importance | Affected | Name | Reading |
|---|---|---:|---|---|
| P11 | Important | 158 | Missing domain or range in properties | Design rule 3: value ranges are kept in the SHACL shapes, and properties have no `rdfs:domain` |
| P24 | Important | 1 | Using recursive definitions | `HereditaryRoleTenure`: the intended restriction that a hereditary role tenure succeeds only another one |
| P30 | Important | 2 | Equivalent classes not explicitly declared | Word-similarity suggestions (`crm:E53_Place`/`Office`, `crm:E6_Destruction`/`crm:E69_Death`); neither pair is equivalent |
| P04 | Minor | 16 | Creating unconnected ontology elements | Reused external classes, declared as OWL 2 DL requires |
| P07 | Minor | 1 | Merging different concepts in the same class | `crm:E29_Design_or_Procedure` (a CIDOC-CRM class name) |
| P08 | Minor | 6 | Missing annotations | External terms only (SKOS, PROV-O, CIDOC-CRM) |
| P13 | Minor | 103 | Inverse relationships not explicitly declared | |
| P22 | Minor | 1 | Using different naming conventions | CIDOC-CRM identifiers next to camel case |

For comparison, PROV-O scanned the same way has one critical pitfall (P19).
