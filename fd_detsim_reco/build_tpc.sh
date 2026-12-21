#!/bin/bash
# Stage 3b build: dunetpc (AddEtrim, submodule fd_detsim_reco/dunetpc), larsoft v07_06_02 e17:prof
# Run INSIDE the SL7 dev container, e.g.
#   apptainer exec -B /cvmfs,/exp,/nashome,/pnfs,/opt \
#     /cvmfs/singularity.opensciencegrid.org/fermilab/fnal-dev-sl7:latest bash build_tpc.sh > build_tpc.log 2>&1
# Follows the "TDR Pairs" section of fd_detsim_reco/README.md.
FD=/exp/dune/app/users/lorenzog/ndfd-pairs/fd_detsim_reco
A=$FD/larsoft_area_dunetpc
source /cvmfs/dune.opensciencegrid.org/products/dune/setup_dune.sh
mkdir -p $A && cd $A || exit 1
[ -d localProducts_larsoft_v07_06_02_e17_prof ] || mrb newDev -v v07_06_02 -q e17:prof || exit 1
cd srcs
[ -d dunetpc ] || cp -r $FD/dunetpc . || exit 1
cd ..
cp srcs/dunetpc/scripts/dev/* .
sed -i "s#/exp/dune/app/users/awilkins/tdr_dunetpc_larsoft#$A#" setup.sh
cat setup.sh
source setup.sh
mrb uc || exit 1
# README: the first build fails and is a required step, then it builds with the old cmake
source build_ninja.sh
echo "FIRST_BUILD_EXIT=$? (expected to fail)"
source setup_old_cmake.sh
source build_ninja.sh
echo "BUILD_EXIT=$?"

# Libraries the CVN needs that are on the dunegpvms but not in the grid containers
if [ ! -d lib64 ]; then
  cp /pnfs/dune/persistent/users/awilkins/larbath_ndfd_pairs/dunegpvm_lib64.tar.gz . &&
    tar -xzf dunegpvm_lib64.tar.gz && rm dunegpvm_lib64.tar.gz
fi
ls -d lib64 && echo "LIB64_OK"
