#!/bin/bash
################################################################################
# Stage 3 grid job, one ND-FD pair h5 per job. Submitted by bash/submit_stage3.sh as a DAG node:
#
#   stage3_job.sh 3a OUT INPUT_H5
#     duneextrapolation (larsoft v09_78_03): FD deposits (fd_deps, fd_deps_trim) -> ionisation +
#     electron drift -> SimChannels (fd_simchannels, fd_simchannels_trim), written into a copy of
#     INPUT_H5 (not modified) -> OUT/pair_fdsimchannels_h5/<name>_fdsimchannels.h5
#
#   stage3_job.sh 3b OUT FDSIMCHANNELS_H5
#     dunetpc AddEtrim (v07_06_02): SimChannels -> TDR-era FD detsim + reco (+ trimmed) -> fd_reco,
#     fd_reco_trim -> OUT/pair_fdreco_h5/<name>_fdreco.h5 (FDSIMCHANNELS_H5 is left in place)
#
#   stage3_job.sh 3a_electron OUT INPUT_H5
#   stage3_job.sh 3b_electron OUT FDSIMCHANNELS_ELECTRON_H5
#     the same, with the untrimmed pass on the lepton-swapped deposits; the trim pass is unchanged
#     (the muon fd_deps_trim):
#     fd_deps_electron, fd_deps_trim -> fd_simchannels_electron, fd_simchannels_trim
#       -> OUT/pair_fdsimchannels_electron_h5/<name>_fdsimchannels_electron.h5
#     -> fd_reco_electron, fd_reco_trim -> OUT/pair_fdreco_electron_h5/<name>_fdreco_electron.h5
#     Needs duneextrapolation and dunetpc builds whose modules have the DeposDataset, SimChannelsGroup and
#     RecoDataset parameters (checked at run time).
#
# Every output is a copy of its input plus the new datasets: the stage-1 content (fd_deps, fd_deps_trim,
# fd_deps_electron, ...) is always kept, so the other mode can be run later on an output file. The trim
# pass writes the same datasets in both modes: a job skips it if its output is already in the file.
#
# Tarballs (jobsub_submit --tar_file_name order): $INPUT_TAR_DIR_LOCAL = duneextrapolation area,
# $INPUT_TAR_DIR_LOCAL_1 = dunetpc area (see fd_detsim_reco/build_dx.sh, build_tpc.sh).
# The steps are those of duneextrapolation/scripts/jobs/produce_fd_pair_simchannels.sh (AddEtrim) and
# dunetpc/scripts/jobs/produce_fd_pair_reco_from_simchannels.sh, with:
#   - the input file as an argument (in a DAG every job has PROCESS=0)
#   - every lar / ifdh step checked: the job exits non-zero on the first failure, so DAGMan does not
#     start 3b after a failed 3a and no partial h5 is copied out
#   - the input datasets checked before running, and a job that would overwrite a dataset refused
#   - the SimDriftElectrons "step cannot be found in a cryostat/TPC" warnings (~2M lines per 3a job)
#     limited to the first few
#   - logs copied to OUT/stage3_logs/<name>.<step>.job.{out,err} at exit
# The output folders are created by submit_stage3.sh, not here.
################################################################################

STEP=$1
OUT=$2
INPUT=$3

usage="usage: $0 3a|3b|3a_electron|3b_electron OUT INPUT_H5"
case $STEP in
  3a|3b)                   SFX="" ;;          # muon: the original deposits
  3a_electron|3b_electron) SFX=_electron ;;   # electron: the lepton-swapped deposits (trim pass still muon)
  *) echo "$usage"; exit 2 ;;
esac
[ -n "$OUT" ] && [ -n "$INPUT" ] || { echo "$usage"; exit 2; }
PART=${STEP%_electron}   # 3a or 3b

