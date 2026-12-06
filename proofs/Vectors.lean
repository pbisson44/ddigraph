import Lean.Data.Json
import Ddigraph.Identity

/-!
# The test vectors

`lake exe vectors vectors.json` reads the identities in `vectors.json` and prints the text form of
each, one per line. `tests/test_proofs.py` compares each line with `ddigraph.urn.text` of the same
identity, so the model and the code are checked against each other.
-/

open Lean (Json)
open Ddigraph.Identity

/-- Read an identity from JSON, tagged as msgspec writes a `ddigraph.urn.Identity`. -/
def identityOf (json : Json) : Except String Identity := do
  let field (name : String) : Except String String := json.getObjValAs? String name
  match ← field "type" with
  | "urn" => return .urn (← field "agency") (← field "id") (← field "version")
  | "scoped" => return .scoped (← field "dataset") (← field "local_id")
  | "derived" =>
    let ordinal ← json.getObjValAs? Nat "ordinal"
    if ordinal < UInt64.size then
      return .derived (← field "parent_key") (← field "role") (← field "content_hash")
        ordinal.toUInt64
    else
      throw s!"An ordinal must be from 0 to 2^64 - 1: {ordinal}"
  | other => throw s!"Not an identity type: {other}"

def main (args : List String) : IO UInt32 := do
  let [path] := args
    | IO.eprintln "usage: vectors VECTORS.json"
      return 2
  let json ← IO.ofExcept (Json.parse (← IO.FS.readFile path))
  let stdout ← IO.getStdout
  for item in ← IO.ofExcept json.getArr? do
    let identity ← IO.ofExcept (identityOf item)
    stdout.write ⟨(text identity ++ [10]).toArray⟩
  return 0
