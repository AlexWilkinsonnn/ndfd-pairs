#!/bin/bash
# Incremental rebuild of an existing stage-3 build area after a code change (only the changed files are
# recompiled). The areas are created by build_dx.sh and build_tpc.sh.
#   rebuild.sh dx    larsoft_area_duneextrapolation (stage 3A)
#   rebuild.sh tpc   larsoft_area_dunetpc (stage 3B)
# Run INSIDE the SL7 dev container, e.g.
#   apptainer exec -B /cvmfs,/exp,/nashome,/pnfs,/opt \
#     /cvmfs/singularity.opensciencegrid.org/fermilab/fnal-dev-sl7:latest bash rebuild.sh tpc
# Then remake the area's tarball with the tar commands of README.md ("TDR Pairs").
# dunetpc: mrbsetenv first (it sets up cetbuildtools), then swap to cmake v3_12_1 as in build_tpc.sh.
shopt -s expand_aliases
FD=/exp/dune/app/users/lorenzog/ndfd-pairs/fd_detsim_reco
case $1 in
  dx)  cd $FD/larsoft_area_duneextrapolation || exit 1 ;;
  tpc) cd $FD/larsoft_area_dunetpc || exit 1 ;;
  *)   echo "usage: $0 dx|tpc"; exit 2 ;;
esac
source setup.sh
cd $MRB_BUILDDIR && mrbsetenv || exit 1
[ "$1" = tpc ] && source ../setup_old_cmake.sh
mrb i --generator=ninja
