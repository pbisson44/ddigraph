---
description: >-
  Module 24 of the ddigraph course: find the variables two datasets share
  with ddigraph match, read each candidate's score as a probability, choose
  a threshold by counting the right, wrong and missed pairs, and check the
  candidates by hand before you record a decision.
---

# Module 24: Find the same variable in two datasets

!!! info "Learning objectives"
    By the end of this module, you can:

    - **O1.** Say why two files that describe the same variable give two nodes with no link, and why a candidate is a guess, not a fact.
    - **O2.** Find candidates between two datasets of the store with `ddigraph match`, and read the candidates file.
    - **O3.** Read a score as a probability, and say why the same pair can score differently in other data.
    - **O4.** Choose a threshold by counting the right pairs it keeps, the wrong pairs it keeps, and the right pairs it misses.
    - **O5.** Name two ways a true pair can be missed, and check candidates by hand before you record a decision in DDI.

**Prerequisites:** [Module 11](module-11-history-and-diffs.md)

**Time:** 45 min self-paced / 60 min instructor-led.

**Needs:** No server. The `match` extra, which the `all` extra of Module 2 holds on Python 3.12 to 3.14.

**New in this module:** `ddigraph match`, candidate, score, `--threshold`, `--seed`, blocking, right, wrong and missed pairs, `ddigraph.match.candidates`

---

## 1. Two files, one variable

Each quarter, the Labour Force Survey sends a new Codebook file. Most of
its variables are the ones from the quarter before: AGE is still AGE. But
the graph does not know that.

A Codebook file's IDs mean something only inside that file. `V2` in one
file and `V2` in another may be two different things. So ddigraph scopes
each ID to its dataset, as Module 4 showed. Read the same file as two
datasets, and AGE gets two identities:

<!-- runnable -->

```python
from ddigraph import ir, urn

for dataset in ("lfs_q3", "lfs_q4"):
    for chunk in ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id=dataset):
        for node in chunk.nodes:
            if node.label == "Variable" and node.properties["name"].value == "AGE":
                print(urn.text(node.identity))
```

Expected output:

<!-- output -->

```text
urn:ddigraph:scoped:lfs_q3:V2
urn:ddigraph:scoped:lfs_q4:V2
```

Two identities make two nodes, and no edge joins them. Someone has to say
that they are the same variable. With seven variables, you can do it by
eye. With seven hundred in each wave, you want help.

`ddigraph match` gives that help. It compares the nodes of two datasets,
and lists the pairs that *may* describe the same thing. Each pair has a
**score**, from 0 to 1. A pair with its score is a **candidate**.

!!! warning "A candidate is a guess, not a fact"
    ddigraph never merges two nodes because of a candidate, and never
    changes a node. The candidates live beside the graph, in a file of their
    own. A person, or a rule you trust, decides which ones are true. Then
    you record that decision in DDI, such as with a concept both variables
    share. The next file you load says it, and every tool can read it.

## 2. Make a second wave

The course has one Codebook file, for the third quarter of 2025. To
practise, make the fourth-quarter file from it. The survey team made four
changes, as teams often do between waves:

| Variable | Third quarter | Fourth quarter |
| --- | --- | --- |
| SEX | Named `SEX`, labelled "Sex of the person" | Named `GENDER`, labelled "Gender of the person" |
| HOURS | Named `HOURS` | Named `HRSMAIN`, with the same label |
| EDUC | Labelled "Highest level of education" | Labelled "Highest certificate, diploma or degree" |
| AGEGRP | Labelled "Age group" | Labelled "Age group of the person" |

AGE, REGION and ILOSTAT do not change. So you know the right answer: seven
pairs, one for each variable. In real work you rarely know it. Here, it
lets you measure how well matching does.

This step copies the third-quarter file, makes the fourth-quarter file
with Python, and adds both to the store:

<!-- runnable -->

```bash
cp tests/fixtures/lfs_codebook.xml lfs_q3.xml
python - <<'EOF'
from pathlib import Path

text = Path("lfs_q3.xml").read_text(encoding="utf-8")
text = text.replace("third quarter", "fourth quarter")
text = text.replace('name="SEX"', 'name="GENDER"')
text = text.replace("Sex of the person", "Gender of the person")
text = text.replace('name="HOURS"', 'name="HRSMAIN"')
text = text.replace("Highest level of education", "Highest certificate, diploma or degree")
text = text.replace("<labl>Age group</labl>", "<labl>Age group of the person</labl>")
Path("lfs_q4.xml").write_text(text, encoding="utf-8")
EOF
ddigraph store add lfs_q3.xml
ddigraph store add lfs_q4.xml
```

