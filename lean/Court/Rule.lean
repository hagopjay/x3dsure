/-
The one rule that every witness answers to.

A witness gives a reading `s` and says how far the truth can be from it, `e`. We hold a value `r` and allow it to
miss the truth by `d`. The rule compares `r` with `s` and answers fail, pass or unknown. All numbers are integers in
whatever small unit both sides share (a millionth of a metre, 1/65280 of full brightness), so nothing here rounds.
-/
namespace Court

inductive Verdict | pass | fail | unknown
  deriving DecidableEq, Repr

/-- `near a b k`: a and b differ by at most k. -/
def near (a b k : Int) : Prop := a - b ≤ k ∧ b - a ≤ k

instance (a b k : Int) : Decidable (near a b k) := by unfold near; infer_instance

/-- r: what we hold. s: what the witness read. e: its error bar. d: what we tolerate. -/
def rule (r s e d : Int) : Verdict :=
  if e < 0 then .unknown
  else if near r s (d - e) then .pass
  else if ¬ near r s (d + e) then .fail
  else .unknown

theorem rule_eq_pass {r s e d : Int} : rule r s e d = .pass ↔ 0 ≤ e ∧ near r s (d - e) := by
  unfold rule
  by_cases h1 : e < 0
  · simp [h1]; omega
  · by_cases h2 : near r s (d - e)
    · simp [h1, h2]; omega
    · by_cases h3 : near r s (d + e) <;> simp [h1, h2, h3]

theorem rule_eq_fail {r s e d : Int} : rule r s e d = .fail ↔ 0 ≤ e ∧ ¬ near r s (d + e) := by
  unfold rule
  by_cases h1 : e < 0
  · simp [h1]; omega
  · by_cases h2 : near r s (d - e)
    · have h3 : near r s (d + e) := by unfold near at *; omega
      simp [h1, h2, h3]
    · by_cases h3 : near r s (d + e)
      · simp [h1, h2, h3]
      · simp [h1, h2, h3]; omega

/-- **A pass is true.** Wherever the truth lies inside the witness's error bar, the value is within tolerance of it. -/
theorem rule_pass {r s e d t : Int} (h : rule r s e d = .pass) (ht : near t s e) : near r t d := by
  have := rule_eq_pass.mp h; unfold near at *; omega

/-- **A fail is true.** Wherever the truth lies inside the witness's error bar, the value misses it by more than allowed. -/
theorem rule_fail {r s e d t : Int} (h : rule r s e d = .fail) (ht : near t s e) : ¬ near r t d := by
  have := rule_eq_fail.mp h; unfold near at *; omega

/-- **Unknown is honest.** The same evidence fits a truth that would pass and another that would fail. -/
theorem rule_unknown {r s e d : Int} (he : 0 ≤ e) (hd : 0 ≤ d) (h : rule r s e d = .unknown) :
    (∃ t, near t s e ∧ near r t d) ∧ (∃ t, near t s e ∧ ¬ near r t d) := by
  have h1 : ¬ near r s (d - e) := fun q => by have := rule_eq_pass.mpr ⟨he, q⟩; simp [h] at this
  have h2 : near r s (d + e) := Decidable.byContradiction fun q => by have := rule_eq_fail.mpr ⟨he, q⟩; simp [h] at this
  unfold near at *
  refine ⟨?_, ?_⟩
  · by_cases hr : r ≤ s
    · by_cases h3 : s - r ≤ e
      · exact ⟨r, by omega, by omega⟩
      · exact ⟨s - e, by omega, by omega⟩
    · by_cases h3 : r - s ≤ e
      · exact ⟨r, by omega, by omega⟩
      · exact ⟨s + e, by omega, by omega⟩
  · by_cases hr : r ≤ s
    · exact ⟨s + e, by omega, by omega⟩
    · exact ⟨s - e, by omega, by omega⟩

