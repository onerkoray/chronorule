import Refinement.Arithmetic

namespace ChronoRule.Refinement

def accumulate (a : Int) : List Int → Option Int
  | [] => some a
  | x :: xs => (checked (a+x)).bind (fun b => accumulate b xs)

theorem accumulation_sound (xs : List Int) (a z : Int)
    (h : accumulate a xs = some z) : z = a + total id xs := by
  induction xs generalizing a with
  | nil => simp [accumulate] at h; simp [total, h]
  | cons x xs ih =>
    cases hc : checked (a+x) with
    | none => simp [accumulate,hc] at h
    | some b =>
      have hb := (checked_range hc).1
      have tail := ih b (by simpa [accumulate,hc] using h)
      simp only [total,id]
      omega

def balanced (delta scale : Int) (shares : List Int) : Option Int := do
  let s ← accumulate 0 shares
  let target ← checked (delta * scale)
  if s = target then some s else none

theorem balance_sound (delta scale z : Int) (shares : List Int)
    (h : balanced delta scale shares = some z) :
    total id shares = delta * scale ∧ fits z ∧ z = delta * scale := by
  cases ha : accumulate 0 shares with
  | none => simp [balanced,ha] at h
  | some s =>
    have sum := accumulation_sound _ _ _ ha
    cases hc : checked (delta * scale) with
    | none => simp [balanced,ha,hc] at h
    | some p =>
      have hp := checked_range hc
      simp [balanced,ha,hc] at h
      unfold fits
      omega

def scale (n : Nat) : Nat :=
  (List.range n).foldl (fun l j => (l*(j+1)) / Nat.gcd l (j+1)) 1

theorem scale_exact (n : Nat) (bound : n ≤ 8) :
    0 < scale n ∧ scale n ∣ 840 ∧ CommonScale n (Int.ofNat (scale n)) := by
  have cases : n=0 ∨ n=1 ∨ n=2 ∨ n=3 ∨ n=4 ∨ n=5 ∨ n=6 ∨ n=7 ∨ n=8 := by omega
  rcases cases with h|h|h|h|h|h|h|h|h <;> subst n <;> refine ⟨by decide, by decide, ?_⟩
  all_goals
    intro k pos le
    have cases : k=1 ∨ k=2 ∨ k=3 ∨ k=4 ∨ k=5 ∨ k=6 ∨ k=7 ∨ k=8 := by omega
    rcases cases with h|h|h|h|h|h|h|h <;> subst k <;> first | omega | decide

theorem scale_efficiency (n : Nat) (bound : n ≤ 8) (v : Nat → Int) :
    total (share n (scale n) v) (List.range n) = (v (2^n-1) - v 0) * (scale n : Int) :=
  efficiency n _ v (scale_exact n bound).2.2

/-- Reproduce the production iteration order with checked integer updates.
The caller supplies the bounded table. -/
def countBits (m n : Nat) :=
  ((List.range n).filter (fun i => m.testBit i)).length

def kernel (v : Array Int) (n : Nat) : Option (Array Int × Array Int) := do
  if n > 8 || v.size != 2^n then return ← none
  let mut ds := v
  for bit in [:n] do
    for mask in [:ds.size] do
      if mask.testBit bit then
        let y ← checked (ds[mask]! - ds[mask ^^^ (1 <<< bit)]!)
        ds := ds.set! mask y
  let denom := scale n
  let mut ss := Array.replicate n (0 : Int)
  for mask in [1:ds.size] do
    let part ← checked (ds[mask]! * (Int.ofNat (denom / countBits mask n)))
    for i in [:n] do
      if mask.testBit i then
        let y ← checked (ss[i]! + part)
        ss := ss.set! i y
  return (ds,ss)

def analyze (v : Array Int) (n : Nat) : Option (Array Int × Array Int) := do
  if n > 8 || v.size != 2^n then return ← none
  let delta ← checked (v.back! - v[0]!)
  let (ds,ss) ← kernel v n
  let _ ← balanced delta (scale n) ss.toList
  return (ds,ss)

theorem accepted_total (v : Array Int) (n : Nat) (ds ss : Array Int)
    (h : analyze v n = some (ds,ss)) :
    total id ss.toList = (v.back! - v[0]!) * (scale n : Int) := by
  unfold analyze at h
  split at h
  · contradiction
  cases hd : checked (v.back! - v[0]!) with
  | none => simp [hd] at h
  | some d =>
    cases hk : kernel v n with
    | none => simp [hd,hk] at h
    | some pair =>
      obtain ⟨x,y⟩ := pair
      cases hb : balanced d (scale n) y.toList with
      | none => simp [hd,hk,hb] at h
      | some z =>
        simp [hd,hk,hb] at h
        rw [← h.2, (checked_range hd).1]
        exact (balance_sound _ _ _ _ hb).1

end ChronoRule.Refinement
