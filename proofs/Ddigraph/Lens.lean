/-!
# The memory lens keeps PutGet and GetPut

A model of `MemoryLens` (`src/ddigraph/lens/memory.py`) for one dataset, and the two laws that
`tests/lens_laws.py` checks on every lens:

* PutGet (`put_get`): write a chunk to an empty lens, read it back, and get the chunk, in key
  order.
* GetPut (`get_put`): write back what a read gives, and the lens is as it was.

The lens holds a finite map from key to node. A node is opaque except for its key, so a write puts
each node of the chunk under its key, in place of the node there, and a read gives the nodes in key
order. Keys are strings, ordered by code point, as Python orders them.

What the code does that the model does not:

* several datasets, each with its own memberships, and the read of every dataset at once;
* stubs, which never change a stored node, and the filling of a stub by a real node;
* relationships, and the check that both ends of one are written or stored;
* type labels by flavor, and the properties the spec owns for each label, which a write sets while
  it keeps the ones a user set;
* the checks that refuse a stream, the dry run and the purge;
* reads in chunks of 200 nodes, the Dataset node first. A read here gives one chunk, and a stream
  is its chunks written in order (`write_append`).
-/

namespace Ddigraph.Lens

variable {Node : Type} (key : Node → String)

/-- One dataset in the memory lens: a finite map from key to node. It is held as its nodes in
strictly increasing key order, so it has one node per key. -/
structure Store where
  /-- The nodes, in key order. -/
  nodes : List Node
  /-- Keys strictly increase. -/
  sorted : nodes.Pairwise (fun a b => key a < key b)

/-- The empty lens. -/
def Store.empty : Store key := ⟨[], List.Pairwise.nil⟩

/-- Put a node into a list in key order, in place of a node with the same key. -/
def insertNode (n : Node) : List Node → List Node
  | [] => [n]
  | m :: ms =>
    if key n < key m then n :: m :: ms
    else if key n = key m then n :: ms
    else m :: insertNode n ms

/-! ## The order of keys -/