Expected output:

<!-- output -->

```text
Generation 1 of dataset 'lfs_q3': 80 nodes, 48 relationships
Generation 1 of dataset 'lfs_q4': 80 nodes, 48 relationships
```

The dataset IDs come from the file names, as in Module 11: `lfs_q3` and
`lfs_q4`.

## 3. Find the candidates

`ddigraph match` takes the two dataset IDs and a file to write. It
compares the variables of each dataset's HEAD, and keeps the pairs that
score 0.5 or more:

<!-- runnable -->

```bash
cp tests/fixtures/lfs_codebook.xml lfs_q3.xml
python - <<'EOF'
from pathlib import Path

text = Path("lfs_q3.xml").read_text(encoding="utf-8")
text = text.replace("third quarter", "fourth quarter")
text = text.replace('name="SEX"', 'name="GENDER"')
text = text.replace("Sex of the person", "Gender of the person")
text = text.replace('name="HOURS"', 'name="HRSMAIN"')
text = text.replace("Highest level of education", "Highest certificate, diploma or degree")
text = text.replace("<labl>Age group</labl>", "<labl>Age group of the person</labl>")
Path("lfs_q4.xml").write_text(text, encoding="utf-8")
EOF
ddigraph store add lfs_q3.xml > /dev/null
ddigraph store add lfs_q4.xml > /dev/null
ddigraph match lfs_q3 lfs_q4 --out candidates.jsonl
head -n 1 candidates.jsonl
```

Expected output:

<!-- output -->

```text
5 candidates between 'lfs_q3' and 'lfs_q4' in candidates.jsonl
{"start":"...","end":"...","score":0...,"model":"splink-...","generation":[1,1]}
```

Each line of the file is one candidate, as JSON:

| Field | What it holds |
| --- | --- |
| `start` | The key of the node in the first dataset |
| `end` | The key of the node in the second dataset |
| `score` | How likely it is that the two describe the same thing, from 0 to 1 |
| `model` | The version of Splink, the tool that scores, then a hash of its settings and the seed |
| `generation` | The HEADs of the two datasets it was computed from |

Splink picks some pairs at random to learn from, so `match` takes a
**seed**: a number that fixes the random picks. The default is 42, and
`--seed` changes it. Run `match` twice with the same seed, on the same
generations, and you get the same file, byte for byte. Add a new
generation, and run it again: the scores can change.

## 4. Put names on the pairs

A key says little to a person. This step does the same work in Python,
with `ddigraph.match.candidates`. It reads the names of the variables from
the store, and prints each candidate as a score and two names, best first:

<!-- runnable -->

```python
from pathlib import Path

from ddigraph import ir
from ddigraph.match import candidates
from ddigraph.store import Store

text = Path("tests/fixtures/lfs_codebook.xml").read_text(encoding="utf-8")
text = text.replace("third quarter", "fourth quarter")
text = text.replace('name="SEX"', 'name="GENDER"')
text = text.replace("Sex of the person", "Gender of the person")
text = text.replace('name="HOURS"', 'name="HRSMAIN"')
text = text.replace("Highest level of education", "Highest certificate, diploma or degree")
text = text.replace("<labl>Age group</labl>", "<labl>Age group of the person</labl>")
Path("lfs_q4.xml").write_text(text, encoding="utf-8")

store = Store("ddigraph-store")
for dataset, path in (("lfs_q3", "tests/fixtures/lfs_codebook.xml"), ("lfs_q4", "lfs_q4.xml")):
    store.write(dataset, ir.parse(path, dataset_id=dataset), memory_limit=64 * 2**20)

names = {}
for dataset in ("lfs_q3", "lfs_q4"):
    for chunk in store.read(dataset):
        for node in chunk.nodes:
            if node.label == "Variable":
                names[node.key] = node.properties["name"].value

found = candidates(store, "lfs_q3", "lfs_q4")
for candidate in sorted(found, key=lambda c: (-c.score, names[c.start])):
    print(f"{candidate.score:.2f}  {names[candidate.start]:8} {names[candidate.end]}")
```

