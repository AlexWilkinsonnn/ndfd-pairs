# Stage 3: FD detector simulation and reconstruction

Stage 3 takes the stage-1 h5 files (`FHC.<seed>.ndfd_preco_pairs.h5`, see [STAGE1.md](STAGE1.md)), simulates the FD detector response, runs the FD reconstruction and **writes the results into copies of those h5 files** (the stage-1 files are not modified). Code and full instructions: `fd_detsim_reco/` and the "TDR Pairs" section of `fd_detsim_reco/README.md`.

Status: built and tarred, submission script ready (`bash/submit_stage3.sh`); not run on the grid yet.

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

## Builds and tarballs (done)

| Step | Build script (run in the SL7 dev container) | Area in `fd_detsim_reco/` | Tarball in `/exp/dune/data/users/lorenzog/ndfd-pairs-tarballs/` |
|---|---|---|---|
| 3A | `fd_detsim_reco/build_dx.sh` | `larsoft_area_duneextrapolation` (v09_78_03 e20:prof) | `jobdata_duneextrapolation.tar.gz` (868 MB) |
| 3B | `fd_detsim_reco/build_tpc.sh` | `larsoft_area_dunetpc` (v07_06_02 e17:prof, + `lib64`) | `jobdata_dunetpc.tar.gz` (2.05 GB) |

The tarballs are made with the `tar` commands of `fd_detsim_reco/README.md`. Rebuild a tarball only after changing that larsoft area: the job script is not in the tarballs.

## Submitting: `bash/submit_stage3.sh`

Run on a dunegpvm. For each stage-1 h5 file it runs a chain of two grid jobs, both using `fd_detsim_reco/jobs/stage3_job.sh`. The script has the steps of the two original job scripts above, with:

- the input file and the output folder as arguments;
- every `lar` and `ifdh cp` checked;
- logs saved for every job.

The chains are grouped in HTCondor **DAGs**, 200 files per DAG by default. In a DAG, 3B of a file starts only when 3A of that file has succeeded. A failed 3A blocks only its own 3B, and the other files go on.

Outputs (under `OUT`, by default `/pnfs/dune/scratch/users/lorenzog/ndfd_pairs_lepswap_saveall`, next to the stage-1 `pair_allinfo_h5/`):

- `pair_fdreco_h5/FHC.<seed>.ndfd_preco_pairs_fdreco.h5`: final file, the stage-1 content plus the SimChannels and `fd_reco`, `fd_reco_trim`.
- `pair_fdsimchannels_h5/FHC.<seed>.ndfd_preco_pairs_fdsimchannels.h5`: 3A output. 3B deletes it when it succeeds.
- `stage3_logs/FHC.<seed>.ndfd_preco_pairs.3a|3b.job.out|err`: job logs, also for failed jobs, but not for jobs killed by the batch system.

```bash
bash bash/submit_stage3.sh -h                 # options
bash bash/submit_stage3.sh -d -n 3            # dry run: write the DAG for 3 files, print the command
bash bash/submit_stage3.sh -n 5 -o <test OUT> -i <folder with stage-1 h5>   # small test
bash bash/submit_stage3.sh -x 100             # everything; at most 100 jobs per DAG in the queue
```

Rerunning the same command submits only what is missing:

- files with a final output are skipped;
- files with only a 3A output get 3B alone.

Don't rerun while DAGs of an earlier submission are still in the queue (check with `jobsub_q`), or their files are submitted twice.

Resources per job (`-A` for 3A, `-B` for 3B, as `lifetime,disk,memory`):

- 3A: default `4h,30GB,6000MB`.
- 3B: default `12h,30GB,6000MB`.

These come from the README figures for ~300 events/file; the stage-1 files have about 130. Set them from the step timestamps in the logs of the first test.
