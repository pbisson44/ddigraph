---
description: >-
  Le moteur Rust : ddigraph-core lit les fichiers DDI XML plusieurs fois plus vite que
  lxml et donne le même graphe. ddigraph le choisit pour chaque fichier où il convient.
---

# Le moteur Rust

ddigraph lit un fichier DDI XML avec lxml, en Python. Le moteur Rust est une deuxième
façon de le lire. Il donne le même graphe : les mêmes nœuds et les mêmes relations, dans
le même ordre, avec les mêmes décomptes de références et de conflits.

Le moteur vit dans son propre paquet, `ddigraph-core`, que ddigraph installe avec lui.
Par défaut, ddigraph choisit le moteur pour chaque fichier, comme le dit
[Quel moteur lit un fichier](#quel-moteur-lit-un-fichier). lxml reste la référence à
laquelle le moteur est comparé.

## L'installer

`pip install ddigraph` installe aussi `ddigraph-core`, à la même version. Là où une roue
toute prête convient à votre système, pip la prend, et rien n'est compilé :

- Linux (x86_64 et aarch64), macOS (Intel et Apple silicon) et Windows (x64) ;
- une roue pour Python 3.12 à 3.14, et une autre pour Python 3.15, avec ou sans le
  GIL.

Partout ailleurs, pip prend un remplaçant du même nom, sans moteur. ddigraph lit alors
chaque fichier avec lxml, comme il l'a toujours fait.

Le moteur lui-même tourne sans le GIL. Mais ddigraph ne s'installe pas encore sur un
Python sans GIL, car l'une de ses dépendances, orjson, ne s'y construit pas. Et lxml 6.1
réactive le GIL quand on l'importe.

Pour construire le moteur vous-même depuis un clone de ddigraph, il faut une chaîne
d'outils Rust, que [rustup](https://rustup.rs/) installe :

```bash
pip install --force-reinstall ./rust
```

## Quel moteur lit un fichier

Le réglage `engine` prend l'une de trois valeurs :

- **`auto`**, le défaut, lit un fichier avec le moteur Rust quand deux conditions
  tiennent. Le moteur doit être installé, et son pic de mémoire pour le fichier doit
  tenir dans la limite de mémoire (`--memory-limit`, `DDIGRAPH_MEMORY_LIMIT_MB`).
  Sinon, il lit le fichier avec lxml.
- **`rust`** lit toujours avec le moteur Rust. Sans lui, ddigraph s'arrête avant de lire
  le fichier, avec un message qui dit comment le construire.
- **`lxml`** lit toujours avec lxml.

Avec `auto`, lxml lit aussi tout fichier que le moteur Rust refuse, par exemple un
fichier qui n'est pas du XML bien formé. Un fichier qui dépasse une limite de sûreté fait
seul exception : lxml s'arrête à la même limite, et cette erreur reste. `auto` donne donc
le graphe que donne lxml, hormis les cas rares que liste la section
[En quoi il diffère de lxml](#en-quoi-il-differe-de-lxml).

Le pic de mémoire compte comme la taille du fichier fois 64 pour Codebook, 16 pour DDI-L
et 8 pour DDI-CDI : environ 1,5 fois ce que le banc d'essai a mesuré. Avec la limite par
défaut de 256 Mo, `auto` prend le moteur pour un fichier Codebook jusqu'à 4 Mo, un
fichier DDI-L jusqu'à 16 Mo et un fichier DDI-CDI jusqu'à 32 Mo. `store add` et un
chargement par le magasin donnent la moitié de la limite à la lecture. Relevez la limite
pour prendre le moteur sur de plus gros fichiers.

## L'utiliser

Passez `--engine` à `load`, `export`, `preview` ou `store add` :

```bash
ddigraph load study.xml --engine rust
ddigraph export study.xml -o study.ttl --engine lxml
```

Ou réglez-le une fois, pour ces quatre commandes et pour l'API HTTP :

```bash
export DDIGRAPH_ENGINE=rust
```

En Python, passez `engine` à `ddigraph.ir.parse`, `ddigraph.iter_graph`,
`ddigraph.export` ou `ddigraph.preview`. `ddigraph.load` le lit dans ses réglages :

```python
import ddigraph
from ddigraph import ir
from ddigraph.config import Settings

chunks = ir.parse("study.xml", engine="rust")
result = ddigraph.load("study.xml", dry_run=True, settings=Settings(engine="rust"))
```

Pour lire des fichiers auxquels vous ne vous fiez pas, voyez
[Le bac à sable](sandbox.md).

## Ce qu'il lit

Le moteur lit toutes les variantes que lit ddigraph :

- DDI Codebook 2.x (`codebook`) ;
- DDI-CDI 1.0 (`cdi`) et DDI-CDI 1.1, expérimental (`cdi11`) ;
- DDI-Lifecycle 3.1 à 3.3, dans un fichier FragmentInstance (`lifecycle`) ;
- DDI-Lifecycle 4.0, expérimental, dans un fichier ItemContainer (`lifecycle4`).

`ddigraph_core.UnsupportedFlavorError`, une `ValueError`, signale un nom de variante que
le moteur ne connaît pas. `ddigraph.ir.parse` refuse un tel nom avant d'appeler le
moteur.

## Vitesse

Le moteur Rust lit un fichier de 5 à 7,5 fois plus vite que le moteur lxml, démarrage
du processus compris. Il garde toute l'analyse en mémoire, en revanche, et il lui en faut
donc plus : environ 1,1 Go pour un fichier de 400 000 éléments, quand lxml reste près de
80 Mo. C'est de 5,6 à 43 fois la taille du fichier, selon la variante. [Import en masse
et gros fichiers](bulk-import.md#le-moteur-rust) donne les chiffres.

## En quoi il diffère de lxml

Il diffère de trois façons principales. Quelques cas rares, nommés plus bas,
diffèrent aussi.

- **Il ne lit que du XML bien formé.** lxml peut passer outre certaines erreurs de
  syntaxe, comme un `&` seul dans un texte, sauf si vous demandez l'analyse stricte. Le
  moteur Rust s'arrête toujours à la première, avec une `ValueError` qui donne sa ligne
  et sa colonne. La liste plus bas dit ce que cela couvre encore.
- **Il garde tout le fichier en mémoire.** Il accepte `--memory-limit`
  (`DDIGRAPH_MEMORY_LIMIT_MB`) et ne l'applique pas. Pour un fichier plus gros que votre
  mémoire, utilisez le moteur lxml, qui trie au-delà de la limite dans des fichiers
  temporaires.
- **Il lit moins d'encodages.** Il lit UTF-8, UTF-16, US-ASCII, ISO-8859-1 à
  ISO-8859-16, windows-874, windows-1250 à windows-1254, windows-1256, windows-1257,
  KOI8-R et IBM866. Il les connaît sous les noms que libxml2 leur connaît, comme
  `latin2` ou `IBM819`. Un fichier dans un autre encodage, comme UTF-32, Shift_JIS ou
  windows-1255, lève une `ValueError` qui dit `Unsupported encoding`. Utilisez le moteur
  lxml pour ce fichier.

Comme il ne lit que du XML bien formé, le moteur s'arrête aussi à ce que lxml lit sans
l'analyse stricte :

- un deux-points dans la cible d'une instruction de traitement, ou dans le nom d'une
  entité ;
- un nom d'espace de noms qui n'est pas un URI, par exemple avec une espace ;
- une entité dont le texte n'est pas bien formé là où le fichier l'emploie. Son texte ne
  peut contenir ni une référence de caractère qui ne désigne aucun caractère, ni un `&`
  seul. Dans le texte d'un élément, il ne peut contenir `]]>`.

Il garde les mêmes limites de sécurité que le moteur lxml. Il ne télécharge jamais de
DTD et ne lit jamais d'entité externe. Il refuse une entité dont le texte contient du
balisage. Un texte, une profondeur ou un nom au-delà de sa limite lève la même
`XMLLimitError`, et `huge_tree` (`DDIGRAPH_XML_HUGE_TREE`) relève les mêmes limites.
Une bombe d'entités la lève aussi, où qu'elle soit dans le fichier, tout comme un
morceau de balisage qui remplit le tampon de 10 Mo de libxml2, la bibliothèque sous
lxml. lxml remplit ce tampon 32 Ko à la fois, et le moteur le suit : un morceau d'un peu
moins de 10 Mo peut déjà remplir le tampon.

libxml2 vérifie son tampon une fois qu'il a analysé les 32 Ko entiers qu'il a reçus.
Le moteur lit donc d'abord les éléments de ces 32 Ko, comme lxml : une erreur dans l'un
d'eux passe avant la limite du tampon.

Certaines limites n'arrêtent rien sur le coup. libxml2 les note, abandonne ce qui
dépasse la limite et poursuit sa lecture. Ce sont un nom de plus de 50 000 octets dans
un attribut, une référence d'entité ou une instruction de traitement, une section
CDATA de plus de 10 Mo, le texte d'une entité ou la valeur par défaut d'un attribut de
plus de 10 Mo, et des entités imbriquées trop profondément dans la valeur d'un
attribut. lxml lève la première plus tard : à sa vérification suivante des 32 Ko qu'il
a lus, à la fin du fichier, ou à la place d'une limite plus tardive. Le moteur la lève
au même moment.

libxml2 garde telle quelle une valeur d'attribut de plus de 10 Mo, sauf s'il doit la
modifier, par exemple pour développer une référence. lxml la refuse au premier
événement de son élément que le lecteur demande, et le moteur aussi, avec la même ligne.

lxml cherche aussi ces limites en avance. De temps en temps, il vérifie si les 32 Ko
qu'il a lus atteignent une limite. Ainsi, quand une limite suit de près une autre
erreur, lxml peut lever la limite d'abord. Le moteur regarde en avance aux mêmes points,
et lève donc la même erreur. Il y a une exception. Avec l'analyse stricte
(`--strict-parsing`), lxml saute la vérification à la racine d'un fichier DDI-L : il
peut alors lever l'autre erreur d'abord. Le moteur vérifie toujours comme lxml le fait
par défaut.

Les lignes qu'il donne sont aussi celles de lxml. lxml garde une ligne sur 16 bits :
au-delà de la ligne 65 535, il prend la ligne d'un nœud voisin, et le moteur fait de
même. Il transmet aussi le texte par parties, comme libxml2 le fait à la fin de chaque
bloc de 32 Ko : une ligne trouvée dans un texte est donc la même. Au-delà de la ligne
65 535, ces cas rares diffèrent :

- la ligne dans l'erreur d'un élément de premier niveau vide, comme un
  `TopLevelReference` vide ;
- la ligne d'un item qui contient un `Fragment` imbriqué, quand aucun texte ne précède
  le premier enfant de l'item. lxml peut la prendre d'un nœud après ce `Fragment` ;
- la ligne dans l'erreur d'une valeur d'attribut de plus de 10 Mo, quand lxml la prend
  d'un nœud que le moteur ne garde pas. C'est un élément DDI-L de premier niveau vide,
  un objet DDI-CDI vide, un conteneur DDI-CDI (`Wrapper` ou `DDICDIModels`), ou une
  racine DDI-L qui commence au-delà de cette ligne.

Six autres cas rares diffèrent :

- un nom d'attribut de plus de 50 000 octets. libxml2 abandonne l'attribut et répare la
  suite de la balise ouvrante, ce qui peut changer ce qui suit ;
- un commentaire de plus de 10 Mo dans un élément. lxml peut en lire la fin comme du
  texte, puis nommer la limite d'un texte ;
- une instruction de traitement de près de 10 Mo ou plus au tout début du fichier.
  libxml2 peut l'abandonner juste avant la limite de son tampon, et lxml lit alors le
  fichier comme vide ;
- une déclaration d'espace de noms à laquelle la DTD donne un type autre que CDATA,
  quand sa valeur renvoie à une entité dont le texte a des espaces. libxml2 supprime ou
  fusionne ces espaces, et le moteur non ;
- une limite atteinte dans le texte d'une entité à laquelle renvoie le texte d'un
  élément. C'est une bombe d'entités, des entités imbriquées trop profondément, ou une
  entité qui renvoie à elle-même. Les deux moteurs lèvent une `XMLLimitError` pour la
  même limite. Mais lxml donne une ligne du texte de l'entité, et le moteur la ligne de
  la référence ;
- un fichier bien formé dans lequel libxml2 note 100 erreurs et poursuit, comme un
  `xml:id` employé deux fois. lxml s'arrête alors avec une `XMLLimitError`, et le
  moteur lit le fichier.

## Le comparer à lxml

`ddigraph.conform` lit chaque fichier avec les deux moteurs et liste chaque différence :

```bash
python -m ddigraph.conform run --corpus tests/fixtures --engine rust
python -m ddigraph.conform run --corpus my-files --engine rust --generated 300
```

Il lit chaque fichier dans chaque mode de `--resolve`, à un nœud par lot et à la taille
de lot par défaut. lxml le lit comme il le fait par défaut. Les deux moteurs doivent
donner le même graphe, les mêmes lots dans le même ordre et le même rapport. Là où lxml
lève une erreur, le moteur doit en lever une du même type, avec le même message.
`--generated N` ajoute N documents générés.

La commande affiche une ligne par fichier, puis un total. Elle liste aussi deux sortes de
fichiers qu'elle met de côté :

- **Not checked** (non vérifié) : un fichier d'une variante que le `ddigraph-core`
  installé ne lit pas, comme une version plus ancienne.
- **Skipped** (ignoré) : un fichier dont la variante DDI ne peut être reconnue, qu'aucun
  des deux moteurs ne lit. Aussi un fichier qui n'est pas du XML bien formé : lxml ne le
  lit qu'en récupérant, et le moteur le refuse. Un fichier que le moteur lit est comparé,
  même si une lecture stricte de lxml s'y arrête, comme sur un `xml:id` employé deux
  fois.

Elle sort avec 1 dès qu'elle trouve une différence, avec 2 quand elle ne peut pas
démarrer (sans ddigraph-core, par exemple), et avec 0 sinon.

## Valider dans la même passe (expérimental)

Le moteur Rust peut aussi vérifier un fichier contre son XSD pendant qu'il
le lit. Il fait de chaque modèle de contenu du XSD un automate, et vérifie
chaque élément à mesure qu'il arrive. Il garde un état par élément ouvert,
et les ID déjà vus, car un ID doit être unique. L'état de la vérification
croît donc avec la profondeur du fichier, pas avec sa taille. Le moteur
garde tout de même le fichier entier en mémoire pendant qu'il le lit, comme
une analyse.

C'est expérimental. `XMLSchema` de lxml reste le moteur par défaut et la
référence. Chaque fois que le moteur ne peut pas trancher, lxml tranche.

### Le demander

```bash
ddigraph validate survey.xml --engine rust
```

En Python, passez `engine="rust"` :

```python
from ddigraph.validation import validate

result = validate("survey.xml", engine="rust")
print(result.valid, result.engine, result.unsupported)
```

`result.engine` dit quel moteur a tranché. Quand le moteur Rust n'a pas pu,
`result.unsupported` dit pourquoi, et lxml a vérifié le fichier. Le moteur
Rust s'arrête au premier problème : `result.issues` ne contient donc que
celui-là. `DDIGRAPH_ENGINE` ne choisit pas le moteur ici : seuls
`--engine` et `engine=` le font.

Pour lire le graphe d'un fichier et le vérifier en une passe, appelez le
moteur lui-même avec `validate=True`. Un troisième élément, le verdict,
suit alors les fragments et le rapport. Les fragments sont ceux que le
moteur donne sans cette option :

```python
import ddigraph_core

chunks, report, verdict = ddigraph_core.parse(
    "survey.xml",
    "cdi",
    dataset_id="survey",
    dataset_name=None,
    chunk_size=1000,
    resolve="exact",
    huge_tree=False,
    memory_limit=256 * 2**20,
    validate=True,
)
status, line, message = verdict  # "valid", "invalid" ou "unsupported"
```

`ddigraph_core.validate(path, flavor)` donne le même verdict, sans le
graphe.

### Ce qu'il vérifie

Il vérifie DDI-Codebook 2.6, DDI-Lifecycle 3.1 à 3.3 et DDI-CDI 1.0. Il lit
les modèles de contenu que [le métamodèle](../reference/metamodel.md)
enregistre, jamais les XSD. Les XSD de DDI-L 3.1 et 3.2 que ddigraph livre
sont ceux de 3.3, à la version près dans leurs espaces de noms. Le moteur
les lit donc avec les tables de 3.3. Il vérifie :

- l'ordre et le nombre des éléments enfants : séquences, choix, groupes de
  substitution et jokers. Un nombre borné est un compteur ;
- les contenus vides, d'éléments seuls, mixtes et simples ;
- les attributs obligatoires, facultatifs et interdits, les valeurs fixes
  et les jokers d'attributs ;
- les types prédéfinis, et les facettes des types simples : énumérations,
  motifs, longueurs, bornes et chiffres, listes et unions ;
- que chaque ID ne sert qu'une fois.

Comme libxml2, il vérifie une valeur d'un type de nom, comme `ID` ou
`NMTOKEN`, avec les lettres de la quatrième édition de XML 1.0. Les motifs
`\i` et `\c` s'en servent aussi. Les noms du fichier lui-même suivent la
cinquième édition : le nom d'un élément peut contenir `ǉ`, mais pas un `ID`.

### Ce qu'il laisse à lxml

Il répond « unsupported », avec une raison, pour :

- un élément d'un schéma que le métamodèle ne lit pas, comme du XHTML dans
  un élément de texte ;
- un élément ou un type que le métamodèle ne garde pas, parce qu'un autre
  espace de noms déclare son nom en premier, comme les dispositions
  d'enregistrement des schémas ncube de DDI-L ;
- `xsi:type` et `xsi:nil`, qu'il ne suit pas ;
- `xml:id`, car libxml2 compte ces ID pendant l'analyse ;
- un fichier dont la DTD déclare des éléments, des attributs ou des
  notations, car libxml2 vérifie ces déclarations et compte les ID qu'elles
  déclarent ;
- une valeur `base64Binary`, un motif à classes Unicode et une borne sur
  une date ;
- DDI-Lifecycle 4.0 et DDI-CDI 1.1, pour lesquels il n'a pas de tables ;
- un fichier qu'il ne peut pas lire, comme un fichier dans un encodage
  qu'il ne décode pas.

Il continue après une telle partie. Une erreur qu'il trouve plus loin
compte toujours, et le verdict est alors « invalid ».

### À quel point il s'accorde

La porte (`tests/test_validate_rust_gate.py`) compare ses verdicts à ceux
de lxml sur les fichiers de test et sur 5 000 documents générés des trois
variantes. Un document DDI-L est en 3.1, 3.2 ou 3.3. La moitié des
documents porte un changement que le XSD interdit : un enfant retiré,
répété ou permuté, un élément inconnu, un attribut retiré ou non déclaré,
une valeur hors de son énumération, ou une valeur qui n'est pas de son
type.

| Mesure | Résultat |
| --- | --- |
| Documents | 5 009 (2 203 valides et 2 806 invalides pour lxml) |
| Tranchés | 4 481, chacun avec le verdict de lxml |
| Non pris en charge | 528, tous pour du contenu XHTML |
| Première erreur à la ligne de lxml | 2 798 sur 2 799 documents invalides |
| Graphe de chaque document valide | le même que celui de lxml, avec ou sans `validate` |

Quand la ligne de la première erreur diffère, la première erreur de lxml
est dans une partie que le moteur ne vérifie pas, comme du XHTML.

Au-delà de la ligne 65 535, la ligne de la première erreur peut aussi
différer. lxml garde une ligne sur 16 bits : au-delà, il prend la ligne d'un
nœud voisin, le premier enfant de l'élément ou sinon un frère. L'automate
donne la ligne de la balise ouvrante de l'élément, à la différence d'une
lecture, qui donne celle de lxml.

### Vitesse

Ces temps portent sur les fichiers du banc d'essai (`ddigraph.bench`),
tous valides, le meilleur de trois passes sur 4 processeurs. lxml compile
le XSD une fois, et ce temps n'est pas compté.

| Variante | Éléments | Taille | Analyse lxml et `XMLSchema` | Vérification Rust | Lecture Rust | Lecture et vérification Rust | Lecture lxml |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Codebook | 50 000 | 3,3 Mo | 0,08 s | 0,13 s | 0,45 s | 0,54 s | 4,21 s |
| Codebook | 400 000 | 26,9 Mo | 0,95 s | 1,21 s | 4,21 s | 5,03 s | 37,12 s |
| DDI-L | 50 000 | 13,0 Mo | 0,30 s | 0,38 s | 0,55 s | 0,78 s | 4,09 s |
| DDI-L | 400 000 | 104,6 Mo | 2,37 s | 3,17 s | 4,83 s | 6,97 s | 38,17 s |
| DDI-CDI | 50 000 | 27,5 Mo | 0,24 s | 0,57 s | 0,65 s | 0,94 s | 5,65 s |
| DDI-CDI | 400 000 | 220,9 Mo | 1,90 s | 4,81 s | 5,84 s | 8,59 s | 50,50 s |

« Vérification Rust » est `ddigraph_core.validate`, et « Lecture Rust » la
lecture du moteur sans `validate`. « Lecture lxml » est `ddigraph.ir.parse`
avec le moteur lxml. La vérification ajoute de 20 à 47 % à la lecture du
moteur Rust. lxml compile le XSD de DDI-CDI en 0,6 s, et ceux de Codebook
et de DDI-L en moins de 0,1 s.

lxml vérifie un fichier plus vite que le moteur Rust : le validateur de
libxml2 est rapide, et il ne construit pas de graphe. Le moteur gagne quand
il vous faut à la fois le graphe et le verdict. Une passe du moteur Rust
donne les deux, là où lxml doit lire le fichier pour le graphe puis le
vérifier à nouveau. Pour les deux, le moteur Rust est de 5,6 à 7,9 fois
plus rapide.

## Pour les contributeurs

Le code du moteur est dans `rust/` : le moteur dans `crates/ddigraph-core`, et son module
Python, `ddigraph_core`, dans `crates/ddigraph-core-py`. Vérifiez-le depuis ce dossier :

```bash
cargo fmt --all --check
cargo clippy --all-targets -- -D warnings
cargo test
```

`scripts/ci_local.sh` lance ces vérifications quand `cargo` est installé. La CI construit
la roue et lance la comparaison ci-dessus à chaque pull request.

Dans un clone, `uv sync` installe le remplaçant : il ne faut pas de Rust pour travailler
sur ddigraph. Pour lancer les tests avec le moteur, construisez-le par-dessus le
remplaçant. Lancez-les ensuite avec `--no-sync`, car `uv run` remettrait le remplaçant :

```bash
uv pip install --reinstall-package ddigraph-core ./rust
uv run --no-sync pytest
```

Une version publie les deux paquets à la même version : les roues, la source du moteur
et le remplaçant.