Expected output:

<!-- output -->

```text
0.89  AGE      AGE
0.89  ILOSTAT  ILOSTAT
0.89  REGION   REGION
0.63  AGEGRP   AGEGRP
0.63  EDUC     EDUC
```

The three variables that did not change score highest. The two whose
labels changed score lower, but still above 0.5. All five pairs are right.
But two right pairs are not there: SEX with GENDER, and HOURS with
HRSMAIN. The next sections show why.

## 5. What a score means

A score is a **probability**: how likely it is, from 0 to 1, that the two
nodes describe the same thing. You can read it as a share of 100:

| Score | Read it as |
| --- | --- |
| 0.89 | About 89 chances in 100 that the pair is right |
| 0.5 | As likely as not |
| 0.07 | About 7 chances in 100 |

Splink makes the score from each node's name and label. For each field,
it asks two questions:

- When two nodes are the same thing, how often do their fields look like
  this? Equal names are common then.
- When two nodes are *not* the same thing, how often do their fields look
  like this? Equal names are rare then.

A field that looks like what true pairs look like pushes the score up. A
field that looks like what other pairs look like pushes it down. Splink
learns the second answer from the data itself, from pairs it picks at
random. So the same pair can score 0.89 in one run and 0.77 in another, in
other data. Even a perfect pair does not score 1 here. In a small dataset,
many of the random pairs are true pairs, so agreement does not look rare.

So read the scores of one run against each other, as a ranking. Do not
read them as a promise, and do not compare scores from two different
runs.

## 6. See every pair Splink compared

`threshold` sets the lowest score to keep: 0.5 by default, or
`--threshold` on the command line. A threshold of 0 keeps every pair
Splink compared, so you see what the default left out:

<!-- runnable -->

```python
from pathlib import Path

from ddigraph import ir
from ddigraph.match import candidates
from ddigraph.store import Store

text = Path("tests/fixtures/lfs_codebook.xml").read_text(encoding="utf-8")
text = text.replace("third quarter", "fourth quarter")
text = text.replace('name="SEX"', 'name="GENDER"')
text = text.replace("Sex of the person", "Gender of the person")
text = text.replace('name="HOURS"', 'name="HRSMAIN"')
text = text.replace("Highest level of education", "Highest certificate, diploma or degree")
text = text.replace("<labl>Age group</labl>", "<labl>Age group of the person</labl>")
Path("lfs_q4.xml").write_text(text, encoding="utf-8")

store = Store("ddigraph-store")
for dataset, path in (("lfs_q3", "tests/fixtures/lfs_codebook.xml"), ("lfs_q4", "lfs_q4.xml")):
    store.write(dataset, ir.parse(path, dataset_id=dataset), memory_limit=64 * 2**20)

names = {}
for dataset in ("lfs_q3", "lfs_q4"):
    for chunk in store.read(dataset):
        for node in chunk.nodes:
            if node.label == "Variable":
                names[node.key] = node.properties["name"].value

found = candidates(store, "lfs_q3", "lfs_q4", threshold=0)
for candidate in sorted(found, key=lambda c: (-c.score, names[c.start], names[c.end])):
    print(f"{candidate.score:.2f}  {names[candidate.start]:8} {names[candidate.end]}")
```

Expected output:

<!-- output -->

```text
0.89  AGE      AGE
0.89  ILOSTAT  ILOSTAT
0.89  REGION   REGION
0.63  AGEGRP   AGEGRP
0.63  EDUC     EDUC
0.07  HOURS    HRSMAIN
0.02  AGE      AGEGRP
0.02  AGEGRP   AGE
```

Three more pairs show up:

- **HOURS with HRSMAIN, at 0.07.** This pair is right. The labels are
  equal, but the names are far apart, and far-apart names are what most
  wrong pairs have. So the score drops.
- **AGE with AGEGRP, and AGEGRP with AGE, at 0.02.** These pairs are
  wrong. The names start alike, so Splink compared them, but little else
  agrees.

SEX with GENDER is still not there, even at 0. Section 8 explains why.

## 7. Choose a threshold

