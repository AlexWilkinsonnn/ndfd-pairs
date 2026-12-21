#!/bin/bash
# Submit stage 1 (ndfd_depos, DiffEdep branch) grid jobs:
#   GENIE -> edep-sim (LAr bath + ND) -> ND_CAFMaker paramreco -> DUNE_ND_GeoEff throws -> pair h5
#   GENIE rootracker -> mu -> e lepton swap -> edep-sim (LAr bath, electrons)
#
# Run on a dunegpvm (AlmaLinux 9, native jobsub_lite). Each job runs
#   produce_edep-paramreco_larbath_transrots_tdr_lepswap.sh FIRST NPOT
# (the lepton swap is the only difference from ..._tdr.sh; to run the old pipeline use -s <path to ..._tdr.sh>)
# and gets seed = 1000000 + FIRST + PROCESS, so the output is FHC.<seed>.ndfd_preco_pairs.h5.
# Expect ~0.13 selected pairs per 1e13 POT (1e15 POT/job -> ~130 pairs, ~1-2 h).
#
# Usage:
#   bash submit_stage1.sh [-n NJOBS] [-p POT_PER_JOB] [-f FIRST] [-c CHUNK] [-o OUT_PARENT_FOLDER]
#                         [-l LIFETIME] [-D DISK] [-M MEMORY] [-m MAILMODE] [-e EMAIL] [-r] [-R] [-d]
#     -n  number of jobs                       (default 3)
#     -o  output parent folder                 (default $OUT_PARENT_FOLDER below; the jobs create
#                                               the subfolders they write to)
#     -p  POT per job                          (default 1e15)
#     -f  run-number offset FIRST              (default: auto, first seed after
#                                               the highest FHC.<seed>.*.h5 already in the output dir;
#                                               it cannot see jobs still running -> pass -f then)
#     -c  max jobs per jobsub_submit call      (default 200; more jobs -> several clusters)
#     -t  code tarball                         (default $TARBALL below)
#     -v  venv tarball                         (default $VENV_TARBALL below)
#     -s  produce script                       (default $PRODUCE below)
#     -l  expected lifetime                    (default 6h)
#     -D  disk request                         (default 60GB)
#     -M  memory request                       (default 3000MB)
#     -r  rebuild the code tarball (~15 MB, seconds) before submitting: needed after editing
#         ND_CAFMaker/, DUNE_ND_GeoEff/, sim_inputs_larbath_selected_ndfd_pairs/, ndfd_depos/lepton_swap/
#         or ndfd_depos/utils/
#     -R  rebuild the venv tarball (~1 GB, can take 20+ min on /exp): only after changing the venv
#         Each tarball is built automatically if missing. The produce script is NOT in a tarball
#         and is sent fresh at every submission.
#     -m  email notification: never | error | always   (default error)
#         jobsub mails once PER JOB: with 'always' a 450-job submission sends 450 emails
#     -e  email address                        (default lgiannes@uni-mainz.de; -e '' -> jobsub's $USER@fnal.gov)
#     -d  dry run: print the commands, do not submit
#
# Before the first submission:
#   - build the venv + tarball (see README / make_venv.sh), set OUT_PARENT_FOLDER below
#   - get a token:  htgettoken -a htvaultprod.fnal.gov -i dune
# Monitor:  jobsub_q -G dune --user $USER
# Logs:     each job copies its stdout/stderr to $OUT_PARENT_FOLDER/logs (produce script, SAVE_LOGS=true)
#           as FHC.<seed>.job.out / .job.err; otherwise jobsub_fetchlog -G dune -J <jobid>
#

REPO=/exp/dune/app/users/lorenzog/ndfd-pairs
# Output parent folder, passed to the jobs (-o to change it per submission). Each job writes to
# subfolders: pair_allinfo_h5, logs, and genie, edep, caf, pair_root if their SAVE_* flag is on.
OUT_PARENT_FOLDER=/pnfs/dune/scratch/users/lorenzog/ndfd_pairs_test/FHC
PRODUCE=$REPO/ndfd_depos/nd-sim-tools/produce_scripts/produce_edep-paramreco_larbath_transrots_tdr_lepswap.sh
# Two tarballs: the code changes often and is small, the venv rarely changes and is ~1 GB.
# In the job the code tarball is unpacked in $INPUT_TAR_DIR_LOCAL, the venv one in $INPUT_TAR_DIR_LOCAL_1.
TARBALL=/exp/dune/data/users/lorenzog/ndfd-pairs-tarballs/ndfd_code.tar.gz
VENV_TARBALL=/exp/dune/data/users/lorenzog/ndfd-pairs-tarballs/ndfd_venv.tar.gz
INPUTS=$REPO/ndfd_depos/nd-sim-tools/inputs
TAR_CONTENT="ND_CAFMaker DUNE_ND_GeoEff sim_inputs_larbath_selected_ndfd_pairs"
# also in the code tarball, from outside $INPUTS (dirs of ndfd_depos): the mu -> e lepton swap and
# utils (count_events.py, the event count summary at the end of the job)
EXTRA_PARENT=$REPO/ndfd_depos
CODE_EXTRA="lepton_swap utils"
VENV_CONTENT=".venv_3.9.2_ndfd_pairs"
NJOBS=3; NPOT=1e15; FIRST=auto; CHUNK=200; LIFETIME=6h; DISK=60GB; MEMORY=3000MB; DRY=false; REBUILD=false; REBUILD_VENV=false
# not called MAIL: login shells set MAIL to the system mailbox path
MAILMODE=error; EMAIL=lgiannes@uni-mainz.de


