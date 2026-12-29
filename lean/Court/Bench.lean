/-
The bench: many findings, one verdict.

A finding names what was asked, whether the answer is needed, where the evidence came from, what the answer was and how
strong the method is. The verdict of the bench is fail if any needed answer is fail, pass if every needed answer is
pass, and unknown otherwise.
-/
import Court.Rule
namespace Court

/-- How far a pass reaches: 0 opinion, 1 sampled, 2 bounded, 3 certified, 4 proved. -/
structure Finding where
  needed : Bool
  source : Nat
  verdict : Verdict
  strength : Nat
  deriving Repr

def bench (l : List Finding) : Verdict :=
  if l.any (fun f => f.needed && decide (f.verdict = .fail)) then .fail
  else if l.any (·.needed) && l.all (fun f => ! f.needed || decide (f.verdict = .pass)) then .pass
  else .unknown

theorem bench_fail {l : List Finding} : bench l = .fail ↔ ∃ f ∈ l, f.needed = true ∧ f.verdict = .fail := by
  unfold bench; split
  · rename_i h; simp only [List.any_eq_true, Bool.and_eq_true, decide_eq_true_eq] at h; simpa using h
  · rename_i h; simp only [List.any_eq_true, Bool.and_eq_true, decide_eq_true_eq] at h
    constructor
    · intro q; split at q <;> cases q
    · intro q; exact absurd q h

/-- **Nothing slips through.** A pass means that something was asked and that every needed answer is a pass: no crash,
time-out or missing witness can hide inside it. -/
theorem bench_pass {l : List Finding} (h : bench l = .pass) :
    (∃ f ∈ l, f.needed = true) ∧ ∀ f ∈ l, f.needed = true → f.verdict = .pass := by
  unfold bench at h; split at h
  · cases h
  · split at h
    · rename_i q; simp only [Bool.and_eq_true, List.any_eq_true, List.all_eq_true, Bool.or_eq_true, Bool.not_eq_true', decide_eq_true_eq] at q
      refine ⟨q.1, fun f hf hn => ?_⟩
      cases q.2 f hf with
      | inl a => simp [hn] at a
      | inr a => exact a
    · cases h

/-- **An empty court acquits nobody.** -/
theorem bench_nil : bench [] = .unknown := rfl

/-- **The order of the witnesses does not matter.** -/
theorem bench_perm {l m : List Finding} (h : l.Perm m) : bench l = bench m := by
  have e1 : ∀ p : Finding → Bool, l.any p = m.any p := fun p => by
    rw [Bool.eq_iff_iff]; simp only [List.any_eq_true]; exact ⟨fun ⟨x, a, b⟩ => ⟨x, h.mem_iff.mp a, b⟩, fun ⟨x, a, b⟩ => ⟨x, h.mem_iff.mpr a, b⟩⟩
  have e2 : ∀ p : Finding → Bool, l.all p = m.all p := fun p => by
    rw [Bool.eq_iff_iff]; simp only [List.all_eq_true]; exact ⟨fun q x a => q x (h.mem_iff.mpr a), fun q x a => q x (h.mem_iff.mp a)⟩
  unfold bench; rw [e1, e1, e2]

/-- **No later witness can undo a fail.** -/
theorem bench_fail_stays {l m : List Finding} (h : bench l = .fail) : bench (l ++ m) = .fail := by
  rw [bench_fail] at *; obtain ⟨f, a, b⟩ := h; exact ⟨f, List.mem_append_left m a, b⟩

/-! ### Independence: a copy of a witness is not a second witness -/

/-- The distinct sources among the needed passes. -/
def sources : List Finding → List Nat
  | [] => []
  | f :: l => if f.needed && decide (f.verdict = .pass) && ! (sources l).contains f.source then f.source :: sources l else sources l

def independent (l : List Finding) : Nat := (sources l).length

theorem sources_nodup : ∀ l, (sources l).Nodup
  | [] => List.nodup_nil
  | f :: l => by
    simp only [sources]; split
    · rename_i h; simp only [Bool.and_eq_true, Bool.not_eq_true', List.contains_eq_mem, decide_eq_false_iff_not] at h
      exact List.nodup_cons.mpr ⟨h.2, sources_nodup l⟩
    · exact sources_nodup l

/-- **Calling the same source twice counts once.** -/
theorem copy_counts_once (f : Finding) (l : List Finding) (h : f.source ∈ sources l) : independent (f :: l) = independent l := by
  simp [independent, sources, h]

/-! ### Strength: the weakest link -/

def strength : List Finding → Nat
  | [] => 4
  | f :: l => if f.needed then min f.strength (strength l) else strength l

/-- **The whole is never surer than any part it needs.** -/
theorem strength_le : ∀ (l : List Finding) (f : Finding), f ∈ l → f.needed = true → strength l ≤ f.strength
  | [], _, h, _ => by cases h
  | g :: l, f, h, hn => by
    simp only [strength]; cases List.mem_cons.mp h with
    | inl e => subst e; simp only [hn, ite_true]; exact Nat.min_le_left ..
    | inr e => have := strength_le l f e hn; split
               · exact Nat.le_trans (Nat.min_le_right ..) this
               · exact this

end Court
