---
description: >-
  Des preuves en Lean 4 que deux identités de nœud n'ont jamais la même forme texte, et que la
  lentille en mémoire rend ce qu'elle a écrit. Elles sont expérimentales, et la CI ne les lance pas.
---

# Preuves (expérimental)

!!! warning "Expérimental"
    Les preuves sont un projet de recherche. Elles ne sont pas livrées avec
    ddigraph, et la CI ne les vérifie pas. Elles prouvent des faits sur un
    petit modèle du code, pas sur le code lui-même. Le modèle peut changer
    dans n'importe quelle version.

Le dossier `proofs/` du dépôt contient un projet
[Lean 4](https://lean-lang.org/). Lean vérifie chaque étape d'une preuve.
Une preuve qui se construit, et qui n'utilise que les axiomes standard de
Lean, n'a aucune lacune. Le projet n'a besoin que de Lean : ni Mathlib, ni
aucun autre paquet.

Chaque preuve porte sur un modèle : une courte version en Lean d'une partie
de ddigraph. Un test lance le modèle sur des vecteurs de test et compare ce
qu'il écrit avec ce qu'écrit ddigraph. Le modèle et le code sont ainsi
vérifiés l'un par l'autre.

## Ce qui est prouvé

### Deux identités n'ont jamais la même forme texte

Chaque nœud a une identité, avec une forme texte, comme
`urn:ddigraph:scoped:survey%202024:v%3A1` (voir
[Identité des nœuds](../user-guide/identity.md)). La clé du nœud est une
empreinte de ce texte. Deux identités différentes ne doivent donc jamais donner
le même texte. Lean le prouve sous le nom `text_injective` : si deux
identités ont la même forme texte, c'est la même identité.

Le modèle suit `ddigraph.urn.text` :

- Il y a trois sortes : `Urn`, `Scoped` et `Derived`.
- Chaque sorte a son propre préfixe : `urn:ddi:`, `urn:ddigraph:scoped:` ou
  `urn:ddigraph:derived:`.
- Chaque composant est encodé en pourcentage. Chaque octet de sa forme UTF-8
  hors de `A-Z a-z 0-9 - . _ ~` devient `%XX`, avec des chiffres
  hexadécimaux en majuscules.
- Le rang d'une identité dérivée s'écrit en décimal, de 0 à 2^64 - 1.

La preuve repose sur quatre lemmes :

| Lemme | Ce qu'il dit |
| --- | --- |
| `encode_injective` | Deux suites d'octets différentes ne s'encodent jamais de la même façon. |
| `colon_not_mem_encode` | Un composant encodé ne contient aucun `:`. |
| `split_intercalate` | Découper une forme texte sur `:` rend ses parties. |
| `decimal_injective` | Deux nombres différents n'ont jamais la même forme décimale. |

### La lentille en mémoire respecte ses lois

Une lentille écrit le graphe dans un backend et le relit. Chaque lentille doit
respecter deux lois, que vérifie `tests/lens_laws.py` :

- **PutGet :** écrivez un flux, relisez-le, et vous obtenez le flux.
- **GetPut :** réécrivez ce que donne une lecture, et rien ne change.

Lean prouve ces deux lois pour un modèle de la lentille en mémoire
(`ddigraph.lens.memory`). Le modèle garde un jeu de données comme une table
de la clé vers le nœud. Un nœud est opaque, sauf sa clé. Une écriture place
chaque nœud d'un bloc sous sa clé. Une lecture donne les nœuds dans l'ordre
des clés.

- `put_get` : écrivez un bloc aux clés distinctes dans une lentille vide.
  Une lecture rend alors le bloc, trié par clé.
- `get_put` : réécrivez dans la lentille ce que donne une lecture. La
  lentille est alors exactement comme avant.

## Ce que le modèle laisse de côté

Les preuves valent pour le modèle. Là où le code fait plus que le modèle, les
preuves n'en disent rien.

Pour l'identité :

- Une `str` Python contient des points de code, qui peuvent être des
  seizets d'indirection isolés (*lone surrogates*). Une chaîne Lean ne
  contient que des valeurs scalaires Unicode : le modèle part donc des octets
  UTF-8 de chaque composant. `text` ne peut pas encoder un seizet isolé, et
  lève donc une erreur. Chaque composant qu'il écrit a un modèle.
- Le modèle écrit la forme texte en octets. La forme texte est en ASCII :
  chaque octet est donc un caractère.
- `text` refuse un composant vide. Le modèle en accepte un, et la preuve n'a
  pas besoin de composants non vides. La preuve couvre donc plus que ce
  qu'écrit `text`.
- Dans le modèle, le rang est un entier non signé de 64 bits : son type
  fixe son intervalle. `text` vérifie l'intervalle d'un `int` Python, et
  refuse un `bool`.
- La clé est une empreinte BLAKE3 de la forme texte. La preuve porte sur la
  forme texte, pas sur l'empreinte.

Pour la lentille en mémoire, le code fait tout ceci, et le modèle non :

- Il garde plusieurs jeux de données, et une lecture peut les donner tous à
  la fois.
- Il écrit des nœuds provisoires. Un nœud provisoire ne change jamais un
  nœud stocké, et un vrai nœud remplit un nœud provisoire sur place.
- Il écrit des relations, et vérifie que les deux bouts de chacune existent.
- Il garde les étiquettes de type par variante, et les propriétés que la
  spécification possède pour chaque étiquette. Une écriture fixe ces
  propriétés, et garde celles qu'un utilisateur a fixées.
- Il refuse un flux qui enfreint une règle, et il a un essai à blanc et une
  purge.
- Une lecture donne des blocs de 200 nœuds, le nœud Dataset en premier. Dans
  le modèle, une lecture donne un seul bloc. Un flux, ce sont ses blocs
  écrits dans l'ordre, et le modèle prouve que cela revient à un seul bloc
  (`write_append`).

Le modèle demande aussi un bloc aux clés distinctes. Les tests des lentilles
comparent les flux avec `ddigraph.conform.canonical`, qui refuse deux nœuds
qui partagent une clé mais diffèrent par leur contenu. Si un nœud revient
avec le même contenu, `canonical` n'en garde qu'une copie. Le `put_get` du
modèle ne couvre pas ce cas.

## Comment les vérifier

Il vous faut Lean 4.35.0. [elan](https://github.com/leanprover/elan)
l'installe, et choisit la version que nomme `proofs/lean-toolchain`.
Construisez ensuite le projet, depuis un clone de ddigraph :

```bash
cd proofs
lake build
```

La construction vérifie chaque preuve. Elle prend quelques secondes.
Affichez ensuite les axiomes qu'utilise chaque théorème principal :

```bash
lake env lean Axioms.lean
```

```text
'Ddigraph.Identity.text_injective' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ddigraph.Lens.put_get' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ddigraph.Lens.get_put' depends on axioms: [propext, Classical.choice, Quot.sound]
```

Ce sont les axiomes standard de Lean. Une preuve laissée ouverte avec
`sorry` se construit quand même, avec un avertissement, mais elle ajoute
`sorryAx` ici.

Lancez ensuite le modèle sur les vecteurs de test de `proofs/vectors.json`.
Il affiche la forme texte de chaque identité, une par ligne :

```bash
lake exe vectors vectors.json
```

```text
urn:ddi:int.example:V1:1.0.0
urn:ddi:a%3Ab:100%25:x%20y
urn:ddi:Qu%C3%A9bec:%F0%9F%98%80:AZaz09-._~
urn:ddigraph:scoped:survey%202024:v%3A1
urn:ddigraph:scoped:a%2Fb%3Fc%23d%5Be%5Df%40g:%21%24%26%27%28%29%2A%2B%2C%3B%3D%22%3C%3E%5C%5E%60%7B%7C%7D
urn:ddigraph:derived:0123456789abcdef0123456789abcdef:universe:fedcba9876543210fedcba9876543210:0
urn:ddigraph:derived:p:r%3As:h:9
urn:ddigraph:derived:p:r:%2520:10
urn:ddigraph:derived:%E6%97%A5%E6%9C%AC:%F0%9D%84%9E%20clef:h:18446744073709551615
```

Le test `tests/test_proofs.py` fait tout cela. Il construit le projet, et
compare chaque ligne avec `ddigraph.urn.text` du même vecteur. Il vérifie les
axiomes, et que les vecteurs couvrent chaque sorte et chaque cas difficile. Il
vérifie aussi qu'aucun fichier de `proofs/` ne contient `sorry`, `sorryAx`,
`admit`, `stop` ou une déclaration `axiom`. Il trouve Lake par la variable
`DDIGRAPH_LAKE`, ou comme `lake` sur votre `PATH` :

```bash
DDIGRAPH_LAKE=~/.elan/bin/lake pytest tests/test_proofs.py
```

## La CI ne les lance pas

La CI n'a pas Lean : les tests qui ont besoin de Lake y sont donc ignorés.
Les vérifications qui n'ont pas besoin de Lean tournent toujours : les
vecteurs, la sortie montrée sur cette page, la recherche de `sorry`, et la
vérification que le projet n'a besoin d'aucun paquet. La recherche ne
regarde que des mots : la vérification des axiomes, qui a besoin de Lake, est
la vérification complète. Lancez vous-même tout le test quand vous changez
`ddigraph.urn`, `ddigraph.lens.memory` ou `proofs/`.
