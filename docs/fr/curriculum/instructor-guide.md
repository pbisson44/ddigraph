---
description: >-
  Calendriers, liste d'installation, conseils pour chaque module et erreurs
  courantes, pour enseigner le programme de formation de ddigraph.
---

# Guide de l'instructeur

Ce guide vous aide à enseigner le [programme de formation](index.md) de
ddigraph en classe, en atelier ou en ligne. Les apprenants qui travaillent
seuls peuvent aussi le lire, pour les conseils qu'il donne sur chaque
module.

## En classe ou en autonomie

Le cours fonctionne des deux façons :

- **En classe.** Vous montrez chaque idée en direct, puis les apprenants
  font les exercices. Servez-vous des durées et des conseils ci-dessous.
- **En autonomie.** Les apprenants lisent chaque module, exécutent son
  code, et vérifient leur travail avec la réponse sous chaque exercice, ou
  avec les [corrigés](answer-keys.md).

## Calendriers suggérés

Chaque ligne additionne les durées que donnent les modules, sans les pauses
ni l'installation, comme le fait la
[présentation du cours](index.md#calendriers-suggeres).

| Format | Modules | Avec instructeur | En autonomie | Contenu |
| --- | --- | --- | --- | --- |
| Atelier d'une demi-journée | 1–4 | 3 h 15 | 2 h 15 | Ce qu'est DDI, l'installation, un premier regard sur un fichier, et le modèle de graphe |
| Atelier d'une journée | 1–7 | 6 h 30 | 4 h 40 | Tout le niveau 1, jusqu'à un premier chargement dans Neo4j |
| Formation intensive de trois jours | 1–16 | 15 h 50, environ 5 h 20 par jour | 11 h 40 | Les niveaux 1 et 2, avec le projet de synthèse |
| Journée des moteurs | au choix parmi 17–23 | jusqu'à 7 h 10 | jusqu'à 5 h 20 | Les parcours des moteurs que vous utilisez |
| En autonomie | 1–24, un module par séance | | 17 h 45 min | 24 séances de 30 à 60 min, environ 4 à 6 semaines |

## Utiliser les objectifs d'apprentissage

Chaque module s'ouvre sur des objectifs d'apprentissage numérotés (O1, O2,
...). Il indique, pour chaque exercice et chaque question du quiz, les
objectifs qu'il travaille, et se termine par une liste **Vérifiez vos
acquis**, une ligne par objectif. Servez-vous-en pour mener chaque séance :

- **Ouvrez avec les objectifs.** Lisez-les à voix haute, ou montrez
  l'encadré, au début. Les apprenants savent alors ce qu'ils sauront faire à
  la fin, et vous savez quoi vérifier.
- **Choisissez les exercices par objectif.** Peu de temps ? Prenez un
  exercice par objectif, et non les premiers de la liste. Si un apprenant
  bute sur un objectif, donnez-lui un autre exercice qui porte le même.
- **Fermez avec Vérifiez vos acquis.** Dans les cinq dernières minutes, les
  apprenants cochent les lignes qu'ils maîtrisent. Une ligne que beaucoup
  laissent vide vous dit quoi reprendre au début de la séance suivante. Au
  module 16, la grille d'évaluation et le court exposé jouent ce rôle.

## L'enquête d'exemple du cours

La plupart des exemples utilisent une seule enquête : une Enquête sur la
population active fictive, pour le troisième trimestre de 2025, par un
« Office national de la statistique ». Elle est inventée, mais elle suit la
logique d'une vraie enquête. Elle compte huit questions avec des
branchements, sept variables, et des listes de codes avec toutes leurs
catégories. Par exemple, la situation d'activité est dérivée de trois
questions, comme la définit le BIT. Le dépôt la contient dans quatre
fichiers :

| Fichier | Ce qu'il contient |
| --- | --- |
| `tests/fixtures/lfs_codebook.xml` | L'enquête en DDI-Codebook 2.6 |
| `tests/fixtures/lfs_lifecycle.xml` | L'enquête en DDI-Lifecycle 3.3, avec son questionnaire |
| `tests/fixtures/lfs_cdi.xml` | Les variables et les listes de codes de l'enquête en DDI-CDI 1.0 |
| `tests/fixtures/lfs_correspondence.xml` | Les groupes d'âge mis en correspondance avec des groupes d'âge larges, et la CITE 1997 avec la CITE 2011, en DDI-CDI 1.0 |

Les autres fichiers de `tests/fixtures/` sont de petits fichiers de test.
Un module n'en utilise un que pour montrer un cas limite, comme un fichier
mal formé ou invalide, et il le dit. Ne les présentez pas comme des
enquêtes.

## Liste d'installation

Avant la première séance, vérifiez que chaque apprenant a :

- [ ] Python 3.12 ou plus récent, et un terminal
- [ ] ddigraph installé avec les extras qu'utilise le cours :
  `pip install "ddigraph[all]"`, ou `uv sync` dans un clone
- [ ] Un clone du dépôt, ouvert à sa racine, pour que les chemins
  `tests/fixtures/...` fonctionnent
- [ ] Un éditeur de texte ou un IDE
- [ ] Pour le module 7 et les parcours avec serveur : Docker, ou un compte
  Neo4j Aura gratuit pour Neo4j

Vous pouvez aussi lancer les serveurs une seule fois pour toute la classe.
Démarrez Neo4j 5, PostgreSQL 18 et Gremlin Server 3.8.2 sur une machine,
comme le montre le [module 2](module-02-setup.md), et donnez les adresses à
chaque apprenant. Demandez alors à chacun d'utiliser ses propres
identifiants de jeu de données, comme `m07-ana`, pour que deux apprenants ne
remplacent jamais les données l'un de l'autre.

!!! warning "Ne branchez jamais une classe sur une base de données qui compte"
    Les modules chargent, remplacent et purgent des jeux de données, et
    certains scripts suppriment ce qu'une exécution précédente a écrit.
    Utilisez un Neo4j neuf et vide pour le cours, jamais un Neo4j qui
    contient du vrai travail.

Prévoyez un plan B : un carnet dans le nuage ou un conteneur où tout est
installé. Les modules 1 à 6 et les parties NetworkX, pandas, DuckDB et
Oxigraph se passent de serveur, donc une classe peut continuer pendant que
vous en réparez un.

## Conseils pour chaque module

### Module 1 : Ce que sont les métadonnées DDI, et pourquoi un graphe

- Commencez par un fichier de données sans métadonnées. Demandez à la
  classe ce qu'il faudrait savoir pour l'utiliser, avant de définir les
  métadonnées.
- Dessinez au tableau une question, sa variable et sa liste de codes, en
  boîtes et en flèches. Ce dessin est le graphe que construit tout le
  cours.
- Si la classe connaît DDI, passez le temps sur la section 4 : comment un
  fichier DDI-L écrit un lien, par une référence à un URN.

### Module 2 : Préparer votre environnement

- Prévoyez toute la plage. L'installation est ce qui fait perdre le plus de
  temps à une classe.
- Le problème le plus courant est un chemin : ceux qui exécutent le code
  hors de la racine du clone obtiennent « fichier introuvable » pour
  `tests/fixtures/...`.
- Démarrez les serveurs dans cette séance, même si le module 7 est le
  premier à s'en servir. Les images sont longues à télécharger sur un
  réseau lent.

### Module 3 : Regarder avant de charger

- Exécutez `ddigraph preview` au projecteur sur un fichier que personne n'a
  vu, et demandez à la classe de deviner sa variante d'après les comptes.
- La section 4 est la leçon : un compte qui semble juste ne prouve pas que
  le fichier a été bien lu. Montrez `--limit` sur un échantillon.
- Ouvrez dans un navigateur la page HTML qu'écrit `--format html`.

### Module 4 : Nœuds, relations et identité

- C'est le modèle qu'utilisent tous les modules suivants. Prenez votre
  temps.
- Mettez un nœud au tableau avec ses six champs. Puis montrez que deux
  fichiers qui nomment le même URN donnent la même `key`.
- Les nœuds provisoires surprennent. Expliquez qu'un nœud provisoire n'est pas une
  erreur : il garde la trace d'une référence que le fichier fait sans la
  contenir.

### Module 5 : Interroger le graphe en mémoire

- Construisez la première requête en direct, un motif à la fois, et
  exécutez-la après chaque étape.
- La question des listes de codes de la section 7 revient aux modules 9, 17
  et 22. Assurez-vous que chacun repart avec les deux formes bien claires.
- Les onglets NetworkX et pandas montrent la même réponse avec d'autres
  outils. Signalez-les, mais gardez la séance sur `ddigraph.query`.

### Module 6 : Prouver que c'est juste : XSD et SHACL

- Mettez les deux questions côte à côte : « le fichier est-il du DDI
  valide ? », c'est le XSD ; « le graphe est-il bien formé ? », c'est
  SHACL.
- La plupart des fichiers d'exemple échouent au XSD exprès, car ils sont
  petits. Dites-le avant qu'on l'exécute, sinon la classe croira que
  quelque chose est cassé.
- Installez l'extra `shacl` avant la séance.

### Module 7 : Votre première base de données graphe : Neo4j

- Chargez un fichier au projecteur, puis ouvrez Neo4j Browser et laissez la
  classe parcourir le graphe.
- Montrez qu'un second chargement avec `--replace` donne les mêmes comptes.
  Un chargement peut se répéter sans risque.
- Les onglets Gremlin, PostgreSQL, DuckDB et Oxigraph montrent les mêmes
  étapes ailleurs. C'est Neo4j qu'on enseigne ici.

### Module 8 : Données liées : le RDF à l'aller et au retour

- Montrez un nœud en Turtle avant tout SPARQL. Désignez ses deux
  `rdf:type`.
- Ceux qui connaissent RDF demanderont pourquoi deux types : l'un est le
  terme publié (DISCO, SKOS), l'autre est celui de ddigraph.

### Module 9 : Listes de codes et classifications : SKOS et XKOS

- Dessinez les deux formes DDI-L, avec et sans codes, avant de montrer le
  chemin `CONTAINS*0..1`. Le chemin prend son sens une fois les deux vues.
- Pour un bureau de statistique, apportez une classification qu'utilise la
  classe, et demandez à quoi ressembleraient ses niveaux et ses
  correspondances en XKOS.

### Module 10 : Une requête, plusieurs moteurs

- Exécutez la même requête dans chaque onglet, et montrez que les lignes
  sont les mêmes.
- Puis montrez le texte compilé côte à côte : Cypher, SQL et SPARQL. L'idée
  est que la requête s'écrit une seule fois.
- La section 6 donne les règles qui surprennent : les lignes forment un
  multiensemble, une valeur manquante est inconnue, et une limite demande
  un ordre.

### Module 11 : Rechargement, historique et différences

- Chargez un fichier, changez une étiquette dans une copie, chargez la
  copie, et montrez la différence. Un petit changement donne une petite
  différence.
- Pour les archivistes, reliez les générations aux versions d'une enquête
  qu'ils conservent.

### Module 12 : Construire votre propre chaîne et votre lentille

- Pour les développeurs. Les autres peuvent le survoler.
- Écrivez d'abord en direct la boucle en une passe de la section 4. Puis
  faites-en une lentille avec les quatre méthodes de la section 6, et
  montrez qu'elle relit ce qu'elle a écrit.

### Module 13 : Fichiers volumineux, mal formés ou douteux

- Cassez un fichier exprès devant la classe, en supprimant une balise
  fermante, et lisez-le dans les deux modes.
- Insistez sur la règle de sécurité : levez les limites avec `huge_tree`
  seulement pour un fichier de confiance.

### Module 14 : Ancrer un modèle de langage dans le graphe

- La plus grande partie du module se passe de clé d'API. Un seul appel
  atteint un modèle, et les apprenants peuvent le sauter.
- Demandez à la classe ce qu'un modèle répondrait sur une enquête qu'il n'a
  jamais vue. Puis montrez ce que change le dossier.

### Module 15 : Donner à un modèle des outils sur le graphe

- Déroulez un tour du modèle à la main, au tableau : le `tool_use`, votre
  fonction, puis le `tool_result`.
- Terminez par la section 6 : quand un dossier suffit, et quand un outil
  vaut mieux.

### Module 16 : Projets de synthèse

- Laissez chaque apprenant choisir un parcours. Dans un groupe mixte,
  formez des équipes par rôle.
- Demandez à voir chaque plan avant qu'on écrive du code.
- Laissez chaque apprenant choisir son moteur dans les onglets. Gardez du
  temps pour de courts exposés à la fin.

### Module 17 : Neo4j en profondeur

- Pour ceux qui feront tourner ddigraph sur Neo4j en production.
- Le dépôt (section 7) et `ddigraph repair` (section 8) sont ce dont ils
  auront le plus besoin. Passez-y du temps.
- `neo4j-admin import` demande un Neo4j que vous gérez vous-même. Sur Aura,
  montrez seulement l'étape d'export.

### Module 18 : NetworkX

- Aucun serveur. Un bon parcours pour les analystes.
- Demandez à la classe de deviner le nœud le plus connecté avant de le
  calculer.

### Module 19 : pandas

- Aucun serveur. Un bon parcours pour les analystes qui vivent dans les
  tableaux.
- Montrez une jointure entre les tables des nœuds et des relations, puis
  écrivez-la dans Excel. Excel demande openpyxl, qu'installe l'extra
  `pandas`.

### Module 20 : SQL avec DuckDB et PostgreSQL

- DuckDB s'exécute sans serveur, donc commencez par là. PostgreSQL, c'est
  la même lentille sur un serveur.
- SQL/PGQ demande l'extension duckpgq, qu'un réseau verrouillé peut ne pas
  atteindre. Téléchargez-la avant la séance, ou sautez cette partie.

### Module 21 : RDF et SPARQL avec Oxigraph

- Aucun serveur : Oxigraph tourne dans Python.
- La section 7, sur les étiquettes de langue, est courte mais compte pour
  les libellés en français et en anglais.

### Module 22 : Gremlin

- Commencez par la section 3 : ddigraph ne fait qu'écrire dans Gremlin.
  Les apprenants l'interrogent avec leurs propres parcours.
- Les onglets Neo4j montrent la même question en Cypher. Comparez les deux
  côte à côte.

### Module 23 : Servir le graphe : HTTP et Arrow Flight

- Lancez `ddigraph serve` au projecteur, et ouvrez sa page `/docs` avant
  tout code.
- Arrow Flight sert à ceux qui déplacent de grands tableaux entre
  programmes. Sautez-le pour un public général.

### Module 24 : Trouver la même variable dans deux jeux de données

- Avant tout code, demandez au groupe d'apparier à l'œil les variables
  des deux trimestres. Comparez ensuite sa réponse avec ce que trouve
  `match`.
- Passez le plus de temps sur la section 7. Demandez qui, dans la salle,
  paierait pour une paire fausse, et qui pour une paire manquée, avant
  de choisir un seuil.
- Répétez-le : un candidat est une supposition. La décision retourne
  dans DDI, jamais dans une fusion.

## Erreurs courantes

| Erreur | Module | Correction |
| --- | --- | --- |
| Exécuter le code hors de la racine du clone | 2 et suivants | `cd` dans le clone ; les chemins commencent par `tests/fixtures/` |
| Prendre un bon compte pour la preuve d'une bonne lecture | 3 | Affichez des échantillons avec `--limit` |
| Prendre un nœud provisoire pour une erreur | 4 | Un nœud provisoire garde la trace d'une référence absente du fichier |
| Utiliser `q.edge` avant que ses nœuds soient liés | 5, 10 | Placez chaque `q.node` avant le `q.edge` qui l'utilise |
| Lire l'échec XSD d'un fichier d'exemple comme un bogue | 6 | Les exemples sont petits exprès ; lisez les problèmes |
| Chercher les catégories seulement sous la liste de codes | 9 | Utilisez le chemin `CONTAINS*0..1` puis `HAS_CATEGORY` |
| Demander une limite sans ordre | 10 | Ajoutez `order_by`, sinon les lignes peuvent changer |
| Lever les limites XML pour tous les fichiers | 13 | N'utilisez `huge_tree` que pour un fichier de confiance |
| Attendre de `ddigraph.query` qu'il lise Gremlin, NetworkX ou pandas | 10, 18, 19, 22 | Interrogez-les avec leurs propres outils |
| Deux apprenants qui chargent le même identifiant de jeu de données | 7 et suivants | Donnez à chacun ses propres identifiants |

## Adapter le cours à chaque public

| Public | Insister sur | Sauter ou survoler |
| --- | --- | --- |
| Archivistes et gestionnaires de données | Modules 1, 3, 4, 6, 8, 9 et 11 | Modules 12, 13 et 23 |
| Méthodologistes d'enquête | Modules 4, 5 et 9, puis 14 | Modules 12, 13 et les parcours avec serveur |
| Ingénieurs de données | Modules 7, 11, 12 et 13, puis le parcours de votre moteur | Module 1 |
| Développeurs | Modules 4, 10, 12 et 13, puis 15 et 23 | Modules 1 et 3 |
| Analystes | Modules 4 et 5, puis 18, 19 et 20 | Modules 12, 13 et 17 |

## Évaluation

- **Quiz** (chaque module) : pour vérifier la compréhension au fil du cours.
  En classe, reprenez les réponses ensemble.
- **Vérifiez vos acquis** (chaque module) : un billet de sortie à la fin de
  chaque séance. Voyez
  [Utiliser les objectifs d'apprentissage](#utiliser-les-objectifs-dapprentissage).
- **Projet de synthèse** (module 16) : l'épreuve finale. Sa grille note les
  objectifs du module sur un jeu de données, le plan et l'exposé compris.

## Les mots en anglais et en français

| Anglais | Français |
| --- | --- |
| Metadata | Métadonnées |
| Graph | Graphe |
| Node | Nœud |
| Edge, relationship | Arête, relation |
| Key | Clé |
| Identity | Identité |
| Stub | Nœud provisoire |
| Code list | Liste de codes |
| Category | Catégorie |
| Classification | Classification |
| Lens | Lentille |
| Store | Dépôt |
| Backend | Moteur |
| Query | Requête |
| Validate | Valider |
| Shape (SHACL) | Forme (SHACL) |
| Dataset | Jeu de données |
| Grounding pack | Dossier d'ancrage |
| Candidate | Candidat |
| Score | Score |
| Threshold | Seuil |
| Blocking | Blocage |

## Recueillir les commentaires

Après la dernière séance :

1. Demandez aux apprenants de remplir un court formulaire, de trois à cinq
   questions.
2. Tenez un bilan de dix minutes : ce qui a marché, ce qui n'a pas marché,
   et ce qu'il faut changer la prochaine fois.
3. Signalez une erreur dans un module par un ticket sur le
   [dépôt](https://github.com/pbisson44/ddigraph/issues).

## Autres ressources

- [Présentation du cours](index.md) : les modules, leurs durées et leurs
  prérequis
- [Aide-mémoire](cheat-sheet.md) : les commandes et les appels Python sur
  une page
- [Corrigés](answer-keys.md) : chaque réponse aux exercices et aux quiz sur
  une page
