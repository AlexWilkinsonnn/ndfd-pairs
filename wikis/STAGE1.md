# Stage 1: ND–FD paired energy deposits

Stage 1 makes the ND–FD paired event file `FHC.<seed>.ndfd_preco_pairs.h5`. Each grid job produces one file and runs one script:

```
ndfd_depos/nd-sim-tools/produce_scripts/produce_edep-paramreco_larbath_transrots_tdr_lepswap.sh FIRST NPOT
```

`submit_stage1.sh` uses `..._tdr_lepswap.sh` by default. It is `..._tdr.sh` (still there, unchanged) plus the lepton swap in 1B.

The seed is `1000000 + FIRST + PROCESS`. It is used for GENIE, makeCAF and every file name.

Submit with `bash/submit_stage1.sh` (run `bash submit_stage1.sh -h` for the options). Outputs go to the `*_OUTPATH` / `*_OUTPUT` folders at the top of the produce script. By default only the h5 is copied out (`SAVE_PAIR_H5=true`); the other `SAVE_*` flags keep the intermediate files.

The script runs 5 steps. Steps 1C and 1D need different software, so before each of them the script restores the clean environment it saved at start-up (`env.sh`) and sets up again.

## 1A: GENIE (neutrino interactions)

- **`copy_dune_flux`**: copies a random subset of the DUNE beam flux files (dk2nu, g4lbne v3r5p4) into `flux_files/`.
- **`sed` on `GNuMIFlux.xml`**: moves the flux window off axis by `OFFAXIS` metres. It is not used: `OFFAXIS=0`, so the file is unchanged and all events are on axis.
- **`gevgen_fnal`**: generates interactions for the requested **POT**, not a fixed number of events, so the event count varies from job to job. Events are generated in the ND geometry (`MPD_SPY_LAr.gdml`, active volume `volArgonCubeActive`), so every vertex is inside ND-LAr. Output: `neutrino.<seed>.ghep.root`.
- **`gntpc`**: converts the GENIE output to RooTracker format (`input_file.gtrac.root`), which edep-sim reads.
- **`genie -l -b` one-liner**: counts the generated events (`NPER`) so edep-sim simulates exactly that many.

## 1B: edep-sim (Geant4 energy deposits)

The same GENIE events go through edep-sim (Geant4 particle propagation, `dune-nd.mac`) twice:

- **LAr bath** (`LArBath_ndtopvol.gdml`): a huge volume of liquid argon, so nothing escapes. This is the full, uncut event; step 1D places it in the FD. It is not the FD geometry itself. Output: `edep_larbath.<seed>.root`.
- **Real ND geometry** (`MPD_SPY_LAr.gdml`): used only for the ND parameterised reconstruction in 1C. Output: `edep_ND.<seed>.root`.

edep-sim takes its input file from the macro (`/generator/kinematics/rooTracker/input input_file.gtrac.root`), not from the command line.

**Lepton swap (`..._lepswap.sh` only).** Before edep-sim, `ndfd_depos/lepton_swap/lepton_swap_rootracker.py` turns the νμ CC events of `input_file.gtrac.root` into νe CC (μ → e, energy conserved by default; the lost 4-momentum goes to the nuclear remnant) and writes `input_file_swap.gtrac.root`. NC and νe events are copied unchanged. It runs in a subshell with the root/venv environment, because it needs PyROOT. A copy of the macro, `dune-nd_swap.mac`, points to the swapped file, and edep-sim runs a third time, in the LAr bath. Output: `edep_larbath_swap.<seed>.root`. It skips 1C (it is not an ND event) and the 1D trim pass. In 1D it gets a third, untrimmed `Edepsim_ana.py` pass with `--fixed_throws_file n2fd_outputs/root_out/n2fd_paired_out.root`: each event takes exactly the ND throw (vertex and rotation angle, stored in the new `nd_throw_rot_rad` branch) and FD vertex of the same entry of the muon pass, with no selection of its own. So it lands at the same FD vertex with the same orientation as its muon partner (output `n2fd_outputs_electron/`). 1E writes its FD deposits to `fd_deps_electron`: one entry per written event, with the same eventIDs as `fd_deps`. The job fails if a vertex or the angle does not match the muon event's.

## 1C: CAFMaker (ND parameterised reconstruction)

The environment is reset to an old ND_CAFMaker setup (`ND_CAFMaker/ndcaf_setup.sh`), the version used for the TDR results.