A threshold splits the pairs in two: the ones you keep and the ones you
drop. Since you know the right answer, you can count how each threshold
does. Each right pair is either kept or **missed**. Each pair you keep is
either **right** or **wrong**.

This step counts them at three thresholds:

<!-- runnable -->

```python
from pathlib import Path

from ddigraph import ir
from ddigraph.match import candidates
from ddigraph.store import Store

text = Path("tests/fixtures/lfs_codebook.xml").read_text(encoding="utf-8")
text = text.replace("third quarter", "fourth quarter")
text = text.replace('name="SEX"', 'name="GENDER"')
text = text.replace("Sex of the person", "Gender of the person")
text = text.replace('name="HOURS"', 'name="HRSMAIN"')
text = text.replace("Highest level of education", "Highest certificate, diploma or degree")
text = text.replace("<labl>Age group</labl>", "<labl>Age group of the person</labl>")
Path("lfs_q4.xml").write_text(text, encoding="utf-8")

store = Store("ddigraph-store")
for dataset, path in (("lfs_q3", "tests/fixtures/lfs_codebook.xml"), ("lfs_q4", "lfs_q4.xml")):
    store.write(dataset, ir.parse(path, dataset_id=dataset), memory_limit=64 * 2**20)

names = {}
for dataset in ("lfs_q3", "lfs_q4"):
    for chunk in store.read(dataset):
        for node in chunk.nodes:
            if node.label == "Variable":
                names[node.key] = node.properties["name"].value

# The right answer: the pairs the fourth-quarter file was made with.
truth = {
    ("AGE", "AGE"),
    ("AGEGRP", "AGEGRP"),
    ("EDUC", "EDUC"),
    ("HOURS", "HRSMAIN"),
    ("ILOSTAT", "ILOSTAT"),
    ("REGION", "REGION"),
    ("SEX", "GENDER"),
}
found = candidates(store, "lfs_q3", "lfs_q4", threshold=0)
for threshold in (0.5, 0.05, 0):
    kept = {(names[c.start], names[c.end]) for c in found if c.score >= threshold}
    right = len(kept & truth)
    wrong = len(kept) - right
    missed = len(truth) - right
    print(f"threshold {threshold}: kept {len(kept)}, right {right}, wrong {wrong}, missed {missed}")
```

Expected output:

<!-- output -->

```text
threshold 0.5: kept 5, right 5, wrong 0, missed 2
threshold 0.05: kept 6, right 6, wrong 0, missed 1
threshold 0: kept 8, right 6, wrong 2, missed 1
```

A lower threshold keeps more pairs. You miss fewer right pairs, but you
keep more wrong ones. Two shares sum it up:

- Of the pairs you keep, the share that is right. At 0.5, it is 5 of 5.
  At 0, it is 6 of 8. People call it **precision**.
- Of the right pairs, the share you keep. At 0.5, it is 5 of 7. At 0.05,
  it is 6 of 7. People call it **recall**.

No threshold is best in general. It depends on what a mistake costs you:

- If a program links the pairs with no one to check them, a wrong pair
  costs most. Keep the threshold high.
- If a person checks each pair, a missed pair costs most: no one will see
  it. Keep the threshold low, and let the person drop the wrong pairs.

Here, 0.05 does best: it keeps six right pairs and no wrong one. But you
found that out only because you knew the right answer. In real work, check
a sample by hand, count as you did here, and then pick a threshold.

## 8. What the score cannot see

Even at 0, one right pair is missed: SEX with GENDER. Splink never
compared it.

Comparing every node with every other one takes too long in a large
dataset. So Splink compares only some pairs: those whose names share their
first three letters, or whose labels share their first five. This is
**blocking**. `SEX` and `GENDER` share no first letters, and nor do "Sex
of the person" and "Gender of the person". So the pair is never compared,
and no threshold can bring it back.

These are the two ways a right pair is missed:

- **Blocking** never compares it, as SEX with GENDER.
- **One field disagrees** so much that the score falls under the
  threshold, as HOURS with HRSMAIN, whose names are far apart.

A high score can be wrong too. Two variables named `Q1` in two surveys
agree on their name, yet may ask different questions. The score sees only
the name and the label: not the question, the code list or the universe.

