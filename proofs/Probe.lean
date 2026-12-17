import ChronoRule

/-! A line adapter for bounded, trusted test vectors produced by correspondence.py.
All calculations below use the definitions checked in the library. -/
open ChronoRule
deriving instance Inhabited for Window, Row, Edition

private def window (s e : String) : Window :=
  ⟨s.toNat!, if e = "-" then none else some e.toNat!⟩

private def parseRow (s : String) : Row :=
  match s.splitOn "," with
  | [key,a,b,c,d,v] => ⟨key.toNat!,window a b,window c d,v.toInt!⟩
  | _ => panic! "bad row"

private def parseEdition (s : String) : Edition :=
  match s.splitOn ";" with
  | day :: rows => ⟨day.toNat!, rows.map parseRow⟩
  | _ => panic! "bad edition"

private def emitInts (xs : List Int) := String.intercalate "," (xs.map toString)

private def test (line : String) : String :=
  match line.splitOn " " with
  | "A" :: width :: entries =>
    let n := width.toNat!
    let table := (entries.map String.toInt!).toArray
    if n > 8 || table.size != 2^n then "bad-width" else
    let v := fun (m : Nat) => table[m]!
    let ds := transform n v
    let shares := (List.range n).map (share n 840 v)
    emitInts (ds.map Prod.snd) ++ "|" ++ emitInts shares
  | "P" :: on :: cut :: schedules =>
    let eds := schedules.map parseEdition
    match latest cut.toNat! eds with
    | none => "no_edition"
    | some _ =>
      match replay on.toNat! cut.toNat! eds with
      | none => "no_rule"
      | some r => toString r.value
  | "T" :: on :: cut :: rows =>
    let facts := rows.map parseRow
    let sel := selectRow on.toNat! cut.toNat! facts
    let env := environment on.toNat! cut.toNat! (fun _ => facts)
    let e := Expr.bin (.mul 10000 .even) (.input 0) (.lit 1250)
    match sel, eval env e with
    | some r, some x => s!"{r.id},{r.value},{x}"
    | _, _ => "missing_input"
  | ["M",a,b,d,m] =>
    let mode := match m with
      | "floor" => Mode.floor
      | "away" => Mode.away
      | _ => Mode.even
    let e := Expr.bin (.mul d.toNat! mode) (.lit a.toInt!) (.lit b.toInt!)
    match eval (fun _ => none) e with
    | none => "overflow"
    | some z => toString z
  | _ => "bad-format"

def main : IO Unit := do
  let stdin ← IO.getStdin
  repeat
    let s ← stdin.getLine
    if s.isEmpty then break
    IO.println (test s.trim)