**Input:** the ND-geometry edep-sim events (`edep_ND.<seed>.root`) plus the GENIE file (`neutrino.<seed>.ghep.root`). The LAr-bath file is not used here.

- **`dumpTree_tdr_nogeoeff_larbath.py`**: flattens the ND edep-sim file into a simple tree (deposits grouped per particle and per detector region), which is the input format makeCAF expects. Its geometric-efficiency part is removed, because 1D does that instead.
- **`makeCAF`**: applies the parameterised ND reconstruction (smeared reco lepton and hadron energies, containment and muon-tracker-match flags, etc.) to the GENIE + dumped info. Output: `FHC.<seed>.nd.CAF.root`. In the h5 this becomes `nd_paramreco` / `nd_paramreco_part`.

## 1D: translation + rotation throws (DUNE_ND_GeoEff)

The environment is reset to dunetpc v09_41_00_02 + the python venv. `Edepsim_ana.py` (config `UserConfig_tdr_nofdthrows.py`) uses the `pyGeoEff` library. It runs twice:

**Input:** the LAr-bath edep-sim events (`edep_larbath.<seed>.root`). It also reads the CAF from 1C (`--caf_file`). The ND-geometry edep-sim file is not used here.

1. **Untrimmed** (`n2fd_outputs/`): for each event it
   - randomly translates and rotates the event inside ND-LAr (`N_throws = 4096`) to estimate the geometric efficiency, i.e. how often the hadronic system would be contained;
   - keeps an ND position for the event (`nd_*_nonecc`) and places the same event at an FD position (`fd_*_pair_nd_nonecc`);
   - applies an event selection; only selected events are written.

   `nonecc` = no Earth-curvature correction.
2. **Trimmed** (`--trim`, `n2fd_outputs_trim/`): the same events and the same FD vertex (`--vtx_file`, taken from pass 1). FD deposits are dropped if they are not from the primary lepton and would lie outside the ND-LAr active volume at the event's ND position.

Both outputs are therefore **FD events**:

- **untrimmed** = the full event as the FD would see it;
- **trimmed** = the same event, keeping only the part the ND could have seen, plus the whole lepton.

The ND view of the event is the ND deposits plus the CAF paramreco. Matching across passes is on `eventID` + `uniqID`: a trimmed deposit has the same `uniqID` as the untrimmed one.

> The throw details above (what exactly is selected, how the ND position is chosen) come from reading the config and branch names. Check them in `Edepsim_ana.py` / `pyGeoEff`.

## 1E: make the h5

- **`dumpTree_larndsimv0_3_4_transrots-paramreco.py`**: takes the job's three files, i.e. the CAF (1C) and the untrimmed and trimmed throw outputs (1D), keeps the events that passed the throws and have ≥ 20 deposits, and writes **one h5 per job** (one per seed).

Main datasets in the h5 output file (units: deposits in cm / MeV, energies in GeV). **Full per-dataset documentation, with a true-vs-reco breakdown: [STAGE1_H5.md](STAGE1_H5.md).**

| dataset | content |
|---|---|
| `segments` | ND deposits (`eventID`, `uniqID`, positions, `dE`, `dx`, …) |
| `fd_deps` | FD deposits, untrimmed; row-by-row match to `segments` |
| `fd_deps_trim` | FD deposits, trimmed; same `uniqID` as in `fd_deps` (positions may differ: see [fd_deps_trim](h5_datasets/fd_deps_trim.md)) |
| `fd_deps_electron` | lepswap only: LAr-bath deposits of the lepton-swapped events (μ → e, others unchanged), same eventIDs, FD vertex and orientation as `fd_deps` (see [fd_deps_electron](h5_datasets/fd_deps_electron.md)) |
| `primaries_electron`, `lepton_electron`, `fd_ehad_electron` | lepswap only: GENIE particles, final-state lepton and FD hadronic energy of the lepton-swapped events (see [electron datasets](h5_datasets/electron_datasets.md)) |
| `vertices`, `fd_vertices` | ND / FD vertex per event |
| `nd_ehad`, `fd_ehad`, `fd_ehad_trim` | hadronic energy per event |
| `nd_paramreco`, `nd_paramreco_part` | ND parameterised reco (from the CAF) |
| `primaries`, `lepton` | GENIE primaries, primary lepton |
