import Refinement.Bounded

open ChronoRule ChronoRule.Refinement

private def emit (a : Array Int) := String.intercalate "," (a.toList.map toString)

-- Only trusted local test vectors produced by refinement.py.
private def replay (s : String) : String :=
  match s.splitOn " " with
  | ["C",n,d] =>
    match core n.toInt! d.toInt! with
    | some z => toString z
    | none => "invalid_divisor"
  | ["M",a,b,d,m] =>
    let mode := if m = "even" then Mode.even else if m = "floor" then Mode.floor else Mode.away
    match product a.toInt! b.toInt! d.toNat! mode with
    | some z => toString z
    | none => "overflow"
  | "A" :: n :: vals =>
    match analyze (vals.map String.toInt!).toArray n.toNat! with
    | none => "effect_overflow"
    | some (ds,ss) => emit ds ++ "|" ++ emit ss
  | _ => "invalid"

def main : IO Unit := do
  let stdin ← IO.getStdin
  repeat
    let line ← stdin.getLine
    if line.isEmpty then break
    IO.println (replay line.trim)
