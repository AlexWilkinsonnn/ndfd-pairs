#!/bin/bash
# Submit stage 1 (ndfd_depos) at NERSC Perlmutter: the same chain and produce script as submit_stage1.sh
# at Fermilab, run as a Slurm job array, one seed per array task.
#   GENIE -> edep-sim (LAr bath + ND) -> ND_CAFMaker paramreco -> DUNE_ND_GeoEff throws -> pair h5
#   GENIE rootracker -> mu -> e lepton swap -> edep-sim (LAr bath, electrons)
#
# Run on a Perlmutter login node. Each array task runs stage1_nersc_job.sh, which runs
#   produce_edep-paramreco_larbath_transrots_tdr_lepswap.sh FIRST NPOT
# inside the SL7 image (shifter, fermilab/fnal-wn-sl7:latest) with CVMFS. Seed = 1000000 + FIRST + task
# index, so the output is FHC.<seed>.ndfd_preco_pairs.h5, as at Fermilab.
# Expect ~0.13 selected pairs per 1e13 POT (1e15 POT/job -> ~130 pairs, ~1-2 h).
#
# Usage:
#   bash submit_stage1_nersc.sh [-n NJOBS] [-p POT_PER_JOB] [-f FIRST] [-o OUT_PARENT_FOLDER] [-t TIME]
#                               [-q QOS] [-A ACCOUNT] [-j MAXRUNNING] [-m MAILMODE] [-e EMAIL]
#                               [-s PRODUCE] [-d]
#     -n  number of jobs (array tasks)          (default 3; at most 5000 in shared, 5 in debug)
#     -p  POT per job                           (default 1e15)
#     -f  run-number offset FIRST               (default: auto, first seed after the highest
#                                                FHC.<seed>.*.h5 already in the output dir; refused
#                                                while stage1 jobs are queued or running -> pass -f then)
#     -o  output parent folder                  (default $OUT_PARENT_FOLDER below; the jobs create
#                                                the subfolders they write to)
#     -t  wall time per job                     (default 06:00:00; max 48:00:00 shared, 00:30:00 debug)
#     -q  QOS: shared (1 core per job, charged per core) or debug (tests: whole node charged,
#         <= 30 min, at most 5 jobs queued)     (default shared)
#     -A  NERSC account                         (default dune)
#     -j  max array tasks running at once       (default: no limit)
#     -m  email: never | error | always         (default error; Slurm mails for the array, not per task)
#     -e  email address                         (default lgiannes@uni-mainz.de; -e '' -> your NERSC address)
#     -s  produce script                        (default $PRODUCE below)
#     -d  dry run: print the sbatch command, copy nothing, submit nothing
#
# At each submission the code (ND_CAFMaker, DUNE_ND_GeoEff, sim_inputs_larbath_selected_ndfd_pairs,
# lepton_swap, utils and the produce script) is copied to $JOBAREA/code_<date>_<id>: as with the Fermilab
# code tarball, editing the repo after submitting does not affect queued jobs. The venv is synced to
# $JOBAREA/venv (only changed files are copied, so after the first time it takes seconds).
#
# Before the first submission, build the venv on a login node, inside the SL7 image (from the repo top):
#   shifter --image=fermilab/fnal-wn-sl7:latest --module=cvmfs bash make_venv.sh
# Monitor:  squeue --me    (finished tasks: sacct -j <jobid>; cancel the array: scancel <jobid>)
# Logs:     $OUT_PARENT_FOLDER/logs/FHC.<seed>.job.out / .job.err (produce script, SAVE_LOGS=true), and
#           the Slurm log of each task, also for tasks killed at the wall time:
#           $OUT_PARENT_FOLDER/slurm/stage1_<jobid>_<task>.out
# $SCRATCH is purged: files not accessed for 8 weeks are deleted. Copy what you keep elsewhere.
#