while getopts "n:p:f:c:t:v:s:l:D:M:m:e:o:rRdh" o; do
  case $o in
    o) OUT_PARENT_FOLDER=$OPTARG ;;
    n) NJOBS=$OPTARG ;; p) NPOT=$OPTARG ;; f) FIRST=$OPTARG ;; c) CHUNK=$OPTARG ;;
    t) TARBALL=$OPTARG ;; v) VENV_TARBALL=$OPTARG ;; s) PRODUCE=$OPTARG ;; l) LIFETIME=$OPTARG ;;
    D) DISK=$OPTARG ;; M) MEMORY=$OPTARG ;;
    d) DRY=true ;; r) REBUILD=true ;; R) REBUILD_VENV=true ;; m) MAILMODE=$OPTARG ;; e) EMAIL=$OPTARG ;;
    *) sed -n '2,46p' "$0"; exit 0 ;;
  esac
done

# jobsub_lite needs the login environment (JOBSUB_DROPBOX_SERVER_LIST etc.);
# without it the tarball upload fails with NoPublisherHandlerServerError.
if [ -z "$JOBSUB_DROPBOX_SERVER_LIST" ] && [ -z "$_SUBMIT_STAGE1_RELOGIN" ]; then
  export _SUBMIT_STAGE1_RELOGIN=1
  exec bash -l "$0" "$@"
fi
command -v jobsub_submit >/dev/null || { echo "jobsub_submit not found (run on a dunegpvm)"; exit 1; }

# prepare_tarball TARBALL REBUILD FLAG EXTRA CONTENT...: (re)build it if asked or missing, else warn if stale.
# CONTENT: dirs in $INPUTS; EXTRA: space-separated dirs in $EXTRA_PARENT also put at the top of the
# tarball ("" for none)
prepare_tarball() {
  local tarball=$1 rebuild=$2 flag=$3 extra=$4; shift 4
  local excl=() extra_args=() d
  [ -n "$extra" ] && { excl=(--exclude=__pycache__); extra_args=(-C "$EXTRA_PARENT" $extra); }
  if ! $rebuild && [ ! -f "$tarball" ]; then
    echo "$tarball does not exist: building it"; rebuild=true
  elif ! $rebuild; then
    for d in $extra; do
      if ! tar -tzf "$tarball" "$d" >/dev/null 2>&1; then
        echo "$tarball has no $d/: rebuilding it"; rebuild=true; break
      fi
    done
  fi
  if $rebuild; then
    echo "Building $tarball from $INPUTS ($*)${extra:+ and $EXTRA_PARENT ($extra)}"
    if $DRY; then echo "  (dry run: not built)"; return; fi
    mkdir -p "$(dirname "$tarball")"
    # write to a temp file and move, so a failed tar never leaves a truncated tarball
    tar "${excl[@]}" -C "$INPUTS" -czf "$tarball.tmp" "$@" "${extra_args[@]}" && mv "$tarball.tmp" "$tarball" \
      || { rm -f "$tarball.tmp"; echo "tar failed"; exit 1; }
    ls -lh "$tarball"
  else
    local newer
    newer=$( (cd "$INPUTS" && find "$@" -newer "$tarball" -type f 2>/dev/null;
              [ -n "$extra" ] && cd "$EXTRA_PARENT" && find $extra -newer "$tarball" -type f ! -path '*__pycache__*' 2>/dev/null) | head -3)
    [ -n "$newer" ] && echo "WARNING: files changed since $tarball was made (e.g. $(echo $newer)); use $flag to rebuild"
  fi
}
prepare_tarball "$TARBALL" $REBUILD -r "$CODE_EXTRA" $TAR_CONTENT
prepare_tarball "$VENV_TARBALL" $REBUILD_VENV -R "" $VENV_CONTENT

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

$DRY || for f in "$PRODUCE" "$TARBALL" "$VENV_TARBALL"; do [ -f "$f" ] || { echo "Missing: $f"; exit 1; }; done
# the venv must come from the second tarball: the produce script reads it from $INPUT_TAR_DIR_LOCAL_1
grep -q 'INPUT_TAR_DIR_LOCAL_1' "$PRODUCE" || { echo "$PRODUCE does not read the venv tarball (INPUT_TAR_DIR_LOCAL_1): pull nd-sim-tools"; exit 1; }

