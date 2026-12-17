import Std

/-! Equal division of subset dividends. Arithmetic here is mathematical Int.
The empty term belongs to the baseline. Player numbers start at zero. -/
namespace ChronoRule

abbrev Term := List Nat × Int

def total {α : Type} (f : α → Int) : List α → Int
  | [] => 0
  | x :: xs => f x + total f xs

private theorem total_append {α : Type} (f : α → Int) (xs ys : List α) :
    total f (xs ++ ys) = total f xs + total f ys := by
  induction xs with
  | nil => simp [total]
  | cons x xs ih => simp only [List.cons_append,total,ih]; omega

private theorem total_map {α β : Type} (f : β → Int) (g : α → β) (xs : List α) :
    total f (xs.map g) = total (fun i => f (g i)) xs := by
  induction xs <;> simp_all [total]

private theorem total_add {α : Type} (g h : α → Int) (xs : List α) :
    total (fun i => g i + h i) xs = total g xs + total h xs := by
  induction xs with
  | nil => simp [total]
  | cons x xs ih => simp only [total,ih]; omega

private theorem total_zero {α : Type} (xs : List α) :
    total (fun _ => 0) xs = 0 := by
  induction xs <;> simp_all [total]

private theorem commute {α β : Type} (g : α → β → Int) (xs : List α) (ys : List β) :
    total (fun x => total (g x) ys) xs =
    total (fun y => total (fun x => g x y) xs) ys := by
  induction xs with
  | nil => simp [total,total_zero]
  | cons x xs ih => simp only [total,ih,total_add]

/-- Low half followed by the transform of high-minus-low, in binary mask order. -/
def transform : Nat → (Nat → Int) → List Term
  | 0, v => [([],v 0)]
  | n+1, v =>
    transform n v ++ (transform n (fun m => v (m+2^n) - v m)).map
      (fun t => (n :: t.1,t.2))

theorem transform_length (n : Nat) (v : Nat → Int) :
    (transform n v).length = 2^n := by
  induction n generalizing v with
  | zero => rfl
  | succ n ih => simp [transform,ih,Nat.pow_succ,Nat.mul_two]

theorem reconstruct_top (n : Nat) (v : Nat → Int) :
    total Prod.snd (transform n v) = v (2^n-1) := by
  induction n generalizing v with
  | zero => simp [transform,total]
  | succ n ih =>
    rw [transform,total_append,total_map]
    change total Prod.snd (transform n v) +
      total Prod.snd (transform n (fun m => v (m+2^n) - v m)) = _
    rw [ih,ih]
    have h : 2^n - 1 + 2^n = 2^(n+1)-1 := by
      rw [Nat.pow_succ]
      have := Nat.two_pow_pos n
      omega
    rw [h]
    omega

/-- The index of a coalition described by a Boolean membership predicate. -/
def encode (keep : Nat → Bool) : Nat → Nat
  | 0 => 0
  | n+1 => encode keep n + (if keep n then 2^n else 0)

def restrictTerm (keep : Nat → Bool) (p : Term) : Int :=
  if p.1.all keep then p.2 else 0

theorem reconstruct_any (n : Nat) (v : Nat → Int) (keep : Nat → Bool) :
    total (restrictTerm keep) (transform n v) = v (encode keep n) := by
  induction n generalizing v with
  | zero => simp [transform,total,restrictTerm,encode]
  | succ n ih =>
    rw [transform,total_append,total_map,ih,encode]
    cases h : keep n with
    | false =>
      simp only [restrictTerm,List.all_cons,h,Bool.false_and,Bool.false_eq_true,
        if_false,total_zero,Int.add_zero,Nat.add_zero]
    | true =>
      have step := ih (fun m => v (m+2^n) - v m)
      simp only [restrictTerm,List.all_cons,h,Bool.true_and,if_true] at step ⊢
      unfold restrictTerm at step
      rw [step]
      omega

def baseline (p : Term) : Int := if p.1.isEmpty then p.2 else 0

theorem reconstruct_base (n : Nat) (v : Nat → Int) :
    total baseline (transform n v) = v 0 := by
  induction n generalizing v with
  | zero => simp [transform,total,baseline]
  | succ n ih =>
    rw [transform,total_append,total_map,ih]
    change v 0 + total (fun _ => 0) _ = v 0
    simp [total_zero]