So check the candidates by hand, best first. For each one, look at more
than the name: the question text, the categories, the universe. Then
record what you decide in DDI, as section 1 said. `ddigraph match --neo4j`
also writes the candidates to Neo4j, as edges of their own type, so you
can look at them there. [Candidate links](../advanced/matching.md) covers
that, and how the score is made.

## Exercises

!!! example "Scenario"
    You keep the metadata of a survey that changes a little each quarter.
    Before you publish a new quarter, you link each of its variables to
    its twin from the quarter before. You use `ddigraph match` to find the
    pairs, and you check them before you trust them.

**Exercise 1 (O1, O2).** The survey's Codebook file and its DDI-L file,
`tests/fixtures/lfs_lifecycle.xml`, describe the same seven variables. Add
both to the store, and run `ddigraph match` between them. Then run it
again into a second file, and check that the two files are the same.

Expected output:

```text
Generation 1 of dataset 'lfs_codebook': 80 nodes, 48 relationships
Generation 1 of dataset 'lfs_lifecycle': 87 nodes, 108 relationships
7 candidates between 'lfs_codebook' and 'lfs_lifecycle' in first.jsonl
7 candidates between 'lfs_codebook' and 'lfs_lifecycle' in second.jsonl
same file
```

??? success "Answer"
    <!-- runnable -->

    ```bash
    ddigraph store add tests/fixtures/lfs_codebook.xml
    ddigraph store add tests/fixtures/lfs_lifecycle.xml
    ddigraph match lfs_codebook lfs_lifecycle --out first.jsonl
    ddigraph match lfs_codebook lfs_lifecycle --out second.jsonl
    cmp first.jsonl second.jsonl && echo "same file"
    ```

    <!-- output -->

    ```text
    Generation 1 of dataset 'lfs_codebook': 80 nodes, 48 relationships
    Generation 1 of dataset 'lfs_lifecycle': 87 nodes, 108 relationships
    7 candidates between 'lfs_codebook' and 'lfs_lifecycle' in first.jsonl
    7 candidates between 'lfs_codebook' and 'lfs_lifecycle' in second.jsonl
    same file
    ```

    The two files describe the same survey, but their nodes have different
    identities: a Codebook ID is scoped to its dataset, and a DDI-L item
    has a URN. So the graph holds two nodes for each variable, and `match`
    finds the seven pairs. The same seed, on the same generations, gives
    the same file: `cmp` prints nothing when two files are equal.

**Exercise 2 (O3).** Print the scores of the seven pairs of Exercise 1,
with two decimals, and the names of their variables. All seven pairs are
perfect: same name, same label. Why do they score 0.77 here, when the
perfect pairs of section 4 scored 0.89?

Expected output:

```text
0.77  AGE      AGE
0.77  AGEGRP   AGEGRP
0.77  EDUC     EDUC
0.77  HOURS    HOURS
0.77  ILOSTAT  ILOSTAT
0.77  REGION   REGION
0.77  SEX      SEX
```

??? success "Answer"
    <!-- runnable -->

    ```python
    from ddigraph import ir
    from ddigraph.match import candidates
    from ddigraph.store import Store

    store = Store("ddigraph-store")
    for dataset in ("lfs_codebook", "lfs_lifecycle"):
        path = f"tests/fixtures/{dataset}.xml"
        store.write(dataset, ir.parse(path, dataset_id=dataset), memory_limit=64 * 2**20)

    names = {}
    for dataset in ("lfs_codebook", "lfs_lifecycle"):
        for chunk in store.read(dataset):
            for node in chunk.nodes:
                if node.label == "Variable":
                    names[node.key] = node.properties["name"].value

    found = candidates(store, "lfs_codebook", "lfs_lifecycle")
    for candidate in sorted(found, key=lambda c: (-c.score, names[c.start])):
        print(f"{candidate.score:.2f}  {names[candidate.start]:8} {names[candidate.end]}")
    ```

    <!-- output -->

    ```text
    0.77  AGE      AGE
    0.77  AGEGRP   AGEGRP
    0.77  EDUC     EDUC
    0.77  HOURS    HOURS
    0.77  ILOSTAT  ILOSTAT
    0.77  REGION   REGION
    0.77  SEX      SEX
    ```

    Splink learns how often other pairs agree from the data itself. Here,
    every variable has an exact twin, so more of the pairs it picks at
    random agree. Agreement looks less rare, so it counts for less, and
    the same kind of pair scores lower. That is why you compare the scores
    of one run with each other, not with the scores of another run.

