import ChronoRule.Temporal

namespace ChronoRule

/-! Eager expression semantics after name, type and unit checking.
Missing inputs and failed bounds have no successful derivation. -/

inductive Mode where
  | even | away | floor
  deriving Repr

inductive Op where
  | add | sub | min | max
  | mul (divisor : Nat) (mode : Mode)
  deriving Repr

inductive Expr where
  | lit (n : Int)
  | input (key : Nat)
  | bin (op : Op) (left right : Expr)
  | choose (left right yes no : Expr)
  deriving Repr

abbrev Env := Nat → Option Int

def checked (x : Int) : Option Int :=
  if -(2^127) ≤ x ∧ x < 2^127 then some x else none

def rounded (x d : Int) (mode : Mode) : Int :=
  let lo := x / d
  let rem2 := 2 * (x % d)
  match mode with
  | .floor => lo
  | .away => if rem2 < d ∨ (rem2 = d ∧ x < 0) then lo else lo + 1
  | .even => if rem2 < d ∨ (rem2 = d ∧ lo % 2 = 0) then lo else lo + 1

def applyOp (op : Op) (a b : Int) : Option Int :=
  match op with
  | .add => checked (a+b)
  | .sub => checked (a-b)
  | .min => checked (min a b)
  | .max => checked (max a b)
  | .mul d m =>
    if d = 0 then none
    else (checked (a*b)).bind fun p => checked (rounded p d m)

def eval (env : Env) : Expr → Option Int
  | .lit x => checked x
  | .input k => (env k).bind checked
  | .bin op a b => do
    let x ← eval env a
    let y ← eval env b
    applyOp op x y
  | .choose a b c d => do
    let x ← eval env a
    let y ← eval env b
    let u ← eval env c
    let v ← eval env d
    return if x ≥ y then u else v

inductive Derives (env : Env) : Expr → Int → Prop where
  | literal : checked x = some z → Derives env (.lit x) z
  | read : env k = some x → checked x = some z → Derives env (.input k) z
  | binary : Derives env a x → Derives env b y → applyOp op x y = some z →
      Derives env (.bin op a b) z
  | branch : Derives env a x → Derives env b y → Derives env c u → Derives env d v →
      Derives env (.choose a b c d) (if x ≥ y then u else v)

theorem sound {env : Env} {e : Expr} {z : Int} (h : Derives env e z) :
    eval env e = some z := by
  induction h with
  | literal hz => exact hz
  | read hx hz => simp [eval,hx,hz]
  | binary _ _ hz ha hb => simp [eval,ha,hb,hz]
  | branch _ _ _ _ ha hb hc hd => simp [eval,ha,hb,hc,hd]

theorem complete {env : Env} {e : Expr} {z : Int} (h : eval env e = some z) :
    Derives env e z := by
  induction e generalizing z with
  | lit => exact .literal h
  | input k =>
    cases hx : env k with
    | none => simp [eval,hx] at h
    | some x => exact .read hx (by simpa [eval,hx] using h)
  | bin op a b ha hb =>
    cases hx : eval env a with
    | none => simp [eval,hx] at h
    | some x =>
      cases hy : eval env b with
      | none => simp [eval,hx,hy] at h
      | some y => exact .binary (ha hx) (hb hy) (by simpa [eval,hx,hy] using h)
  | choose a b c d ha hb hc hd =>
    cases hx : eval env a with
    | none => simp [eval,hx] at h
    | some x =>
      cases hy : eval env b with
      | none => simp [eval,hx,hy] at h
      | some y =>
        cases hu : eval env c with
        | none => simp [eval,hx,hy,hu] at h
        | some u =>
          cases hv : eval env d with
          | none => simp [eval,hx,hy,hu,hv] at h
          | some v =>
            have hz : (if x ≥ y then u else v) = z := by simpa [eval,hx,hy,hu,hv] using h
            rw [← hz]
            exact .branch (ha hx) (hb hy) (hc hu) (hd hv)

theorem deterministic {env : Env} {e : Expr} {x y : Int}
    (a : Derives env e x) (b : Derives env e y) : x = y :=
  Option.some.inj ((sound a).symm.trans (sound b))

theorem product_before_scale (d : Nat) (m : Mode) (a b : Int)
    (overflow : a*b < -(2^127) ∨ 2^127 ≤ a*b) :
    applyOp (.mul d m) a b = none := by
  have h : checked (a*b) = none := by
    unfold checked
    split <;> first | rfl | omega
  simp [applyOp,h]

theorem checked_range {v z : Int} (h : checked v = some z) :
    v = z ∧ -(2^127) ≤ z ∧ z < 2^127 := by
  unfold checked at h
  split at h <;> simp_all

theorem result_in_range {env : Env} {e : Expr} {z : Int} (h : Derives env e z) :
    -(2^127) ≤ z ∧ z < 2^127 := by
  induction h with
  | literal hz => exact (checked_range hz).2
  | read _ hz => exact (checked_range hz).2
  | @binary a x b y op z _ _ hz _ _ =>
    cases op with
    | mul d m =>
      by_cases hd : d = 0
      · simp [applyOp,hd] at hz
      cases hp : checked (x*y) with
      | none => simp [applyOp,hd,hp] at hz
      | some p => exact (checked_range (v := rounded p d m) (by simpa [applyOp,hd,hp] using hz)).2
    | _ => exact (checked_range hz).2
  | branch _ _ _ _ _ _ u v =>
    split <;> assumption

abbrev Ledger := Nat → List Row

def environment (t cut : Nat) (xs : Ledger) : Env :=
  fun k => (selectRow t cut (xs k)).map Row.value

theorem context_equivalent (t cut : Nat) (xs ys : Ledger)
    (same : ∀ k, (view cut (xs k)).Perm (view cut (ys k))) :
    environment t cut xs = environment t cut ys := by
  funext k
  have eq := selection_perm t cut (same k)
  rw [select_view,select_view] at eq
  simp [environment,eq]

theorem no_future_effect (t cut : Nat) (xs later : Ledger) (e : Expr)
    (future : ∀ k, ∀ r ∈ later k, cut < r.known.start) :
    eval (environment t cut (fun k => xs k ++ later k)) e =
    eval (environment t cut xs) e := by
  have eq := context_equivalent t cut (fun k => xs k ++ later k) xs
    (by intro k; rw [view_append_future cut (xs k) (later k) (future k)])
  rw [eq]

end ChronoRule