theorem support_bound (n : Nat) (v : Nat → Int) (p : Term) (h : p ∈ transform n v) :
    p.1.length ≤ n ∧ (∀ i ∈ p.1, i < n) ∧ p.1.Nodup := by
  induction n generalizing v p with
  | zero =>
    simp [transform] at h
    subst p
    simp
  | succ n ih =>
    rw [transform,List.mem_append] at h
    rcases h with left | right
    · obtain ⟨a,b,c⟩ := ih v p left
      exact ⟨by omega,fun i hi => Nat.lt_succ_of_lt (b i hi),c⟩
    · obtain ⟨q,hq,rfl⟩ := List.mem_map.mp right
      obtain ⟨a,b,c⟩ := ih _ q hq
      have absent : n ∉ q.1 := fun hn => (Nat.lt_irrefl n) (b n hn)
      refine ⟨Nat.succ_le_succ a,?_,List.nodup_cons.mpr ⟨absent,c⟩⟩
      intro i hi
      rcases List.mem_cons.mp hi with rfl | mem
      · omega
      · exact Nat.lt_succ_of_lt (b i mem)

/-- A term pays the same integer number of scaled units to each member. -/
def part (scale : Int) (p : Term) : Int :=
  if p.1.isEmpty then 0 else p.2 * (scale / (p.1.length : Int))

def credit (scale : Int) (p : Term) (i : Nat) : Int :=
  total (fun j => if j = i then part scale p else 0) p.1

def share (n : Nat) (scale : Int) (v : Nat → Int) (i : Nat) :=
  total (fun p => credit scale p i) (transform n v)

private theorem range_hit (n j : Nat) (z : Int) :
    total (fun i => if j = i then z else 0) (List.range n) =
      if j < n then z else 0 := by
  induction n with
  | zero => simp [total]
  | succ n ih =>
    rw [List.range_succ,total_append,ih]
    simp only [total]
    split <;> split <;> split <;> omega

private theorem all_hits (n : Nat) (ids : List Nat) (z : Int)
    (h : ∀ i ∈ ids, i < n) :
    total (fun i => total (fun j => if j = i then z else 0) ids) (List.range n)
    = z * (ids.length : Int) := by
  rw [commute (fun i j => if j = i then z else 0)]
  induction ids with
  | nil => simp [total]
  | cons a xs ih =>
    have ha := h a (by simp)
    have ht := ih (fun i hi => h i (by simp [hi]))
    rw [total,ht,range_hit,if_pos ha,List.length_cons,Int.natCast_succ,Int.mul_add]
    omega

def CommonScale (n : Nat) (s : Int) : Prop :=
  ∀ k : Nat, 0 < k → k ≤ n → (s / k) * k = s

private theorem term_balance (n : Nat) (s : Int) (scale : CommonScale n s)
    (p : Term) (bound : p.1.length ≤ n) (ok : ∀ i ∈ p.1, i < n) :
    total (credit s p) (List.range n) = (p.2 - baseline p) * s := by
  unfold credit
  rw [all_hits n p.1 (part s p) ok]
  rcases p with ⟨ids,d⟩
  cases ids with
  | nil => simp [part,baseline]
  | cons a xs =>
    have hs := scale (a::xs).length (by simp) bound
    simp only [baseline,part,List.isEmpty_cons,Bool.false_eq_true,if_false,Int.sub_zero]
    rw [Int.mul_assoc,hs]

private theorem sum_balance (n : Nat) (s : Int) (v : Nat → Int) (scale : CommonScale n s)
    (ps : List Term) (h : ∀ p ∈ ps, p ∈ transform n v) :
    total (fun p => total (credit s p) (List.range n)) ps =
      (total Prod.snd ps - total baseline ps) * s := by
  induction ps with
  | nil => simp [total]
  | cons p ps ih =>
    obtain ⟨b,ok,_⟩ := support_bound n v p (h p (by simp))
    have ht := ih (fun q hq => h q (by simp [hq]))
    simp only [total,term_balance n s scale p b ok,ht,Int.sub_mul,Int.add_mul]
    omega

theorem efficiency (n : Nat) (s : Int) (v : Nat → Int) (scale : CommonScale n s) :
    total (share n s v) (List.range n) = (v (2^n-1) - v 0) * s := by
  unfold share
  rw [commute (fun i p => credit s p i)]
  rw [sum_balance n s v scale _ (fun _ hp => hp),reconstruct_top,reconstruct_base]

theorem scale840 (n : Nat) (h : n ≤ 8) : CommonScale n 840 := by
  intro k pos le
  have cases : k=1 ∨ k=2 ∨ k=3 ∨ k=4 ∨ k=5 ∨ k=6 ∨ k=7 ∨ k=8 := by omega
  rcases cases with h|h|h|h|h|h|h|h <;> subst k <;> decide

theorem bounded_efficiency (n : Nat) (h : n ≤ 8) (v : Nat → Int) :
    total (share n 840 v) (List.range n) = (v (2^n-1) - v 0) * 840 :=
  efficiency n 840 v (scale840 n h)

end ChronoRule
