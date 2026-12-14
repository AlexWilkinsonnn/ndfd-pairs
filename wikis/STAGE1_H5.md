# Stage 1 output: the paired h5 file

Each stage-1 job writes **one** file, `${HORN}.${RNDSEED}.ndfd_preco_pairs.h5`, to `PAIR_H5_OUTPUT`. Step 1E creates it with
`inputs/sim_inputs_larbath_selected_ndfd_pairs/dumpTree_larndsimv0_3_4_transrots-paramreco.py`
(called "the writer" below). See [STAGE1.md](STAGE1.md) for the steps that produce its inputs.

Everything here was checked against the code on branch `lepton_swap`. Items that are not fully verified are marked **(unverified)**.

## Datasets

| Dataset | Rows | Content | True / reco |
|---|---|---|---|
| [segments](h5_datasets/segments.md) | 1 per energy deposit | LAr-bath deposits moved to the **ND** throw position (larnd-sim format) | true (geometric transform) |
| [vertices](h5_datasets/vertices.md) | 1 per event | ND throw vertex (always (0, 0, 0), see below) | true |
| [fd_vertices](h5_datasets/fd_vertices.md) | 1 per event | FD throw vertex | true |
| [fd_deps](h5_datasets/fd_deps.md) | 1 per energy deposit | the same deposits, moved to the **FD** throw position | true |
| [fd_deps_trim](h5_datasets/fd_deps_trim.md) | 1 per kept deposit | the FD deposits after the ND-LAr-size trim | true |
| [fd_deps_electron](h5_datasets/fd_deps_electron.md) | 1 per energy deposit | **lepswap files only**: FD deposits of the lepton-swapped events (μ → e, or unchanged if not a muon), with the same eventIDs, FD vertex and orientation as `fd_deps` | true (geometric transform) |
| [fd_ehad / fd_ehad_trim](h5_datasets/fd_ehad.md) | 1 per event | FD hadronic energy accounting | true deposited energy |
| [primaries_electron, lepton_electron, fd_ehad_electron](h5_datasets/electron_datasets.md) | as `primaries`, `lepton`, `fd_ehad` | **lepswap files only**: the same quantities for the lepton-swapped events. No ND columns: the NN columns of `lepton_electron` are NaN | true |
| [nd_ehad](h5_datasets/nd_ehad.md) | 1 per event | ND hadronic energy accounting (CAF) | true deposited energy |
| [nd_paramreco](h5_datasets/nd_paramreco.md) | 1 per event | the full ND CAF record: GENIE truth plus parameterised reco | **mixed** |
| [nd_paramreco_part](h5_datasets/nd_paramreco_part.md) | 1 per final-state particle | per-particle CAF `fs*` arrays | true, despite the `Reco` names |
| [primaries](h5_datasets/primaries.md) | 1 per GENIE final-state particle | GENIE 4-momenta | true |
| [lepton](h5_datasets/lepton.md) | 1 per event | GENIE final-state lepton, plus the ND muon NN probabilities | true, plus an NN estimate |

## Which events are in the file

The writer loops over the throw tree from step 1D (`Edepsim_ana.py`, untrimmed pass), one entry per GENIE/edep-sim event. It **skips** an entry if either:
- `nd_fd_throws_passed == 0`, or
- `nEdeps < 20` (the `min_nEdeps` argument).

An event passes the throws when `Edepsim_ana.py` finds both of these within `max_nd_throws` and `max_fd_throws` attempts:
- an ND throw whose vertex is in the ND fiducial volume, that passes the ND hadronic veto, and whose lepton NN passes the cut (`contained_prob >= nd_contained_mu_cut` or `tracker_prob >= nd_tracker_mu_cut`);
- an FD throw that passes the FD hadronic veto.

With the tdr config (`UserConfig_tdr_nofdthrows.py`) none of these can fail: `IsInNDFV` returns True, the veto thresholds are 1e9 MeV and the NN cuts are 0. Every event passes on the first ND and first FD attempt.

**The ND throw is not random.** `Edepsim_ana.py` calls `geoEff.throwTransforms(0, 0, 0, 2π)`. geoEff draws a random vertex and angle only when all four arguments are 0, so every event gets the **same fixed ND throw**: vertex (0, 0, 0) and φ = 2π (a full turn, i.e. no rotation about the beam). The FD vertex is random (`throwTransformsFD()` with no arguments), uniform in `FD_FV_min`..`FD_FV_max`.

Each event in the file therefore has exactly **one** ND position and **one** paired FD position.

## Joining datasets: `eventID`

- In every dataset, `eventID = i_event`, the entry index in the throw tree. This is also the index in the GENIE ghep file, the edep-sim files and the CAF.
- Because rejected events are skipped, `eventID` values are **not contiguous**.
- `eventID` is only unique **within one file**. To combine files, also use the file's `RNDSEED`.
- Deposit-level datasets (`segments`, `fd_deps`, `fd_deps_trim`) also carry `uniqID`. Join them on (`eventID`, `uniqID`).
- `nd_paramreco.cafTree_event` must equal `eventID`. The writer requires the CAF and the throw tree to have the same number of entries and reads them in step.

