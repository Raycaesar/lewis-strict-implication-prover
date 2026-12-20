# C11 from C10 and C12

[Certificate S5-002](S5-002.json) · [Checked rendering](S5-002.txt) · [Catalogue](catalogue.json)

## Source and attribution

The [working scan](../../../Strict_Implication/Symbolic%20Logic_Lewis_Langford_1959.pdf)
of Lewis and Langford’s *Symbolic Logic* identifies itself on the title page
as the second edition. The copyright page dates the Century Company first
edition to 1932 and the corrected Dover edition to 1959. The references
below use printed pages in that scan. The frozen source ID remains LL1932.

The last sentence of Appendix II, p. 492, footnote 1 credits Y. T. Shen
(Shen Yuting) with the proof of **(14) on p. 498**. That credit does not
extend to (12), (13) or the modern certificate steps below.

Page 497 gives C10.1 in implication and equivalence forms. Page 498
assumes A1–A8 or B1–B9 for the paragraph covering (12)–(14). Page 501
lists the two S5 presentations based on B1–B7. The checked expansion
uses fewer primitive postulates than the printed B-series background.
Its reachable instances use B1, B2, B3, B4, B6, B7, C10 and C12.
McKinsey’s argument supplies double negation without primitive B5.

## Reading item (14)

The printed proof starts with (a). The rendering puts the proof of the
equivalence first because it is the first parent of the final replacement.

| Printed argument | Certificate nodes | Rendered lines | Reconstruction |
| --- | --- | --- | --- |
| C12 with ◇p for p, giving (a) | n70 | 70 | ◇p ⥽ ∼◇∼◇◇p |
| C10.1, forward direction from p. 497 (b) | n34–n41 | 34–41 | Instantiate C10 at ∼p and derive ◇◇p ⥽ ◇p. |
| C10.1, converse from 18.4 | n67 | 67 | Substitute ◇p for p to obtain ◇p ⥽ ◇◇p. |
| C10.1, equivalence | n68–n69 | 68–69 | Adjoin n41 and n67 in order and contract DEF_EQUIV_S to ◇◇p ≡ₛ ◇p. |
| Replace inside (a) to obtain C11 | n71 | 71 | Sb on n69 and n70 gives ◇p ⥽ ∼◇∼◇p. |

The printed equality of the two consequents is implemented directly by
one left-to-right Sb at `["right", "arg", "arg", "arg"]`. This selects
only ◇◇p under ∼◇∼. Neither implication alone licenses the replacement.

## Direction

For `C10_C12_DERIVE_C11` in [systems.yaml](../../../spec/systems.yaml),
a proof using C11 starts in `S5_PRIMARY_B1_B7_C11`. The replacement for
that primitive must check in `S5_ALT_B1_B7_C10_C12`. Only the latter
basis appears in S5-002. The catalogue records both endpoints. This
certificate recovers C11 at p. Separate [primary-basis proofs](../#s5-recoveries)
recover C10 and C12 at p.
