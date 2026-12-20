# HeritageGraph IRIs on w3id.org

From 2.0.0 the HeritageGraph namespace is `https://w3id.org/heritagegraph/` (prefix `hg:`).
w3id.org redirects every IRI in it, with content negotiation, to the documentation site on
GitHub Pages, `https://cairnepal.github.io/heritagegraphontology/`, which this repository's CI
builds from `docs/`. Releases 1.0.0 to 1.1.0 used `https://cair-nepal.org/heritagegraph/`; their
files keep those IRIs and stay under `releases/<version>/`.

| IRI | `text/html` | `text/turtle` · `application/rdf+xml` · `application/ld+json` · `application/n-triples` |
|---|---|---|
| `/heritagegraph/`, `/heritagegraph/ontology` | documentation home page | `ontology.{ttl,owl,jsonld,nt}` (current release) |
| `/heritagegraph/ontology/<version>` | `releases/<version>/` | `releases/<version>/ontology.{ttl,owl,jsonld,nt}` |
| `/heritagegraph/<Term>` (class, property) | home page `#<Term>`, forwarded to the term's entry | current release |
| `/heritagegraph/<Enum>`, `/heritagegraph/scheme/<Enum>` | `enum/<Enum>.html` | current release |
| `/heritagegraph/crm-prov-bridge` | `crm-prov-bridge.ttl` | `crm-prov-bridge.ttl` |

All redirects are `303 See Other`. `ontology.<ext>` and `ontology/<version>.<ext>` give a
serialisation directly.

- **Terms.** A redirect rule cannot tell a class from a property, so a term's HTML request goes
  to the home page with the local name as fragment. `scripts/gen_term_redirects.py` (run by
  `scripts/build.sh`) writes into the home page a table from each term to its entry on the
  classes, properties or concepts page, and the page forwards `#<Term>` there. Deprecated terms
  have no entry and stay on the home page.
- **Enumeration values** are hash IRIs (`…/ConditionType#Damaged`). The fragment is not sent to
  the server; the browser keeps it across the redirect to `enum/ConditionType.html`, which has
  one anchor per value (written by `scripts/gen_enum_pages.py`).
- **Not redirected.** A path with a slash other than `ontology/<version>` and `scheme/<Enum>`
  (for example the `…/example/` IRIs of the examples, or IRIs minted for instance data)
  returns 404.

## Files

- `.htaccess`: the rules registered in [perma-id/w3id.org](https://github.com/perma-id/w3id.org)
  as `ids/heritagegraph/.htaccess`. Keep this copy and the registered one the same; a change is
  made by a pull request to perma-id/w3id.org. The `crm-prov-bridge` rule was added after the
  first registration request (perma-id/w3id.org#7610) and must be registered too; until it is,
  the bridge IRI resolves as a term (to the main ontology).
- `check_conneg.py`: requests the ontology IRI, the version IRI and a sample of terms with each
  Accept type and checks the redirects and the returned RDF.

## Test

```bash
make conneg                                            # against https://w3id.org/heritagegraph/
make conneg BASE=http://localhost:8080/heritagegraph/  # w3id.org's local test server
```

The w3id.org repository runs the rules locally with `cd tools/server && docker compose up`
(see its testing guide); copy `.htaccess` to `ids/heritagegraph/` there first.
