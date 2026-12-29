/-
Certificates about the scene itself. Something else, fast and untrusted, finds the certificate. The functions here only
check it, and the theorems say what a successful check means.
-/
namespace Court

/-! ### A closed skin -/

/-- Half-edge `h` belongs to triangle `h / 3`; it runs from its corner to the next one. `tri` lists the corners. -/
def start (tri : Array Nat) (h : Nat) : Nat := tri.getD h 0
def stop (tri : Array Nat) (h : Nat) : Nat := tri.getD (3 * (h / 3) + (h + 1) % 3) 0

def closedAt (tri twin : Array Nat) (h : Nat) : Bool :=
  let t := twin.getD h 0
  decide (t < tri.size) && decide (twin.getD t 0 = h) && decide (t ≠ h) && decide (start tri h = stop tri t) && decide (stop tri h = start tri t)

def allBelow (n : Nat) (p : Nat → Bool) : Bool := Nat.all n fun i _ => p i

theorem allBelow_spec {n : Nat} {p : Nat → Bool} (h : allBelow n p = true) : ∀ i, i < n → p i = true := by
  intro i hi; unfold allBelow at h; rw [Nat.all_eq_finRange_all] at h; exact (List.all_eq_true.mp h) ⟨i, hi⟩ (List.mem_finRange _)

def closed (tri twin : Array Nat) : Bool := decide (tri.size % 3 = 0) && decide (0 < tri.size) && allBelow tri.size (closedAt tri twin)

/-- A skin is closed when its half-edges fall into pairs that run along the same edge in opposite directions. -/
def Closed (tri : Array Nat) : Prop :=
  ∃ twin : Nat → Nat, ∀ h, h < tri.size →
    twin h < tri.size ∧ twin (twin h) = h ∧ twin h ≠ h ∧ start tri h = stop tri (twin h) ∧ stop tri h = start tri (twin h)

/-- **No holes and no turned faces.** If the check succeeds, every side of every triangle meets exactly one partner that
runs the other way. -/
theorem closed_sound {tri twin : Array Nat} (h : closed tri twin = true) : Closed tri := by
  simp only [closed, Bool.and_eq_true] at h
  refine ⟨fun k => twin.getD k 0, fun k hk => ?_⟩
  have := allBelow_spec h.2 k hk
  simp only [closedAt, Bool.and_eq_true, decide_eq_true_eq] at this
  exact ⟨this.1.1.1.1, this.1.1.1.2, this.1.1.2, this.1.2, this.2⟩

/-- A side that no other side answers. -/
def hole (tri : Array Nat) (h : Nat) : Bool :=
  decide (h < tri.size) && allBelow tri.size fun g => ! (decide (start tri g = stop tri h) && decide (stop tri g = start tri h))

/-- **One unanswered side is enough**: the skin is not closed, whoever looks. -/
theorem hole_sound {tri : Array Nat} {h : Nat} (q : hole tri h = true) : ¬ Closed tri := by
  intro ⟨twin, c⟩
  simp only [hole, Bool.and_eq_true, decide_eq_true_eq] at q
  obtain ⟨a, _, _, d, e⟩ := c h q.1
  have := allBelow_spec q.2 (twin h) a
  simp [← d, ← e] at this

/-! ### Wires that come to rest -/

/-- `wires` are pairs (from, to); `rank` orders the nodes so that every wire climbs. -/
def climbs (wires : List (Nat × Nat)) (rank : Nat → Nat) : Bool := wires.all fun w => decide (rank w.1 < rank w.2)

inductive Path (wires : List (Nat × Nat)) : Nat → Nat → Nat → Prop
  | nil (a) : Path wires a a 0
  | step {a b c n} : (a, b) ∈ wires → Path wires b c n → Path wires a c (n + 1)

theorem climbs_path {wires rank} (h : climbs wires rank = true) {a b n} (p : Path wires a b n) : rank a + n ≤ rank b := by
  induction p with
  | nil => simp
  | step hw _ ih => have := List.all_eq_true.mp h _ hw; simp only [decide_eq_true_eq] at this; omega

/-- **No event can come back to where it started**, so every cascade ends. -/
theorem no_loop {wires rank} (h : climbs wires rank = true) {a n} (p : Path wires a a n) : n = 0 := by
  have := climbs_path h p; omega

/-- **How long a cascade can get** is known in advance. -/
theorem cascade_bound {wires rank} (h : climbs wires rank = true) {m} (hm : ∀ x, rank x ≤ m) {a b n} (p : Path wires a b n) : n ≤ m := by
  have := climbs_path h p; have := hm b; omega

/-! ### Names that lead somewhere -/

def bound (defs uses : List Nat) : Bool := uses.all fun u => defs.contains u

theorem bound_sound {defs uses : List Nat} (h : bound defs uses = true) : ∀ u ∈ uses, u ∈ defs := by
  intro u hu; have := List.all_eq_true.mp h u hu; simpa using this

end Court
