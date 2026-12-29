/-
x3d-court: reads evidence, applies the proved rules, prints verdicts.
Input is lines of words; `-` in a name stands for nothing special. Everything decided here is decided by a function in
`Court/` about which a theorem is proved. Reading the text and printing are ordinary, unproved code.

  rule NAME needed source strength r s e d              one reading against one value
  light NAME needed source strength d atMostWrong share total   then `total` lines `r s e`: fails if more than share/1000000 of the readings are provably wrong
  skin NAME needed source                                then a line of corners and a line of partners (or one number: a side that nothing answers)
  wires NAME needed source                               then a line `from to from to ...` and a line of ranks
  names NAME needed source                               then a line of definitions and a line of uses
  given NAME needed source strength pass|fail|unknown    an answer from a tool outside this program
-/
import Court
open Court

def Court.Verdict.word : Verdict → String | .pass => "pass" | .fail => "fail" | .unknown => "unknown"
def ofWord : String → Verdict | "pass" => .pass | "fail" => .fail | _ => .unknown
def ints (s : String) : List Int := (s.splitOn " ").filterMap String.toInt?
def nats (s : String) : List Nat := (s.splitOn " ").filterMap String.toNat?

partial def readings (h : IO.FS.Stream) (n : Nat) (acc : List Reading) : IO (List Reading) := do
  if n = 0 then return acc
  let l ← h.getLine
  if l.isEmpty then return acc
  match ints l.trimAscii.toString with
  | [r, s, e] => readings h (n - 1) (⟨r, s, e⟩ :: acc)
  | _ => readings h (n - 1) acc

partial def loop (h : IO.FS.Stream) (acc : List Finding) : IO (List Finding) := do
  let line ← h.getLine
  if line.isEmpty then return acc
  let w := (line.trimAscii.toString.splitOn " ").filter (· ≠ "")
  let say (name : String) (needed : String) (src : String) (st : Nat) (v : Verdict) (more : String) : IO (List Finding) := do
    IO.println s!"{name} {v.word}{more}"
    return ⟨needed = "1", src.toNat?.getD 0, v, st⟩ :: acc
  match w with
  | ["rule", name, nd, src, st, r, s, e, d] =>
    let v := match r.toInt?, s.toInt?, e.toInt?, d.toInt? with | some r, some s, some e, some d => rule r s e d | _, _, _, _ => .unknown
    loop h (← say name nd src (st.toNat?.getD 0) v "")
  | ["given", name, nd, src, st, v] => loop h (← say name nd src (st.toNat?.getD 0) (ofWord v) "")
  | ["light", name, nd, src, st, d, k, share, total] =>
    let n := total.toNat?.getD 0
    let l ← readings h n []
    let d := d.toInt?.getD 0; let k := k.toNat?.getD n
    let f := count (fun x => decide (x.verdict d = .fail)) l; let p := count (fun x => decide (x.verdict d = .pass)) l
    let v := region d k (share.toNat?.getD 0) n l
    loop h (← say name nd src (st.toNat?.getD 0) v s!" failed {f} passed {p} of {n} certainly-wrong {f - k}")
  | ["skin", name, nd, src] =>
    let a := (nats (← h.getLine).trimAscii.toString).toArray; let b := (nats (← h.getLine).trimAscii.toString).toArray
    loop h (← say name nd src 4 (if closed a b then .pass else if b.size = 1 && hole a (b.getD 0 0) then .fail else .unknown) "")
  | ["wires", name, nd, src] =>
    let rec pairs : List Nat → List (Nat × Nat) | a :: b :: l => (a, b) :: pairs l | _ => []
    let ws := pairs (nats (← h.getLine).trimAscii.toString); let r := (nats (← h.getLine).trimAscii.toString).toArray
    loop h (← say name nd src 4 (if climbs ws (fun i => r.getD i 0) then .pass else .unknown) "")
  | ["names", name, nd, src] =>
    let a := nats (← h.getLine).trimAscii.toString; let b := nats (← h.getLine).trimAscii.toString
    loop h (← say name nd src 4 (if bound a b then .pass else .fail) "")
  | _ => loop h acc

def main : IO Unit := do
  let l ← loop (← IO.getStdin) []
  IO.println s!"= {(bench l).word} strength {strength l} independent {independent l}"
