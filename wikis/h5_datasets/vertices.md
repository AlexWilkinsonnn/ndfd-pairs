# `vertices`

← [Stage 1 h5 overview](../STAGE1_H5.md)

**Content:** the **ND throw vertex**, i.e. where the interaction was placed in the ND for this pair. It is **(0, 0, 0) for every event** (see Notes).
**Rows:** one per event.
**True / reco:** **true** (a fixed position, not a random throw).

| Column | Type | Unit | Meaning / source |
|---|---|---|---|
| `eventID` | u4 | – | throw-tree entry index |
| `x_vert`, `y_vert`, `z_vert` | f4 | cm | `nd_vtx_cm_nonecc[0..2]` = `throwVtx{X,Y,Z}_nd` from `geoEff.throwTransforms` (`Edepsim_ana.py`) |

## Notes
- **Always (0, 0, 0).** `Edepsim_ana.py` calls `geoEff.throwTransforms(0, 0, 0, 2π)`. geoEff draws a random vertex and angle only when all four arguments are 0, so every event gets the **same fixed ND throw**: vertex (0, 0, 0) and φ = 2π (a full turn, i.e. no rotation about the beam). In the offset-subtracted coordinates of `ND_FV_*` and `NDActiveVol_*` this is (0, −5.5, −411) cm: outside the ND fiducial and active volumes. A random throw would have landed in `ND_FV` + offset, i.e. z between 461 and 761 cm. Nothing checks this, because `IsInNDFV` returns True in the tdr config.
- Same frame as [`segments`](segments.md). This includes `NDLAr_OnAxis_offset`, so the fiducial-volume check in `Edepsim_ana.py` uses `x_vert − NDLAr_OnAxis_offset[0]`, etc.
- This is **not** the vertex of the CAF / ND-geometry event. That one is `nd_paramreco.vtx_{x,y,z}`, the original GENIE vertex. See the frames section of the overview.
