import ChronoRule

open ChronoRule
set_option maxRecDepth 8000

private def early : Row := ⟨1,⟨10,some 20⟩,⟨5,some 15⟩,700⟩
private def revised : Row := ⟨2,⟨10,some 20⟩,⟨15,none⟩,600⟩
private def base : Edition := ⟨5,[early]⟩
private def gap : Edition := ⟨8,[]⟩
private def toy (m : Nat) : Int := if m = 3 then 1 else 0

-- Each line also generates a separate, intentionally rejected false goal.
example : ¬ (inside 20 early.valid = true) := by decide
example : ¬ (visible 12 5 early = false) := by decide
example : ¬ (visible 12 14 revised = true) := by decide
example : ¬ (selectRow 12 14 [early,revised] = some early) := by decide
example : ¬ (selectRow 12 15 [early,revised] = none) := by decide
example : ¬ (replay 12 9 [gap,base] = replay 12 9 [base]) := by decide
example : ¬ (eval (fun _ => none) (.choose (.lit 1) (.lit 0) (.lit 3) (.input 0)) = some 3) := by decide
example : ¬ (rounded (-5) 2 .even = -3) := by decide
example : ¬ (applyOp (.mul 10000 .even) (2^126) 2 = some (rounded (2^127) 10000 .even)) := by decide
example : ¬ (share 2 840 toy 0 = 0) := by decide
example : ¬ (total (share 2 1 toy) (List.range 2) = toy 3 - toy 0) := by decide

