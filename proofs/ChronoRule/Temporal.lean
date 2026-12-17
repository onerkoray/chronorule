import Std

/-! Ordinal civil days after validation. The selector operates on one key.
All upper endpoints are exclusive. A missing upper endpoint is unbounded. -/
namespace ChronoRule

structure Window where
  start : Nat
  stop : Option Nat
  deriving Repr, DecidableEq

def inside (t : Nat) (w : Window) : Bool :=
  decide (w.start ≤ t) && match w.stop with
    | none => true
    | some u => decide (t < u)

structure Row where
  id : Nat
  valid : Window
  known : Window
  value : Int
  deriving Repr, DecidableEq

def visible (t cut : Nat) (r : Row) : Bool :=
  inside t r.valid && inside cut r.known

def maskEnd (cut : Nat) (w : Window) : Window :=
  match w.stop with
  | some u => if u ≤ cut then w else { w with stop := none }
  | none => w

def redact (cut : Nat) (r : Row) : Row := { r with known := maskEnd cut r.known }

def candidates (t cut : Nat) (xs : List Row) : List Row :=
  xs.filter (visible t cut)

def only : List Row → Option Row
  | [r] => some r
  | _ => none

def selectRow (t cut : Nat) (xs : List Row) : Option Row :=
  (only (candidates t cut xs)).map (redact cut)

def view (cut : Nat) (xs : List Row) :=
  (xs.filter (fun r => decide (r.known.start ≤ cut))).map (redact cut)

def Disjoint (a b : Row) : Prop :=
  ∀ t cut, visible t cut a = true → visible t cut b = true → False

theorem halfOpen (t s e : Nat) :
    inside t ⟨s,some e⟩ = true ↔ s ≤ t ∧ t < e := by
  simp [inside]

theorem mask_preserves (cut : Nat) (w : Window) :
    inside cut (maskEnd cut w) = inside cut w := by
  rcases w with ⟨a, _ | b⟩
  · rfl
  by_cases h : b ≤ cut
  · simp [maskEnd,h]
  · simp [maskEnd,h,inside,Nat.lt_of_not_ge h]

theorem mask_idempotent (cut : Nat) (r : Row) :
    redact cut (redact cut r) = redact cut r := by
  rcases r with ⟨i,v,⟨s,_ | e⟩,x⟩
  · rfl
  by_cases h : e ≤ cut <;> simp [redact, maskEnd,h]

theorem closure_hidden (cut s e : Nat) (h : cut < e) :
    maskEnd cut ⟨s,some e⟩ = maskEnd cut ⟨s,none⟩ := by
  simp [maskEnd,Nat.not_le_of_lt h]

theorem future_invisible {cut : Nat} (t : Nat) (r : Row) (h : cut < r.known.start) :
    visible t cut r = false := by
  simp [visible,inside,Nat.not_le_of_lt h]

theorem view_append_future (cut : Nat) (xs ys : List Row)
    (hf : ∀ r ∈ ys, cut < r.known.start) :
    view cut (xs ++ ys) = view cut xs := by
  have hempty : ys.filter (fun r => decide (r.known.start ≤ cut)) = [] := by
    apply List.filter_eq_nil_iff.mpr
    intro r hr
    simp [Nat.not_le_of_lt (hf r hr)]
  simp [view,List.filter_append,hempty]

theorem select_append_future (t cut : Nat) (xs ys : List Row)
    (hf : ∀ r ∈ ys, cut < r.known.start) :
    selectRow t cut (xs ++ ys) = selectRow t cut xs := by
  have hempty : candidates t cut ys = [] := by
    apply List.filter_eq_nil_iff.mpr
    intro r hr
    simp [future_invisible t r (hf r hr)]
  unfold candidates at hempty
  simp [selectRow,candidates,List.filter_append,hempty]

theorem projected_candidates (t cut : Nat) (xs : List Row) :
    candidates t cut (view cut xs) = (candidates t cut xs).map (redact cut) := by
  induction xs with
  | nil => rfl
  | cons r rs ih =>
    have same : visible t cut (redact cut r) = visible t cut r := by
      simp [visible,redact,mask_preserves]
    by_cases known : r.known.start ≤ cut
    · have step : view cut (r :: rs) = redact cut r :: view cut rs := by
        simp [view,known]
      rw [step]
      unfold candidates at *
      cases hx : visible t cut r <;> simp [same,hx,ih]
    · have step : view cut (r :: rs) = view cut rs := by simp [view,known]
      rw [step,ih]
      simp [candidates,future_invisible t r (Nat.lt_of_not_ge known)]

