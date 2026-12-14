# `fd_deps_electron`

← [Stage 1 h5 overview](../STAGE1_H5.md)

**Content:** the FD energy deposits of the **lepton-swapped** version of every event in the file, simulated in the LAr bath and moved to the **same FD position and orientation** as the event in [`fd_deps`](fd_deps.md). Events whose primary lepton is a muon were swapped μ → e. All other events (NC, νe CC, …) went through the swap unchanged.
**Only in files from `produce_edep-paramreco_larbath_transrots_tdr_lepswap.sh`.**
**Rows:** one per deposit. Every `eventID` of `fd_deps` is present, so you can match them on `eventID`. Deposits do **not** match row by row (see Notes).
**True / reco:** **all true** (Geant4 deposits, geometric transform as `fd_deps`).

## Where it comes from
1. 1B: `lepton_swap_rootracker.py` writes `input_file_swap.gtrac.root`. edep-sim then runs a third time in the LAr bath, giving `edep_larbath_swap.<seed>.root`.
2. That file **skips 1C** (it is not an ND event: no dumpTree, no makeCAF).
3. 1D, untrimmed only: a third `Edepsim_ana.py` pass, with `--fixed_throws_file n2fd_outputs/root_out/n2fd_paired_out.root` (the muon pass), output `n2fd_outputs_electron/`. Same CAF event list, so the same entries as the muon pass. For each entry it:
   - checks that the GENIE vertex matches the muon event's `larbath_vtx_cm` (within 0.01 cm, float32 storage);
   - uses exactly the muon event's ND throw (`nd_vtx_cm_nonecc` and the rotation angle `nd_throw_rot_rad`, a branch added for this) and FD vertex (`fd_vtx_cm_pair_nd_nonecc`), through the fixed-value geoEff calls. The transform depends only on these and on the GENIE vertex, so the electron event gets the same FD position and orientation as its muon partner;
   - applies **no selection** of its own (ND FV, vetoes, lepton NN); events that failed in the muon pass are written as failed;
   - checks after the throw that the vertices and angle stored are bit-identical to the muon ones. Any mismatch, or a different number of entries, **fails the job**.
4. 1E: the writer (`--electron_file n2fd_outputs_electron/root_out/n2fd_paired_out.root`) reads the same entry as the muon event for each event it writes:
   - The columns are built as in `fd_deps`, from the `fd_deps_*_cm_pair_nd_nonecc` branches. `eventID` is the same as in the other datasets.
   - Consistency checks: same number of entries, throws passed, `larbath_vtx_cm` within 0.01 cm, `nd_vtx_cm_nonecc`, `nd_throw_rot_rad` and `fd_vtx_cm_pair_nd_nonecc` exactly equal to the muon event's. If any check fails, **the job fails**: no event is skipped silently.
   - It checks that the primary lepton is the one expected (±13 → ±11, otherwise unchanged). A mismatch is only a warning.

## Columns
These are the same as [`fd_deps`](fd_deps.md) (`depos_dtype`), in the same frame:

| Column | Type | Unit | Meaning / source |
|---|---|---|---|
| `eventID` | u4 | – | same as the other datasets |
| `uniqID` | u4 | – | deposit index in this event (0..n−1). **Not** the same deposit as the `fd_deps`/`segments` row with the same `uniqID` |
| `x_start`, `y_start`, `z_start` | f4 | cm | start point, at the FD throw (same as `fd_deps`) |
| `x_end`, `y_end`, `z_end` | f4 | cm | end point, at the FD throw |
| `x`, `y`, `z` | f4 | cm | midpoint |
| `t0_start`, `t0_end`, `t0` | f8 | µs | edep-sim times |
| `dE` | f4 | MeV | deposited energy |
| `dx` | f4 | cm | segment length |
| `dEdx` | f4 | MeV/cm | `dE/dx` (0 if `dx` = 0) |
| `outsideNDLAr` | i4 | – | always −1 (as in `fd_deps`) |

## Notes
- **Frame:** same as `fd_deps`: same FD vertex and same rotation as the muon partner, so the two can be compared position by position.
- **Unchanged events are re-simulated, not copied.** They have the same generator-level event as the muon file, but their Geant4 showers come from an independent edep-sim run. They differ from the LAr-bath deposits behind `fd_deps`/`segments` statistically, and the number of deposits differs.
- **No selection is applied** to the electron deposits: no FD veto, no containment, no `nEdeps` cut. The events are the ones selected on the muon (original) version. Electron showers can therefore leave the FD volume where the muon event did not.
- To tell swapped events from unchanged ones, use the `lepton` dataset: |`pdg`| = 13 (stored as u4, so reinterpret as int32) means swapped. Note that `lepton`, `primaries`, `fd_ehad` and `nd_paramreco` describe the **original** (muon) event. The swapped event's GENIE particles, lepton and FD hadronic energy are in [`primaries_electron`, `lepton_electron` and `fd_ehad_electron`](electron_datasets.md).
- `utils/inspect_ndfd_h5.py --lepton_swap` gives the summary, the event display and the distributions.