input_name=${INPUT##*/}
if [ "$PART" = 3a ]; then
  NAME=${input_name%.h5}                         # e.g. FHC.<seed>.ndfd_preco_pairs
else
  NAME=${input_name%_fdsimchannels${SFX}.h5}
fi
SC_OUTPUT=$OUT/pair_fdsimchannels${SFX}_h5
RECO_OUTPUT=$OUT/pair_fdreco${SFX}_h5
LOG_OUTPUT=$OUT/stage3_logs
# datasets / groups in the h5
DEPS=fd_deps${SFX}
SC_GROUP=fd_simchannels${SFX}
RECO=fd_reco${SFX}

# Don't try over and over again to copy a file when it isn't going to work
export IFDH_CP_UNLINK_ON_ERROR=1
export IFDH_CP_MAXRETRIES=1
export IFDH_DEBUG=0

# Logs: everything printed from here on also goes to job.out / job.err, copied at exit (whatever the
# exit status) to LOG_OUTPUT. A job killed by the batch system never reaches the trap: no logs then.
JOB_DIR=$PWD
exec 3>&1 4>&2
exec > >(tee -a "$JOB_DIR/job.out") 2> >(tee -a "$JOB_DIR/job.err" >&2)
save_logs() {
  local rc=$?
  echo "[$(date '+%F %T')] Exit status: $rc"
  exec 1>&3 2>&4  # close the pipes to tee, so the files are complete
  sleep 2
  cd "$JOB_DIR"
  if ! command -v ifdh >/dev/null; then
    source /cvmfs/dune.opensciencegrid.org/products/dune/setup_dune.sh >/dev/null 2>&1
    setup ifdhc v2_6_6
  fi
  for s in out err; do
    if ifdh cp job.$s ${LOG_OUTPUT}/${NAME}.${STEP}.job.$s >/dev/null 2>&1; then
      echo "log saved: ${LOG_OUTPUT}/${NAME}.${STEP}.job.$s"
    else
      echo "WARNING: copy of job.$s to ${LOG_OUTPUT} failed"
    fi
  done
  exit $rc
}
trap save_logs EXIT

# run CMD...: print a timestamp and the command, run it, exit 1 if it fails
run() {
  echo; echo "[$(date '+%F %T')] $*"
  "$@" || { local rc=$?; echo "[$(date '+%F %T')] FAILED (exit $rc): $*"; exit 1; }
}

echo "Stage $STEP for $NAME on $(hostname) at ${GLIDEIN_Site}. GLIDEIN_DUNESite = ${GLIDEIN_DUNESite}. At ${PWD}"
echo "Input: $INPUT"
echo "Tarballs: INPUT_TAR_DIR_LOCAL=$INPUT_TAR_DIR_LOCAL INPUT_TAR_DIR_LOCAL_1=$INPUT_TAR_DIR_LOCAL_1"

# set_fcl_h5 FCL KEY: point FCL's NDFDH5FileLoc (under physics.KEY) to the local h5
set_fcl_h5() {
  sed -i "s#physics.$2.NDFDH5FileLoc: \"\"#physics.$2.NDFDH5FileLoc: \"${input_file_local}\"#" $1
  grep -q "NDFDH5FileLoc: \"${input_file_local}\"" $1 || { echo "could not set NDFDH5FileLoc in $1"; exit 1; }
}

# set_fcl_par FCL KEY PARAM VALUE: append physics.KEY.PARAM: "VALUE" to FCL. PARAMCONFIG is the module's
# config fcl: if the one found in FHICL_FILE_PATH does not define PARAM, the tarball was built without
# the electron-mode parameters and the module would silently use its built-in dataset name, so stop.
set_fcl_par() {
  local fcl=$1 key=$2 par=$3 val=$4 cfg=$5 d found=""
  local IFS=:
  for d in $FHICL_FILE_PATH; do [ -f "$d/$cfg" ] && { found=$d/$cfg; break; }; done
  [ -n "$found" ] && grep -q "^ *$par:" "$found" ||
    { echo "$par not in ${found:-$cfg (not found)}: tarball built from code without the electron-mode parameters?"; exit 1; }
  echo "physics.$key.$par: \"$val\"" >> $fcl
  echo "$fcl: physics.$key.$par: \"$val\""
}

# H5LIST: the top-level objects of the input h5, from h5ls ("name   Dataset {N/Inf}" or "name   Group")
h5_has() { echo "$H5LIST" | grep -q "^$1 "; }
check_h5() {  # check_h5 "needed objects" "objects that must not exist yet"
  local x
  for x in $1; do h5_has $x || { echo "$x not in $input_name: cannot run $STEP"; exit 1; }; done
  for x in $2; do ! h5_has $x || { echo "$x already in $input_name: $STEP would overwrite it"; exit 1; }; done
  num_events=$(echo "$H5LIST" | sed -n "s/^vertices.*Dataset {\([0-9]\+\).*/\1/p")
  echo "$input_name has ${num_events:-?} events"
  [ -n "$num_events" ] && [ "$num_events" -gt 0 ] || { echo "no events (vertices dataset) in $input_name"; exit 1; }
}

if [ "$PART" = 3a ]; then
  ##############################################################################
  # 3a: duneextrapolation -> SimChannels
  TAR=$INPUT_TAR_DIR_LOCAL
  [ -d "$TAR/srcs/duneextrapolation" ] || { echo "duneextrapolation tarball not found in $TAR"; exit 1; }
  echo "[$(date '+%F %T')] Setting up duneextrapolation"
  $TAR/srcs/duneextrapolation/scripts/make_setup_grid.sh $TAR/localProducts_larsoft_*/setup setup-grid
  source /cvmfs/dune.opensciencegrid.org/products/dune/setup_dune.sh
  source setup-grid
  setup dunesw v09_78_03d01 -q e20:prof
  setup duneprototypes v09_78_03d01 -q e20:prof
  setup duneana v09_78_03d01 -q e20:prof
  setup dunesim v09_78_03d01 -q e20:prof
  mrbslp

  run ifdh cp $INPUT $input_name
  input_file_local=$PWD/$input_name
  H5LIST=$(h5ls-shared $input_name)

  cp $TAR/srcs/duneextrapolation/duneextrapolation/NDFDPairs/run_fcls/*.fcl .
  set_fcl_h5 run_LoadFDDepos_oldgeo.fcl producers.largeant
  set_fcl_h5 run_AddFDSimChannels_oldgeo.fcl analyzers.addsc
  set_fcl_h5 run_LoadFDDeposTrim_oldgeo.fcl producers.largeant
  set_fcl_h5 run_AddFDSimChannelsTrim_oldgeo.fcl analyzers.addsc
  if [ -n "$SFX" ]; then   # untrimmed pass on the electron deposits
    set_fcl_par run_LoadFDDepos_oldgeo.fcl producers.largeant DeposDataset $DEPS LoadFDDeposConfig.fcl
    set_fcl_par run_AddFDSimChannels_oldgeo.fcl analyzers.addsc SimChannelsGroup $SC_GROUP AddFDSimChannelsConfig.fcl
  fi
  # electron drift, with the SimDriftElectrons warnings (one per step outside a cryostat or TPC) limited.
  # The included fcl sets no services.message (art then uses its built-in cout logger), so the whole
  # message config is defined here: a partial one replaces art's default and fails ("No 'type' specified").
  cat > elecdrift.fcl <<EOF
#include "ionandscint_elecdrift_dune10kt_1x2x6oldgeooldg4params.fcl"
services.message: {
  destinations: {
    STDOUT: {
      type: "cout"
      threshold: "INFO"
      categories: {
        default: { limit: -1 }
        SimDriftElectrons: { limit: 5 }
      }
    }
  }
}
EOF

  # trim pass (fd_deps_trim, same in both modes): skipped if the other mode already wrote its output
  if h5_has fd_simchannels_trim; then
    TRIM=false; echo "fd_simchannels_trim already in $input_name: trim pass skipped"
    check_h5 "fd_vertices $DEPS" "$SC_GROUP"
  else
    TRIM=true
    check_h5 "fd_vertices $DEPS fd_deps_trim" "$SC_GROUP"
  fi

  # FD SimChannels ($DEPS), then the same for the trimmed deposits
  run lar -c ./run_LoadFDDepos_oldgeo.fcl -n $num_events
  run lar -c ./elecdrift.fcl -s LoadedFDDeps.root -n -1
  if $TRIM; then
    run lar -c ./run_LoadFDDeposTrim_oldgeo.fcl -n $num_events
    run lar -c ./elecdrift.fcl -s LoadedFDDepsTrim.root -n -1
  fi
  # write them into the h5
  run lar -c ./run_AddFDSimChannels_oldgeo.fcl -s LoadedFDDeps_g4.root -n -1
  if $TRIM; then
    run lar -c ./run_AddFDSimChannelsTrim_oldgeo.fcl -s LoadedFDDepsTrim_g4.root -n -1
  fi

  ls -lrth
  run ifdh cp $input_name ${SC_OUTPUT}/${NAME}_fdsimchannels${SFX}.h5

else
  ##############################################################################
  # 3b: dunetpc -> FD reco
  TAR=$INPUT_TAR_DIR_LOCAL_1
  [ -d "$TAR/srcs/dunetpc" ] || { echo "dunetpc tarball not found in $TAR (second --tar_file_name)"; exit 1; }
  # make_setup_grid.sh writes MRB paths relative to $INPUT_TAR_DIR_LOCAL: point it to the dunetpc area
  export INPUT_TAR_DIR_LOCAL=$TAR
  echo "[$(date '+%F %T')] Setting up dunetpc"
  $TAR/srcs/dunetpc/scripts/jobs/make_setup_grid.sh $TAR/localProducts_larsoft_*/setup setup-grid
  source /cvmfs/dune.opensciencegrid.org/products/dune/setup_dune.sh
  source setup-grid
  unsetup mrb
  setup mrb v4_04_06
  mrbslp

  run ifdh cp $INPUT $input_name
  input_file_local=$PWD/$input_name
  H5LIST=$(h5ls $input_name)

  cp $TAR/srcs/dunetpc/dune/NDFDPairs/run_fcls/*.fcl .
  set_fcl_h5 run_LoadFDSimChannels.fcl producers.largeant
  set_fcl_h5 run_AddFDReco.fcl analyzers.addreco
  set_fcl_h5 run_LoadFDSimChannelsTrim.fcl producers.largeant
  set_fcl_h5 run_AddFDRecoTrim.fcl analyzers.addreco
  if [ -n "$SFX" ]; then   # untrimmed pass on the electron SimChannels
    set_fcl_par run_LoadFDSimChannels.fcl producers.largeant SimChannelsGroup $SC_GROUP LoadFDSimChannelsConfig.fcl
    set_fcl_par run_AddFDReco.fcl analyzers.addreco RecoDataset $RECO AddFDRecoConfig.fcl
  fi

  # CVN needs libraries (e.g. libgtk-3.so) that are on the dunegpvms but not on the grid: they are in
  # the tarball's lib64 (appended, so used only for libraries not found elsewhere)
  export LD_LIBRARY_PATH=${LD_LIBRARY_PATH}:${TAR}/lib64

  # trim pass (fd_simchannels_trim, same in both modes): skipped if the other mode already wrote its output
  if h5_has fd_reco_trim; then
    TRIM=false; echo "fd_reco_trim already in $input_name: trim pass skipped"
    check_h5 "$SC_GROUP" "$RECO"
  else
    TRIM=true
    check_h5 "$SC_GROUP fd_simchannels_trim" "$RECO"
  fi

  # FD reco from SimChannels ($SC_GROUP), then the same for the trimmed events
  run lar -c ./run_LoadFDSimChannels.fcl -n $num_events
  run lar -c standard_detsim_dune10kt_nooptdetsim_1x2x6.fcl -s LoadedFDSimChannels.root -n -1
  run lar -c standard_reco_dune10kt_nu_1x2x6.fcl -s LoadedFDSimChannels_detsimnoopt.root -n -1
  run lar -c select_ana_dune10kt_nu.fcl -s LoadedFDSimChannels_detsimnoopt_reco.root -n -1
  if $TRIM; then
    run lar -c ./run_LoadFDSimChannelsTrim.fcl -n $num_events
    run lar -c standard_detsim_dune10kt_nooptdetsim_1x2x6.fcl -s LoadedFDSimChannelsTrim.root -n -1
    run lar -c standard_reco_dune10kt_nu_1x2x6.fcl -s LoadedFDSimChannelsTrim_detsimnoopt.root -n -1
    run lar -c select_ana_dune10kt_nu.fcl -s LoadedFDSimChannelsTrim_detsimnoopt_reco.root -n -1
  fi
  # write the reco into the h5
  run lar -c ./run_AddFDReco.fcl -s LoadedFDSimChannels_detsimnoopt_reco_*_merged.root -n -1
  if $TRIM; then
    run lar -c ./run_AddFDRecoTrim.fcl -s *LoadedFDSimChannelsTrim_detsimnoopt_reco_*_merged.root -n -1
  fi

  ls -lrth
  run ifdh cp $input_name ${RECO_OUTPUT}/${NAME}_fdreco${SFX}.h5
  # the 3a intermediate is not deleted here: job tokens have no storage.modify scope (ifdh rm gets HTTP 403)
fi

echo "[$(date '+%F %T')] Stage $STEP done for $NAME"
