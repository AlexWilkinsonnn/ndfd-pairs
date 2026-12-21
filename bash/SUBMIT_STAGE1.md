# Submitting stage 1 jobs (`submit_stage1.sh`)

How to run stage 1 on the grid. For what each job does, see [STAGE1.md](../wikis/STAGE1.md).
To run it at NERSC instead, see [Running at NERSC](#running-at-nersc-submit_stage1_nerscsh) at the end.

## Before submitting (on a dunegpvm)

```bash
cd /exp/dune/app/users/lorenzog/ndfd-pairs
git pull                                     # parent repo
cd ndfd_depos/nd-sim-tools && git pull && cd ../..
htgettoken -a htvaultprod.fnal.gov -i dune   # grid token, if expired
```

Run the script from a **login shell** on the gpvm (AlmaLinux 9, native jobsub_lite), not inside the SL7 container.

## Submit

```bash
bash bash/submit_stage1.sh -n 10 -p 1e16 -l 12h     # 10 jobs, 1e16 POT each
bash bash/submit_stage1.sh -d -n 10 -p 1e16        # dry run: print, do not submit
bash bash/submit_stage1.sh -h                       # all options
```

| option | meaning | default |
|---|---|---|
| `-n` | number of jobs | 3 |
| `-p` | POT per job (~0.13 selected pairs per 1e13 POT) | 1e15 |
| `-f` | run-number offset; seed = 1000000 + FIRST + PROCESS | auto: after the highest seed already in the output dir |
| `-o` | output parent folder (passed to the jobs, which create the subfolders) | `OUT_PARENT_FOLDER` at the top of `submit_stage1.sh` |
| `-l` | expected job lifetime | 6h |
| `-D` | disk request per job | 60GB |
| `-M` | memory request per job | 3000MB |
| `-r` | rebuild the code tarball | |
| `-R` | rebuild the venv tarball | |
| `-m` / `-e` | mail mode (`never`, `error`, `always`) / address | `error` / your address |

Auto `-f` only sees finished files. If jobs are still running, pass `-f` yourself, or the new jobs will reuse their seeds.

At the end, the script prints the folder the h5 files will go to.

## Tarballs: when to rebuild

The jobs get two tarballs from `/exp/dune/data/users/lorenzog/ndfd-pairs-tarballs/`.

| tarball | content | size | rebuild |
|---|---|---|---|
| `ndfd_code.tar.gz` | `ND_CAFMaker`, `DUNE_ND_GeoEff`, `sim_inputs_larbath_selected_ndfd_pairs`, plus `ndfd_depos/lepton_swap` and `ndfd_depos/utils` (`count_events.py`, the event count summary at the end of the job) | ~4 MB, < 1 s | `-r`, after editing any of those dirs |
| `ndfd_venv.tar.gz` | `.venv_3.9.2_ndfd_pairs` | ~270 MB, **15–20 min** | `-R`, only after changing the venv |

- A missing tarball is built automatically. The first venv build is slow: it reads thousands of small files from `/exp`.
- The code tarball is also rebuilt automatically if one of the `ndfd_depos` dirs (`CODE_EXTRA` in the script) is missing from it.
- If you change files without rebuilding, the script warns that the tarball is out of date.
- The build writes to `*.tar.gz.tmp` and renames it only when it is complete. If you Ctrl-C a build, the `.tmp` file stays and the next run starts over. Do not use a `.tmp` file.
- The **produce script is not in a tarball**: it is sent fresh at every submission, so editing it needs no rebuild.
- The first submission after a rebuild uploads the new tarball, so it is slower. Later submissions reuse the uploaded copy.

## jobsub cheat sheet

Job IDs:

- `12345678.0@jobsub01.fnal.gov` is a single job (cluster `12345678`, process `0`).
- `12345678@jobsub01.fnal.gov` is the whole cluster, i.e. all `-n` jobs of one submission.

`submit_stage1.sh` prints the IDs. All commands need `-G dune`.

**Status**

```bash
jobsub_q -G dune --user $USER                 # my jobs (I idle, R running, H held, X removed)
jobsub_q -G dune -J <cluster>@jobsub01.fnal.gov   # one submission
jobsub_q -G dune --user $USER -hold           # held jobs + hold reason (condor_q options pass through)
jobsub_q -G dune -J <jobid> -better-analyze   # why an idle job does not start
jobsub_history -G dune --user $USER           # finished jobs
jobsub_totals                                 # summary counts (run with -h for options)
```

**Logs.** These are only available once the job has finished. There is no live stdout and no `condor_tail`.

**Log files in the output area (default).** With `SAVE_LOGS=true` in the produce script, each job writes its stdout and stderr as plain text files. You don't need `jobsub_fetchlog`:
```bash
less /pnfs/dune/scratch/users/lorenzog/ndfd_pairs_test/FHC/logs/FHC.<seed>.job.out   # = LOG_OUTPUT
less /pnfs/dune/scratch/users/lorenzog/ndfd_pairs_test/FHC/logs/FHC.<seed>.job.err
tail -3 .../logs/FHC.<seed>.job.out          # "h5 file saved: ..." / "ERROR: ...", then "Exit status: N"
grep -L "Exit status: 0" .../logs/*.job.out  # the jobs that failed
```
- **What is in the files:** everything the produce script prints, copied by an exit trap whatever the exit status, so failed jobs have logs too.
- **The directory:** `$OUT_PARENT_FOLDER/logs`, created by the job if missing.
- **Killed jobs:** a job killed by the batch system (lifetime or memory exceeded) never reaches the trap. For those, use `jobsub_fetchlog`:

```bash
jobsub_fetchlog -G dune -J <jobid> --partial --destdir logs_<jobid>   # stdout/stderr only, unpacked
jobsub_fetchlog -G dune -J <jobid> --destdir logs_<jobid>             # everything (incl. condor logs)
less logs_<jobid>/*.out                                               # job stdout (the produce script)
less logs_<jobid>/*.err                                               # job stderr
tail -3 logs_<jobid>/*.out                                            # "h5 file saved: ..." or "ERROR: ..."
```

- `jobsub_fetchlog --condor` crashes (htcondor2 bug); use the default mode.
- A failed h5 copy prints `ERROR: ...` and the job exits with an error, so you get a mail with `-m error`.

**Control**

```bash
jobsub_rm      -G dune -J <jobid or cluster>      # kill
jobsub_rm      -G dune --user $USER               # kill ALL my jobs
jobsub_hold    -G dune -J <jobid or cluster>      # pause
jobsub_release -G dune -J <jobid or cluster>      # resume (also releases jobs held by the system)
jobsub_wait    -G dune -J <cluster>               # block until done
```

**Outputs**

```bash
ls -lrt /pnfs/dune/scratch/users/lorenzog/ndfd_pairs_test/FHC/pair_allinfo_h5/ | tail
```

## Outputs

**Setting the output folder.** Set `OUT_PARENT_FOLDER` at the top of `submit_stage1.sh`, or pass `-o` for one submission.
- **How it reaches the jobs:** it is passed with `jobsub_submit -e`.
- **Subfolders:** the produce script (`ndfd_depos/nd-sim-tools/produce_scripts/produce_edep-paramreco_larbath_transrots_tdr_lepswap.sh`) puts every output in a subfolder: `pair_allinfo_h5`, `logs`, `genie`, `edep`, `caf` and `pair_root`. At the start of the job it creates the ones it will write to (`ifdh mkdir_p`). If that fails, the job stops in its first minutes with `ERROR: cannot create output folder ...`.
- **Interactive runs:** the produce script has its own default, used only when it runs without the submit script.
- **`..._tdr.sh`:** the same pipeline without the lepton swap. It still has its own hard-coded paths and does not create folders.

Currently:
 
```
/pnfs/dune/scratch/users/lorenzog/ndfd_pairs_test/FHC/pair_allinfo_h5/FHC.<seed>.ndfd_preco_pairs.h5
```

Only the h5 is saved by default. Set the `SAVE_*` flags in the produce script to keep the intermediate files (GENIE, edep-sim, CAF, throw outputs). In the lepswap script, `SAVE_GTRAC` keeps the original and swapped RooTracker files (`<horn>.<seed>.gtrac.root`, `<horn>.<seed>.swap.gtrac.root`) `SAVE_EDEP` also keeps the electron LAr-bath deposits (`<horn>.<seed>.edep_larbath_swap.root`), and `SAVE_NDFD_ROOT` also keeps their throw output (`<horn>.<seed>.n2fd_paired_out_electron.root`). `/pnfs/.../scratch` is not permanent: copy files you want to keep to `/pnfs/dune/persistent` or `/exp/dune/data`.

## Editing code (laptop ↔ cluster)

Edit on the laptop, commit and push. Then `git pull` on the cluster, in the parent repo and in `nd-sim-tools`. If you changed code that goes into the tarball, submit with `-r`.

After pushing a change to `nd-sim-tools`, also record the new submodule commit in the parent repo:

```bash
git add ndfd_depos/nd-sim-tools && git commit
```

Otherwise `git submodule status` shows `+` on the cluster.

## Running at NERSC (`submit_stage1_nersc.sh`)

The same jobs run on Perlmutter: same produce script, seeds and output file names. They run as a Slurm job array, one seed per array task, inside the same SL7 image (shifter) with the CVMFS software.

One-time setup, on a Perlmutter login node:

```bash
git clone -b lepton_swap git@github.com:AlexWilkinsonnn/ndfd-pairs.git
cd ndfd-pairs
git submodule update --init ndfd_depos/nd-sim-tools   # stage 1 needs only this submodule
git -C ndfd_depos/nd-sim-tools checkout lepton_swap
shifter --image=fermilab/fnal-wn-sl7:latest --module=cvmfs bash make_venv.sh
```

Submit (`bash bash/submit_stage1_nersc.sh -h` lists all options):

```bash
bash bash/submit_stage1_nersc.sh -n 200 -p 1e15                          # account dune, QOS shared
bash bash/submit_stage1_nersc.sh -n 1 -p 1e14 -q debug -t 00:30:00 -o $SCRATCH/ndfd_pairs_test/FHC   # quick test
```

What differs from Fermilab:

| | Fermilab | NERSC |
|---|---|---|
| Batch system | jobsub_lite (HTCondor) | Slurm array (`squeue --me`, `sacct -j <id>`, `scancel <id>`) |
| Container | apptainer, SL7 image from CVMFS | shifter, `fermilab/fnal-wn-sl7:latest` |
| Code + venv | tarballs, rebuilt with `-r` / `-R` | copied to `$SCRATCH/ndfd_pairs_jobarea` at every submission (code in a new folder each time, venv synced) |
| Outputs | `/pnfs/...` (`-o`) | `$SCRATCH/ndfd_pairs/FHC` (`-o`); **purged after 8 weeks without access** |
| Resources | 1 CPU, 3000 MB | 1 core (2 hyperthreads), 3.5 GB, charged per core in QOS `shared` |
| Logs | `<out>/logs` | `<out>/logs`, and the Slurm log of each task in `<out>/slurm` (also for tasks killed at the wall time) |

Each task runs `stage1_nersc_job.sh`, which sets the variables jobsub sets on the grid (`PROCESS`, `INPUT_TAR_DIR_LOCAL`, `_CONDOR_JOB_IWD`), so the produce script runs unchanged. Its work dir in `$SCRATCH/ndfd_pairs_jobarea/work` is deleted when the task succeeds and kept when it fails.
