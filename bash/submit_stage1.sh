#!/bin/bash
# Submit stage 1 (ndfd_depos, DiffEdep branch) grid jobs:
#   GENIE -> edep-sim (LAr bath + ND) -> ND_CAFMaker paramreco -> DUNE_ND_GeoEff throws -> pair h5
#
# Run on a dunegpvm (AlmaLinux 9, native jobsub_lite). Each job runs
#   produce_edep-paramreco_larbath_transrots_tdr.sh FIRST NPOT
# and gets seed = 1000000 + FIRST + PROCESS, so the output is FHC.<seed>.ndfd_preco_pairs.h5.
# Expect ~0.13 selected pairs per 1e13 POT (1e15 POT/job -> ~130 pairs, ~1-2 h).
#
# Usage:
#   bash submit_stage1.sh [-n NJOBS] [-p POT_PER_JOB] [-f FIRST] [-c CHUNK] [-d]
#     -n  number of jobs                       (default 3)
#     -p  POT per job                          (default 1e15)
#     -f  run-number offset FIRST              (default: auto, first seed after
#                                               the highest FHC.<seed>.*.h5 already in the output dir;
#                                               it cannot see jobs still running -> pass -f then)
#     -c  max jobs per jobsub_submit call      (default 200; more jobs -> several clusters)
#     -t  tarball                              (default $TARBALL below)
#     -s  produce script                       (default $PRODUCE below)
#     -l  expected lifetime                    (default 6h)
#     -d  dry run: print the commands, do not submit
#
# Before the first submission:
#   - build the venv + tarball (see README / make_venv.sh), set the output paths in the produce script
#   - get a token:  htgettoken -a htvaultprod.fnal.gov -i dune
# Monitor:  jobsub_q -G dune --user $USER      Logs:  jobsub_fetchlog -G dune -J <jobid>

REPO=/exp/dune/app/users/lorenzog/ndfd-pairs
PRODUCE=$REPO/ndfd_depos/nd-sim-tools/produce_scripts/produce_edep-paramreco_larbath_transrots_tdr.sh
TARBALL=/exp/dune/data/users/lorenzog/ndfd-pairs-tarballs/jobdata.tar.gz
NJOBS=3; NPOT=1e15; FIRST=auto; CHUNK=200; LIFETIME=6h; DRY=false

while getopts "n:p:f:c:t:s:l:dh" o; do
  case $o in
    n) NJOBS=$OPTARG ;; p) NPOT=$OPTARG ;; f) FIRST=$OPTARG ;; c) CHUNK=$OPTARG ;;
    t) TARBALL=$OPTARG ;; s) PRODUCE=$OPTARG ;; l) LIFETIME=$OPTARG ;; d) DRY=true ;;
    *) sed -n '2,27p' "$0"; exit 0 ;;
  esac
done

# jobsub_lite needs the login environment (JOBSUB_DROPBOX_SERVER_LIST etc.);
# without it the tarball upload fails with NoPublisherHandlerServerError.
if [ -z "$JOBSUB_DROPBOX_SERVER_LIST" ] && [ -z "$_SUBMIT_STAGE1_RELOGIN" ]; then
  export _SUBMIT_STAGE1_RELOGIN=1
  exec bash -l "$0" "$@"
fi
command -v jobsub_submit >/dev/null || { echo "jobsub_submit not found (run on a dunegpvm)"; exit 1; }

for f in "$PRODUCE" "$TARBALL"; do [ -f "$f" ] || { echo "Missing: $f"; exit 1; }; done

# Output dirs are hard-coded in the produce script: create them (ifdh cp does not)
OUTDIRS=$(grep -E '^[A-Z0-9_]+(OUTPATH|OUTPUT)=' "$PRODUCE" | cut -d'"' -f2)
H5DIR=$(grep -E '^PAIR_H5_OUTPUT=' "$PRODUCE" | cut -d'"' -f2)
[ -n "$OUTDIRS" ] || { echo "Could not read output paths from $PRODUCE"; exit 1; }

if [ "$FIRST" = auto ]; then
  last=$(ls "$H5DIR" 2>/dev/null | sed -n 's/^FHC\.\([0-9]*\)\..*h5$/\1/p' | sort -n | tail -1)
  FIRST=$(( ${last:-999999} + 1 - 1000000 ))
fi
seed0=$((1000000 + FIRST)); seed1=$((seed0 + NJOBS - 1))
clash=$(ls "$H5DIR" 2>/dev/null | sed -n 's/^FHC\.\([0-9]*\)\..*h5$/\1/p' | awk -v a=$seed0 -v b=$seed1 '$1>=a && $1<=b' | head -3)
[ -n "$clash" ] && { echo "Seeds $seed0-$seed1 overlap existing files in $H5DIR (e.g. $clash). Use -f."; exit 1; }

echo "Produce script : $PRODUCE"
echo "Tarball        : $TARBALL"
echo "Jobs           : $NJOBS x $NPOT POT, FIRST=$FIRST -> seeds $seed0..$seed1"
echo "Outputs        :"; echo "$OUTDIRS" | sed 's/^/  /'

if ! $DRY; then
  mkdir -p $OUTDIRS || exit 1
  # make sure a token exists (prompts for Kerberos/vault login only if needed)
  htgettoken -q -a htvaultprod.fnal.gov -i dune || { echo "htgettoken failed"; exit 1; }
fi

REQS='(TARGET.HAS_Singularity==true&&TARGET.HAS_CVMFS_dune_opensciencegrid_org==true&&TARGET.HAS_CVMFS_larsoft_opensciencegrid_org==true&&TARGET.CVMFS_dune_opensciencegrid_org_REVISION>=1105&&TARGET.HAS_CVMFS_fifeuser1_opensciencegrid_org==true&&TARGET.HAS_CVMFS_fifeuser2_opensciencegrid_org==true&&TARGET.HAS_CVMFS_fifeuser3_opensciencegrid_org==true&&TARGET.HAS_CVMFS_fifeuser4_opensciencegrid_org==true&&TARGET.HAS_CVMFS_dune_osgstorage_org==true)'

done_jobs=0
while [ $done_jobs -lt $NJOBS ]; do
  n=$(( NJOBS - done_jobs < CHUNK ? NJOBS - done_jobs : CHUNK ))
  first=$(( FIRST + done_jobs ))
  cmd=(jobsub_submit -G dune -N $n --disk=60GB --memory=3000MB --expected-lifetime=$LIFETIME --cpu=1
       --resource-provides=usage_model=DEDICATED,OPPORTUNISTIC,OFFSITE
       --tar_file_name=dropbox://$TARBALL --use-cvmfs-dropbox
       -l '+SingularityImage="/cvmfs/singularity.opensciencegrid.org/fermilab/fnal-wn-sl7:latest"'
       --append_condor_requirements="$REQS"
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
