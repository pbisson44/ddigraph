---
description: >-
  Module 13 du cours ddigraph : lire des fichiers mal formés en mode
  tolérant et en mode strict, connaître les limites de sécurité de libxml2 et
  les bombes d'entités, choisir le moteur qui lit un fichier et lire un gros
  fichier par blocs.
---

# Module 13 : Fichiers volumineux, mal formés ou douteux

!!! info "Objectifs d'apprentissage"
    À la fin de ce module, vous saurez :

    - **O1.** Lire un fichier mal formé en mode tolérant et en mode strict (`recover=`, `--strict-parsing`), et dire ce que chaque mode vous coûte.
    - **O2.** Reconnaître une `XMLLimitError`, expliquer la limite de sécurité qui la cause, et lever les limites avec `huge_tree` (`DDIGRAPH_XML_HUGE_TREE`) seulement pour un fichier de confiance.
    - **O3.** Montrer que ddigraph refuse une bombe d'entités et ne lit jamais une entité externe, quels que soient les réglages.
    - **O4.** Choisir le moteur qui lit un fichier avec `--engine auto|lxml|rust`, et prévoir celui que choisit `auto`.
    - **O5.** Lire un gros fichier par blocs avec `chunk_size` et `memory_limit`, et dire quand arrive le premier bloc.

**Prérequis :** [Module 12](module-12-your-own-pipeline.md)

**Durée :** 50 min en autonomie / 65 min avec instructeur.

**Besoins :** Aucun serveur.

**Nouveau dans ce module :** `recover=`, `--strict-parsing`, `XMLLimitError`, `huge_tree`, `DDIGRAPH_XML_HUGE_TREE`, `--engine`, `DDIGRAPH_ENGINE`, `chunk_size`, `memory_limit`, `--memory-limit`

---

## 1. Un fichier mal formé, lu malgré tout

Jusqu'ici, chaque fichier était bien formé. Les vrais fichiers ne sont pas
toujours aussi propres. Quelqu'un en modifie un à la main et tape `&` au lieu
de `&amp;`. Un outil coupe un fichier en plein milieu. Quelqu'un vous envoie
un fichier conçu pour nuire.

Ce module provoque chaque problème exprès, en quelques lignes de Python,
pour que vous voyiez comment ddigraph réagit. Les fichiers fautifs sont des
copies de l'Enquête sur la population active d'exemple,
`tests/fixtures/lfs_codebook.xml`, avec un défaut ajouté : aucun n'est un
vrai fichier. Commencez par une copie qui contient une seule erreur.
Quelqu'un a modifié à la main le libellé de la variable EDUC, en « Highest
level of education & training », avec un `&` nu. XML exige `&amp;` à cet
endroit.

Par défaut, ddigraph est **tolérant** (il *récupère*) : libxml2, l'analyseur
XML sous lxml, passe l'erreur et continue.

<!-- runnable -->

```python
from pathlib import Path

from ddigraph import iter_graph
from ddigraph.ir.model import Text

# Une copie du Codebook de l'enquête avec une erreur : un & nu dans un libellé
text = Path("tests/fixtures/lfs_codebook.xml").read_text(encoding="utf-8")
LABEL = "<labl>Highest level of education</labl>"
broken = text.replace(LABEL, "<labl>Highest level of education & training</labl>")
Path("broken.xml").write_text(broken, encoding="utf-8")

nodes = [node for chunk in iter_graph("broken.xml") for node in chunk.nodes]
print("Nodes:", len(nodes))
for node in nodes:
    if node.label == "Variable":
        label = node.properties["label"]
        print(node.properties["name"], repr(label.value if isinstance(label, Text) else label))
```

Résultat attendu :

<!-- output -->

```text
Nodes: 80
Text(value='SEX', lang=None) 'Sex of the person'
Text(value='AGE', lang=None) 'Age in completed years'
Text(value='AGEGRP', lang=None) 'Age group'
Text(value='REGION', lang=None) 'Region of residence'
Text(value='EDUC', lang=None) 'Highest level of education  training'
Text(value='ILOSTAT', lang=None) 'Labour force status (ILO)'
Text(value='HOURS', lang=None) 'Usual weekly hours in the main job'
```

Le fichier a les mêmes 80 nœuds que le fichier propre de l'enquête. Mais
regardez EDUC : l'analyseur a laissé tomber le `&`, et le libellé se lit
maintenant `Highest level of education  training`, avec deux espaces. Rien
n'a échoué. Un avertissement, `Recovered DDI XML parse error`, est allé
dans le journal, et c'est tout.

Voilà le prix du mode tolérant. Vous obtenez un graphe, mais certaines de
ses parties peuvent différer de ce que l'auteur voulait, et seul le journal
le dit.

## 2. Le mode strict refuse le fichier

Le mode **strict** est l'autre choix. L'analyseur s'arrête à la première
erreur de syntaxe, avec sa ligne et sa colonne. En Python, passez
`recover=False` à `iter_graph` :

<!-- runnable -->

