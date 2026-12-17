#!/bin/bash
# Count the events in a stage-1 output folder from the job logs, without opening the h5 files
# (h5py on /pnfs hangs). Each job's count_events.py writes lines like
#     1E h5 lepton                     31 rows, 31 events
# into logs/<HORN>.<seed>.job.out; this sums the "events" of one h5 dataset over all logs.
#
#   bash bash/count_events.sh DIR [DATASET]
#
#   DIR      the output folder (containing logs/) or the logs folder itself, e.g.
#            /pnfs/dune/scratch/users/lorenzog/ndfd_pairs_lepswap_saveall
#   DATASET  h5 dataset whose events are counted (default: lepton, one row per event)
#
# Prints "N/M  total events" after each log (N = logs processed, M = logs in the folder), then a summary
# with the logs that have no count for DATASET (job failed before the h5, or h5 missing).
# A log that can't be read within 60 s (stuck /pnfs read) is skipped and counted as unreadable.

DIR=${1:?usage: bash bash/count_events.sh DIR [DATASET]}
DATASET=${2:-lepton}
[ -d "$DIR/logs" ] && DIR=$DIR/logs
[ -d "$DIR" ] || { echo "ERROR: $DIR is not a directory"; exit 1; }

LOGS=()
while IFS= read -r f; do LOGS+=("$f"); done < <(find "$DIR" -maxdepth 1 -name '*.job.out' | sort)
M=${#LOGS[@]}
[ "$M" -gt 0 ] || { echo "ERROR: no *.job.out in $DIR"; exit 1; }
echo "Counting '$DATASET' events in $M logs from $DIR"

N=0; TOTAL=0; NOCOUNT=0; UNREADABLE=0
for f in "${LOGS[@]}"; do
  N=$((N+1))
  line=$(timeout 60 grep -m1 "1E h5 ${DATASET} .* events" "$f"); rc=$?
  if [ $rc -eq 124 ]; then
    UNREADABLE=$((UNREADABLE+1)); echo "WARNING: timed out reading $f"
  elif [ -z "$line" ]; then
    NOCOUNT=$((NOCOUNT+1))
  else
    ev=$(awk '{print $(NF-1)}' <<< "$line")
    TOTAL=$((TOTAL+ev))
  fi
  echo "$N/$M  $TOTAL events"
done

echo "----"
echo "Total: $TOTAL '$DATASET' events in $((M-NOCOUNT-UNREADABLE)) logs with a count"
echo "Logs without a count: $NOCOUNT, unreadable (timeout): $UNREADABLE, total logs: $M"
