import Refinement.Generated

namespace ChronoRule.Refinement

theorem parity (q : Int) : q.tmod 2 ≠ 0 ↔ q % 2 ≠ 0 := by
  simp only [Int.tmod_eq_emod, Int.dvd_iff_emod_eq_zero]
  split <;> omega

theorem quotient (x d : Int) (hd : 0 < d) :
    x.tdiv d = x / d + if 0 ≤ x ∨ x % d = 0 then 0 else 1 := by
  simp only [Int.tdiv_eq_ediv, Int.dvd_iff_emod_eq_zero, Int.sign_eq_one_of_pos hd]

theorem magnitude (x d : Int) (hd : 0 < d) :
    ((x.tmod d).natAbs : Int) = if 0 ≤ x ∨ x % d = 0 then x % d else d - x % d := by
  have := Int.emod_lt_of_pos x hd
  have := Int.emod_nonneg x (by omega : d ≠ 0)
  simp only [Int.tmod_eq_emod, Int.dvd_iff_emod_eq_zero]
  split <;> omega

theorem signed_round (x d : Int) (m : Mode) (hd : 0 < d) :
    typed x d m = rounded x d m := by
  have hl := Int.emod_nonneg x (by omega : d ≠ 0)
  have hu := Int.emod_lt_of_pos x hd
  by_cases hx : x = 0
  · subst x
    cases m <;> simp [typed, rounded, Int.tdiv_eq_ediv, Int.tmod_eq_emod,hd,show d ≠ 0 by omega, show ¬ 0 > d by omega, show (0:Int) ≠ d by omega]
  cases m <;> simp only [typed, rounded, parity, quotient x d hd, magnitude x d hd,
    reduceCtorEq, if_false, if_true, false_or, true_or, and_true]
  all_goals
    by_cases neg : x < 0
    · rw [Int.sign_eq_neg_one_of_neg neg]
      by_cases he : x % d = 0
      · simp [he, hd, show ¬ (0:Int) > d by omega, show (0:Int) ≠ d by omega]
      · simp only [show ¬0 ≤ x by omega, he, or_self, if_false]
        (repeat' split) <;> omega
    · rw [Int.sign_eq_one_of_pos (by omega : 0 < x)]
      simp only [show 0 ≤ x by omega, true_or, if_true]
      (repeat' split) <;> omega

def fits (z : Int) : Prop := -(2^127) ≤ z ∧ z < 2^127

theorem rounding_range (x d : Int) (m : Mode) (hd : 0 < d) (hx : fits x) :
    fits (rounded x d m) := by
  have hl := Int.emod_nonneg x (by omega : d ≠ 0)
  have hu := Int.emod_lt_of_pos x hd
  have h := Int.ediv_add_emod x d
  have floor_bounds : -(2^127) ≤ x/d ∧ x/d < 2^127 ∧ (x/d = 2^127-1 → x%d = 0) := by
    unfold fits at hx
    by_cases hn : 0 ≤ x/d
    · have := Int.mul_le_mul_of_nonneg_right (by omega : 1 ≤ d) hn
      rw [Int.one_mul] at this
      omega
    · have le := Int.mul_le_mul_of_nonneg_right (by omega : 1 ≤ d)
        (by omega : 0 ≤ -(x/d)-1)
      rw [Int.one_mul,Int.mul_sub,Int.mul_neg,Int.mul_one] at le
      omega
  unfold fits
  cases m <;> simp only [rounded] <;> (repeat' split) <;> omega

theorem core_refines (x d : Int) (hd : 0 < d) (hx : fits x) :
    core x d = checked (rounded x d .even) := by
  have h := rounding_range x d .even hd hx
  rw [← signed_round x d .even hd] at h ⊢
  simp only [typed,reduceCtorEq,false_or,if_false] at h
  simp only [core,typed,show ¬d ≤ 0 by omega,if_false,reduceCtorEq,false_or]
  have guard : ((x.tmod d).natAbs : Int) > d - ((x.tmod d).natAbs : Int) ∨
      (((x.tmod d).natAbs : Int) = d - ((x.tmod d).natAbs : Int) ∧ (x.tdiv d).tmod 2 ≠ 0) ↔
      2 * ((x.tmod d).natAbs : Int) > d ∨
      (2 * ((x.tmod d).natAbs : Int) = d ∧ (x.tdiv d).tmod 2 ≠ 0) := by omega
  simp only [guard]
  split
  · rfl
  · rename_i hg
    rw [if_neg hg] at h
    exact (if_pos h).symm

theorem core_invalid (x d : Int) (bad : d ≤ 0) : core x d = none := by
  simp [core,bad]

theorem division_bounds (x d : Int) (hx : fits x) (hd : 0 < d) (bd : d < 2^127) :
    fits (x.tdiv d) ∧ fits (x.tmod d) ∧ fits ((x.tmod d).natAbs : Int) ∧
    fits (d - ((x.tmod d).natAbs : Int)) := by
  have lo := Int.emod_nonneg x (by omega : d ≠ 0)
  have hi := Int.emod_lt_of_pos x hd
  have f := rounding_range x d .floor hd hx
  have h := Int.ediv_add_emod x d
  have aux : x < 0 → x/d < 0 := by
    intro hn
    exact (Int.ediv_lt_iff_lt_mul hd).mpr (by simp [hn])
  simp only [rounded,fits] at f
  rw [quotient x d hd,magnitude x d hd]
  simp only [Int.tmod_eq_emod,Int.dvd_iff_emod_eq_zero,fits]
  split <;> omega

theorem twice_safe (x d : Int) (hd : 0 < d) (small : d ≤ 10000) :
    fits (2 * ((x.tmod d).natAbs : Int)) := by
  have := Int.emod_nonneg x (by omega : d ≠ 0)
  have := Int.emod_lt_of_pos x hd
  rw [magnitude x d hd]
  unfold fits
  split <;> omega

def product (a b : Int) (d : Nat) (m : Mode) : Option Int :=
  (checked (a*b)).map (fun p => typed p d m)

theorem product_refines (a b : Int) (d : Nat) (m : Mode) (hd : 0 < d) :
    product a b d m = applyOp (.mul d m) a b := by
  simp only [product,applyOp,show d ≠ 0 by omega,if_false]
  cases hp : checked (a*b) with
  | none => rfl
  | some p =>
    have pos : 0 < (d:Int) := by omega
    have bound := rounding_range p d m pos (checked_range hp).2
    change some (typed p d m) = checked (rounded p d m)
    rw [signed_round p d m pos]
    exact (if_pos bound).symm

end ChronoRule.Refinement
