# Stage 1 produce scripts: differences

The scripts are in `ndfd_depos/nd-sim-tools/produce_scripts/`. All six start the same way: GENIE in the ND geometry, then the RooTracker conversion. They differ in which geometry edep-sim uses and in what happens next. **`..._tdr_lepswap.sh` is the one `submit_stage1.sh` uses; it and `..._tdr.sh` are the only ones kept up to date.**

| script | edep-sim geometry | ND paramreco (1C) | throws (1D) | last change |
|---|---|---|---|---|
| **`produce_edep-paramreco_larbath_transrots_tdr_lepswap.sh`** (ours, default) | as `..._tdr.sh`, plus LAr bath on the μ → e swapped events | same as `..._tdr.sh` | same as `..._tdr.sh` | 2026-12 |
| **`produce_edep-paramreco_larbath_transrots_tdr.sh`** (ours) | LAr bath **and** real ND | TDR-era makeCAF on the **ND-geometry** deposits | `UserConfig_tdr_nofdthrows.py`, 2 passes: untrimmed + `--trim` | 2026-12 |
| `produce_ndedep-paramreco_larbath_transrots_tdr.sh` | **real ND only** | same as ours | same config, **1 pass**, run on the ND-geometry deposits (`edep_ND`) | 2026-03 |
| `produce_edep-paramreco_larbath_transrots.sh` | LAr bath only | `dumpTree_nogeoeff.py` + makeCAF on `edep_nd.<seed>.root`, a file this script never creates | `UserConfig_10000throws.py`, 1 pass | 2026-01 |
| `produce_edep-paramreco_larbath_transrots_infillinfo.sh` | LAr bath only | makeCAF variant `makeCAFInfillInfo`, run on the LAr-bath deposits | `UserConfig_10000throws.py`, 1 pass | 2024-05 |
| `produce_edep_larbath_transrots.sh` | LAr bath only | **none** (no CAF) | `UserConfig_10000throws.py`, 1 pass | 2024-01 |

## `..._tdr.sh` (ours, the DiffEdep setup)

The same GENIE event is simulated once in the realistic ND (used for the ND reco) and once in the LAr bath (moved into the FD). So the ND and FD sides have different, realistic deposits. The trim pass adds `fd_deps_trim` and `fd_ehad_trim`. This matches the README's description of the DiffEdep branch.

## `..._tdr_lepswap.sh` (ours, default)

`..._tdr.sh` plus the μ → e lepton swap: the RooTracker file goes through `ndfd_depos/lepton_swap/lepton_swap_rootracker.py`, and the swapped events run through edep-sim a third time, in the LAr bath (`edep_larbath_swap.<seed>.root`). Those deposits skip 1C and the 1D trim pass; a third, untrimmed 1D pass (`Edepsim_ana.py --fixed_throws_file`) gives each of them exactly the ND throw and FD vertex of its muon partner, with no selection of its own. The 1E writer (`--electron_file`) saves their FD deposits in the `fd_deps_electron` dataset, with the same eventIDs, FD vertex and orientation as `fd_deps`; NC and other non-muon events come through the swap unchanged. Everything else is unchanged. Kept as a separate file so `..._tdr.sh` still works as before.

## `ndedep_..._tdr.sh`

Same as ours, except there is no LAr-bath run: the FD event is also made from the ND-geometry deposits, so both sides share the same deposits. It also has no trim pass. The 2026-03 commit message describes it as "all of the energy depositions come from the ND geometry instead of LArbath".

## `..._transrots.sh`

The older non-TDR version. Its header says the ND paramreco "comes from resimulating the primary particles in the ND geometry", so it is not a deposit-level match to the FD side. As written, though, it reads `edep_nd.<seed>.root`, which nothing in the script produces, so it looks stale.

## `..._infillinfo.sh`

Like the previous one, but makeCAF and the h5 writer are versions that save extra "infill" information. Probably for an infill study, i.e. filling in the ND's inactive regions. From 2024.

## `produce_edep_larbath_transrots.sh`

The oldest and simplest: LAr bath plus throws, with no ND reco. The h5 has only deposits and no `nd_paramreco`.

## Throw configs

- `UserConfig_10000throws.py`: presumably 10000 throws.
- `UserConfig_tdr_nofdthrows.py`: 64×64 = 4096 throws and 1 FD throw; disables the FD hadronic veto.

The two configs, the makeCAF variants and the dumpTree variants have not been compared line by line. The descriptions above come from the script headers, the commit messages and the commands each script runs.