**Exercise 3 (O4).** In section 6, HOURS with HRSMAIN scored 0.07, and the
two wrong pairs 0.02. Pick a `--threshold` that keeps the HOURS pair and
no wrong pair, and run `ddigraph match` with it on the two quarters. How
many candidates does it keep?

Expected output:

```text
6 candidates between 'lfs_q3' and 'lfs_q4' in candidates.jsonl
```

??? success "Answer"
    Any threshold above 0.02 and up to 0.07 works, such as 0.05:

    <!-- runnable -->

    ```bash
    cp tests/fixtures/lfs_codebook.xml lfs_q3.xml
    python - <<'EOF'
    from pathlib import Path

    text = Path("lfs_q3.xml").read_text(encoding="utf-8")
    text = text.replace("third quarter", "fourth quarter")
    text = text.replace('name="SEX"', 'name="GENDER"')
    text = text.replace("Sex of the person", "Gender of the person")
    text = text.replace('name="HOURS"', 'name="HRSMAIN"')
    text = text.replace("Highest level of education", "Highest certificate, diploma or degree")
    text = text.replace("<labl>Age group</labl>", "<labl>Age group of the person</labl>")
    Path("lfs_q4.xml").write_text(text, encoding="utf-8")
    EOF
    ddigraph store add lfs_q3.xml > /dev/null
    ddigraph store add lfs_q4.xml > /dev/null
    ddigraph match lfs_q3 lfs_q4 --threshold 0.05 --out candidates.jsonl
    ```

    <!-- output -->

    ```text
    6 candidates between 'lfs_q3' and 'lfs_q4' in candidates.jsonl
    ```

    It keeps the five pairs of section 4 and HOURS with HRSMAIN: six right
    pairs, no wrong one. Only SEX with GENDER is missed. Remember that you
    could pick 0.05 only because you knew the right answer.

**Exercise 4 (O5).** The survey team also renames REGION to `PROV`, with
the label "Province of residence". Add that change to the fourth-quarter
file, run the match with a threshold of 0, and print the third-quarter
variables that have a candidate. Which right pairs are missed, and why?

Expected output:

```text
['AGE', 'AGEGRP', 'EDUC', 'HOURS', 'ILOSTAT']
```

??? success "Answer"
    <!-- runnable -->

    ```python
    from pathlib import Path

    from ddigraph import ir
    from ddigraph.match import candidates
    from ddigraph.store import Store

    text = Path("tests/fixtures/lfs_codebook.xml").read_text(encoding="utf-8")
    text = text.replace("third quarter", "fourth quarter")
    text = text.replace('name="SEX"', 'name="GENDER"')
    text = text.replace("Sex of the person", "Gender of the person")
    text = text.replace('name="HOURS"', 'name="HRSMAIN"')
    text = text.replace("Highest level of education", "Highest certificate, diploma or degree")
    text = text.replace("<labl>Age group</labl>", "<labl>Age group of the person</labl>")
    text = text.replace('name="REGION"', 'name="PROV"')
    text = text.replace("Region of residence", "Province of residence")
    Path("lfs_q4.xml").write_text(text, encoding="utf-8")

    store = Store("ddigraph-store")
    for dataset, path in (("lfs_q3", "tests/fixtures/lfs_codebook.xml"), ("lfs_q4", "lfs_q4.xml")):
        store.write(dataset, ir.parse(path, dataset_id=dataset), memory_limit=64 * 2**20)

    names = {}
    for chunk in store.read("lfs_q3"):
        for node in chunk.nodes:
            if node.label == "Variable":
                names[node.key] = node.properties["name"].value

    found = candidates(store, "lfs_q3", "lfs_q4", threshold=0)
    print(sorted({names[c.start] for c in found}))
    ```

    <!-- output -->

    ```text
    ['AGE', 'AGEGRP', 'EDUC', 'HOURS', 'ILOSTAT']
    ```

    REGION and SEX have no candidate at all, even at 0. Blocking never
    compared them: `REGION` and `PROV` share no first three letters, and
    "Region of residence" and "Province of residence" share no first five.
    No threshold brings such a pair back. Only a person who knows the
    survey, or a look at the questions and categories, finds it.

