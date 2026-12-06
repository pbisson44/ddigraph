---
description: >-
  Le bac à sable : lire des fichiers DDI auxquels vous ne vous fiez pas avec le
  moteur Rust dans WebAssembly, où il ne peut lire que les octets du fichier.
---

# Le bac à sable

Le bac à sable lit un fichier DDI avec le [moteur Rust](rust-engine.md), exécuté
comme un programme WebAssembly. Ce programme ne peut rien lire d'autre que les
octets du fichier qu'on lui donne.

## Pourquoi l'utiliser

Un fichier DDI venu d'ailleurs est une entrée à laquelle vous ne vous fiez pas.
Les deux moteurs refusent déjà les attaques connues. Ils ne lisent aucune entité
externe, ne vont rien chercher sur le réseau, et s'arrêtent à des limites de
taille, de profondeur et d'entités. Mais un bogue dans un analyseur pourrait
encore laisser un fichier forgé faire du tort.

Le bac à sable ajoute un second mur. Il exécute le moteur sous
[wasmtime](https://wasmtime.dev/), et le moteur reçoit :

- aucun fichier et aucun dossier : il reçoit les octets du fichier sur son
  entrée, et rien d'autre ;
- aucun réseau ;
- aucune variable d'environnement et aucun argument ;
- un plafond de mémoire, et de ce qu'il écrit ;
- une limite de carburant (*fuel*), qui plafonne le travail qu'il peut faire ;
- une limite de temps.

Ainsi, même un bogue du moteur ne peut ni lire vos fichiers, ni joindre un
serveur, ni tourner sans fin. Utilisez le bac à sable pour les fichiers venus du
web, d'utilisateurs ou de partenaires.

## Construire l'invité

Le programme qu'exécute le bac à sable s'appelle l'invité. Il n'est pas encore
livré avec ddigraph. Construisez-le depuis un clone de ddigraph. Il faut Rust,
que [rustup](https://rustup.rs/) installe :

```bash
rustup target add wasm32-wasip1
cd rust
cargo build --release --target wasm32-wasip1 -p ddigraph-sandbox
```

Cela écrit `rust/target/wasm32-wasip1/release/ddigraph-sandbox.wasm`. Dites à
ddigraph où il se trouve :

```bash
export DDIGRAPH_SANDBOX_WASM="$PWD/target/wasm32-wasip1/release/ddigraph-sandbox.wasm"
```

Installez ensuite wasmtime, qui vient avec l'extra `sandbox` :

```bash
pip install 'ddigraph[sandbox]'
```

L'extra installe wasmtime 46.0.1 ou plus récent. Les versions plus anciennes ne
demandent pas plus de carburant pour copier ou remplir un grand bloc de mémoire
qu'un petit. Avec elles, le carburant n'arrêterait donc pas un invité qui boucle
sur de telles copies.

Le bac à sable n'a pas besoin du moteur compilé de `ddigraph-core` : l'invité
porte sa propre copie. Les roues de `ddigraph-core` pourraient aussi porter
l'invité : une seule installation vous donnerait les deux.

## L'utiliser

Appelez `ddigraph.sandbox.parse`. Elle prend les options du moteur Rust, et
donne chaque bloc (*chunk*) et le rapport en MessagePack. Décodez-les avec
msgspec :

```python
import msgspec

from ddigraph import sandbox
from ddigraph.ir.model import GraphChunk, ParseReport

encoded, encoded_report = sandbox.parse(
    "untrusted.xml",
    flavor="cdi",
    dataset_id="untrusted",
    dataset_name=None,
    chunk_size=200,
    resolve="exact",
    huge_tree=False,
)
chunks = [msgspec.msgpack.decode(chunk, type=GraphChunk) for chunk in encoded]
report = msgspec.msgpack.decode(encoded_report, type=ParseReport)
```

Vous obtenez les mêmes blocs et le même rapport que
`ir.parse(path, engine="rust")`. Quelques détails :

- Passez `wasm=` pour nommer l'invité, au lieu de définir la variable.
- Le bac à sable prend `dataset_id` tel que vous le donnez. `ir.parse` le
  nettoie d'abord : passez donc l'identifiant tel que vous voulez le stocker.
- L'invité lit toutes les saveurs (*flavors*) que lit le moteur Rust : Codebook,
  DDI-Lifecycle et DDI-CDI. Pour un nom de saveur qu'il ne connaît pas, il lève une
  `ValueError`.
- L'invité ne voit le chemin du fichier que comme un nom, pour les messages et
  la provenance. Sous Windows, ce nom a des barres obliques (`/`).

## Les limites

Le bac à sable garde toutes les limites du moteur : aucune DTD, aucune entité
externe, et les limites de taille de texte, de profondeur et de noms que
`huge_tree` lève. Il en ajoute trois :

- **La mémoire.** `memory_cap` vaut 512 Mio, sauf si vous en passez une autre.
  Le moteur a besoin d'environ 6 fois la taille d'un fichier DDI-CDI typique, et
  d'environ 10 fois celle d'un fichier DDI-Lifecycle. Un fichier fait de
  nombreux petits objets en demande plus. Le plafond par défaut lui permet donc
  de lire un fichier DDI-CDI d'environ 80 Mo au plus, ou un fichier
  DDI-Lifecycle d'environ 50 Mo au plus. Un fichier Codebook demande environ
  40 fois sa taille : le plafond par défaut en lit donc un d'environ 12 Mo au
  plus. Un fichier plus grand que le plafond
  n'est pas lu du tout. L'invité ne peut pas non plus écrire plus que le
  plafond.
- **Le carburant.** Une unité de carburant vaut à peu près une instruction
  WebAssembly. Copier ou remplir de la mémoire coûte une unité par octet. Sauf
  si vous passez `fuel`, une lecture reçoit 4 000 unités par octet du fichier
  et 150 000 par `<` qu'il contient, et au moins 2 milliards. Le travail du
  moteur croît avec le nombre d'éléments plus qu'avec les octets. Un fichier
  DDI-CDI en utilise environ 450 par octet, un fichier DDI-Lifecycle environ
  750, et un fichier Codebook environ 2 400. Un Codebook de variables vides,
  `<var/>`, en utilise environ 90 000 par variable. Un Codebook dont chaque
  variable contient des dizaines d'éléments vides en utilise jusqu'à environ
  131 000 par `<`. Le carburant par défaut lit l'un et l'autre. Des éléments
  imbriqués sur plus de 250 niveaux environ en demandent plus : passez alors
  un `fuel` plus grand.
  Un invité qui boucle sans fin épuise 2 milliards d'unités en une seconde ou
  deux.
- **Le temps.** Le carburant ne compte pas le temps que l'invité passe dans un
  appel à l'interface système, comme une demande de nombres aléatoires. Une
  horloge arrête donc aussi l'invité. Sauf si vous passez `timeout`, en
  secondes, une lecture reçoit 10 secondes par Mo du fichier, et au moins 60
  secondes. Le carburant arrête la lecture d'un fichier DDI bien avant. Un
  fichier fait surtout de `<` reçoit plus de carburant, et pour un grand
  fichier, l'horloge peut l'arrêter d'abord.

Les erreurs qu'il lève :

- `XMLLimitError` : le fichier a dépassé une limite du moteur, ou l'invité a
  épuisé son carburant, atteint son plafond de mémoire ou manqué de temps. Le
  message nomme la limite. Si vous vous fiez au fichier, passez un `fuel`, un
  `memory_cap` ou un `timeout` plus grand.
- `ValueError` : le fichier n'est pas du XML bien formé, contient ce que la
  spécification de correspondance refuse, ou est d'une saveur que le moteur ne
  lit pas.
- `RuntimeError` : l'invité s'est arrêté d'une autre façon. C'est un bogue :
  signalez-le, s'il vous plaît.
- `ImportError` sans wasmtime, et `FileNotFoundError` sans l'invité. Chaque
  message dit comment y remédier.

## Comment il fonctionne

ddigraph lit le fichier en Python. Il écrit une courte requête et les octets du
fichier sur l'entrée de l'invité, exécute l'invité, et lit la réponse sur sa
sortie. L'invité appelle `parse_bytes` du moteur sur ces octets.

L'invité demande très peu à l'interface système de WebAssembly (WASI). Il lit
son entrée, écrit sa sortie et son flux d'erreur, lit son environnement vide,
obtient des nombres aléatoires et se termine. Il n'a aucun appel qui ouvre un
fichier ou un socket. `tests/test_sandbox.py` le vérifie. Il exécute aussi un
invité qui cherche un dossier, une variable ou un argument, et vérifie qu'il
n'en trouve aucun.

## nsjail

[nsjail](https://nsjail.dev/) est une seconde façon d'enfermer le moteur. Il
exécute le moteur natif, donc plus vite que WebAssembly. Mais il ne fonctionne
que sous Linux, il a besoin du moteur compilé de `ddigraph-core` (pas du
remplaçant que pip prend là où aucune roue ne convient), et il a besoin des
espaces de noms utilisateur (*user namespaces*), que certains conteneurs
n'autorisent pas.

`scripts/nsjail_config.py` écrit une configuration qui exécute Python avec
`ddigraph_core` sur un seul fichier :

```bash
python scripts/nsjail_config.py untrusted.xml --flavor cdi --dataset-id untrusted -o jail.cfg
nsjail --config jail.cfg > untrusted.msgpack
```

Dans la prison, Python voit le fichier, sa propre installation, les dossiers de
`ddigraph_core` et de msgspec (pas le reste de leur site-packages),
`/dev/urandom` et les bibliothèques du système. Il les voit en lecture
seule, aux mêmes chemins, et ne voit rien d'autre. Certaines versions de Python
ont besoin de `/dev/urandom` pour démarrer. Python n'a aucun réseau, pas même
une interface de bouclage, et aucun environnement. Ces options fixent ses
limites :

| Option | Défaut | Ce qu'elle plafonne |
| --- | --- | --- |
| `--memory-mb` | 1024 | L'espace d'adressage, en Mio |
| `--cpu-seconds` | 60 | Le temps CPU |
| `--output-mb` | 1024 | La taille d'un fichier qu'il écrit, sa sortie aussi |
| `--time-limit` | 120 | Les secondes avant que nsjail l'arrête |

La sortie est faite des blocs et du rapport, en un seul tableau MessagePack.
Lisez-la avec `msgspec.msgpack.decode(data, type=tuple[list[bytes], bytes])`.

## Pour les contributeurs

Le code de l'invité est dans `rust/crates/ddigraph-sandbox`. Le
[`rust/README.md`](https://github.com/pbisson44/ddigraph/blob/main/rust/README.md)
explique comment vérifier les crates. L'invité se construit aussi pour l'hôte :
`cargo test` y exécute ses tests.

`tests/test_sandbox.py` est sauté sans wasmtime ou sans l'invité construit. Il
cherche l'invité dans `rust/target`, ou là où l'indique `DDIGRAPH_SANDBOX_WASM`.
`tests/test_nsjail_config.py` vérifie la configuration nsjail. Son exécution
sous nsjail est sautée, sauf si nsjail fonctionne sur votre machine.