/-- **A better witness never overturns a verdict**: narrowing the bar around the same reading keeps pass and fail. -/
theorem rule_narrow {r s e e' d : Int} (h0 : 0 ≤ e') (h1 : e' ≤ e) (h : rule r s e d ≠ .unknown) :
    rule r s e' d = rule r s e d := by
  cases hv : rule r s e d with
  | pass => have := rule_eq_pass.mp hv; exact rule_eq_pass.mpr ⟨h0, by unfold near at *; omega⟩
  | fail => have := rule_eq_fail.mp hv; exact rule_eq_fail.mpr ⟨h0, by unfold near at *; omega⟩
  | unknown => exact absurd hv h

/-! ### Many readings, some of whose error bars are wrong -/

structure Reading where
  r : Int
  s : Int
  e : Int
  deriving Repr

def Reading.verdict (x : Reading) (d : Int) : Verdict := rule x.r x.s x.e d

/-- How many readings of the list satisfy p. -/
def count {α : Type} (p : α → Bool) : List α → Nat
  | [] => 0
  | x :: xs => (if p x then 1 else 0) + count p xs

theorem count_le_add {α : Type} (p q b : α → Bool) (h : ∀ x, p x = true → q x = true ∨ b x = true) :
    ∀ l : List α, count p l ≤ count q l + count b l
  | [] => by simp [count]
  | x :: xs => by
    have ih := count_le_add p q b h xs
    have hx := h x
    simp only [count]
    cases hp : p x <;> cases hq : q x <;> cases hb : b x <;> simp_all <;> omega

/-- **Light, counted.** Let `truth` be the unseen picture. If at most `k` of the error bars miss it, then of the readings
that fail at least `failed - k` are truly wrong by more than the tolerance. -/
theorem truly_wrong (d : Int) (truth : Reading → Int) (l : List Reading) (k : Nat)
    (hk : count (fun x => ! decide (near (truth x) x.s x.e)) l ≤ k) :
    count (fun x => decide (x.verdict d = .fail)) l - k ≤ count (fun x => ! decide (near x.r (truth x) d)) l := by
  have := count_le_add (fun x : Reading => decide (x.verdict d = .fail)) (fun x => ! decide (near x.r (truth x) d))
    (fun x => ! decide (near (truth x) x.s x.e)) (by
      intro x hx
      by_cases hn : near (truth x) x.s x.e
      · left; have := rule_fail (of_decide_eq_true hx) hn; simp [this]
      · right; simp [hn]) l
  omega

/-- The other side: of the readings that do not pass, plus the bad error bars, the truly wrong ones are at most so many. -/
theorem truly_wrong_le (d : Int) (truth : Reading → Int) (l : List Reading) (k : Nat)
    (hk : count (fun x => ! decide (near (truth x) x.s x.e)) l ≤ k) :
    count (fun x => ! decide (near x.r (truth x) d)) l ≤ count (fun x => ! decide (x.verdict d = .pass)) l + k := by
  have := count_le_add (fun x : Reading => ! decide (near x.r (truth x) d)) (fun x => ! decide (x.verdict d = .pass))
    (fun x => ! decide (near (truth x) x.s x.e)) (by
      intro x hx
      by_cases hn : near (truth x) x.s x.e
      · left
        by_cases hp : x.verdict d = .pass
        · have := rule_pass hp hn; simp [this] at hx
        · simp [hp]
      · right; simp [hn]) l
  omega

/-- The verdict on a whole region: `share` millionths of `total` readings may be off by more than `d`, and at most `k`
error bars are expected to miss. -/
def region (d : Int) (k share total : Nat) (l : List Reading) : Verdict :=
  if l.length ≠ total ∨ total = 0 then .unknown
  else if share * total < (count (fun x => decide (x.verdict d = .fail)) l - k) * 1000000 then .fail
  else if (count (fun x => ! decide (x.verdict d = .pass)) l + k) * 1000000 ≤ share * total then .pass
  else .unknown

/-- **A region that fails is wrong**: more than the allowed share of its readings truly miss. -/
theorem region_fail {d : Int} {k share total : Nat} {l : List Reading} (truth : Reading → Int)
    (hk : count (fun x => ! decide (near (truth x) x.s x.e)) l ≤ k) (h : region d k share total l = .fail) :
    share * total < count (fun x => ! decide (near x.r (truth x) d)) l * 1000000 := by
  have w := truly_wrong d truth l k hk
  unfold region at h
  by_cases h1 : l.length ≠ total ∨ total = 0
  · simp [h1] at h
  · by_cases h2 : share * total < (count (fun x => decide (x.verdict d = .fail)) l - k) * 1000000
    · exact Nat.lt_of_lt_of_le h2 (Nat.mul_le_mul_right _ w)
    · by_cases h3 : (count (fun x => ! decide (x.verdict d = .pass)) l + k) * 1000000 ≤ share * total <;> simp [h1, h2, h3] at h

/-- **A region that passes is right**: no more than the allowed share of its readings truly miss. -/
theorem region_pass {d : Int} {k share total : Nat} {l : List Reading} (truth : Reading → Int)
    (hk : count (fun x => ! decide (near (truth x) x.s x.e)) l ≤ k) (h : region d k share total l = .pass) :
    count (fun x => ! decide (near x.r (truth x) d)) l * 1000000 ≤ share * total := by
  have w := truly_wrong_le d truth l k hk
  unfold region at h
  by_cases h1 : l.length ≠ total ∨ total = 0
  · simp [h1] at h
  · by_cases h2 : share * total < (count (fun x => decide (x.verdict d = .fail)) l - k) * 1000000
    · simp [h1, h2] at h
    · by_cases h3 : (count (fun x => ! decide (x.verdict d = .pass)) l + k) * 1000000 ≤ share * total
      · exact Nat.le_trans (Nat.mul_le_mul_right _ w) h3
      · simp [h1, h2, h3] at h

end Court