theorem select_view (t cut : Nat) (xs : List Row) :
    selectRow t cut (view cut xs) = selectRow t cut xs := by
  unfold selectRow
  rw [projected_candidates]
  generalize candidates t cut xs = cs
  match cs with
  | [] | [_] | _ :: _ :: _ => simp [only,mask_idempotent]

theorem disjoint_unique {xs : List Row} (h : xs.Pairwise Disjoint) (t cut : Nat) :
    (candidates t cut xs).length ≤ 1 := by
  have hp : (candidates t cut xs).Pairwise Disjoint := h.filter _
  have hv : ∀ r ∈ candidates t cut xs, visible t cut r = true :=
    fun _ hr => (List.mem_filter.mp hr).2
  generalize candidates t cut xs = cs at *
  match cs with
  | [] | [_] => simp
  | a :: b :: rest =>
    exact False.elim ((List.pairwise_cons.mp hp).1 b (by simp) t cut
      (hv a (by simp)) (hv b (by simp)))

theorem selection_exact {xs : List Row} (h : xs.Pairwise Disjoint) (t cut : Nat) (out : Row) :
    selectRow t cut xs = some out ↔
    ∃ r ∈ xs, visible t cut r = true ∧ redact cut r = out := by
  have short := disjoint_unique h t cut
  have aux : selectRow t cut xs = some out ↔
      ∃ r ∈ candidates t cut xs, redact cut r = out := by
    unfold selectRow
    generalize candidates t cut xs = cs at *
    match cs with
    | [] | [_] => simp [only]
    | _ :: _ :: _ => simp at short
  simpa [candidates,and_assoc] using aux

private theorem only_perm {xs ys : List Row} (h : xs.Perm ys) : only xs = only ys := by
  have len := h.length_eq
  match xs, ys with
  | [], [] | _ :: _ :: _, _ :: _ :: _ => rfl
  | [x], [y] =>
    have hy : x ∈ [y] := h.mem_iff.mp (by simp)
    simp at hy
    rw [hy]
  | [], _ :: _ | _ :: _, [] | [_], _ :: _ :: _ | _ :: _ :: _, [_] => simp at len

theorem selection_perm (t cut : Nat) {xs ys : List Row} (h : xs.Perm ys) :
    selectRow t cut xs = selectRow t cut ys := by
  unfold selectRow candidates
  rw [only_perm (h.filter (visible t cut))]

/-- Latest first, as in the reversed validated registry. -/
structure Edition where
  admitted : Nat
  rows : List Row
  deriving Repr

def latest (cut : Nat) (editions : List Edition) :=
  editions.find? (fun e => decide (e.admitted ≤ cut))

def replay (t cut : Nat) (eds : List Edition) : Option Row :=
  (latest cut eds).bind (fun e => selectRow t cut e.rows)

theorem latest_maximal {cut : Nat} {eds : List Edition} {chosen : Edition}
    (sorted : eds.Pairwise (fun a b => b.admitted < a.admitted))
    (found : latest cut eds = some chosen) :
    chosen ∈ eds ∧ chosen.admitted ≤ cut ∧
    ∀ e ∈ eds, e.admitted ≤ cut → e.admitted ≤ chosen.admitted := by
  refine ⟨List.mem_of_find?_eq_some found, by simpa using (List.find?_some (p := fun e : Edition => decide (e.admitted ≤ cut)) found), ?_⟩
  induction eds with
  | nil => simp [latest] at found
  | cons a rest ih =>
    obtain ⟨first,others⟩ := List.pairwise_cons.mp sorted
    by_cases h : a.admitted ≤ cut
    · simp [latest,List.find?,h] at found
      subst chosen
      intro e he _
      rcases List.mem_cons.mp he with rfl | hr
      · exact Nat.le_refl _
      · exact Nat.le_of_lt (first e hr)
    · have tail : latest cut rest = some chosen := by
        simpa [latest,List.find?,h] using found
      intro e he ok
      rcases List.mem_cons.mp he with rfl | hr
      · exact False.elim (h ok)
      · exact ih others tail e hr ok

theorem replay_future (t cut : Nat) (new old : List Edition)
    (hf : ∀ e ∈ new, cut < e.admitted) :
    replay t cut (new ++ old) = replay t cut old := by
  induction new with
  | nil => rfl
  | cons a rest ih =>
    have ha := Nat.not_le_of_lt (hf a (by simp))
    have ht := ih (fun e h => hf e (by simp [h]))
    simpa [replay, latest, List.find?, ha] using ht

theorem no_fallback {t cut : Nat} {e : Edition} {eds : List Edition}
    (h : latest cut eds = some e) (gap : candidates t cut e.rows = []) :
    replay t cut eds = none := by
  simp [replay,h,selectRow,gap,only]

end ChronoRule
