#!/bin/bash
# Submit stage 3 (FD SimChannels + FD detsim/reco) for every ND-FD pair h5 in a folder, as HTCondor DAGs.
# Run on a dunegpvm. For each input file FHC.<seed>.ndfd_preco_pairs.h5 a DAG chain runs
#   3a  fd_detsim_reco/jobs/stage3_job.sh 3a OUT <input>      (duneextrapolation: SimChannels)
#   3b  fd_detsim_reco/jobs/stage3_job.sh 3b OUT <3a output>  (dunetpc: detsim + reco)
# and 3b starts only if 3a succeeded. Files are grouped CHUNK per DAG (one jobsub_submit per DAG);
# chains are independent, so a failure blocks only that file's 3b.
# Both modes also run the trim pass on the muon fd_deps_trim. Muon mode (default) runs the untrimmed pass
# on fd_deps; electron mode (-E) runs 3a_electron, 3b_electron, with the untrimmed pass on fd_deps_electron.
#
# Outputs, in OUT (electron mode: <X>_electron instead of <X>, e.g. pair_fdreco_electron_h5/<name>_fdreco_electron.h5):
#   pair_fdsimchannels_h5/<name>_fdsimchannels.h5   3a output, not deleted by the jobs (no permission)
#   pair_fdreco_h5/<name>_fdreco.h5                 final output: the input file + SimChannels + reco
#   stage3_logs/<name>.<step>.job.out|err           job logs (also for failed jobs)
# The outputs keep all the input datasets, so the other mode can be run later with -i on the output folder.
# Rerunning the same command submits only what is missing: files with a final output are skipped,
# files with only a 3a output get 3b alone. Do not rerun while DAGs of an earlier submission are still
# running (their files would be submitted twice): check with jobsub_q first.
#
# Usage: bash bash/submit_stage3.sh [options]
#   -E        electron mode: 3a_electron, 3b_electron (needs builds with the electron-mode module parameters)
#   -o OUT    output parent folder (default: the stage-1 production folder, see OUT below)
#   -i DIR    input folder with the stage-1 h5 files (default: OUT/pair_allinfo_h5)
#   -n N      submit at most N files (default: all)
#   -c N      files per DAG (default 30000: one DAG for a whole production). Every DAG is a separate
#             jobsub_submit (fast once the tarball hashes are saved, see rcds_hash below)
#   -x N      at most N jobs of each DAG in the queue (idle + running) at once (jobsub --maxConcurrent;
#             default 200, 0 = no limit). This, not -c, limits how many jobs start together
#   -A L,D,M  3a lifetime,disk,memory (default 4h,30GB,6000MB)
#   -B L,D,M  3b lifetime,disk,memory (default 12h,30GB,6000MB)
#   -m MODE   mail: never, error (default) or always
#   -e ADDR   email address (default below; "" for the jobsub default, $USER@fnal.gov)
#   -d        dry run: write the DAG files and print the jobsub_submit commands, submit nothing
#   -h        this help
#
# Examples:
#   bash bash/submit_stage3.sh -d -n 3                  # look at the DAG for 3 files
#   bash bash/submit_stage3.sh -n 5 -o /pnfs/dune/scratch/users/lorenzog/stage3_test \
#        -i /pnfs/dune/scratch/users/lorenzog/ndfd_pairs_lepswap_saveall/pair_allinfo_h5
#   bash bash/submit_stage3.sh -x 1000                  # everything, at most 1000 jobs queued
#   bash bash/submit_stage3.sh -E -x 1000               # the same, electron mode
#

REPO=/exp/dune/app/users/lorenzog/ndfd-pairs
JOB=$REPO/fd_detsim_reco/jobs/stage3_job.sh
OUT=/pnfs/dune/scratch/users/lorenzog/ndfd_pairs_lepswap_saveall
INDIR=""
# Built with fd_detsim_reco/build_dx.sh and build_tpc.sh, tarred as in fd_detsim_reco/README.md.
# Order matters: the job reads the first from $INPUT_TAR_DIR_LOCAL (3a), the second from
# $INPUT_TAR_DIR_LOCAL_1 (3b).
TAR_DX=/exp/dune/data/users/lorenzog/ndfd-pairs-tarballs/jobdata_duneextrapolation.tar.gz
TAR_TPC=/exp/dune/data/users/lorenzog/ndfd-pairs-tarballs/jobdata_dunetpc.tar.gz
DAGDIR=/exp/dune/data/users/lorenzog/stage3_dags/$(date +%Y%m%d_%H%M%S)
NMAX=0; CHUNK=30000; MAXCONC=200;RES_A=4h,30GB,6000MB; RES_B=12h,30GB,6000MB; DRY=false; SFX=""
# not called MAIL: login shells set MAIL to the system mailbox path
MAILMODE=error; EMAIL=lgiannes@uni-mainz.de