## Quiz

???+ question "Question 1 (O1): Two Codebook files each have a variable with the ID `V2`. You load both. How many nodes do the two variables make?"
    **A.** One, since they have the same ID.

    **B.** Two, since a Codebook ID is scoped to its dataset.

    **C.** One, if their names are the same.

    **D.** None: ddigraph refuses two files with the same ID.

    ??? success "Answer"
        **B.** A Codebook ID means something only inside its file, so
        ddigraph scopes it to the dataset: `urn:ddigraph:scoped:lfs_q3:V2`
        and `urn:ddigraph:scoped:lfs_q4:V2`. A and C are tempting, but an ID
        or a name alone does not say that two things are the same. That is
        why `ddigraph match` exists.

???+ question "Question 2 (O1): `ddigraph match` finds a candidate with a score of 0.95. What does ddigraph do with the two nodes?"
    **A.** It merges them into one node.

    **B.** It adds a shared concept to both variables.

    **C.** Nothing: the candidate goes in a file, and the nodes stay as they are.

    **D.** It deletes the node of the older dataset.

    ??? success "Answer"
        **C.** A candidate is a guess, never a fact, even at 0.95. A person,
        or a rule you trust, decides. Then you record the decision in DDI,
        as B describes, but by hand, in the next file you load.

???+ question "Question 3 (O2): Which field of a line of the candidates file tells you which versions of the datasets it was computed from?"
    **A.** `model`

    **B.** `generation`

    **C.** `start`

    **D.** `score`

    ??? success "Answer"
        **B.** `generation` holds the HEADs of the two datasets. A is
        tempting, but `model` names Splink's version and its settings, not
        the data. After you add a new generation, run `match` again.

???+ question "Question 4 (O3): A pair scores 0.89 in one run, and another pair scores 0.77 in a run on other data. What can you say?"
    **A.** The first pair is more likely to be right than the second.

    **B.** Nothing for sure: each run learns from its own data, so scores from two runs do not compare.

    **C.** Both pairs are wrong, since neither scores 1.

    **D.** The second run used a worse seed.

    ??? success "Answer"
        **B.** Splink learns how often other pairs agree from the data of
        each run, so the same kind of pair can score 0.89 in one and 0.77
        in the other, as Exercise 2 showed. Compare scores within one run.
        C is tempting, but a perfect pair rarely scores 1.

???+ question "Question 5 (O4): You lower the threshold from 0.5 to 0. What happens?"
    **A.** You keep fewer pairs, and all of them are right.

    **B.** You keep more pairs: you may miss fewer right pairs, but you keep more wrong ones.

    **C.** Nothing changes, since the scores stay the same.

    **D.** Splink compares more pairs.

    ??? success "Answer"
        **B.** In section 7, going from 0.5 to 0 kept three more pairs: one
        right, two wrong. D is tempting, but the threshold only filters the
        pairs Splink already compared. Blocking decides which pairs it
        compares.

???+ question "Question 6 (O5): The variables `SEX` and `GENDER`, labelled Sex of the person and Gender of the person, get no candidate, even at a threshold of 0. Why?"
    **A.** Their score is exactly 0.

    **B.** Splink never compared them: their names share no first three letters, and their labels no first five.

    **C.** ddigraph leaves out variables whose name changed.

    **D.** The seed was wrong.

    ??? success "Answer"
        **B.** This is blocking. A pair it never compares is never a
        candidate, whatever the threshold. A is tempting, but a threshold of
        0 keeps every pair that was compared, even one that scores 0.

## Check yourself

- [ ] I can say why two files that describe the same variable give two nodes with no link, and why a candidate is a guess, not a fact. (O1)
- [ ] I can find candidates between two datasets of the store with `ddigraph match`, and read the candidates file. (O2)
- [ ] I can read a score as a probability, and say why the same pair can score differently in other data. (O3)
- [ ] I can choose a threshold by counting the right pairs it keeps, the wrong pairs it keeps, and the right pairs it misses. (O4)
- [ ] I can name two ways a true pair can be missed, and check candidates by hand before I record a decision in DDI. (O5)

---

Back to the [course overview](index.md)