theorem key_lt_of_not_lt_of_ne {a b : String} (h : ¬a < b) (ne : a ≠ b) : b < a := by
  apply Classical.byContradiction
  intro h'
  exact ne (String.le_antisymm (String.not_lt.mp h') (String.not_lt.mp h))

theorem key_le_of_lt {a b : String} (h : a < b) : a ≤ b :=
  String.not_lt.mp (String.lt_asymm h)

/-! ## Insertion -/

theorem mem_insertNode {n x : Node} {l : List Node} (h : x ∈ insertNode key n l) :
    x = n ∨ x ∈ l := by
  induction l with
  | nil => simpa [insertNode] using h
  | cons m ms ih =>
    unfold insertNode at h
    split at h
    · simpa using h
    · split at h
      · simp only [List.mem_cons] at h
        rcases h with h | h
        · exact Or.inl h
        · exact Or.inr (List.mem_cons_of_mem _ h)
      · simp only [List.mem_cons] at h
        rcases h with h | h
        · exact Or.inr (by simp [h])
        · rcases ih h with h | h
          · exact Or.inl h
          · exact Or.inr (List.mem_cons_of_mem _ h)

theorem sorted_insertNode (n : Node) {l : List Node} (h : l.Pairwise (fun a b => key a < key b)) :
    (insertNode key n l).Pairwise (fun a b => key a < key b) := by
  induction l with
  | nil => simp [insertNode]
  | cons m ms ih =>
    rw [List.pairwise_cons] at h
    unfold insertNode
    split
    · next lt =>
      refine List.pairwise_cons.mpr ⟨?_, List.pairwise_cons.mpr h⟩
      intro x hx
      rcases List.mem_cons.mp hx with rfl | hx
      · exact lt
      · exact String.lt_trans lt (h.1 x hx)
    · split
      · next eq =>
        refine List.pairwise_cons.mpr ⟨?_, h.2⟩
        intro x hx
        rw [eq]
        exact h.1 x hx
      · next lt eq =>
        refine List.pairwise_cons.mpr ⟨?_, ih h.2⟩
        intro x hx
        rcases mem_insertNode key hx with rfl | hx
        · exact key_lt_of_not_lt_of_ne lt eq
        · exact h.1 x hx

/-- A node whose key the list does not hold joins it. -/
theorem insertNode_perm {n : Node} {l : List Node} (h : ∀ m ∈ l, key m ≠ key n) :
    (insertNode key n l).Perm (n :: l) := by
  induction l with
  | nil => simp [insertNode]
  | cons m ms ih =>
    unfold insertNode
    split
    · exact List.Perm.refl _
    · split
      · next eq => exact absurd eq.symm (h m (by simp))
      · exact ((ih fun x hx => h x (List.mem_cons_of_mem _ hx)).cons m).trans
          (List.Perm.swap n m ms)

/-- A node the list already holds leaves it as it is. -/
theorem insertNode_of_mem {n : Node} {l : List Node}
    (sorted : l.Pairwise (fun a b => key a < key b)) (h : n ∈ l) : insertNode key n l = l := by
  induction l with
  | nil => contradiction
  | cons m ms ih =>
    rw [List.pairwise_cons] at sorted
    unfold insertNode
    rcases List.mem_cons.mp h with rfl | h
    · simp [String.lt_irrefl]
    · have lt := sorted.1 n h
      simp [String.lt_asymm lt, String.ne_of_lt lt |>.symm, ih sorted.2 h]

/-! ## Write and read -/

/-- Write one node: put it under its key. -/
def Store.put (s : Store key) (n : Node) : Store key :=
  ⟨insertNode key n s.nodes, sorted_insertNode key n s.sorted⟩

/-- Write a chunk: each node in turn, so a later node of the same key wins. -/
def write (s : Store key) (chunk : List Node) : Store key :=
  chunk.foldl (Store.put key) s

/-- Read the dataset: its nodes, in key order. -/
def read (s : Store key) : List Node := s.nodes

/-- Writing two chunks is writing them as one. -/
theorem write_append (s : Store key) (first second : List Node) :
    write key s (first ++ second) = write key (write key s first) second :=
  List.foldl_append

theorem write_perm {s : Store key} {chunk : List Node}
    (distinct : chunk.Pairwise (fun a b => key a ≠ key b))
    (fresh : ∀ m ∈ s.nodes, ∀ n ∈ chunk, key m ≠ key n) :
    (write key s chunk).nodes.Perm (s.nodes ++ chunk) := by
  induction chunk generalizing s with
  | nil => simp [write]
  | cons n rest ih =>
    rw [List.pairwise_cons] at distinct
    have joins := insertNode_perm key fun m hm => fresh m hm n (by simp)
    have fresh' : ∀ m ∈ (s.put key n).nodes, ∀ x ∈ rest, key m ≠ key x := by
      intro m hm x hx
      rcases List.mem_cons.mp (joins.mem_iff.mp hm) with rfl | hm
      · exact distinct.1 x hx
      · exact fresh m hm x (List.mem_cons_of_mem _ hx)
    exact (ih distinct.2 fresh').trans
      ((joins.append_right rest).trans (List.perm_middle.symm))

theorem eq_of_key_eq {l : List Node} (distinct : l.Pairwise (fun a b => key a ≠ key b))
    {a b : Node} (ha : a ∈ l) (hb : b ∈ l) (h : key a = key b) : a = b := by
  induction l with
  | nil => contradiction
  | cons x xs ih =>
    rw [List.pairwise_cons] at distinct
    rcases List.mem_cons.mp ha with rfl | ha' <;> rcases List.mem_cons.mp hb with rfl | hb'
    · rfl
    · exact absurd h (distinct.1 b hb')
    · exact absurd h.symm (distinct.1 a ha')
    · exact ih distinct.2 ha' hb'

/-! ## The laws -/

/-- PutGet: write a chunk of distinct keys to an empty lens, and reading it back gives the chunk,
in key order. The law in `tests/lens_laws.py` also holds when a node comes twice with the same
content, as `ddigraph.conform.canonical` keeps one copy; this theorem does not cover that case. -/
theorem put_get (chunk : List Node) (distinct : (chunk.map key).Nodup) :
    read key (write key (Store.empty key) chunk) =
      chunk.mergeSort (fun a b => decide (key a ≤ key b)) := by
  have distinct' : chunk.Pairwise (fun a b => key a ≠ key b) := List.pairwise_map.mp distinct
  have written : (read key (write key (Store.empty key) chunk)).Perm chunk := by
    exact write_perm key distinct' (by simp [Store.empty])
  apply List.Perm.eq_of_pairwise (le := fun a b => decide (key a ≤ key b) = true)
  · intro a b ha hb hab hba
    simp only [decide_eq_true_eq] at hab hba
    exact eq_of_key_eq key distinct' (written.mem_iff.mp ha)
      ((List.mergeSort_perm _ _).mem_iff.mp hb) (String.le_antisymm hab hba)
  · exact (write key (Store.empty key) chunk).sorted.imp fun h => decide_eq_true (key_le_of_lt h)
  · apply List.pairwise_mergeSort
    · intro a b c hab hbc
      simp only [decide_eq_true_eq] at hab hbc ⊢
      exact String.le_trans hab hbc
    · intro a b
      simpa using String.le_total (key a) (key b)
  · exact written.trans (List.mergeSort_perm _ _).symm

theorem write_of_mem {s : Store key} {chunk : List Node} (h : ∀ n ∈ chunk, n ∈ s.nodes) :
    write key s chunk = s := by
  induction chunk with
  | nil => rfl
  | cons n rest ih =>
    have same : s.put key n = s := by
      cases s
      simp only [Store.put, Store.mk.injEq]
      exact insertNode_of_mem key ‹_› (h n (by simp))
    simp only [write, List.foldl_cons, same]
    exact ih fun x hx => h x (List.mem_cons_of_mem _ hx)

/-- GetPut: write back what a read gives, and the lens is as it was. -/
theorem get_put (s : Store key) : write key s (read key s) = s :=
  write_of_mem key fun _ h => h

end Ddigraph.Lens
