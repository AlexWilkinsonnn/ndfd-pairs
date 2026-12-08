#!/bin/bash
# Stage 3a build: duneextrapolation (AddEtrim) + larsim (elecdrift fix), larsoft v09_78_03 e20:prof
# Run INSIDE the SL7 container.
FD=/exp/dune/app/users/lorenzog/ndfd-pairs/fd_detsim_reco
A=$FD/larsoft_area_duneextrapolation
source /cvmfs/dune.opensciencegrid.org/products/dune/setup_dune.sh
mkdir -p $A && cd $A || exit 1
[ -d localProducts_larsoft_v09_78_03_e20_prof ] || mrb newDev -v v09_78_03 -q e20:prof
cd srcs
[ -d duneextrapolation ] || git clone -b AddEtrim https://github.com/AlexWilkinsonnn/duneextrapolation.git
[ -d larsim ] || git clone -b v09_38_01-elecdrift_fix https://github.com/AlexWilkinsonnn/larsim.git
cd ..
cp srcs/duneextrapolation/scripts/dev/* .
sed -i "s#/exp/dune/app/users/awilkins/duneextrapolation_larsoft_updated_upsdeps#$A#" setup.sh
cat setup.sh
source setup.sh
cd srcs
[ -d dunecore ] || mrb g --tag v09_78_03d01 dunecore
[ -d larsoft ] || mrb g --tag v09_78_03 larsoft
[ -d larexamples ] || mrb g --tag v09_08_03 larexamples
mrb uc || exit 1
cd ..
source build_ninja.sh
echo "BUILD_EXIT=$?"