## True vs reco: what "reco" means here

Nothing in this file comes from real reconstruction: there is no larnd-sim, no pixel readout and no ND reco. The only "reco" is the **parameterised ND reco** done by `makeCAF.cxx` (step 1C). It takes truth (GENIE plus edep-sim in the ND geometry) and applies:
- **Lepton:** a category chosen from where the true muon ends (`muonReco`: LAr-contained, gas tracker, ECAL, exiting). The energy and angle are then Gaussian-smeared with per-category resolutions.
  - Exiting muons get `Elep_reco = longest_mip × 0.0022`.
  - Electrons are smeared with `em_const + em_sqrtE/√E`.
- **Charge** (`reco_q`): fixed by FHC, or by a random Michel efficiency.
- **Flavour / NC confusion:** a π0 can fake a νe; a short or heavy longest track makes the event reco as NC; an NC event with a long MIP becomes a νμ CC.
- **Hadronic energy:** `ND_EhadReco` = **true** hadronic deposits in `volLArActive`, with no smearing. A random pileup energy is added with probability `pileup_frac`.

So the "reco" columns are **truth plus random smearing plus categorical choices**. Columns named `ND_eReco*` or `Reco*` are often pure truth. Each subpage says, per column, which is which.

## Coordinate frames (important)

Three different event placements coexist in the file:

| Placement | Used by | How it is made |
|---|---|---|
| **ND throw**: the LAr-bath event translated to the fixed ND vertex (0, 0, 0) and rotated by the beam-direction change between the two vertices (no extra φ) | `segments`, `vertices`, lepton NN | `Edepsim_ana.py`, ND loop |
| **FD throw**: the same event moved to the ND origin, Earth-curvature rotated, then translated to a random FD vertex | `fd_deps`, `fd_deps_trim`, `fd_vertices`, `fd_ehad`; `fd_deps_electron`, `fd_ehad_electron` (lepswap files only: same throw, through `--fixed_throws_file`) | `Edepsim_ana.py`, FD loop |
| **Original GENIE vertex in the ND geometry** (no throw) | `nd_paramreco`, `nd_paramreco_part`, `nd_ehad` | separate edep-sim run in the full ND geometry, then `makeCAF` |

⇒ The CAF quantities (`nd_*`) do **not** describe the same placement as `segments`. They come from the same GENIE interaction, but at the original vertex and with a different edep-sim run (different random seeds for the showers).

GENIE momenta (`primaries`, `lepton` p0..p3) are in the **original GENIE frame**. They are not rotated to the ND or FD throw.

## Units

| Quantity | Unit |
|---|---|
| positions, `dx` | cm |
| `t0*` | µs (edep-sim time) |
| `dE` | MeV |
| `dEdx` | MeV/cm |
| `primaries` / `lepton` momenta | MeV |
| `fd_ehad`, `nd_ehad`, CAF energies and momenta | GeV (exception: `nd_paramreco.Ehad_veto` is in **MeV**) |

## Known quirks

- **`pdg` stored as u4** (`primaries`, `lepton`, their `_electron` versions, `nd_paramreco.reco_lepton_pdg`): negative PDG codes wrap around (e.g. −13 → 4294967283). Fix with `.astype(np.int32)`.
- **`p0..p3`** are (px, py, pz, E), in GENIE `StdHepP4` order. p0 is **not** the energy.
- **`segments.pdgID`** is never filled (`np.empty`, so it contains garbage). Several other `segments` columns are always 0 (see the page).
- **`fd_deps.outsideNDLAr`** is always −1.
- **`lepton`** for NC events is the outgoing **neutrino** (the last status-1 particle with |pdg| in 11–16).
- **`hadTrue`** in the CAF: the remnant-nucleus branch uses `=` instead of `+=` (`dumpTree_tdr_nogeoeff_larbath.py` line ~154). That overwrites the sum accumulated so far for events with a nuclear remnant.
- **Writer resize bug (latent):** in `updateHDF5File`, `nd_paramreco`, `nd_paramreco_part`, `primaries` and `lepton` resize using `nvert`, a variable left over from the vertices block. This is harmless because the writer calls `updateHDF5File` only once, on an empty file.

## Quick read example

```python
import h5py, numpy as np
f = h5py.File("FHC.1000001.ndfd_preco_pairs.h5", "r")
seg = f["segments"][:]; lep = f["lepton"][:]; reco = f["nd_paramreco"][:]
lep_pdg = lep["pdg"].astype(np.int32)                         # undo u4 wrap
evt = seg[seg["eventID"] == lep["eventID"][0]]                 # deposits of the first event
```

## Inspection and plotting tools (`ndfd_depos/utils/`)

