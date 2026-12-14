#!/bin/bash
# One stage-1 seed at NERSC: a Slurm array task submitted by submit_stage1_nersc.sh, which sets the
# #SBATCH options and exports the variables checked below. Do not sbatch it directly.
#
# Runs the Fermilab produce script, unchanged, inside the SL7 image (shifter + CVMFS) with a clean
# environment, setting the variables jobsub sets on the grid:
#   PROCESS                array task index (0..NJOBS-1) -> seed = 1000000 + FIRST + PROCESS
#   INPUT_TAR_DIR_LOCAL    code staged by the submit script (the code tarball at Fermilab)
#   INPUT_TAR_DIR_LOCAL_1  staged venv (the venv tarball)
#   _CONDOR_JOB_IWD        the job's work dir
# Work dir: $WORK_PARENT/<array job id>_<task>, on $SCRATCH; deleted if the job succeeds, kept if it fails.

for v in CODE_DIR VENV_PARENT PRODUCE_NAME IMAGE FIRST NPOT OUT_PARENT_FOLDER WORK_PARENT; do
  [ -n "${!v}" ] || { echo "ERROR: $v not set (submit with submit_stage1_nersc.sh)"; exit 1; }
done
TASK=${SLURM_ARRAY_TASK_ID:?not a Slurm array task (submit with submit_stage1_nersc.sh)}
WORK_NAME=${SLURM_ARRAY_JOB_ID}_$TASK
WORK=$WORK_PARENT/$WORK_NAME
mkdir -p "$WORK" && cd "$WORK" || { echo "ERROR: cannot create work dir $WORK"; exit 1; }
echo "Array task $WORK_NAME on $(hostname), work dir $WORK"

# env -i: only the variables below enter the container (no host modules/paths), like a grid job
shifter --image="$IMAGE" --module=cvmfs env -i \
  HOME="$HOME" USER="$USER" LOGNAME="$USER" PATH=/usr/bin:/bin TMPDIR="$WORK" \
  PROCESS="$TASK" INPUT_TAR_DIR_LOCAL="$CODE_DIR" INPUT_TAR_DIR_LOCAL_1="$VENV_PARENT" \
  _CONDOR_JOB_IWD="$WORK" GLIDEIN_Site=NERSC-Perlmutter OUT_PARENT_FOLDER="$OUT_PARENT_FOLDER" \
  bash "$CODE_DIR/$PRODUCE_NAME" "$FIRST" "$NPOT"
rc=$?

echo "Produce script exit status: $rc"
if [ $rc -eq 0 ]; then
  cd "$WORK_PARENT" && rm -rf -- "$WORK_NAME"
else
  echo "Work dir kept for debugging: $WORK"
fi
exit $rc
