#!/usr/bin/env python3
"""
Merge ("hadd") ND-FD paired h5 files.

Usage:
    python merge_h5.py out.h5 in1.h5 in2.h5 ...
    python merge_h5.py out.h5 /pnfs/.../*.h5

Every dataset of every input is appended to the same-named dataset in the output.
eventID is only unique within one input file, so each file's eventIDs are shifted
by a running offset; the "files" dataset records (file, eventID_offset, n_entries).
Joins on eventID (and eventID + uniqID for deposits) keep working after the merge.
nd_paramreco.cafTree_event is NOT shifted (= eventID - eventID_offset of its file).
"""
import os
import sys

import h5py
import numpy as np


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    out_name, inputs = sys.argv[1], sorted(sys.argv[2:])
    if out_name in inputs or os.path.exists(out_name):
        # also catches a forgotten output name: "merge_h5.py *.h5" would make the first input the output
        sys.exit(f"ERROR: output {out_name} already exists (or is an input): give a new output file first")
    if out_name.startswith("/pnfs"):
        print("WARNING: HDF5 needs random-access writes, which dCache (/pnfs) does not support;"
              " write to /exp/dune/data or local disk and copy to /pnfs afterwards")

    offset = 0
    book = []  # (file, eventID offset, n_entries)

    with h5py.File(out_name, "w") as fout:
        for fname in inputs:
            with h5py.File(fname, "r") as fin:
                max_id = -1
                for name, ds in fin.items():
                    if not isinstance(ds, h5py.Dataset) or name == "files":
                        print(f"  skipping {name} in {fname}")
                        continue
                    data = ds[:]  # one dataset of one file in memory at a time
                    names = data.dtype.names or ()
                    if "eventID" in names:
                        if len(data):
                            max_id = max(max_id, int(data["eventID"].max()))
                        data["eventID"] += offset
                    if name not in fout:
                        fout.create_dataset(name, data=data, maxshape=(None,) + data.shape[1:],
                                            chunks=True, compression="gzip")
                    else:
                        d = fout[name]
                        if d.dtype != data.dtype:
                            sys.exit(f"ERROR: dtype of {name} in {fname} differs from earlier files")
                        n = d.shape[0]
                        d.resize((n + len(data),) + d.shape[1:])
                        d[n:] = data
                book.append((fname.encode(), offset, max_id + 1))
                print(f"{fname}: eventID offset {offset}, {max_id + 1} entries")
                offset += max_id + 1

        fout.create_dataset("files", data=np.array(book, dtype=[
            ("file", "S300"), ("eventID_offset", "u8"), ("n_entries", "u8")]))

    print(f"Merged {len(inputs)} files into {out_name}")


if __name__ == "__main__":
    main()
