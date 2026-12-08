cd /exp/dune/app/users/lorenzog/ndfd-pairs/ndfd_depos/nd-sim-tools/inputs
source /cvmfs/dune.opensciencegrid.org/products/dune/setup_dune.sh > /dev/null
setup dunetpc v09_41_00_02 -q e20:prof
setup ifdhc v2_6_6
setup root v6_22_08d -q e20:p392:prof
setup duneutil v09_65_01d00 -q e20:prof
setup cmake v3_24_1
setup gcc v6_4_0
setup eigen v3_3_5
setup geant4 v4_10_6_p01e -q e20:prof
setup edepsim v3_2_0 -q e20:prof
unsetup -j libtorch   # fix: larsoft libtorch 1.6 clashes with pip torch
source .venv_3.9.2_ndfd_pairs/bin/activate
cd DUNE_ND_GeoEff/app
python -c "
import sys, ctypes; sys.path.insert(0, '../lib'); ctypes.CDLL('../lib/libgeoEff.so')
import torch, numpy, scipy, h5py, fire, ROOT, pyGeoEff
from ROOT import TG4Event
from muonEffModel import muonEffModel
print('ALL IMPORTS OK; torch', torch.__version__, 'numpy', numpy.__version__)"
ls muonEff30.nn