```python
from pathlib import Path

from lxml import etree

from ddigraph import iter_graph

text = Path("tests/fixtures/lfs_codebook.xml").read_text(encoding="utf-8")
LABEL = "<labl>Highest level of education</labl>"
broken = text.replace(LABEL, "<labl>Highest level of education & training</labl>")
Path("broken.xml").write_text(broken, encoding="utf-8")

try:
    for chunk in iter_graph("broken.xml", recover=False):
        pass
except etree.XMLSyntaxError as error:
    print("Refused:", error.msg)
```

Résultat attendu :

<!-- output -->

```text
Refused: xmlParseEntityRef: no name, line 87, column 41
```

En ligne de commande, `load` est tolérant, sauf si vous passez
`--strict-parsing` (`DDIGRAPH_STRICT_PARSING`). Un chargement strict lit
tout le fichier une première fois avant d'écrire quoi que ce soit : un
fichier refusé laisse donc la base telle quelle. Un essai à blanc
(`--dry-run`) n'a besoin d'aucune base, vous pouvez donc essayer les deux
ici :

<!-- runnable -->

```bash
# La même copie fautive, faite avec sed (\& est un & littéral pour sed)
sed 's|<labl>Highest level of education</labl>|<labl>Highest level of education \& training</labl>|' tests/fixtures/lfs_codebook.xml > broken.xml

# Tolérant (par défaut) : le chargement aboutit, et le journal nomme l'erreur
ddigraph load broken.xml --dry-run 2> log.txt | tail -n 1
grep -o "Recovered DDI XML parse error.*" log.txt

# Strict : le chargement s'arrête avant d'écrire quoi que ce soit
ddigraph load broken.xml --dry-run --strict-parsing > /dev/null 2> error.txt \
  || echo "Refused: $(tail -n 1 error.txt)"
```

Résultat attendu :

<!-- output -->

```text
Ingestion complete: dataset_id=broken, nodes_written=80, relationships_written=48, stubs=0, references=41, resolved=41, unresolved=0, conflicts=0
Recovered DDI XML parse error column=41 dataset_id=broken line=87 parse_error="xmlParseEntityRef: no name"
Refused: .../broken.xml: not well-formed XML: xmlParseEntityRef: no name, line 87, column 41
```