REPO=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
# Output parent folder (-o to change it per submission). Each job writes to subfolders: pair_allinfo_h5,
# logs, and genie, edep, caf, pair_root if their SAVE_* flag is on in the produce script.
OUT_PARENT_FOLDER=$SCRATCH/ndfd_pairs/FHC
PRODUCE=$REPO/ndfd_depos/nd-sim-tools/produce_scripts/produce_edep-paramreco_larbath_transrots_tdr_lepswap.sh
JOB_SCRIPT=$REPO/bash/stage1_nersc_job.sh
# staged code (code_*), venv (venv) and work dirs of the running jobs (work)
JOBAREA=$SCRATCH/ndfd_pairs_jobarea
IMAGE=fermilab/fnal-wn-sl7:latest
INPUTS=$REPO/ndfd_depos/nd-sim-tools/inputs
CODE_CONTENT="ND_CAFMaker DUNE_ND_GeoEff sim_inputs_larbath_selected_ndfd_pairs"
# also staged, from outside $INPUTS (dirs of ndfd_depos): the mu -> e lepton swap and utils (count_events.py)
EXTRA_PARENT=$REPO/ndfd_depos
CODE_EXTRA="lepton_swap utils"
VENV_DIR=.venv_3.9.2_ndfd_pairs
NJOBS=3; NPOT=1e15; FIRST=auto; WALL=06:00:00; QOS=shared; ACCOUNT=dune; MAXRUN=; DRY=false
# not called MAIL: login shells set MAIL to the system mailbox path
MAILMODE=error; EMAIL=lgiannes@uni-mainz.de
JOBNAME=stage1_FHC

while getopts "n:p:f:o:t:q:A:j:m:e:s:dh" o; do
  case $o in
    n) NJOBS=$OPTARG ;; p) NPOT=$OPTARG ;; f) FIRST=$OPTARG ;; o) OUT_PARENT_FOLDER=$OPTARG ;;
    t) WALL=$OPTARG ;; q) QOS=$OPTARG ;; A) ACCOUNT=$OPTARG ;; j) MAXRUN=$OPTARG ;;
    m) MAILMODE=$OPTARG ;; e) EMAIL=$OPTARG ;; s) PRODUCE=$OPTARG ;; d) DRY=true ;;
    *) sed -n '2,46p' "$0"; exit 0 ;;
  esac
done

[ -n "$SCRATCH" ] || { echo "SCRATCH is not set: run on a Perlmutter login node"; exit 1; }
for c in sbatch squeue shifter rsync; do
  command -v $c >/dev/null || { echo "$c not found: run on a Perlmutter login node"; exit 1; }
done

case $QOS in
  shared) maxjobs=5000 ;;
  debug)  maxjobs=5 ;;
  *) echo "-q must be shared or debug (one seed uses one core: whole-node QOSes would waste the node)"; exit 1 ;;
esac
[[ "$NJOBS" =~ ^[1-9][0-9]*$ ]] && [ "$NJOBS" -le $maxjobs ] || { echo "-n must be 1..$maxjobs for QOS $QOS"; exit 1; }
[ -z "$MAXRUN" ] || [[ "$MAXRUN" =~ ^[1-9][0-9]*$ ]] || { echo "-j must be a positive integer"; exit 1; }

case $MAILMODE in
  never)  MAIL_OPTS=() ;;
  error)  MAIL_OPTS=(--mail-type=FAIL) ;;
  always) MAIL_OPTS=(--mail-type=ALL) ;;
  *) echo "-m must be never, error or always"; exit 1 ;;
esac
if [ -n "$EMAIL" ] && [ "$MAILMODE" != never ]; then
  [[ "$EMAIL" =~ ^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+$ ]] || { echo "Bad email address: $EMAIL"; exit 1; }
  MAIL_OPTS+=(--mail-user="$EMAIL")
fi

for f in "$PRODUCE" "$JOB_SCRIPT"; do [ -f "$f" ] || { echo "Missing: $f"; exit 1; }; done
for d in $CODE_CONTENT; do [ -d "$INPUTS/$d" ] || { echo "Missing: $INPUTS/$d (submodules checked out?)"; exit 1; }; done
for d in $CODE_EXTRA; do [ -d "$EXTRA_PARENT/$d" ] || { echo "Missing: $EXTRA_PARENT/$d"; exit 1; }; done
[ -d "$INPUTS/$VENV_DIR" ] || { echo "Missing venv $INPUTS/$VENV_DIR: build it first (see the top of this script)"; exit 1; }

