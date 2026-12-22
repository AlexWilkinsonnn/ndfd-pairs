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

The chains are grouped in HTCondor **DAGs**. In a DAG, 3B of a file starts only when 3A of that file has succeeded. A failed 3A blocks only its own 3B, and the other files go on.

Two options control the submission:

- **`-c`, files per DAG (default 30000, i.e. one DAG for the whole production).** Every DAG is a separate `jobsub_submit`. For every `dropbox://` tarball, every `jobsub_submit` decompresses it and re-compresses it to bzip2 before hashing it, and nothing is cached between calls (`/opt/jobsub_lite/lib/tarfiles.py`, `tarchmod`). That takes 69 s for the 275 MB stage-1 venv tarball. For the 2.9 GB of stage-3 tarballs it is an estimated 10–15 min per DAG. So keep DAGs big: 200-file DAGs would spend about 30 h just on this.
- **`-x`, jobs queued at once per DAG (default 200; `0` = no limit).** DAGMan keeps at most this many jobs of the DAG idle or running and submits more as they finish. This is what limits how many jobs start together. In stage 1 the 200-job chunks did not: they were submitted back to back, and the held/failed fraction was highest when most jobs were starting together. Start low, check the failure rate in `stage3_logs/`, then raise it.

Outputs (under `OUT`, by default `/pnfs/dune/scratch/users/lorenzog/ndfd_pairs_lepswap_saveall`, next to the stage-1 `pair_allinfo_h5/`):

- `pair_fdreco_h5/FHC.<seed>.ndfd_preco_pairs_fdreco.h5`: final file, the stage-1 content plus the SimChannels and `fd_reco`, `fd_reco_trim`.
- `pair_fdsimchannels_h5/FHC.<seed>.ndfd_preco_pairs_fdsimchannels.h5`: 3A output. The jobs cannot delete it (DUNE job tokens have no `storage.modify` scope, so `ifdh rm` gets HTTP 403); delete it from the gpvm with `rm` once the final file exists.
- `stage3_logs/FHC.<seed>.ndfd_preco_pairs.3a|3b.job.out|err`: job logs, also for failed jobs, but not for jobs killed by the batch system. These are the only logs: the script submits without `JOBSUB_OUTPUT_URL`, so jobsub's web-log sandbox is not used. With it, jobsub copies two files per DAG node to `/dune/persistent/jobsub` one by one before submitting, and dCache throttles that (HTTP 429) for DAGs of thousands of nodes.

```bash
bash bash/submit_stage3.sh -h                 # options
bash bash/submit_stage3.sh -d -n 3            # dry run: write the DAG for 3 files, print the command
bash bash/submit_stage3.sh -n 5 -o <test OUT> -i <folder with stage-1 h5>   # small test
bash bash/submit_stage3.sh                    # everything, one DAG, at most 200 jobs in the queue
bash bash/submit_stage3.sh -x 1000            # same, at most 1000 jobs in the queue
```

Rerunning the same command submits only what is missing:

- files with a final output are skipped;
- files with only a 3A output get 3B alone.

Don't rerun while DAGs of an earlier submission are still in the queue (check with `jobsub_q`), or their files are submitted twice.

Resources per job (`-A` for 3A, `-B` for 3B, as `lifetime,disk,memory`):

- 3A: default `4h,30GB,6000MB`.
- 3B: default `12h,30GB,6000MB`.

These come from the README figures for ~300 events/file; the stage-1 files have about 130. Set them from the step timestamps in the logs of the first test.

## Electron mode (`-E`)

The stage-1 files also hold `fd_deps_electron`, the FD deposits with the lepton swapped to an electron. `bash bash/submit_stage3.sh -E ...` runs the steps `3a_electron`, `3b_electron`: the untrimmed pass uses them instead of `fd_deps`, and the trim pass is unchanged. It still uses the muon `fd_deps_trim`, because stage 1 has no trimmed electron deposits. The two modes are either/or: one submission runs one mode.

