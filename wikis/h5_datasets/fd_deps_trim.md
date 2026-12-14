# `fd_deps_trim`

← [Stage 1 h5 overview](../STAGE1_H5.md)

**Content:** FD deposits from the **second (`--trim`) pass** of `Edepsim_ana.py`. Only deposits that ND-LAr could have seen are kept. Stage 3 uses them for the FD "trimmed" reco (`fd_reco_trim`, i.e. Etrim).
**Rows:** one per kept deposit; `event_trim.nEdeps` rows per event.
**True / reco:** **all true** (Geant4 deposits plus a geometric transformation).

## What "trim" means (from `Edepsim_ana.py`, `--trim`)
A deposit is **dropped** if both of these hold:
- it does **not** come from the primary lepton or its descendants (`IsFromPrimaryLep == False`), and
- its midpoint, in the **LAr-bath frame** (before any throw), is outside the box
  `|x| ≤ 357.35`, `−145.123 ≤ y ≤ 155.897`, `411.45 ≤ z ≤ 920.55` cm.

This box is the ND-LAr active volume (`volArgonCubeActive`). Lepton deposits are always kept.

The trim pass then runs the throws again. The FD vertex is **forced** to the untrimmed one (read back through `--vtx_file`, so it equals [`fd_vertices`](fd_vertices.md)).

## Columns
Same dtype and meaning as [`fd_deps`](fd_deps.md), with these differences:

| Column | Difference from `fd_deps` |
|---|---|
| `uniqID` | taken from the trim tree's `deps_uniqID` branch, which is the index of the deposit in the **untrimmed** list. So (`eventID`, `uniqID`) points to the same deposit in `fd_deps` / `segments`. If the input has no `deps_uniqID` branch (older `Edepsim_ana.py`), the writer prints a warning and renumbers 0..n−1, and the match is lost. |
| `outsideNDLAr` | still always −1 |

## Caveats (read from the code, not yet checked on data)
1. **The ND throw is the same in both passes.** The ND throw is not random: `throwTransforms(0, 0, 0, 2π)` gives vertex (0, 0, 0) and φ = 2π every time (see [`vertices`](vertices.md)). The FD vertex is forced to the untrimmed one. So the trimmed deposits get the same transform as in `fd_deps`, and the same `uniqID` sits at the same x, y, z. This holds only while the ND throw stays fixed: if `Edepsim_ana.py` goes back to random ND throws, the trim pass would draw a new ND vertex and φ, and the trimmed event could be rotated differently around the same FD vertex.
2. **The trim pass evaluates its throw selection again**, on the trimmed hadronic deposits. If it failed, `nEdeps` would be set to 0 and the event would get **no rows** here; the writer only looks at `nd_fd_throws_passed` of the **untrimmed** tree. With the tdr config (vetoes at 1e9 MeV, NN cuts 0, `IsInNDFV` always True) it cannot fail.
3. Entries are matched by **entry index** (`zip(inputTree, inputTreeTrim)`). This assumes both passes ran over the same edep-sim file in the same order, which the tdr produce script does.
