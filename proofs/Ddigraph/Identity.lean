/-!
# The identity text form is injective

A model of `text` in `ddigraph.urn` (`src/ddigraph/urn/__init__.py`), and the proof that two
identities with the same text form are the same identity (`text_injective`).

A text form is the identity's segments joined by `:`. The first segments name the kind; the others
are its components, each percent-encoded, and a `Derived` ordinal in decimal. An encoded component
holds no `:`, so splitting the text form on `:` gives back the segments, and each segment gives back
its component.

What the model leaves out:

* A Python `str` holds code points, lone surrogates included. A Lean `String` holds Unicode scalar
  values only, so the model starts from the UTF-8 bytes of a component. `text` cannot encode a lone
  surrogate as UTF-8 and raises, so every component it accepts has a model.
* The model gives the text form as a list of bytes. The text form is ASCII, so its bytes and its
  characters are one to one.
* `text` refuses an empty component. The model writes one, and the proof does not need components
  to be non-empty, so it covers more than `text` writes.
* The ordinal is a `UInt64`, from 0 to 2^64 - 1 by its type, where `text` checks the range of a
  Python `int` and refuses a `bool`.
* The key is a BLAKE3 hash of the text form (`ddigraph.urn.key`). The proof is about the text form,
  not the hash.
-/

namespace Ddigraph.Identity

/-- An identity, of one of the three kinds of `ddigraph.urn`. -/
inductive Identity where
  /-- A DDI URN: `urn:ddi:{agency}:{id}:{version}`. -/
  | urn (agency id version : String)
  /-- An ID unique within one dataset: `urn:ddigraph:scoped:{dataset}:{local_id}`. -/
  | scoped (dataset localId : String)
  /-- An element without an ID of its own:
  `urn:ddigraph:derived:{parent_key}:{role}:{content_hash}:{ordinal}`. -/
  | derived (parentKey role contentHash : String) (ordinal : UInt64)

/-- The byte of `:`, which separates the segments of a text form. -/
def colon : UInt8 := 58

/-- The byte of `%`, which starts an escape. -/
def percent : UInt8 := 37

/-- The UTF-8 bytes of a string. -/
def utf8 (s : String) : List UInt8 := s.toUTF8.data.toList

/-- Whether a byte stays as it is: `A-Z a-z 0-9 - . _ ~`, as in Python's `quote(s, safe="")`. -/
def unreserved (b : UInt8) : Bool :=
  let n := b.toNat
  (65 ≤ n && n ≤ 90) || (97 ≤ n && n ≤ 122) || (48 ≤ n && n ≤ 57) ||
    n == 45 || n == 46 || n == 95 || n == 126

/-- The uppercase hex digit of a number from 0 to 15. -/
def hexDigit (d : Nat) : UInt8 :=
  if d < 10 then (48 + d).toUInt8 else (55 + d).toUInt8

/-- One byte, percent-encoded: the byte itself if it is unreserved, `%XX` otherwise. -/
def encodeByte (b : UInt8) : List UInt8 :=
  if unreserved b then [b] else [percent, hexDigit (b.toNat / 16), hexDigit (b.toNat % 16)]

/-- Bytes, percent-encoded one by one. -/
def encode : List UInt8 → List UInt8
  | [] => []
  | b :: bs => encodeByte b ++ encode bs

/-- A component: its UTF-8 bytes, percent-encoded. -/
def component (s : String) : List UInt8 := encode (utf8 s)

/-- The byte of a decimal digit. -/
def digit (d : Nat) : UInt8 := (48 + d).toUInt8

/-- A natural number in decimal, with no sign and no leading zero. -/
def decimal (n : Nat) : List UInt8 :=
  if n < 10 then [digit n] else decimal (n / 10) ++ [digit (n % 10)]
termination_by n
decreasing_by omega

/-- The segments of a text form: the kind's prefix, then the components. -/
def segments : Identity → List (List UInt8)
  | .urn agency id version =>
    [utf8 "urn", utf8 "ddi", component agency, component id, component version]
  | .scoped dataset localId =>
    [utf8 "urn", utf8 "ddigraph", utf8 "scoped", component dataset, component localId]
  | .derived parentKey role contentHash ordinal =>
    [utf8 "urn", utf8 "ddigraph", utf8 "derived", component parentKey, component role,
      component contentHash, decimal ordinal.toNat]

/-- The text form: the segments, joined by `:`. -/
def text (identity : Identity) : List UInt8 := [colon].intercalate (segments identity)

/-- Split bytes on `:`, as Python's `str.split(":")` does: `n` colons give `n + 1` parts. -/
def split : List UInt8 → List (List UInt8)
  | [] => [[]]
  | b :: bs =>
    let parts := split bs
    if b = colon then [] :: parts else (b :: parts.headD []) :: parts.tail

/-! ## Percent-encoding -/