Les comptes sont ceux du fichier propre de l'enquête : chaque référence
est résolue, et il n'y a aucun conflit. Seul le journal montre donc que
quelque chose s'est mal passé. Avec `--strict-parsing`, les conflits font
aussi refuser un fichier :
[l'identité des nœuds](../user-guide/identity.md#conflits-et-analyse-stricte)
les explique.

Quel mode choisir ? Le mode tolérant quand vous explorez un fichier pour
voir ce qu'il contient. Le mode strict quand un chargement alimente quelque
chose sur quoi des gens comptent, comme un catalogue. Là, un libellé changé
en silence est pire qu'un chargement qui s'arrête.

## 3. Les limites de sécurité arrêtent un arbre trop profond

libxml2 a des **limites de sécurité**. Il s'arrête à un texte de plus de
10 Mo, à un arbre de plus de 256 niveaux et à un nom de plus de 50 000
caractères. Un petit fichier peut décrire un arbre énorme, et ces limites
l'arrêtent avant qu'il n'épuise votre mémoire. ddigraph transforme un tel
arrêt en `XMLLimitError`, une `ValueError` dont le message dit quoi faire.

Un fichier trop profond se construit en quelques lignes : 300 éléments
`<notes>`, chacun dans le précédent, après le libellé de HOURS. Aucun vrai
fichier n'imbrique des notes ainsi. Cette copie est faite pour dépasser la
limite.

<!-- runnable -->

```python
from pathlib import Path

from ddigraph import iter_graph
from ddigraph.utils.parsing import XMLLimitError

text = Path("tests/fixtures/lfs_codebook.xml").read_text(encoding="utf-8")
LABEL = "<labl>Usual weekly hours in the main job</labl>"
deep = "<notes>" * 300 + "</notes>" * 300
Path("deep.xml").write_text(text.replace(LABEL, LABEL + deep), encoding="utf-8")


def count(**options):
    """Return how many nodes ddigraph reads from deep.xml."""
    return sum(len(chunk.nodes) for chunk in iter_graph("deep.xml", **options))


try:
    count()
except XMLLimitError as error:
    print("XMLLimitError:", str(error).split(": ")[1])
    print("Hint names the setting:", "DDIGRAPH_XML_HUGE_TREE" in str(error))

print("With huge_tree:", count(huge_tree=True), "nodes")
```

Résultat attendu :

<!-- output -->

```text
XMLLimitError: the XML parser stopped at line 109
Hint names the setting: True
With huge_tree: 80 nodes
```

`huge_tree=True` lève les limites : un arbre peut alors avoir 2 048 niveaux,
et un texte environ 1 Go. En ligne de commande, définissez
`DDIGRAPH_XML_HUGE_TREE=true`, ou passez `--tune xml_huge_tree=true` à un
seul chargement. Toutes les commandes qui lisent du XML DDI suivent ce
réglage :

<!-- runnable -->

```bash
python -c "
from pathlib import Path
text = Path('tests/fixtures/lfs_codebook.xml').read_text(encoding='utf-8')
label = '<labl>Usual weekly hours in the main job</labl>'
deep = '<notes>' * 300 + '</notes>' * 300
Path('deep.xml').write_text(text.replace(label, label + deep), encoding='utf-8')
"
ddigraph preview deep.xml > /dev/null 2>&1 || echo "Without the setting: refused"
DDIGRAPH_XML_HUGE_TREE=true ddigraph preview deep.xml | sed -n 2p
```

Résultat attendu :

<!-- output -->

```text
Without the setting: refused
Nodes: 80   Relationships: 48
```

Levez les limites **seulement pour un fichier de confiance**, et seulement
là où personne d'autre ne peut envoyer de fichiers au processus. Sur un
serveur qui reçoit des téléversements, laissez le réglage désactivé.
[Fichiers XML très volumineux](../reference/configuration.md#fichiers-xml-volumineux)
donne la règle complète.

## 4. Trop d'erreurs comptent comme une limite

libxml2 ne signale que les 100 premières erreurs de syntaxe d'un fichier.
Au-delà, une lecture tolérante pourrait dépasser une limite de sécurité
sans rien dire. ddigraph traite donc un fichier de 100 erreurs de syntaxe
ou plus comme un fichier hors limite, même en mode tolérant. Cette copie
répète 100 fois la même note, avec un `&` nu, après le libellé de HOURS.
Elle est faite pour dépasser la limite :

<!-- runnable -->

```python
from pathlib import Path

from ddigraph import iter_graph
from ddigraph.utils.parsing import XMLLimitError

# 100 notes, chacune avec un & nu dans son texte : 100 erreurs de syntaxe
text = Path("tests/fixtures/lfs_codebook.xml").read_text(encoding="utf-8")
LABEL = "<labl>Usual weekly hours in the main job</labl>"
notes = "<notes>Count paid & unpaid overtime.</notes>" * 100
Path("messy.xml").write_text(text.replace(LABEL, LABEL + notes), encoding="utf-8")

try:
    list(iter_graph("messy.xml"))
except XMLLimitError as error:
    print(str(error).split(". ")[0])
```

Résultat attendu :

<!-- output -->

```text
messy.xml: the XML parser found at least 100 syntax errors, the first at line 109: xmlParseEntityRef: no name
```

La solution est de corriger le fichier. Si vous lui faites confiance,
`huge_tree=True` le lit, et ddigraph journalise un avertissement : des
parties du fichier peuvent manquer.

## 5. Bombes d'entités et entités externes

Un fichier XML peut déclarer des **entités** : des noms courts qui
remplacent un texte plus long. Cela ouvre deux attaques classiques.

- Une **bombe d'entités** (dite aussi « billion laughs ») déclare des
  entités qui se répètent les unes les autres. Dix niveaux de dix copies
  donnent un milliard de copies, à partir d'un fichier de quelques
  kilo-octets.
- Une **entité externe** nomme un fichier ou une URL. Un analyseur imprudent
  la lit et met son texte dans le document : un fichier DDI pourrait alors
  divulguer un fichier de votre disque.

Construisez une bombe exprès : déclarez les entités dans une copie du
fichier de l'enquête, et employez la dernière comme nom de la variable
HOURS :

<!-- runnable -->

```python
from pathlib import Path

from ddigraph import iter_graph
from ddigraph.utils.parsing import XMLLimitError

# e1 vaut dix copies de e0, e2 dix copies de e1… e9 vaut 10**9 « ha »
entities = ['<!ENTITY e0 "ha">']
for n in range(1, 10):
    ten_copies = f"&e{n - 1};" * 10
    entities.append(f'<!ENTITY e{n} "{ten_copies}">')
doctype = "<!DOCTYPE codeBook [" + "".join(entities) + "]>\n"

text = Path("tests/fixtures/lfs_codebook.xml").read_text(encoding="utf-8")
body = text.split("\n", 1)[1]  # le fichier sans sa déclaration XML
bomb = doctype + body.replace('name="HOURS"', 'name="&e9;"')
Path("bomb.xml").write_text(bomb, encoding="utf-8")
print(f"bomb.xml: about {Path('bomb.xml').stat().st_size // 1000} KB")

for huge_tree in (False, True):
    try:
        list(iter_graph("bomb.xml", huge_tree=huge_tree))
    except XMLLimitError as error:
        print(f"huge_tree={huge_tree}:", str(error).split(". ")[-1])
```

Résultat attendu :

<!-- output -->

```text
bomb.xml: about 6 KB
huge_tree=False: The file's entities expand far beyond its own size, so it is not read.
huge_tree=True: The file's entities expand far beyond its own size, so it is not read.
```

`huge_tree` n'y change rien, et c'est voulu. Aucun fichier de confiance n'a
besoin d'un milliard de copies de quoi que ce soit.

Voici maintenant une entité externe, qui pointe vers un fichier du disque :

<!-- runnable -->

```python
from pathlib import Path

from ddigraph import iter_graph

doctype = '<!DOCTYPE codeBook [<!ENTITY secret SYSTEM "file:///etc/hostname">]>\n'
text = Path("tests/fixtures/lfs_codebook.xml").read_text(encoding="utf-8")
body = text.split("\n", 1)[1]  # le fichier sans sa déclaration XML
LABEL = "<labl>Usual weekly hours in the main job</labl>"
leak = doctype + body.replace(LABEL, "<labl>&secret;</labl>")
Path("leak.xml").write_text(leak, encoding="utf-8")

for chunk in iter_graph("leak.xml"):
    for node in chunk.nodes:
        if node.properties.get("name") == "HOURS":
            print("Label of HOURS:", node.properties.get("label"))
```

Résultat attendu :

<!-- output -->

```text

```

Le libellé est vide : ddigraph n'a jamais ouvert le fichier. Il ne lit
aucune DTD, ne va jamais chercher quoi que ce soit sur le réseau, et laisse
telle quelle une entité dans le texte d'un élément. Un fichier qui déclare
une entité dont le texte contient du balisage est refusé avec une
`ValueError`, car on ne peut pas le lire sans développer l'entité. La
[référence de la CLI](../reference/cli.md#fichiers-non-fiables-et-volumineux) liste
ces règles. Pour les fichiers d'inconnus, [le bac à sable](../advanced/sandbox.md)
ajoute un second mur autour de l'analyseur.

## 6. Deux moteurs lisent le XML

ddigraph a deux **moteurs**, deux programmes qui lisent un fichier XML DDI
pour en tirer le même graphe :

- **lxml** est du code Python au-dessus de libxml2. C'est la référence.
- **rust** est le moteur compilé du paquet `ddigraph-core`. Il lit un
  fichier 5 à 7,5 fois plus vite, mais garde tout le fichier en mémoire, et
  il ne lit que du XML bien formé : il n'est jamais tolérant.

`--engine` (`DDIGRAPH_ENGINE`, ou `engine=` en Python) en choisit un. `lxml`
et `rust` imposent un moteur. `auto`, la valeur par défaut, prend rust
quand deux conditions sont réunies :

1. Le moteur compilé est installé. Certaines installations n'ont qu'un
   paquet de remplacement, sans moteur.
2. Son pic de mémoire tient dans la limite de mémoire. Ce pic vaut la
   taille du fichier fois 64 pour Codebook, 16 pour DDI-L et 8 pour DDI-CDI.

Sinon, `auto` prend lxml. Il se rabat aussi sur lxml pour un fichier que le
moteur rust refuse, comme notre copie fautive, mais pas pour un fichier
au-delà d'une limite de sécurité. `auto` vous donne donc toujours le graphe
de lxml :

<!-- runnable -->

```python
from ddigraph import iter_graph


def graph(engine):
    """Return the key and label of each node that an engine reads."""
    chunks = iter_graph("tests/fixtures/lfs_codebook.xml", engine=engine)
    return [(node.key, node.label) for chunk in chunks for node in chunk.nodes]


print("auto gives the lxml graph:", graph("auto") == graph("lxml"))

# La règle que suit auto : le plus gros fichier que chaque saveur confie à rust
peak = {"codebook": 64, "lifecycle": 16, "cdi": 8}
for limit_mb in (256, 1024):
    sizes = ", ".join(f"{flavor} {limit_mb // factor} MB" for flavor, factor in peak.items())
    print(f"--memory-limit {limit_mb}: rust reads up to {sizes}")
```

Résultat attendu :

<!-- output -->

```text
auto gives the lxml graph: True
--memory-limit 256: rust reads up to codebook 4 MB, lifecycle 16 MB, cdi 32 MB
--memory-limit 1024: rust reads up to codebook 16 MB, lifecycle 64 MB, cdi 128 MB
```

Le moteur compilé est-il installé sur votre machine ? Demandez-le par son
nom. S'il est là, il donne le même aperçu que lxml. Sinon, la commande
s'arrête avec un message qui dit comment le construire. La dernière ligne
dépend de votre installation, d'où le `...` dans le résultat ci-dessous :

<!-- runnable -->

```bash
ddigraph preview tests/fixtures/lfs_codebook.xml --engine lxml > lxml.txt
if ddigraph preview tests/fixtures/lfs_codebook.xml --engine rust > rust.txt 2> error.txt; then
  cmp -s lxml.txt rust.txt && echo "rust engine: installed, same preview as lxml"
else
  echo "rust engine: not installed, $(grep -o 'pip install --force-reinstall ./rust' error.txt)"
fi
```

Résultat attendu :

<!-- output -->

```text
rust engine: ...
```

La page [Le moteur Rust](../advanced/rust-engine.md) décrit les rares cas où
les deux moteurs diffèrent, et comment construire le moteur vous-même.

## 7. Les gros fichiers arrivent par blocs

`iter_graph` ne vous remet jamais tout le graphe d'un coup. Il produit des
**blocs** (*chunks*) : des listes d'au plus `chunk_size` nœuds, ou
`chunk_size` relations. Un chargement écrit chaque bloc en une transaction.
Votre propre code peut traiter chaque bloc puis l'oublier : sa mémoire
reste petite.

Un fichier plus gros se fabrique facilement à partir de l'enquête.
Certaines archives publient un **fichier harmonisé** : un seul fichier de
données qui contient les mêmes variables pour de nombreux trimestres,
chacune sous son propre nom, comme `SEX_1996Q1`. Construisez le Codebook
d'un tel fichier. Il contient les 7 variables de l'enquête pour chaque
trimestre de 1996 à 2025 : 840 variables, chacune avec sa question, son
concept et sa liste de codes complète. Lisez-le ensuite par blocs :

<!-- runnable -->

```python
import re
from pathlib import Path

from ddigraph import iter_graph

# Les 7 variables de l'enquête, avec leurs questions, concepts et listes de codes
text = Path("tests/fixtures/lfs_codebook.xml").read_text(encoding="utf-8")
start = text.index("<dataDscr>") + len("<dataDscr>")
variables = text[start : text.index("</dataDscr>")]

# Une copie par trimestre : V1 devient V1_1996Q1, SEX devient SEX_1996Q1, etc.
quarters = [f"{year}Q{n}" for year in range(1996, 2026) for n in range(1, 5)]
copies = "".join(re.sub(r'(ID|name)="([^"]+)"', rf'\1="\2_{q}"', variables) for q in quarters)
head = (
    '<codeBook xmlns="ddi:codebook:2_6"><stdyDscr><citation><titlStmt>'
    "<titl>Labour Force Survey, harmonised file 1996 to 2025</titl>"
    "</titlStmt></citation></stdyDscr>"
    '<fileDscr ID="F1"><fileTxt><fileName>lfs_1996_2025.csv</fileName></fileTxt></fileDscr>'
)
# newline="\n" écrit les mêmes octets sous Windows : la taille est la même
Path("big.xml").write_text(
    f"{head}<dataDscr>{copies}</dataDscr></codeBook>", encoding="utf-8", newline="\n"
)
print(f"big.xml: {Path('big.xml').stat().st_size:,} bytes")

chunks = nodes = relationships = largest = 0
for chunk in iter_graph("big.xml", chunk_size=500, memory_limit=16 * 2**20):
    chunks += 1
    nodes += len(chunk.nodes)
    relationships += len(chunk.relationships)
    largest = max(largest, len(chunk.nodes), len(chunk.relationships))

print("Chunks:", chunks, "- largest:", largest, "items")
print("Nodes:", nodes, "- relationships:", relationships)
```

Résultat attendu :

<!-- output -->

```text
big.xml: 484,238 bytes
Chunks: 22 - largest: 500 items
Nodes: 6487 - relationships: 4922
```

Deux réglages façonnent le flux :

- `chunk_size` (`--chunk-size`, 200 par défaut) plafonne chaque bloc. Il
  change le nombre de transactions, jamais le graphe.
- `memory_limit` (`--memory-limit` en Mo, 256 par défaut, au moins 16)
  plafonne la mémoire que ddigraph utilise pour trier ce qu'il lit.
  Au-delà, le tri déborde dans des fichiers temporaires.

Un point surprend souvent : **le premier bloc n'arrive qu'une fois tout le
fichier lu**. ddigraph doit voir chaque élément avant de pouvoir fixer
chaque clé et chaque référence. Un gros fichier marque donc une pause au
début, puis défile vite.

La même chose en ligne de commande, en essai à blanc :

<!-- runnable -->

```bash
python - <<'EOF'
import re
from pathlib import Path

text = Path("tests/fixtures/lfs_codebook.xml").read_text(encoding="utf-8")
start = text.index("<dataDscr>") + len("<dataDscr>")
variables = text[start : text.index("</dataDscr>")]
quarters = [f"{year}Q{n}" for year in range(1996, 2026) for n in range(1, 5)]
copies = "".join(re.sub(r'(ID|name)="([^"]+)"', rf'\1="\2_{q}"', variables) for q in quarters)
head = (
    '<codeBook xmlns="ddi:codebook:2_6"><stdyDscr><citation><titlStmt>'
    "<titl>Labour Force Survey, harmonised file 1996 to 2025</titl>"
    "</titlStmt></citation></stdyDscr>"
    '<fileDscr ID="F1"><fileTxt><fileName>lfs_1996_2025.csv</fileName></fileTxt></fileDscr>'
)
Path("big.xml").write_text(f"{head}<dataDscr>{copies}</dataDscr></codeBook>", encoding="utf-8")
EOF
ddigraph load big.xml --dry-run --chunk-size 500 --memory-limit 16 2> /dev/null | tail -n 1
```

Résultat attendu :

<!-- output -->

```text
Ingestion complete: dataset_id=big, nodes_written=6487, relationships_written=4922, stubs=0, references=4920, resolved=4920, unresolved=0, conflicts=0
```

[Les gros fichiers](../advanced/bulk-import.md#gros-fichiers) donne les mesures
et les fichiers temporaires, et [le réglage des performances](../advanced/tuning.md)
les autres réglages.

---

## Exercices

!!! example "Mise en situation"
    Votre équipe reçoit des fichiers DDI de trois partenaires. L'un modifie
    ses fichiers à la main, un autre envoie de très gros exports, et le
    troisième est nouveau pour vous. Vous préparez l'étape de lecture pour
    que chaque fichier soit lu sans risque, et que personne ne soit surpris
    par ce qu'elle fait.

**Exercice 1 (O1).** L'équipe d'enquête modifie son fichier DDI-L à la
main. Dans une copie de `tests/fixtures/lfs_lifecycle.xml`, la question
HOURS commence maintenant par `How many paid & unpaid hours a week`, avec
un `&` nu. Faites cette copie. Lisez-la en mode tolérant et affichez le
texte de la question HOURS (identifiant DDI `q-hours`). Lisez-la ensuite
en mode strict et affichez l'erreur. Enfin, corrigez la copie en écrivant
`&amp;`, et montrez qu'une lecture stricte donne maintenant le texte de la
question avec son `&`.

Résultat attendu :

```text
Recovered: 'How many paid  unpaid hours a week do you usually work in your main job?'
Strict: xmlParseEntityRef: no name, line 161, column 75
Fixed: 'How many paid & unpaid hours a week do you usually work in your main job?'
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    from pathlib import Path

    from lxml import etree

    from ddigraph import iter_graph
    from ddigraph.ir.model import Text


    def question(path, **options):
        """Return the text of the HOURS question that ddigraph reads from a DDI-L file."""
        for chunk in iter_graph(path, **options):
            for node in chunk.nodes:
                if node.properties.get("ddi_id") == "q-hours":
                    text = node.properties["question_text"]
                    return text.value if isinstance(text, Text) else text


    text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
    old = "How many hours a week"
    Path("hand-edited.xml").write_text(
        text.replace(old, "How many paid & unpaid hours a week"), encoding="utf-8"
    )
    print("Recovered:", repr(question("hand-edited.xml")))
    try:
        question("hand-edited.xml", recover=False)
    except etree.XMLSyntaxError as error:
        print("Strict:", error.msg)

    Path("fixed.xml").write_text(
        text.replace(old, "How many paid &amp; unpaid hours a week"), encoding="utf-8"
    )
    print("Fixed:", repr(question("fixed.xml", recover=False)))
    ```

    <!-- output -->

    ```text
    Recovered: 'How many paid  unpaid hours a week do you usually work in your main job?'
    Strict: xmlParseEntityRef: no name, line 161, column 75
    Fixed: 'How many paid & unpaid hours a week do you usually work in your main job?'
    ```

    La lecture tolérante perd le `&` sans s'arrêter. La lecture stricte
    donne la ligne : vous pouvez corriger le fichier à la source, là où la
    correction doit se faire.

**Exercice 2 (O2).** L'outil d'export d'un partenaire enveloppe son
contenu dans de nombreux niveaux d'éléments. Simulez ce fichier : faites une
copie du fichier DDI-CDI de l'enquête, `tests/fixtures/lfs_cdi.xml`, avec
260 éléments `<extra>` imbriqués juste après la balise ouvrante de sa
racine, `<Wrapper>`. Lisez-la avec `iter_graph`, et affichez le type de
l'erreur.
Lisez-la ensuite avec `huge_tree=True` et affichez le nombre de nœuds.
Mettriez-vous `DDIGRAPH_XML_HUGE_TREE=true` sur un service web qui reçoit
des téléversements ?

Résultat attendu :

```text
Refused: XMLLimitError
With huge_tree: 91 nodes
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    from pathlib import Path

    from ddigraph import iter_graph

    text = Path("tests/fixtures/lfs_cdi.xml").read_text(encoding="utf-8")
    root = '<Wrapper xmlns="http://ddialliance.org/Specification/DDI-CDI/1.0/XMLSchema/">'
    deep = "<extra>" * 260 + "</extra>" * 260
    Path("deep-cdi.xml").write_text(text.replace(root, root + deep), encoding="utf-8")

    try:
        list(iter_graph("deep-cdi.xml"))
    except ValueError as error:
        print("Refused:", type(error).__name__)
    nodes = sum(len(chunk.nodes) for chunk in iter_graph("deep-cdi.xml", huge_tree=True))
    print("With huge_tree:", nodes, "nodes")
    ```

    <!-- output -->

    ```text
    Refused: XMLLimitError
    With huge_tree: 91 nodes
    ```

    Non. Sur un service qui reçoit des téléversements, le prochain fichier
    profond peut venir d'un attaquant. Levez la limite pour un seul fichier
    de confiance, dans une seule commande, avec `DDIGRAPH_XML_HUGE_TREE=true`
    ou `--tune xml_huge_tree=true`, et laissez-la partout ailleurs.

**Exercice 3 (O3).** Un nouveau partenaire envoie un fichier DDI-L.
Vérifiez deux attaques sur une copie de `tests/fixtures/lfs_lifecycle.xml`.
D'abord, ajoutez une entité externe qui nomme `file:///etc/passwd` et
utilisez-la comme texte de la question SEX (identifiant DDI `q-sex`) :
affichez le texte que lit ddigraph. Ensuite, ajoutez une bombe d'entités,
utilisez-la dans l'attribut `xml:lang` du texte de cette question, et
montrez que `huge_tree` ne la laisse pas passer.

Résultat attendu :

```text
Question text: None
Bomb refused, even with huge_tree: True
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    from pathlib import Path

    from ddigraph import iter_graph
    from ddigraph.utils.parsing import XMLLimitError

    text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
    body = text.split("\n", 1)[1]  # le fichier sans sa déclaration XML

    leak = '<!DOCTYPE FragmentInstance [<!ENTITY secret SYSTEM "file:///etc/passwd">]>\n'
    leak += body.replace("What is your sex?", "&secret;")
    Path("leak.xml").write_text(leak, encoding="utf-8")
    for chunk in iter_graph("leak.xml"):
        for node in chunk.nodes:
            if node.properties.get("ddi_id") == "q-sex":
                print("Question text:", node.properties.get("question_text"))

    entities = ['<!ENTITY e0 "ha">']
    for n in range(1, 10):
        ten_copies = f"&e{n - 1};" * 10
        entities.append(f'<!ENTITY e{n} "{ten_copies}">')
    bomb = "<!DOCTYPE FragmentInstance [" + "".join(entities) + "]>\n"
    bomb += body.replace('"en">What is your sex?', '"&e9;">What is your sex?')
    Path("bomb.xml").write_text(bomb, encoding="utf-8")
    try:
        list(iter_graph("bomb.xml", huge_tree=True))
    except XMLLimitError:
        print("Bomb refused, even with huge_tree: True")
    ```

    <!-- output -->

    ```text
    Question text: None
    Bomb refused, even with huge_tree: True
    ```

    L'entité externe n'est jamais lue : la question n'a donc aucun texte. La
    bombe est refusée quel que soit le réglage, car aucun fichier de
    confiance n'en a besoin.

**Exercice 4 (O4, O5).** Un registre garde chaque version des métadonnées
DDI-CDI de l'enquête : une version par trimestre des dix dernières années,
40 en tout. Il les exporte dans un seul fichier. Construisez ce fichier à
partir de `tests/fixtures/lfs_cdi.xml` : copiez 40 fois tout ce que
contient l'élément racine, et donnez aux objets de la copie numéro n la
version n. Lisez le fichier par blocs de 300, et affichez sa taille, le
nombre de blocs et le nombre de nœuds. Déterminez ensuite le moteur que
choisirait `auto` pour ce fichier, avec la limite de mémoire par défaut et
avec `--memory-limit 16`, si le moteur compilé est installé.

Résultat attendu :

```text
Size: 2.7 MB
Chunks: 25 - nodes: 3601
Default limit: rust
--memory-limit 16: lxml
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    from pathlib import Path

    from ddigraph import iter_graph

    text = Path("tests/fixtures/lfs_cdi.xml").read_text(encoding="utf-8")
    start, end = text.index("<Organization>"), text.index("</Wrapper>")
    version_1 = "<versionIdentifier>1</versionIdentifier>"
    versions = "".join(
        text[start:end].replace(version_1, f"<versionIdentifier>{n}</versionIdentifier>")
        for n in range(1, 41)
    )
    # newline="\n" écrit les mêmes octets sous Windows : la taille est la même
    Path("all-versions.xml").write_text(
        text[:start] + versions + text[end:], encoding="utf-8", newline="\n"
    )

    size = Path("all-versions.xml").stat().st_size
    print(f"Size: {size / 2**20:.1f} MB")
    chunks = nodes = 0
    for chunk in iter_graph("all-versions.xml", chunk_size=300):
        chunks += 1
        nodes += len(chunk.nodes)
    print("Chunks:", chunks, "- nodes:", nodes)

    # Un fichier DDI-CDI compte pour 8 fois sa taille face à la limite de mémoire
    for name, limit_mb in (("Default limit", 256), ("--memory-limit 16", 16)):
        print(f"{name}:", "rust" if size * 8 <= limit_mb * 2**20 else "lxml")
    ```

    <!-- output -->

    ```text
    Size: 2.7 MB
    Chunks: 25 - nodes: 3601
    Default limit: rust
    --memory-limit 16: lxml
    ```

    Chaque version est un nouvel objet pour ddigraph, car la version fait
    partie de son identité : 40 copies de 90 objets, plus le nœud Dataset.
    Pour le moteur rust, le fichier compte pour environ 22 Mo. Cela tient
    largement dans 256 Mo, mais pas dans 16 Mo : là, `auto` le lirait avec
    lxml. Dans les deux cas, vous obtenez le même graphe : seuls la vitesse
    et la mémoire changent.

---

## Quiz

???+ question "Question 1 (O1) : Un chargement tolérant d'un fichier modifié à la main se termine sans erreur. Que savez-vous de son graphe ?"
    **A.** C'est le graphe que voulait l'auteur : libxml2 a corrigé les erreurs.

    **B.** Il peut différer de ce que voulait l'auteur là où étaient les erreurs, et seul le journal le dit.

    **C.** Il est vide après la première erreur.

    **D.** Il ne contient aucun nœud d'un fragment qui avait une erreur.

    ??? success "Réponse"
        **B.** Le mode tolérant passe une erreur en devinant, comme l'a
        montré le `&` perdu dans `Highest level of education  training`.
        A est tentante : le chargement aboutit, il a donc l'air corrigé,
        mais libxml2 ne peut pas savoir ce que voulait l'auteur. Lisez les avertissements
        `Recovered DDI XML parse error`, ou chargez avec `--strict-parsing`.

???+ question "Question 2 (O2) : Un fichier de votre propre équipe d'enquête échoue avec une XMLLimitError de profondeur. Que faites-vous ?"
    **A.** Vous mettez `DDIGRAPH_XML_HUGE_TREE=true` dans l'environnement du serveur, pour que cela n'arrive plus.

    **B.** Vous le chargez avec `--engine rust`, qui n'a pas de limites.

    **C.** Vous faites confiance au fichier : vous levez la limite pour ce seul chargement avec `--tune xml_huge_tree=true`.

    **D.** Vous supprimez des éléments jusqu'à ce que le fichier soit assez peu profond.

    ??? success "Réponse"
        **C.** La limite protège contre les fichiers hostiles, et celui-ci
        est le vôtre. A fonctionne, mais expose chaque téléversement
        suivant à une bombe de profondeur. B est faux : le moteur rust a les
        mêmes limites et lève la même `XMLLimitError`. D jette du vrai
        contenu.

???+ question "Question 3 (O3) : Pourquoi huge_tree ne laisse-t-il pas passer une bombe d'entités ?"
    **A.** Parce que la bombe est une erreur de syntaxe.

    **B.** Parce qu'aucun fichier de confiance n'a besoin d'entités qui se développent en millions de fois la taille du fichier : ddigraph la refuse quel que soit le réglage.

    **C.** Parce que `huge_tree` ne s'applique qu'au moteur rust.

    **D.** Il la laisse passer : avec `huge_tree`, la bombe est lue lentement.

    ??? success "Réponse"
        **B.** Une bombe est du XML bien formé : A est donc faux. Son danger
        est le développement lui-même. `huge_tree` existe pour les gros
        fichiers honnêtes, et un fichier honnête n'a jamais besoin de ce
        développement : la limite reste donc en place.

???+ question "Question 4 (O4) : Le moteur compilé est installé. Quel moteur choisit auto pour un Codebook de 10 Mo, avec la limite de mémoire par défaut ?"
    **A.** rust, parce qu'il est installé et plus rapide.

    **B.** lxml, parce que 10 Mo fois 64 font 640 Mo, au-delà de la limite de 256 Mo.

    **C.** rust, parce que les fichiers Codebook sont petits.

    **D.** lxml, parce que `auto` choisit toujours lxml pour Codebook.

    ??? success "Réponse"
        **B.** `auto` compare le pic de mémoire du moteur, la taille du
        fichier fois 64 pour Codebook, à la limite. A est tentante :
        installé et plus rapide sont vrais tous les deux, mais le pic ne
        tient pas. Avec `--memory-limit 1024`, `auto` choisirait rust.

???+ question "Question 5 (O5) : Vous lisez un fichier de 2 Go avec chunk_size=500. Quand votre code reçoit-il le premier bloc ?"
    **A.** Dès que ddigraph a lu 500 éléments.

    **B.** Une fois que ddigraph a lu tout le fichier.

    **C.** Après 500 Mo.

    **D.** Jamais : un fichier de 2 Go dépasse la limite de mémoire.

    ??? success "Réponse"
        **B.** ddigraph doit voir chaque élément avant de pouvoir fixer
        chaque clé et chaque référence : il lit donc d'abord tout le
        fichier, en triant dans la limite de mémoire. A est l'image tentante
        de la lecture en flux, mais elle donnerait des relations vers des
        nœuds encore inconnus. D est faux : au-delà de la limite, le tri
        utilise des fichiers temporaires.

???+ question "Question 6 (O1, O4) : Vous chargez un fichier qui contient un & nu, avec --engine rust. Que se passe-t-il ?"
    **A.** Le moteur rust est tolérant, comme lxml.

    **B.** Le chargement s'arrête : le moteur rust ne lit que du XML bien formé.

    **C.** Le moteur rust passe le fichier à lxml.

    **D.** Le `&` est gardé tel quel.

    ??? success "Réponse"
        **B.** Le moteur rust n'est jamais tolérant, quoi que dise
        `recover`. C est ce que fait `auto`, pas `rust` : seul `auto` se
        rabat sur lxml pour un fichier que le moteur refuse.

---

## Vérifiez vos acquis

- [ ] Je sais lire un fichier mal formé en mode tolérant et en mode strict, et dire ce que chaque mode me coûte. (O1)
- [ ] Je sais reconnaître une `XMLLimitError`, expliquer sa limite, et lever les limites avec `huge_tree` seulement pour un fichier de confiance. (O2)
- [ ] Je sais montrer que ddigraph refuse une bombe d'entités et ne lit jamais une entité externe. (O3)
- [ ] Je sais choisir un moteur avec `--engine`, et prévoir celui que choisit `auto`. (O4)
- [ ] Je sais lire un gros fichier par blocs avec `chunk_size` et `memory_limit`, et dire quand arrive le premier bloc. (O5)

---

Suivant : [Module 14 : Ancrer un modèle de langage dans le graphe](module-14-grounding-a-model.md)