# Outputs: the jobs get OUT_PARENT_FOLDER and create their subfolders themselves.
# Here only the h5 subfolder is read, for -f auto and the seed clash check.
case $OUT_PARENT_FOLDER in /*) ;; *) echo "-o must be an absolute path"; exit 1 ;; esac
H5DIR=$OUT_PARENT_FOLDER/pair_allinfo_h5
SLURM_LOGS=$OUT_PARENT_FOLDER/slurm

if [ "$FIRST" = auto ]; then
  queued=$(squeue --me -h -n $JOBNAME -o %i | head -3)
  [ -n "$queued" ] && { echo "$JOBNAME jobs still queued/running ($(echo $queued)): -f auto cannot see their seeds. Pass -f."; exit 1; }
  last=$(ls "$H5DIR" 2>/dev/null | sed -n 's/^FHC\.\([0-9]*\)\..*h5$/\1/p' | sort -n | tail -1)
  FIRST=$(( ${last:-999999} + 1 - 1000000 ))
fi
seed0=$((1000000 + FIRST)); seed1=$((seed0 + NJOBS - 1))
clash=$(ls "$H5DIR" 2>/dev/null | sed -n 's/^FHC\.\([0-9]*\)\..*h5$/\1/p' | awk -v a=$seed0 -v b=$seed1 '$1>=a && $1<=b' | head -3)
[ -n "$clash" ] && { echo "Seeds $seed0-$seed1 overlap existing files in $H5DIR (e.g. $clash). Use -f."; exit 1; }

echo "Produce script : $PRODUCE"
echo "Jobs           : $NJOBS x $NPOT POT, FIRST=$FIRST -> seeds $seed0..$seed1"
echo "Slurm          : account $ACCOUNT, QOS $QOS, wall time $WALL${MAXRUN:+, at most $MAXRUN running}"
echo "Email          : $MAILMODE${MAIL_OPTS[1]:+ -> $EMAIL}"
echo "Outputs        : $OUT_PARENT_FOLDER/"

# Stage the code (new folder per submission) and sync the venv
if $DRY; then
  CODE_DIR=$JOBAREA/code_DRYRUN
  echo "Would copy the code to $JOBAREA/code_<date>_<id> and sync the venv to $JOBAREA/venv"
else
  mkdir -p "$JOBAREA/work" "$JOBAREA/venv" "$SLURM_LOGS" || exit 1
  CODE_DIR=$(mktemp -d "$JOBAREA/code_$(date +%Y%m%d_%H%M%S)_XXXX") || exit 1
  src=()
  for d in $CODE_CONTENT; do src+=("$INPUTS/$d"); done
  for d in $CODE_EXTRA; do src+=("$EXTRA_PARENT/$d"); done
  rsync -a --exclude=__pycache__ "${src[@]}" "$PRODUCE" "$CODE_DIR/" || { echo "Copying the code failed"; exit 1; }
  echo "Code copied to $CODE_DIR ($(du -sh "$CODE_DIR" | cut -f1))"
  echo "Syncing the venv to $JOBAREA/venv ..."
  rsync -a --delete "$INPUTS/$VENV_DIR" "$JOBAREA/venv/" || { echo "Syncing the venv failed"; exit 1; }
fi

# read by stage1_nersc_job.sh (sbatch exports the submission environment to the job)
export CODE_DIR VENV_PARENT=$JOBAREA/venv PRODUCE_NAME=$(basename "$PRODUCE") IMAGE FIRST NPOT \
       OUT_PARENT_FOLDER WORK_PARENT=$JOBAREA/work

# --cpus-per-task=2: one physical core (2 hyperthreads) and 2 x 1796 MB = 3.5 GB of memory
# (Fermilab jobs ask 3000 MB); in shared the charge is for these 2 CPUs only
cmd=(sbatch --parsable --job-name=$JOBNAME --account="$ACCOUNT" --constraint=cpu --qos="$QOS"
     --time="$WALL" --array=0-$((NJOBS - 1))${MAXRUN:+%$MAXRUN} --ntasks=1 --cpus-per-task=2
     --image="$IMAGE" --module=cvmfs --output="$SLURM_LOGS/stage1_%A_%a.out"
     "${MAIL_OPTS[@]}" "$JOB_SCRIPT")
echo
if $DRY; then
  printf '%q ' "${cmd[@]}"; echo
  echo; echo "Dry run: nothing copied or submitted. Outputs would go to:"
else
  jobid=$("${cmd[@]}") || { echo "sbatch failed"; exit 1; }
  echo "Submitted array job $jobid ($NJOBS task(s)). When they finish, the h5 files will be in:"
fi
echo "  $H5DIR/FHC.<seed>.ndfd_preco_pairs.h5   (seeds $seed0..$seed1)"
grep -qE '^SAVE_LOGS=true' "$PRODUCE" && \
  echo "Job logs (also for failed jobs): $OUT_PARENT_FOLDER/logs/FHC.<seed>.job.out / .job.err"
echo "Slurm logs: $SLURM_LOGS/stage1_${jobid:-<jobid>}_<task>.out"
echo "Monitor: squeue --me    (finished: sacct -j ${jobid:-<jobid>})"