theorem hexDigit_toNat {d : Nat} (h : d < 16) :
    (hexDigit d).toNat = if d < 10 then 48 + d else 55 + d := by
  unfold hexDigit
  split <;> simp [Nat.toUInt8, UInt8.toNat_ofNat'] <;> omega

theorem hexDigit_injective {d e : Nat} (hd : d < 16) (he : e < 16)
    (h : hexDigit d = hexDigit e) : d = e := by
  have h' := congrArg UInt8.toNat h
  rw [hexDigit_toNat hd, hexDigit_toNat he] at h'
  split at h' <;> split at h' <;> omega

theorem hexDigit_ne_colon {d : Nat} (h : d < 16) : hexDigit d ≠ colon := by
  intro h'
  have h'' := congrArg UInt8.toNat h'
  rw [hexDigit_toNat h] at h''
  simp [colon] at h''
  split at h'' <;> omega

theorem colon_not_unreserved : unreserved colon = false := by decide

theorem percent_not_unreserved : unreserved percent = false := by decide

theorem encodeByte_ne_nil (b : UInt8) : encodeByte b ≠ [] := by
  unfold encodeByte
  split <;> simp

/-- The encoding is a prefix code: the first byte of an encoded byte says how long it is. -/
theorem encodeByte_append_inj {a b : UInt8} {x y : List UInt8}
    (h : encodeByte a ++ x = encodeByte b ++ y) : a = b ∧ x = y := by
  unfold encodeByte at h
  split at h <;> split at h
  · simpa using h
  · next ha _ =>
    simp only [List.cons_append, List.nil_append, List.cons.injEq] at h
    rw [h.1] at ha
    simp [percent_not_unreserved] at ha
  · next hb =>
    simp only [List.cons_append, List.nil_append, List.cons.injEq] at h
    rw [← h.1] at hb
    simp [percent_not_unreserved] at hb
  · simp only [List.cons_append, List.nil_append, List.cons.injEq, true_and] at h
    obtain ⟨hi, lo, rest⟩ := h
    have ha := a.toNat_lt
    have hb := b.toNat_lt
    have hi' := hexDigit_injective (by omega) (by omega) hi
    have lo' := hexDigit_injective (by omega) (by omega) lo
    exact ⟨UInt8.toNat_inj.mp (by omega), rest⟩

/-- Percent-encoding is injective. -/
theorem encode_injective {xs ys : List UInt8} (h : encode xs = encode ys) : xs = ys := by
  induction xs generalizing ys with
  | nil =>
    cases ys with
    | nil => rfl
    | cons b bs => simp [encode, encodeByte_ne_nil] at h
  | cons a as ih =>
    cases ys with
    | nil => simp [encode, encodeByte_ne_nil] at h
    | cons b bs =>
      obtain ⟨rfl, rest⟩ := encodeByte_append_inj h
      rw [ih rest]

theorem colon_not_mem_encodeByte (b : UInt8) : colon ∉ encodeByte b := by
  unfold encodeByte
  split
  · next hb =>
    simp only [List.mem_singleton]
    intro h
    rw [← h, colon_not_unreserved] at hb
    contradiction
  · have := b.toNat_lt
    simp only [List.mem_cons, List.not_mem_nil, or_false, not_or]
    refine ⟨by decide, ?_, ?_⟩
    · exact (hexDigit_ne_colon (by omega)).symm
    · exact (hexDigit_ne_colon (by omega)).symm

/-- An encoded component holds no `:`. -/
theorem colon_not_mem_encode (bs : List UInt8) : colon ∉ encode bs := by
  induction bs with
  | nil => simp [encode]
  | cons b bs ih =>
    simp only [encode, List.mem_append, not_or]
    exact ⟨colon_not_mem_encodeByte b, ih⟩

/-! ## Components -/

/-- A string's UTF-8 bytes give it back. -/
theorem utf8_injective {s t : String} (h : utf8 s = utf8 t) : s = t := by
  unfold utf8 at h
  rw [Array.toList_inj] at h
  exact String.toByteArray_inj.mp (by simpa using ByteArray.ext h)

/-- Two strings with the same component are the same string. -/
theorem component_injective {s t : String} (h : component s = component t) : s = t :=
  utf8_injective (encode_injective h)

theorem colon_not_mem_component (s : String) : colon ∉ component s :=
  colon_not_mem_encode _

/-! ## Decimal -/

/-- Read decimal digits back into a number. -/
def value (digits : List UInt8) : Nat :=
  digits.foldl (fun n d => 10 * n + (d.toNat - 48)) 0

theorem digit_toNat {d : Nat} (h : d < 10) : (digit d).toNat = 48 + d := by
  simp [digit, Nat.toUInt8, UInt8.toNat_ofNat']
  omega

/-- Reading the decimal form of a number gives the number back. -/
theorem value_decimal (n : Nat) : value (decimal n) = n := by
  induction n using Nat.strongRecOn with
  | _ n ih =>
    unfold decimal
    split
    · next h => simp [value, digit_toNat h]
    · next h =>
      have := ih (n / 10) (by omega)
      simp only [value, List.foldl_append, List.foldl_cons, List.foldl_nil] at this ⊢
      rw [this, digit_toNat (by omega)]
      omega

/-- The decimal form of a natural number is injective. -/
theorem decimal_injective {m n : Nat} (h : decimal m = decimal n) : m = n := by
  rw [← value_decimal m, ← value_decimal n, h]

theorem colon_not_mem_decimal (n : Nat) : colon ∉ decimal n := by
  induction n using Nat.strongRecOn with
  | _ n ih =>
    unfold decimal
    split
    · next h =>
      simp only [List.mem_singleton]
      intro h'
      have := congrArg UInt8.toNat h'
      rw [digit_toNat h] at this
      simp [colon] at this
      omega
    · next h =>
      simp only [List.mem_append, List.mem_singleton, not_or]
      refine ⟨ih (n / 10) (by omega), ?_⟩
      intro h'
      have := congrArg UInt8.toNat h'
      rw [digit_toNat (by omega)] at this
      simp [colon] at this
      omega

/-! ## Splitting -/

/-- Bytes without a `:` split into one part. -/
theorem split_of_colon_free {s : List UInt8} (h : colon ∉ s) : split s = [s] := by
  induction s with
  | nil => rfl
  | cons b bs ih =>
    simp only [List.mem_cons, not_or] at h
    simp [split, ih h.2, Ne.symm h.1]

/-- A `:` after bytes without one ends the first part. -/
theorem split_append {s rest : List UInt8} (h : colon ∉ s) :
    split (s ++ colon :: rest) = s :: split rest := by
  induction s with
  | nil => simp [split]
  | cons b bs ih =>
    simp only [List.mem_cons, not_or] at h
    simp [split, ih h.2, Ne.symm h.1]

/-- Splitting on `:` gives back the segments, when none of them holds a `:`. -/
theorem split_intercalate {parts : List (List UInt8)} (ne : parts ≠ [])
    (h : ∀ part ∈ parts, colon ∉ part) : split ([colon].intercalate parts) = parts := by
  induction parts with
  | nil => contradiction
  | cons part rest ih =>
    cases rest with
    | nil => simp [split_of_colon_free (h part (by simp))]
    | cons next rest =>
      rw [List.intercalate_cons_cons, List.append_assoc, List.singleton_append,
        split_append (h part (by simp)), ih (by simp)]
      intro p hp
      exact h p (List.mem_cons_of_mem _ hp)

/-! ## The text form -/

/-- No segment of a text form holds a `:`. -/
theorem segments_colon_free (identity : Identity) :
    ∀ part ∈ segments identity, colon ∉ part := by
  cases identity <;>
    simp [segments, colon_not_mem_component, colon_not_mem_decimal] <;> decide

/-- A text form has segments. -/
theorem segments_ne_nil (identity : Identity) : segments identity ≠ [] := by
  cases identity <;> simp [segments]

/-- The segments give back the identity: the prefix names the kind, and each component and the
ordinal come back from their segments. -/
theorem segments_injective {a b : Identity} (h : segments a = segments b) : a = b := by
  have urn_ne : utf8 "ddi" ≠ utf8 "ddigraph" := by decide
  have kind_ne : utf8 "scoped" ≠ utf8 "derived" := by decide
  cases a <;> cases b <;> simp only [segments, List.cons.injEq, true_and] at h
  case urn.urn =>
    obtain ⟨agency, id, version, -⟩ := h
    rw [component_injective agency, component_injective id, component_injective version]
  case scoped.scoped =>
    obtain ⟨dataset, localId, -⟩ := h
    rw [component_injective dataset, component_injective localId]
  case derived.derived =>
    obtain ⟨parentKey, role, contentHash, ordinal, -⟩ := h
    rw [component_injective parentKey, component_injective role,
      component_injective contentHash, UInt64.toNat_inj.mp (decimal_injective ordinal)]
  case urn.scoped | urn.derived => exact absurd h.1 urn_ne
  case scoped.urn | derived.urn => exact absurd h.1 (Ne.symm urn_ne)
  case scoped.derived => exact absurd h.1 kind_ne
  case derived.scoped => exact absurd h.1 (Ne.symm kind_ne)

/-- Two identities with the same text form are the same identity. -/
theorem text_injective {a b : Identity} (h : text a = text b) : a = b := by
  apply segments_injective
  rw [← split_intercalate (segments_ne_nil a) (segments_colon_free a),
    ← split_intercalate (segments_ne_nil b) (segments_colon_free b)]
  exact congrArg split h

end Ddigraph.Identity
