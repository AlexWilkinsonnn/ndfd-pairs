# Stage 3: FD detector simulation and reconstruction

Stage 3 takes the stage-1 h5 files (`FHC.<seed>.ndfd_preco_pairs.h5`, see [STAGE1.md](STAGE1.md)), simulates the FD detector response, runs the FD reconstruction and **writes the results back into the same h5 files**. Code and full instructions: `fd_detsim_reco/` and the "TDR Pairs" section of `fd_detsim_reco/README.md`.

Status: not run yet. This page summarises the README; it has not been checked against the stage-3 code.

## Why not stage 2

The repo README lists 3 stages. Stage 2 (`nd_detsim/`, larnd-sim + larpixsoft) is the full ND pixel-detector simulation. In the **TDR workflow** used here, the ND side is the parameterised reco from stage 1C (`nd_paramreco`), so stage 2 is not needed (`README.md`: "This workflow does not require the `nd_detsim/` step").

## Steps

Two kinds of grid jobs, each with one job per h5 file:

### 3A: duneextrapolation → SimChannels

- Uses a **newer larsoft** (v09_78_03), because the old TDR-era `dunetpc` cannot read the deposits.
- Loads the FD energy deposits from the h5 into an art-root file.
- Simulates ionisation and electron drift to the wires, which gives **SimChannels** (charge per wire per time tick).
- Writes the SimChannels back into the h5.

Job script: `duneextrapolation/scripts/jobs/produce_fd_pair_simchannels.sh`.

### 3B: dunetpc → FD reco

- Uses **TDR-era dunetpc** (v07_06_02). The `AddEtrim` branch (submodule at `9bf84e9`) also reconstructs the trimmed FD event.
- Reads the SimChannels and runs the TDR-era FD detector simulation and reconstruction (energies, CVN scores, …).
- Writes the FD reco back into the h5: `fd_reco`, plus `fd_reco_trim` from `AddEtrim`.

Job script: `dunetpc/scripts/jobs/produce_fd_pair_reco_from_simchannels.sh`.

### 3C (optional): merge

`dunetpc/scripts/h5_add/add_h5_ndfdreco.py` merges all the h5 files into one file, with one group per run (`FHC.<seed>...`):

```bash
cd larsoft_area_dunetpc/
cp srcs/dunetpc/scripts/h5_add/* .
source setup_h5_add_venv.sh
python add_h5_ndfdreco.py <pnfs_path_to_ndfdpairs> <output_h5_name>
```

The merged file then holds the full (ND paramreco ↔ FD reco) pairs.

## Who uses the output

`dune-prism-ndfd/scripts/cut.py`, which builds the training `.csv`, needs the **merged stage-3 file**:

- It requires `fd_reco` (written in 3B), and uses `fd_reco_trim` if present.
- It loops over per-run groups and gets the run number from `FHC.<seed>`, which is the layout of the 3C merge.
- It also reads, from stage 1, `nd_paramreco`, `nd_paramreco_part` and `fd_vertices`, plus `fd_ehad`, `fd_ehad_trim` and `nd_ehad` when present.
- It does not read the deposits (`segments`, `fd_deps`, `fd_deps_trim`).

A raw stage-1 h5 does not work with it.

## To do before running

1. Build the two larsoft areas under `fd_detsim_reco/` (duneextrapolation and dunetpc `AddEtrim`), following `fd_detsim_reco/README.md`.
2. Make a job tarball for each and put it in `/exp/dune/data/users/lorenzog/ndfd-pairs-tarballs/`.
3. Set the output paths in the two job scripts.
4. Submit 3A with `-N` = number of stage-1 h5 files. When it is done, submit 3B on the 3A outputs. README resources for ~300 events/file:
   - 3A: 30 GB disk, 6 GB memory, 2 h
   - 3B: 30 GB disk, 6 GB memory, 12 h
5. Wishlist: a `submit_stage3.sh` like `submit_stage1.sh`. The README gives only very long raw `jobsub_submit` commands.