# Output dirs are set at the top of the produce script: create them (ifdh cp does not).
# Outputs: the jobs get OUT_PARENT_FOLDER (jobsub -e) and create their subfolders themselves.
# Here only the h5 subfolder is needed, for -f auto and the seed clash check.
case $OUT_PARENT_FOLDER in /*) ;; *) echo "-o must be an absolute path"; exit 1 ;; esac
export OUT_PARENT_FOLDER
H5DIR=$OUT_PARENT_FOLDER/pair_allinfo_h5

if [ "$FIRST" = auto ]; then
  last=$(ls "$H5DIR" 2>/dev/null | sed -n 's/^FHC\.\([0-9]*\)\..*h5$/\1/p' | sort -n | tail -1)
  FIRST=$(( ${last:-999999} + 1 - 1000000 ))
fi
seed0=$((1000000 + FIRST)); seed1=$((seed0 + NJOBS - 1))
clash=$(ls "$H5DIR" 2>/dev/null | sed -n 's/^FHC\.\([0-9]*\)\..*h5$/\1/p' | awk -v a=$seed0 -v b=$seed1 '$1>=a && $1<=b' | head -3)
[ -n "$clash" ] && { echo "Seeds $seed0-$seed1 overlap existing files in $H5DIR (e.g. $clash). Use -f."; exit 1; }

echo "Produce script : $PRODUCE"
echo "Tarballs       : $TARBALL"
echo "                 $VENV_TARBALL"
echo "Jobs           : $NJOBS x $NPOT POT, FIRST=$FIRST -> seeds $seed0..$seed1"
echo "Resources/job  : lifetime $LIFETIME, disk $DISK, memory $MEMORY"
echo "Email          : $MAILMODE -> ${EMAIL:-$USER@fnal.gov}"
echo "Outputs        : $OUT_PARENT_FOLDER/"

if ! $DRY; then
  # make sure a token exists (prompts for Kerberos/vault login only if needed)
  htgettoken -q -a htvaultprod.fnal.gov -i dune || { echo "htgettoken failed"; exit 1; }
fi

REQS='(TARGET.HAS_Singularity==true&&TARGET.HAS_CVMFS_dune_opensciencegrid_org==true&&TARGET.HAS_CVMFS_larsoft_opensciencegrid_org==true&&TARGET.CVMFS_dune_opensciencegrid_org_REVISION>=1105&&TARGET.HAS_CVMFS_fifeuser1_opensciencegrid_org==true&&TARGET.HAS_CVMFS_fifeuser2_opensciencegrid_org==true&&TARGET.HAS_CVMFS_fifeuser3_opensciencegrid_org==true&&TARGET.HAS_CVMFS_fifeuser4_opensciencegrid_org==true&&TARGET.HAS_CVMFS_dune_osgstorage_org==true)'

done_jobs=0
while [ $done_jobs -lt $NJOBS ]; do
  n=$(( NJOBS - done_jobs < CHUNK ? NJOBS - done_jobs : CHUNK ))
  first=$(( FIRST + done_jobs ))
  cmd=(jobsub_submit -G dune -N $n "${MAIL_OPTS[@]}" --disk=$DISK --memory=$MEMORY --expected-lifetime=$LIFETIME --cpu=1
       --resource-provides=usage_model=DEDICATED,OPPORTUNISTIC,OFFSITE
       --tar_file_name=dropbox://$TARBALL --tar_file_name=dropbox://$VENV_TARBALL --use-cvmfs-dropbox
       -l '+SingularityImage="/cvmfs/singularity.opensciencegrid.org/fermilab/fnal-wn-sl7:latest"'
       --append_condor_requirements="$REQS"
       -e OUT_PARENT_FOLDER
       file://$PRODUCE $first $NPOT)
  echo; echo ">>> $n jobs, FIRST=$first"
  if $DRY; then
    printf '%q ' "${cmd[@]}"; echo
  else
    # filter the harmless OpenTelemetry tracing noise jobsub_lite prints
    "${cmd[@]}" 2>&1 | grep -v -E "otel|opentelemetry|tracing|collector"
    [ ${PIPESTATUS[0]} -eq 0 ] || { echo "jobsub_submit failed"; exit 1; }
  fi
  done_jobs=$(( done_jobs + n ))
done

echo
$DRY && echo "Dry run: nothing submitted. Outputs would go to:" || echo "Submitted $NJOBS job(s). When they finish, the h5 files will be in:"
echo "  $H5DIR/FHC.<seed>.ndfd_preco_pairs.h5   (seeds $seed0..$seed1)"
grep -qE '^SAVE_LOGS=true' "$PRODUCE" && \
  echo "Job logs (also for failed jobs): $OUT_PARENT_FOLDER/logs/FHC.<seed>.job.out / .job.err"
echo "Monitor: jobsub_q -G dune --user $USER"
