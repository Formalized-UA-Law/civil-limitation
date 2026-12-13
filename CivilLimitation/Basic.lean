/-
Limitation periods of the Civil Code whose length is already a number of
years or months.

A year is not a month count. `Term.eq` compares two lengths only when the
span is the same. One year is therefore not twelve months. `part = 0` means
the article has no numbered `N\.` line before this record.
-/
namespace CivilLimitation

inductive Span
  | year
  | month
deriving Repr, DecidableEq, BEq, Inhabited

structure Term where
  num : Nat
  den : Nat
  span : Span
deriving Repr, DecidableEq, BEq, Inhabited

def Term.wf (t : Term) : Bool :=
  decide (0 < t.num) && decide (0 < t.den) && decide (Nat.gcd t.num t.den = 1)

def Term.eq (a b : Term) : Bool :=
  decide (a.num = b.num) && decide (a.den = b.den) && (a.span == b.span)

structure Limitation where
  code : Nat
  headingOrdinal : Nat
  part : Nat
  index : Nat
  line : Nat
  length : Term
  excluded : Bool
deriving Repr, DecidableEq, BEq

def limitationsOk (xs : List Limitation) (span : Span) : Bool :=
  xs.all fun item =>
    Term.wf item.length && (item.length.span == span) &&
      decide (0 < item.code) && decide (0 < item.headingOrdinal) &&
      decide (0 < item.index) && decide (0 < item.line)

theorem year_is_not_twelve_months :
    Term.eq
        { num := 1, den := 1, span := Span.year }
        { num := 12, den := 1, span := Span.month }
      = false := by decide

/-- For every pair of lengths, a different span makes equality fail. -/
theorem eq_false_on_different_span (a b : Term) (h : a.span ≠ b.span) :
    Term.eq a b = false := by
  rcases a with ⟨na, da, sa⟩
  rcases b with ⟨nb, db, sb⟩
  have hs : (sa == sb) = false := by
    cases sa <;> cases sb <;> first | contradiction | rfl
  unfold Term.eq
  rw [hs]
  cases decide (na = nb) <;> cases decide (da = db) <;> rfl

/-- Every length is equal to itself. -/
theorem eq_refl (a : Term) : Term.eq a a = true := by
  rcases a with ⟨n, d, s⟩
  unfold Term.eq
  rw [decide_eq_true (Eq.refl n), decide_eq_true (Eq.refl d)]
  cases s <;> rfl

end CivilLimitation
