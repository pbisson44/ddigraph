import Ddigraph

/-!
# The axioms of the main theorems

`lake env lean Axioms.lean` prints the axioms each main theorem depends on. Each should list only
Lean's standard ones: `propext`, `Classical.choice` and `Quot.sound`.
-/

#print axioms Ddigraph.Identity.text_injective
#print axioms Ddigraph.Lens.put_get
#print axioms Ddigraph.Lens.get_put
