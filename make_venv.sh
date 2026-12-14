#!/bin/bash
# Run INSIDE the SL7 container. Builds the python venv used by stage 1 (ndfd_depos).
#   Fermilab: in the SL7 apptainer image, bash make_venv.sh
#   NERSC:    shifter --image=fermilab/fnal-wn-sl7:latest --module=cvmfs bash make_venv.sh
# The venv goes in ndfd_depos/nd-sim-tools/inputs of the repo this script is in.
cd "$(dirname "$(readlink -f "$0")")/ndfd_depos/nd-sim-tools/inputs" || exit 1
source /cvmfs/dune.opensciencegrid.org/products/dune/setup_dune.sh
setup dunetpc v09_41_00_02 -q e20:prof   # same products the job uses -> python 3.9.2, numpy 1.20.1
rm -rf .venv_3.9.2_ndfd_pairs
python -m venv .venv_3.9.2_ndfd_pairs
source .venv_3.9.2_ndfd_pairs/bin/activate
# CPU-only torch keeps the venv (and grid tarball) small
python -m pip install -q --force-reinstall torch==2.6.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -q --force-reinstall scipy==1.10 h5py fire
python -c "import torch, scipy, h5py, fire, numpy; print('OK torch', torch.__version__, 'numpy', numpy.__version__, numpy.__file__)"
du -sh .venv_3.9.2_ndfd_pairs
