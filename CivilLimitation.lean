import CivilLimitation.Basic
import CivilLimitation.Generated

open CivilLimitation.Generated

/-
`lake build` elaborates every theorem.
These commands record the axioms of one theorem of each kind.
`tools/verify.py` prints the axioms of every theorem.
-/

#print axioms limitation_years_wf
#print axioms limitation_months_wf
#print axioms limitation_year_count
#print axioms limitation_month_count
#print axioms CivilLimitation.year_is_not_twelve_months