| | muon mode (default) | electron mode (`-E`) |
|---|---|---|
| Steps | `3a`, `3b` | `3a_electron`, `3b_electron` |
| 3A reads | `fd_deps` and `fd_deps_trim` | `fd_deps_electron` and `fd_deps_trim` |
| 3A writes | `fd_simchannels`, `fd_simchannels_trim` | `fd_simchannels_electron`, `fd_simchannels_trim` |
| 3B writes | `fd_reco`, `fd_reco_trim` | `fd_reco_electron`, `fd_reco_trim` |
| 3A output | `pair_fdsimchannels_h5/<name>_fdsimchannels.h5` | `pair_fdsimchannels_electron_h5/<name>_fdsimchannels_electron.h5` |
| Final output | `pair_fdreco_h5/<name>_fdreco.h5` | `pair_fdreco_electron_h5/<name>_fdreco_electron.h5` |
| Logs | `stage3_logs/<name>.3a\|3b.job.*` | `stage3_logs/<name>.3a_electron\|3b_electron.job.*` |

Every output is a copy of its input plus the new datasets, so all the stage-1 datasets are kept. The other mode can be run later on the final files, e.g. the muon mode after the electron one:

```bash
bash bash/submit_stage3.sh -E                                   # electron: pair_fdreco_electron_h5/
bash bash/submit_stage3.sh -i $OUT/pair_fdreco_electron_h5      # muon on those files: pair_fdreco_h5/<name>_fdreco_electron_fdreco.h5, with both
```

Running the muon mode on the stage-1 files instead gives a separate file with the muon datasets only.

The trim pass writes the same datasets in both modes. If the file already has its output from the other mode, the job skips it (3A: `fd_simchannels_trim` present; 3B: `fd_reco_trim` present), so the trimmed reco is done only once.

Each job checks its input before running: the needed datasets must be there and the ones it would write must not, so a file is never processed twice in the same mode.

### Code needed

The dataset names were hardcoded in the modules. Electron mode needs these module parameters, whose defaults are the old names, so muon mode is unchanged:

| Repo | Module | Parameter (default) |
|---|---|---|
| duneextrapolation | `LoadFDDepos` | `DeposDataset` (`fd_deps`) |
| duneextrapolation | `AddFDSimChannels` | `SimChannelsGroup` (`fd_simchannels`) |
| dunetpc | `LoadFDSimChannels` | `SimChannelsGroup` (`fd_simchannels`) |
| dunetpc | `AddFDReco` | `RecoDataset` (`fd_reco`) |

The job script sets them in the job fcls for the electron steps. It stops with an error if the module config fcl in the tarball doesn't define the parameter, meaning the tarball was built from code without them, instead of silently writing to the muon datasets.

The changes are in the forks `lgiannes/duneextrapolation` (branch `lepton_swap`, `33130f8`) and `lgiannes/dunetpc` (branch `AddEtrim`, `b256a32`). The gpvm build areas are on these commits, and the tarballs of Dec 22 2026 are built from them.

After a code change, rebuild in place:

1. Pull in `larsoft_area_duneextrapolation/srcs/duneextrapolation` (remote `fork`) and `larsoft_area_dunetpc/srcs/dunetpc` (remote `origin`).
2. Inside the SL7 container, from `fd_detsim_reco/`, run `bash rebuild.sh dx` and/or `bash rebuild.sh tpc`:
   ```bash
   apptainer exec -B /cvmfs,/exp,/nashome,/pnfs,/opt \
     /cvmfs/singularity.opensciencegrid.org/fermilab/fnal-dev-sl7:latest bash rebuild.sh tpc
   ```
   - It runs `mrbsetenv`, then `mrb i`, which recompiles only the changed files (about 2 min each).
   - For dunetpc it switches to cmake v3_12_1 in between, as `build_tpc.sh` does.
   - `build_dx.sh` and `build_tpc.sh` are only for creating the areas from scratch.
3. Remake the tarball of each rebuilt area with the README `tar` commands.

## Log size

Electron drift prints a `SimDriftElectrons` warning for every deposit outside the TPCs: about 2 million lines per 3A job, 100–400 MB of logs. 3A runs it through a wrapper fcl, written by the job, that includes the original `ionandscint_elecdrift_dune10kt_1x2x6oldgeooldg4params.fcl` and keeps only the first 5 messages of that category:

```
services.message.destinations.STDOUT.categories.SimDriftElectrons.limit: 5
```