`inspect_ndfd_h5.py` and `plot_h5.py` need numpy, h5py and matplotlib, which are all in the stage-1 venv (`bash/setup_ndfd.sh`). `--help` prints the full usage.

### `inspect_ndfd_h5.py`: summary, event display, energy distributions

```bash
python inspect_ndfd_h5.py FILE.h5 [--events] [--event 3 [--plot ev3.png] [-i]] [--lepton_swap]
```
- **Summary:** prints a summary of every file.
- **`--events`:** a per-event table.
- **`--event N`:** all datasets of one event.
  - `--plot` saves the ND/FD deposit display.
  - `-i` opens the display in an interactive window. On the gpvm this needs `ssh -Y`.
- **Energy distributions:** every run saves `ndfd_dists.png`. Change the name with `--dists`, or skip it with `--no-dists`.
- **`--lepton_swap`** adds `fd_deps_electron`:
  - to the summary;
  - to the event display, in the last column, next to `fd_deps`, with the same x/y/z ranges;
  - to separate electron distributions (`ndfd_dists_electron.png`).

### `plot_h5.py`: true kinematics and the μ → e swap shifts

```bash
python plot_h5.py FILE.h5 [FILE2.h5 ...] [--out kinematics_true.png] [--bins 60] [--cc-only]
```
All quantities are true GENIE ones, in GeV, from `nd_paramreco` (copied from the CAF): E_ν, ω = E_ν − E_ℓ, |q|, Q², W, and for muon events γ_μ, m_μ/γ_μ and ω m_μ/γ_μ.

The **mathematical swap shifts** are exact (no E ≫ m approximation) and apply to true muon events only:

| Swap choice | Line style | Changes | Unchanged |
|---|---|---|---|
| same lepton 3-momentum | dashed | ω (+Δ, with Δ = E_μ − E_e), Q², W | q-vector |
| same lepton energy | dotted | \|q\| (the lepton \|p\| grows by δp along its direction), Q², W | ω |

Both are lepton-side shifts only. How the hadronic system absorbs the lepton 4-momentum change is not modelled here.

**Actual swap (lepswap files only).** This needs a file with [`lepton_electron`](h5_datasets/electron_datasets.md). ω, |q|, Q² and W are recomputed with the electron of `lepton_electron` in place of the muon of `lepton`, with the neutrino from `nd_paramreco`. Each variable is shifted from the CAF value by f(electron) − f(muon), so CAF-vs-`lepton` rounding stays out of the comparison. The actual values are drawn as dash-dot lines on top of the figure-1 histograms of ω, |q|, Q² and W.

**Output files:**
- **`<out>` (figure 1):**
  - the histograms, with both mathematical swaps and the actual one (if available) overlaid;
  - the same-p shifts vs E_μ;
  - the relative shifts Δω/ω, −ΔQ²/Q² and ΔW/W;
  - Δ = E_μ − E_e overlaid with the missing energy E_miss = E_ν − E_μ − ΣE_had, from `primaries`.
- **`<out>_swapE.<ext>` (figure 2):**
  - the same-E shifts vs E_μ, and the relative shifts;
  - δp overlaid with the missing momentum |p_miss| = |Σp_had − q|, a proxy for the Fermi momentum.
- **`<out>_actual.<ext>` (figure 3, lepswap files only), for ω, |q|, Q² and W, muon events only:**
  - top row: |shift| of the actual swap next to the two mathematical ones;
  - bottom row: actual minus mathematical shift, for the choice the electrons were made with. The script infers that choice from E_e vs E_μ; the produce script default is `SWAP_CONSERVE="E"`. This row should be ≈ 0, at float32 noise level.

**Printed checks (lepswap files):**
- the muon 4-momentum in `lepton` matches the CAF lepton;
- swapped events have an electron in `lepton_electron`;
- non-muon events are unchanged;
- the inferred swap choice;
- the maximum |actual − mathematical| per variable.

Momenta are in the original GENIE frame, not rotated by the throws. Everything plotted is rotation-invariant, so this does not matter.

### `count_events.py`: event counts through the chain

The lepswap produce script calls it at the end of every job, so the summary lands in the job log (`FHC.<seed>.job.out`). It is read-only, and a failure only prints a warning.

It prints the number of entries at each step:
- the GENIE ghep and rootracker files, and the swapped rootracker;
- the 3 edep-sim files;
- the CAF;
- the 3 `n2fd_paired_out.root` files, with how many events passed the throws;
- the rows and distinct `eventID`s of every h5 dataset.

A missing file shows as `missing`.

You can also run it by hand on saved files. It needs PyROOT, so the full job environment, not only the venv:
```bash
python count_events.py GHEP GTRAC GTRAC_SWAP EDEP_LARBATH EDEP_ND EDEP_LARBATH_SWAP CAF N2FD N2FD_TRIM N2FD_ELECTRON H5
```
It goes to the grid in the code tarball (`CODE_EXTRA` in `bash/submit_stage1.sh`), so after editing it, submit with `-r`.
