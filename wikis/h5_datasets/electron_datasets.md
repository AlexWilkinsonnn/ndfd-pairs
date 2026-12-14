# `primaries_electron`, `lepton_electron`, `fd_ehad_electron`

← [Stage 1 h5 overview](../STAGE1_H5.md)

**Content:** for the **lepton-swapped** version of every event in the file: the generator-level particles, the final-state lepton and the FD hadronic deposited energy. These are the counterparts of [`primaries`](primaries.md), [`lepton`](lepton.md) and [`fd_ehad`](fd_ehad.md). Events whose primary lepton is a muon were swapped μ → e. All other events (NC, νe CC, …) are unchanged.
**Only in files from `produce_edep-paramreco_larbath_transrots_tdr_lepswap.sh`.**
**Rows:** the same as their counterparts:
- `primaries_electron`: one row per GENIE final-state particle;
- `lepton_electron` and `fd_ehad_electron`: one row per event.

The `eventID`s are the same as in the other datasets.
**True / reco:** **all true**.

There is no ND counterpart, because the swapped events are not simulated in the ND. There are no electron versions of `segments`, `nd_ehad` or `nd_paramreco`.

## Source
These come from the same electron `Edepsim_ana.py` pass as [`fd_deps_electron`](fd_deps_electron.md): output `n2fd_outputs_electron/`, same FD throw as the muon event. For each event it writes, the writer reads the same entry as for `fd_deps_electron`, after the same consistency checks.

| Dataset | Branches | Same dtype as |
|---|---|---|
| `primaries_electron` | `GenieParts_pdg`, `GenieParts_p{0..3}_MeV`, from the GENIE copy (`DetSimPassThru/gRooTracker`) in the swapped edep-sim file, i.e. the output of `lepton_swap_rootracker.py` | `primaries` |
| `lepton_electron` | `Genie_final_lep_pdg`, `Genie_final_lep_p{0..3}_MeV` | `lepton` |
| `fd_ehad_electron` | `FD_TrueHad{,Out,Cont,Act}Edep`, `FD_TrueHadEdepCollar` (MeV → GeV) | `fd_ehad` |

## Notes
- **The ND columns of `lepton_electron` are NaN.** `nn_lep_contained_prob`, `nn_lep_tracker_prob` and `lep_ke_outside_ndlar_MeV` are ND quantities. There is no electron at the ND, so they are filled with NaN.
- **`pdg` is u4**, as in `primaries` and `lepton`. Negative codes such as e⁺ (−11) wrap around, so use `.astype(np.int32)`.
- **Swapped or unchanged:** an event was swapped if |`lepton_electron.pdg`| = 11 and |`lepton.pdg`| = 13. Otherwise the two pdgs are equal.
- **`primaries_electron` vs `primaries`:** the hadrons are the same GENIE particles. The lepton is the electron, with the energy-momentum bookkeeping of `lepton_swap_rootracker.py`.
- **`fd_ehad_electron`:** the hadronic deposited energy at the same FD throw as `fd_ehad`, i.e. the deposits not from the primary lepton or its descendants.
  - The hadrons are the same GENIE particles, but the Geant4 run is independent, so the values differ statistically from `fd_ehad`.
  - `hadTrue` is copied from the original event's CAF, since the hadronic system is the same.
- **No trimmed version:** there is no electron `fd_deps_trim` or `fd_ehad_trim`.
- **Plots:** `utils/plot_h5.py` uses `lepton_electron` to compare the actual swap with the mathematical ω, |q|, Q² and W shifts. See [Inspection and plotting tools](../STAGE1_H5.md#inspection-and-plotting-tools-ndfd_deposutils).
