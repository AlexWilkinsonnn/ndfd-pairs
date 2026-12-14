# `nd_paramreco`

← [Stage 1 h5 overview](../STAGE1_H5.md)

**Content:** one row of the ND **CAF** (`caf` tree, made by `makeCAF` in step 1C), copied column by column. It mixes GENIE truth, true energy sums and the **parameterised ND reconstruction**.
**Rows:** one per event (present when `--param_reco_file` is given, as in the tdr script).

⚠ **Different event placement.** The CAF is built from the edep-sim run in the full ND geometry at the original GENIE vertex. It is **not** built from the thrown event in [`segments`](segments.md). The GENIE interaction is the same.

## What "reco" means here
`makeCAF.cxx` (LAr branch, `!par.IsGasTPC`) builds "reco" from truth:
- **Muon category** from where the true muon stops (`muonReco` in `dumpTree_tdr_nogeoeff_larbath.py`). Each category then smears `LepE` and the angle with Gaussians:
  - more than 50 cm of gas TPC → `recoMuonTracker` (momentum smeared by `trk_muRes`)
  - stops in LAr → `recoMuonLAr` (`LAr_muRes`)
  - stops in ECAL → `recoMuonECAL`
  - otherwise "exiting": `Elep_reco = longest_mip × 0.0022`
- **Electron:** `recoElectron`, smeared with `em_const + em_sqrtE/√E`.
- **Confusion** between νe CC, NC and νμ CC, driven by π0 photon conversion and the length of the longest MIP (μ/π) track.
- **Charge:** in FHC, `reco_q = −1` for LAr-contained muons; otherwise a random Michel efficiency decides.
- **Hadronic energy:** the **true** hadronic deposit in live LAr (`volLArActive`). There is no smearing; random pileup is added.

## Columns

### Bookkeeping
| Column | Type | T/R | Meaning |
|---|---|---|---|
| `eventID` | u4 | – | throw-tree entry index |
| `cafTree_event` | u4 | – | CAF `event` (= CAF entry index); should equal `eventID` |
| `isFHC` | u4 | config | 1 for FHC |
| `det_x` | i4 | config | `−100 × OA_xcoord` (cm), the off-axis position from the CAF config. ⚠ Truncated to integer |

### GENIE truth (GeV, rad)
| Column | Type | Meaning |
|---|---|---|
| `isCC` | u4 | true CC (\|LepPDG\| = 11 or 13) |
| `nuPDG` | i4 | neutrino PDG |
| `NuMomX/Y/Z`, `Ev` | f4 | true ν momentum (GeV) and energy |
| `mode` | i4 | GENIE `ScatteringTypeId` (QE, RES, DIS, MEC, …) |
| `LepPDG` | i4 | final-state primary lepton PDG (signed) |
| `LepMomX/Y/Z`, `LepE` | f4 | true lepton momentum and energy (GeV) |
| `LepNuAngle` | f4 | true angle between ν and lepton (rad) |
| `Q2`, `W`, `X`, `Y` | f4 | true kinematics, computed from 4-vectors (`W` uses M = 0.939) |
| `nFSP` | u4 | number of final-state particles (rows in [`nd_paramreco_part`](nd_paramreco_part.md)) |
| `nP`, `nN`, `nipip`, `nipim`, `nipi0`, `nikp`, `nikm`, `nik0`, `niem`, `niother`, `nNucleus`, `nUNKNOWN` | u4 | true final-state multiplicities |
| `eP_ke`, `eN_ke`, `ePip_ke`, `ePim_ke`, `ePi0_ke`, `eOther_ke` | f4 | true KE summed per species (GeV) |
| `vtx_x/y/z` | f4 | true vertex in the ND geometry (cm, detector frame); **not** the throw vertex |
| `muon_endpoint_x/y/z` | f4 | true lepton stopping point (`lepDeath`, cm) |

### Hadronic energy (GeV)
| Column | T/R | Meaning |
|---|---|---|
| `ND_Ehad_reco` | **reco** | CAF `Ehad_reco` = `Ev_reco − Elep_reco` = true live-LAr hadronic deposit + `pileup_energy` |
| `ND_Ehad_reco_nopile` | true | CAF `Ehad_reco_nopile` = `ND_TrueHadActEdep` (= `nd_ehad.nd_true_had_act_edep`) |
| `ND_eRecoP`, `ND_eRecoN`, `ND_eRecoPip`, `ND_eRecoPim`, `ND_eRecoPi0`, `ND_eRecoOther` | **true despite the name** | `ND_True*EdepAct`: true live-LAr deposits split by the species of the primary that started the shower |
| `pileup_energy` | random | 0, or uniform in `[0, pileup_max]` with probability `pileup_frac` |
| `Ehad_veto` | true | `hadCollar`: live-LAr hadronic deposit outside the inner box `|x| < 320, |y| < 120, 30 < z < 470` (cm, offset-subtracted), i.e. in the outer collar. ⚠ **MeV, not GeV**: `makeCAF` copies it without ×0.001 |

### Lepton / event reco
| Column | Type | T/R | Meaning |
|---|---|---|---|
| `Ev_reco` | f4 | **reco** | `Elep_reco + ND_EhadReco + pileup_energy` (GeV) |
| `Elep_reco` | f4 | **reco** | smeared lepton energy (GeV); its definition depends on the category (see above); 0 if reco'd as NC |
| `theta_reco` | f4 | **reco** | smeared lepton angle w.r.t. z (rad); −1 if not set |
| `reco_numu`, `reco_nue`, `reco_nc` | i4 | **reco** | reconstructed event class (one of them is 1) |
| `reco_q` | i4 | **reco** | reconstructed charge (−1, +1, or 0 for unknown) |
| `muon_contained`, `muon_tracker`, `muon_ecal`, `muon_exit` | u4 | **reco category** | which muon reco path was used (from the true muon endpoint) |
| `reco_lepton_pdg` | **u4** | **reco** | PDG of the longest μ/π track, or of the fake electron (11 or 111) if reco'd as νe. ⚠ u4 wrap for negative codes |

## Sources
- Truth: `makeCAF.cxx` main loop (GENIE ghep).
- Reco: the `makeCAF.cxx` "Parameterized reconstruction" block and the `recoMuon*` / `recoElectron` functions.
- Inputs: `dumpTree_tdr_nogeoeff_larbath.py`.
- The resolution parameters (`trk_muRes`, `LAr_muRes`, `em_*`, `michelEff`, `CC_trk_length`, `pileup_*`) come from the makeCAF fhicl/config. **(unverified:** their values in our run.)
