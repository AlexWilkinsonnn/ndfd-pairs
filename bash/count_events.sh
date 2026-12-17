#!/bin/bash
# Count the simulated and selected events in a stage-1 output folder from the job logs, without opening
# the ROOT/h5 files (h5py on /pnfs hangs). Each job's count_events.py writes into
# logs/<HORN>.<seed>.job.out lines like
#     1A GENIE (ghep)                  1000
#     1E h5 lepton                     31 rows, 31 events
# simulated = sum of the GENIE (ghep) entries, selected = sum of the "events" of one h5 dataset.
#
#   bash bash/count_events.sh [-j JOBS] DIR [DATASET]
#
#   DIR      the output folder (containing logs/) or the logs folder itself, e.g.
#            /pnfs/dune/scratch/users/lorenzog/ndfd_pairs_lepswap_saveall
#   DATASET  h5 dataset whose events are counted as selected (default: lepton, one row per event)
#   -j JOBS  logs read in parallel (default 16). On /pnfs each file open has ~0.1-1 s latency, so
#            reading many at once is what makes this fast; lower it if dCache complains.
#
# Prints "N/M  simulated S  selected E" as each log is done (N = logs processed, M = logs in the
# folder; logs finish out of order), then a summary with the logs that have no GENIE count or no count
# for DATASET (job failed before that step, or file missing). A log that can't be read within 60 s
# (stuck /pnfs read) is skipped and counted as unreadable.

JOBS=16
[ "$1" = "-j" ] && { JOBS=$2; shift 2; }
DIR=${1:?usage: bash bash/count_events.sh [-j JOBS] DIR [DATASET]}
DATASET=${2:-lepton}
[ -d "$DIR/logs" ] && DIR=$DIR/logs
[ -d "$DIR" ] || { echo "ERROR: $DIR is not a directory"; exit 1; }

M=$(( $(find "$DIR" -maxdepth 1 -name '*.job.out' | wc -l) ))
[ "$M" -gt 0 ] || { echo "ERROR: no *.job.out in $DIR"; exit 1; }
echo "Counting GENIE (ghep) and h5 '$DATASET' events in $M logs from $DIR, $JOBS in parallel"

# One log -> one output line "<ghep entries> <h5 events>" ("-" where there is no count), or "T <log>" on timeout
count_log() {
  timeout 60 awk -v ds="1E h5 $DATASET " '
    g == "" && index($0, "1A GENIE (ghep) ") { g = $NF }
    e == "" && index($0, ds) && / events$/   { e = $(NF-1) }
    END { print (g ~ /^[0-9]+$/ ? g : "-"), (e ~ /^[0-9]+$/ ? e : "-") }' "$1" || echo "T $1"
}
export -f count_log
export DATASET

find "$DIR" -maxdepth 1 -name '*.job.out' -print0 \
  | xargs -0 -P "$JOBS" -I{} bash -c 'count_log "$1"' _ {} \
  | awk -v M="$M" -v ds="$DATASET" '
      $1 == "T" { unread++; print "WARNING: timed out reading " $2 }
      $1 != "T" {
        if ($1 == "-") nosim++; else sim += $1
        if ($2 == "-") nosel++; else sel += $2
      }
      { n++; printf "%d/%d  simulated %d  selected %d\n", n, M, sim, sel; fflush() }
      END {
        print "----"
        printf "Simulated (GENIE ghep): %d events in %d logs with a count\n", sim, n - nosim - unread
        printf "Selected (h5 %s): %d events in %d logs with a count\n", ds, sel, n - nosel - unread
        printf "Logs without a GENIE count: %d, without an h5 count: %d, unreadable (timeout): %d, total logs: %d\n", nosim, nosel, unread, M
      }'
