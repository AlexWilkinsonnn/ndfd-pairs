# `fd_vertices`

← [Stage 1 h5 overview](../STAGE1_H5.md)

**Content:** the **FD throw vertex** of the paired FD event.
**Rows:** one per event.
**True / reco:** **true** (a randomly thrown position).

| Column | Type | Unit | Meaning / source |
|---|---|---|---|
| `eventID` | u4 | – | throw-tree entry index |
| `x_vert`, `y_vert`, `z_vert` | f4 | cm | `fd_vtx_cm_pair_nd_nonecc[0..2]` = `geoEff.getCurrentFDThrowTranslations{X,Y,Z}()` |

## Notes
- **How it is made:** the ND-thrown event is moved to the ND origin (`move2ndorigin`) and rotated by the ND→FD Earth-curvature correction (`getn2fEarthCurvatureCorr`). It is then **only translated** to a random FD position (`throwTransformsFD`). The position is accepted once the FD hadronic veto passes (at most `max_fd_throws` tries). With the tdr config the veto threshold is 1e9 MeV, so the first position is always kept.
- The `--trim` pass reuses this vertex: it is read back through `--vtx_file`. So `fd_vertices` is also the vertex for [`fd_deps_trim`](fd_deps_trim.md).
- Same frame as [`fd_deps`](fd_deps.md).
