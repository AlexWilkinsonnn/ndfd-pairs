#!/bin/bash
# Environment for the ndfd-pairs software on a dunegpvm (AlmaLinux 9 host, SL7 software).
#
#   bash bash/setup_ndfd.sh       # from the login node: opens an SL7 container shell with everything set up
#   source bash/setup_ndfd.sh     # already inside an SL7 container: set up the current shell
#
# Image: fnal-wn-sl7 by default (same as the grid jobs). For building LArSoft/mrb code use the dev image
# (has extra system headers, e.g. png.h):   NDFD_IMAGE=fnal-dev-sl7 bash bash/setup_ndfd.sh
#
# Currently sets up: UPS dune products, dunetpc v09_41_00_02 (python 3.9 / ROOT for stage 1),
# and the stage-1 python venv (h5py, torch, scipy, fire, matplotlib; numpy 1.20.1 comes from UPS).

NDFD_REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
NDFD_SELF=$NDFD_REPO/bash/setup_ndfd.sh

# ---------------------------------------------------------------- 1. outside the container: start it
if [ -z "$APPTAINER_CONTAINER" ] && [ -z "$SINGULARITY_CONTAINER" ]; then
  if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    echo "setup_ndfd.sh: not in a container. Run it with 'bash' (not 'source') to start the SL7 container."
    return 1
  fi
  IMG=/cvmfs/singularity.opensciencegrid.org/fermilab/${NDFD_IMAGE:-fnal-wn-sl7}:latest
  echo "Starting $IMG"
  # the interactive shell inside the container sources this file as its rc file (-> step 2)
  exec apptainer exec -B /cvmfs,/exp,/nashome,/pnfs,/opt "$IMG" bash --rcfile "$NDFD_SELF" -i
fi

# ---------------------------------------------------------------- 2. inside the container: set up env
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  echo "setup_ndfd.sh: inside a container, use 'source bash/setup_ndfd.sh' so the setup stays in your shell."
  exit 1
fi
if [ -n "$NDFD_SETUP_DONE" ]; then
  echo "setup_ndfd.sh: already set up in this shell"
  return 0
fi

source /cvmfs/dune.opensciencegrid.org/products/dune/setup_dune.sh
setup dunetpc v09_41_00_02 -q e20:prof
# remove only LArSoft's libtorch 1.6 (not its deps, e.g. gcc): it clashes with the venv's torch 2.x
unsetup -j libtorch
source "$NDFD_REPO/ndfd_depos/nd-sim-tools/inputs/.venv_3.9.2_ndfd_pairs/bin/activate"

# keep caches off /nashome (small quota): matplotlib font cache, pip downloads
export MPLCONFIGDIR=/exp/dune/data/users/$USER/.cache/matplotlib
export PIP_CACHE_DIR=/exp/dune/data/users/$USER/.cache/pip
mkdir -p "$MPLCONFIGDIR" "$PIP_CACHE_DIR"

export NDFD_REPO NDFD_SETUP_DONE=1
PS1="[sl7-ndfd] \u@\h:\W\$ "
echo "ndfd-pairs environment ready (repo: $NDFD_REPO)"
echo "  inspect pairs:  python \$NDFD_REPO/ndfd_depos/utils/inspect_ndfd_h5.py FILE.h5 [--events | --event N]"