while getopts "Eo:i:n:c:x:A:B:m:e:dh" o; do
  case $o in
    E) SFX=_electron ;;
    o) OUT=$OPTARG ;; i) INDIR=$OPTARG ;; n) NMAX=$OPTARG ;; c) CHUNK=$OPTARG ;; x) MAXCONC=$OPTARG ;;
    A) RES_A=$OPTARG ;; B) RES_B=$OPTARG ;; m) MAILMODE=$OPTARG ;; e) EMAIL=$OPTARG ;; d) DRY=true ;;
    *) sed -n '2,43p' "$0"; exit 0 ;;
  esac
done

# jobsub_lite needs the login environment (JOBSUB_DROPBOX_SERVER_LIST etc.);
# without it the tarball upload fails with NoPublisherHandlerServerError.
if [ -z "$JOBSUB_DROPBOX_SERVER_LIST" ] && [ -z "$_SUBMIT_STAGE3_RELOGIN" ]; then
  export _SUBMIT_STAGE3_RELOGIN=1
  exec bash -l "$0" "$@"
fi
command -v jobsub_submit >/dev/null || { echo "jobsub_submit not found (run on a dunegpvm)"; exit 1; }

case $OUT in /*) ;; *) echo "-o must be an absolute path"; exit 1 ;; esac
OUT=${OUT%/}
INDIR=${INDIR:-$OUT/pair_allinfo_h5}
STEP_A=3a$SFX; STEP_B=3b$SFX
SC_SFX=_fdsimchannels$SFX; RECO_SFX=_fdreco$SFX   # file name suffixes of the 3a and final outputs
SC_DIR=$OUT/pair_fdsimchannels${SFX}_h5
RECO_DIR=$OUT/pair_fdreco${SFX}_h5
LOG_DIR=$OUT/stage3_logs
[[ "$NMAX" =~ ^[0-9]+$ ]] && [[ "$CHUNK" =~ ^[1-9][0-9]*$ ]] || { echo "-n and -c must be integers"; exit 1; }
[[ "$MAXCONC" =~ ^[0-9]+$ ]] || { echo "-x must be an integer (0 = no limit)"; exit 1; }
[ "$MAXCONC" -eq 0 ] && MAXCONC=""

# resources L,D,M -> jobsub options for one DAG node
node_opts() {
  local l d m
  IFS=, read -r l d m <<< "$1"
  [ -n "$l" ] && [ -n "$d" ] && [ -n "$m" ] || { echo "bad resources '$1' (want lifetime,disk,memory)" >&2; exit 1; }
  echo "--expected-lifetime=$l --disk=$d --memory=$m --cpu=1"
}
OPTS_A=$(node_opts "$RES_A") || exit 1
OPTS_B=$(node_opts "$RES_B") || exit 1

case $MAILMODE in
  never)  MAIL_OPTS=(--mail_never) ;;
  error)  MAIL_OPTS=(--mail_on_error) ;;
  always) MAIL_OPTS=(--mail_always) ;;
  *) echo "-m must be never, error or always"; exit 1 ;;
esac
if [ -n "$EMAIL" ]; then
  [[ "$EMAIL" =~ ^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+$ ]] || { echo "Bad email address: $EMAIL"; exit 1; }
  MAIL_OPTS+=(--email-to "$EMAIL")
fi

for f in "$JOB" "$TAR_DX" "$TAR_TPC"; do [ -f "$f" ] || { echo "Missing: $f"; exit 1; }; done
[ -d "$INDIR" ] || { echo "Input folder not found: $INDIR"; exit 1; }

# What is already done: final outputs and 3a outputs, by name (FHC.<seed>.ndfd_preco_pairs)
declare -A HAVE_RECO HAVE_SC
while read -r f; do [ -n "$f" ] && HAVE_RECO[${f%$RECO_SFX.h5}]=1; done < <(ls "$RECO_DIR" 2>/dev/null | grep "$RECO_SFX\.h5$")
while read -r f; do [ -n "$f" ] && HAVE_SC[${f%$SC_SFX.h5}]=1; done < <(ls "$SC_DIR" 2>/dev/null | grep "$SC_SFX\.h5$")

# To do: "a <name>" = 3a then 3b, "b <name>" = 3b only
TODO=(); n_in=0; n_done=0; n_b=0
while read -r f; do
  [ -n "$f" ] || continue
  n_in=$((n_in + 1))
  name=${f%.h5}
  if [ -n "${HAVE_RECO[$name]}" ]; then n_done=$((n_done + 1)); continue; fi
  [ "$NMAX" -gt 0 ] && [ ${#TODO[@]} -ge "$NMAX" ] && continue
  if [ -n "${HAVE_SC[$name]}" ]; then TODO+=("b $name"); n_b=$((n_b + 1)); else TODO+=("a $name"); fi
done < <(ls "$INDIR" | grep '\.h5$' | sort -V)
NTODO=${#TODO[@]}
NDAGS=$(( (NTODO + CHUNK - 1) / CHUNK ))

echo "Mode           : $([ -n "$SFX" ] && echo "electron ($STEP_A, $STEP_B: fd_deps_electron + muon trim)" || echo "muon ($STEP_A, $STEP_B: fd_deps + muon trim)")"
echo "Job script     : $JOB"
echo "Tarballs       : $TAR_DX  (3a)"
echo "                 $TAR_TPC  (3b)"
echo "Input          : $INDIR  ($n_in h5 files, $n_done already done)"
echo "To submit      : $NTODO files ($((NTODO - n_b)) $STEP_A+$STEP_B, $n_b $STEP_B only) in $NDAGS DAG(s) of up to $CHUNK"
echo "Resources      : $STEP_A $OPTS_A"
echo "                 $STEP_B $OPTS_B"
echo "Max queued/DAG : ${MAXCONC:-no limit}"
echo "Email          : $MAILMODE -> ${EMAIL:-$USER@fnal.gov}"
echo "Outputs        : $RECO_DIR/<name>$RECO_SFX.h5"
echo "DAG files      : $DAGDIR/"
[ "$NTODO" -gt 0 ] || { echo "Nothing to submit."; exit 0; }

if ! $DRY; then
  # the jobs copy into these folders (ifdh cp does not create them)
  mkdir -p "$SC_DIR" "$RECO_DIR" "$LOG_DIR" || { echo "Could not create the output folders in $OUT"; exit 1; }
  # make sure a token exists (prompts for Kerberos/vault login only if needed)
  htgettoken -q -a htvaultprod.fnal.gov -i dune || { echo "htgettoken failed"; exit 1; }
fi
mkdir -p "$DAGDIR" || exit 1

# Tarballs. With --tar_file_name=dropbox://T jobsub_submit re-compresses T (bzip2 on one core, ~20 min for
# both tarballs) only to compute its sha256, finds it already published on RCDS (CVMFS, at
# /cvmfs/fifeuserN.opensciencegrid.org/sw/dune/<sha256>) and uploads nothing. A /cvmfs path given instead
# is used as it is, with the same INPUT_TAR_DIR_LOCAL(_1) in the job. So the hash is computed once per
# tarball build, with jobsub's own code (same bytes, same hash), and saved in T.rcds with T's size and
# mtime. While those match and the directory exists, the jobs get the /cvmfs path; otherwise dropbox://
# (which publishes the tarball if needed). RCDS deletes tarballs unused for a while: then dropbox:// again.
# rcds_hash T: (re)compute T.rcds ("size mtime sha256") if T changed since
rcds_hash() {
  local tar=$1 stamp h
  stamp=$(stat -c '%s %Y' "$tar")
  [ "$(cut -d' ' -f1,2 "$tar.rcds" 2>/dev/null)" = "$stamp" ] && return 0
  echo "Computing the RCDS hash of $tar (once per tarball build, ~10-20 min)"
  # tarchmod writes the .tbz2 into the current folder
  h=$(cd "$DAGDIR" && /usr/bin/python3 -I - "$tar" 2>/dev/null <<'PY' | tail -n 1
import os, sys
sys.path.insert(0, "/opt/jobsub_lite/lib")
from tarfiles import tarchmod, checksum_file  # what jobsub_submit does to a dropbox:// tarball
t = tarchmod(sys.argv[1])
print(checksum_file(t))
os.unlink(t)
PY
  )
  [[ "$h" =~ ^[0-9a-f]{64}$ ]] || { echo "WARNING: could not compute the RCDS hash of $tar: dropbox:// it is"; return 1; }
  echo "$stamp $h" > "$tar.rcds"
}
# tar_arg T: the --tar_file_name value for T
tar_arg() {
  local tar=$1 s m h d
  { read -r s m h < "$tar.rcds"; } 2>/dev/null
  if [ -n "$h" ] && [ "$s $m" = "$(stat -c '%s %Y' "$tar")" ]; then
    for d in /cvmfs/fifeuser{1,2,3,4}.opensciencegrid.org/sw/dune/$h; do
      [ -d "$d" ] && { echo "$d"; return; }
    done
  fi
  echo "dropbox://$tar"
}
if ! $DRY; then
  rcds_hash "$TAR_DX" & rcds_hash "$TAR_TPC" & wait
fi

# DAG file (dagNabbit format, see /opt/jobsub_lite/lib/dagnabbit.py): a <parallel> block of independent
# per-file chains, <serial> 3a -> 3b, or a lone 3b line when 3a is already done. The tarballs are given once
# on the jobsub_submit command line and inherited by every node: on a node line they would be re-hashed
# (2 GB) for each node. Lines must not end with a bare number (dagnabbit would replace it).
write_dag() {
  local dag=$1 first=$2 last=$3 i kind name
  {
    echo "<parallel>"
    for ((i = first; i < last; i++)); do
      read -r kind name <<< "${TODO[$i]}"
      if [ "$kind" = a ]; then
        echo "<serial>"
        echo "jobsub $OPTS_A file://$JOB $STEP_A $OUT $INDIR/$name.h5"
        echo "jobsub $OPTS_B file://$JOB $STEP_B $OUT $SC_DIR/${name}$SC_SFX.h5"
        echo "</serial>"
      else
        echo "jobsub $OPTS_B file://$JOB $STEP_B $OUT $SC_DIR/${name}$SC_SFX.h5"
      fi
    done
    echo "</parallel>"
  } > "$dag"
}

REQS='(TARGET.HAS_Singularity==true&&TARGET.HAS_CVMFS_dune_opensciencegrid_org==true&&TARGET.HAS_CVMFS_larsoft_opensciencegrid_org==true&&TARGET.CVMFS_dune_opensciencegrid_org_REVISION>=1105&&TARGET.HAS_CVMFS_fifeuser1_opensciencegrid_org==true&&TARGET.HAS_CVMFS_fifeuser2_opensciencegrid_org==true&&TARGET.HAS_CVMFS_fifeuser3_opensciencegrid_org==true&&TARGET.HAS_CVMFS_fifeuser4_opensciencegrid_org==true&&TARGET.HAS_CVMFS_dune_osgstorage_org==true)'
CONC_OPTS=(); [ -n "$MAXCONC" ] && CONC_OPTS=(--maxConcurrent "$MAXCONC")

for ((k = 0; k < NDAGS; k++)); do
  first=$((k * CHUNK)); last=$((first + CHUNK)); [ $last -gt $NTODO ] && last=$NTODO
  dag=$DAGDIR/dag_$(printf %03d $k).xml
  write_dag "$dag" $first $last
  # per DAG: after a dropbox:// submission the next DAGs can use the published path
  tar_dx=$(tar_arg "$TAR_DX"); tar_tpc=$(tar_arg "$TAR_TPC")
  cmd=(jobsub_submit -G dune "${MAIL_OPTS[@]}" "${CONC_OPTS[@]}"
       --resource-provides=usage_model=DEDICATED,OPPORTUNISTIC,OFFSITE
       --tar_file_name=$tar_dx --tar_file_name=$tar_tpc --use-cvmfs-dropbox
       -l '+SingularityImage="/cvmfs/singularity.opensciencegrid.org/fermilab/fnal-wn-sl7:latest"'
       --append_condor_requirements="$REQS"
       --dag file://$dag)
  echo; echo ">>> DAG $((k + 1))/$NDAGS: files $((first + 1))-$last -> $dag"
  echo "    tarballs: $tar_dx"
  echo "              $tar_tpc"
  if $DRY; then
    printf '%q ' "${cmd[@]}"; echo
  else
    # Without JOBSUB_OUTPUT_URL jobsub skips its "web logs" sandbox: otherwise it gfal-copies every node's
    # .cmd/.sh (2 files per job, one by one) to /dune/persistent/jobsub before submitting, which dCache
    # throttles (HTTP 429) for big DAGs, and every job copies its stdout/err there too. Our logs are in
    # stage3_logs/. Filter the harmless OpenTelemetry tracing noise jobsub_lite prints.
    env -u JOBSUB_OUTPUT_URL "${cmd[@]}" 2>&1 | grep -v -E "otel|opentelemetry|tracing|collector|JOBSUB_OUTPUT_URL not defined"
    [ ${PIPESTATUS[0]} -eq 0 ] || { echo "jobsub_submit failed (DAG $dag); stopping. Rerun to submit the rest."; exit 1; }
  fi
done

echo
if $DRY; then
  echo "Dry run: nothing submitted. DAG files are in $DAGDIR (e.g. less $DAGDIR/dag_000.xml)"
else
  echo "Submitted $NTODO file(s) in $NDAGS DAG(s). Final outputs: $RECO_DIR/<name>$RECO_SFX.h5"
  echo "Job logs (also for failed jobs): $LOG_DIR/<name>.$STEP_A|$STEP_B.job.out / .job.err"
  echo "Monitor: jobsub_q -G dune --user $USER   (each DAG shows as a dagman job plus its nodes)"
  echo "Rerun the same command later to resubmit only the files without a final output."
fi
