/-! The guard-door controller of the-room.x3d, and why it is safe for ever.
World: a door, any number of people, a counter of parts made (no upper limit).
At one instant any list of events may arrive, in any order. -/
inductive Ev | opn | close | enter | leave | reset | start | tick deriving DecidableEq, Repr
structure S where
  door : Bool      -- controller's view: is the door open
  run : Bool
  cleared : Bool
  occ : Nat        -- controller's head count
  parts : Nat
deriving DecidableEq, Repr
def init : S := ⟨false, false, false, 0, 0⟩
/-- version 3, the rules in the file -/
def step (s : S) : Ev → S
  | .opn   => { s with door := true, run := false, cleared := false }
  | .close => { s with door := false }
  | .enter => { s with occ := s.occ + 1, run := false, cleared := false }
  | .leave => { s with occ := s.occ - 1 }
  | .reset => if s.occ = 0 then { s with cleared := true } else s
  | .start => if s.door = false ∧ s.cleared = true ∧ s.occ = 0 then { s with run := true, cleared := false } else s
  | .tick  => if s.run then { s with parts := s.parts + 1 } else s
/-- version 2: entering is counted but does not stop the robot -/
def step2 (s : S) : Ev → S
  | .enter => { s with occ := s.occ + 1 }
  | e => step s e
def Safe (s : S) : Prop := s.run = true → s.occ = 0
theorem step_safe (s : S) (h : Safe s) (e : Ev) : Safe (step s e) := by
  cases e <;> simp_all [Safe, step] <;> (try split) <;> simp_all <;> (try omega)
/-- any list of events, of any length, in any order -/
theorem always_safe (es : List Ev) : Safe (es.foldl step init) := by
  have : ∀ (es : List Ev) (s : S), Safe s → Safe (es.foldl step s) := by
    intro es; induction es with
    | nil => intro s h; exact h
    | cons e es ih => intro s h; exact ih _ (step_safe s h e)
  exact this es init (by simp [Safe, init])
/-- version 2 breaks: the witness is the machine's own counterexample -/
theorem v2_breaks : ¬ Safe ([.opn, .reset, .close, .start, .enter].foldl step2 init) := by
  simp [Safe, step2, step, init]
/-- and in the order the file lists its ROUTEs, the same instant is harmless -/
theorem v2_file_order : Safe ([.opn, .reset, .close, .enter, .start].foldl step2 init) := by
  simp [Safe, step2, step, init]
/-- the safe controller can still do its job -/
theorem v3_works : ([.reset, .start, .tick].foldl step init).parts = 1 := by decide
#print axioms always_safe
#print axioms v2_breaks
