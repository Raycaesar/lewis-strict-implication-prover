# Feys and the normalized S4 recovery

## Reading the scan

Robert Feys, *Modal Logics*, edited with some complements by Joseph Dopp,
[local scan](../Strict_Implication/feys_modal_logic.pdf). The table follows
the page images. Each pair gives the printed page and the one-based PDF page.
Sections 32 and 33 work in Feys's System 1° and the native constructions
below check in normalized S1. The book supplies historical comparisons.
The frozen YAML determines the formulas and the permitted proof operations.

On p. 44 the single arrow → (30.32) is material, M(X,Y) = ∼(X ∧ ∼Y).
The double arrow ⇒ is strict, I(X,Y) = X ⥽ Y. Write E for the printed
⇔ (strict equivalence ≡ₛ), N(X) = ∼◇∼X for printed □X and C(X,Y) = X ∧ Y.
All equations here describe notation. M and N build ordinary trees.
In the table A denotes I(p,q).

| Pages | Labels | Printed content in this notation and printed argument |
|---|---|---|
| 44 / 64 | 30.22, 30.23, 30.24 | Adjunction, detachment for ⇒, and replacement of Q by P given E(P,Q). Compare Ad, Smp and directed single-occurrence Sb. |
| 44 / 64 | 30.34, 30.35, 30.36 | I(p,q) abbreviates ∼◇(p ∧ ∼q), E(p,q) pairs I(p,q) and I(q,p), □p abbreviates N(p). |
| 50 / 70 | 31.32, 31.34 | E(∼∼p,p) proved in both directions using 31.31 and replacement. E(A,I(∼q,∼p)) follows by 31.31 and 31.32. Our double equivalence faces the other way. |
| 52 / 72 | 32.02 | E(A,N(M(p,q))) from 32.01 by 30.32. The first line of the 32.01 proof cites 30.32 even though the displayed strict expansion matches 30.34. |
| 53 / 73 | 32.111, 32.12 | I(p ∧ q,r) strictly equivalent respectively to I(q ∧ ∼r,∼p) and I(p,M(q,r)). The first uses reassociation, permutation and double negation. The second cites 31.51 for the material rewrite. Both conclude by 30.34. |
| 54 / 74 | 32.311, 32.32 | From I(P,Q) and I(Q ∧ S,R) infer I(P ∧ S,R), via 32.31 and rule 31.02. Three consecutive strict arrows jointly strictly imply the endpoint arrow, by two syllogisms, 32.311 and rearrangement. |
| 55 / 75 | 33.11, 33.31 | E(N(p),I(∼p,p)) via disjunction idempotence, 31.32, 31.19 and a final citation to 32.02. I(A ∧ N(p),N(q)) via 32.32, permutation, contraposition, idempotence and 33.11. |
| 56 / 76 | 33.32, 33.321 | I(A ∧ ◇p,◇q) via 33.31, replacement, 32.11 and 33.22. Line (2) prints 32.12 where the changed antecedent matches 31.34. Export by 32.12 to I(A,M(◇p,◇q)). The inner arrow is material. |
| 56 / 76 | 33.4 | I(I(p ∧ r,q) ∧ N(p),I(r,q)) from 33.31 using 32.12 and 32.02. Our argument order is p,r,q. |
| 79 / 99 | 50.01 | Feys adds I(A,I(◇p,◇q)) to System 1 for System 3. Both arrows after substitution remain strict. |
| 81 / 101 | 51.11, 51.12 | I(A,I(N(p),N(q))) by negated substitution and contraposition, and I(A,I(∼◇q,∼◇p)) by 31.34 on 50.01. The latter matches frozen A8. |
| 81 / 101 | 51.15, 51.16, 51.2 | Affirmative modalities preserve the order and negative ones reverse it in these strict consequents. The book states these generalizations. It explicitly detaches 50.01 at p ∧ q,p with 30.11 to get I(◇(p ∧ q),◇p). |
| 92 / 112 | 60.01, 60.02 | The chosen S4 addition is I(◇◇p,◇p). Its offered dual I(N(p),N(N(p))) is our C10. |
| 92 / 112 | 60.11, 60.12 | E(◇◇p,◇p) from 36.0 and 60.01, then E(N(N(p)),N(p)) by duality. |
| 93 / 113 | 60.41, 60.42 | E(N(A),A) via 60.12 at M(p,q) and 32.02. The projection B8 uses 60.41, 33.32, a projection and 33.4. |
| 93 / 113 | 60.43, 60.44 | For 50.01 the printed intermediate is I(N(A),N(M(◇p,◇q))). The margin cites 33.321 and “rule 33.311”, then 60.41 and 32.02. Page 56 displays 33.311 as a formula with a material inner arrow. 60.44 concludes inclusion of Systems 2 and 3. |

## Native reconstruction

The program takes responsibility for every inference below. In particular
it does not treat the marginal citation at 60.43 as an inference rule.

* For 32.311 rotate the second proof by 12.6 (32.111), obtaining
  I(S ∧ ∼R,∼Q). Rewrite the first by 12.44 (31.34) to I(∼Q,∼P).
  Chain with B6, Ad and Smp, then undo the rotation by Sb.
* For 33.11 use B3 and B2 to equate ∼X and ∼X ∧ ∼X. Rewrite inside
  N(X) on the right of reflexivity and contract strict implication.
* For 33.31 compose two B6 instances by 32.311. The three factors are
  I(∼Y,∼X), I(∼X,X), I(X,Y), with conclusion I(∼Y,Y).
  Use 12.44 and 33.11 to obtain ((A ∧ N(X)) ∧ A) ⥽ N(Y)
  with A = I(X,Y). Reassociate, swap the inner pair, reassociate back
  and reduce A ∧ A by idempotence. Each change uses a separate Sb.
* Substitute ∼q,∼p in 33.31. Reverse contraposition and eliminate both
  double negations under ∼◇ using the McKinsey route through S1-009.
  This proves G = I(A ∧ V,W) in S1, where A = I(p,q), V = ∼◇q,
  W = ∼◇p. Exportation gives a material inner arrow. A8 requires I(V,W).
* For 32.12 expand just the right copy of I(X ∧ Y,Z) in equivalence
  reflexivity. Reassociate under ∼◇ and double Y ∧ ∼Z by Sb before
  contracting. For 32.02 expand the right copy of I(X,Y) and double
  X ∧ ∼Y there. The resulting tree already spells N(M(X,Y)).
  Now 33.31 at X,M(Y,Z) with both rewrites reversed gives
  L(X,Y,Z) = I(I(X ∧ Y,Z) ∧ N(X),I(Y,Z)), the closed 33.4.
* For T = I(U,V), C10 at M(U,V) and reverse 32.02 at left and
  right/arg/arg/arg give I(T,N(T)). This is the direction of 60.41
  needed here. The construction requires the strict surface form.
* Instantiate L twice by simultaneous Sa. Put D = I(V,W).
  L(A,V,W) proves H = I(G ∧ N(A),D).
  L(G,N(A),D) proves I(H ∧ N(G),I(N(A),D)).
  Detach I(G,N(G)) with the closed proof of G. Adjoin H and N(G)
  and detach the second L instance. Chain I(A,N(A)) with I(N(A),D).
  This gives A8 without proving A or applying any general necessitation.
* Undo 12.44 on the consequent of A8 for 60.43. Substitute p ∧ q,p
  simultaneously and detach by B2 for B8, as in the pattern of 51.2.

See [native exports and replay](SYSTEM_BRIDGES.md) for constructors,
dependencies and the extension to arbitrary finite proof DAGs.
