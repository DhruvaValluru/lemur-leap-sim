# Data: what is here, what is not, and how to cite it

## In this repository

### data/dlc/ (Duke Lemur Center weight and animal records)
- `DataRecord_3_DLC_Weight_File_05Feb2019.csv` (weights; read by the package)
- `DataRecord_2_DLC_Animal_List_05Feb2019.csv` (animal list; age at death is joined from it)

Source: Dryad, https://doi.org/10.5061/dryad.fj974, version 2 (published 2019-02-18).
Licence: CC0 1.0. The Dryad record for this dataset gives
`license: https://spdx.org/licenses/CC0-1.0.html` (read 2026-12-13 from
https://datadryad.org/api/v2/datasets/doi%3A10.5061%2Fdryad.fj974).
The files are unchanged copies. The two column README .docx files of the same Dryad
record are not copied here; get them from the Dryad page.

Cite as:
- Zehr SM, Roach RG, Haring D, Taylor J, Cameron FH, Yoder AD. 2014. Life history profiles
  for 27 strepsirrhine primate taxa generated using captive data from the Duke Lemur
  Center. Scientific Data 1:140019. https://doi.org/10.1038/sdata.2014.19
- Zehr SM, Roach RG, Haring D et al. (2019). Data from: Life history profiles for 27
  strepsirrhine primate taxa generated using captive data from the Duke Lemur Center
  [Dataset]. Dryad. https://doi.org/10.5061/dryad.fj974

### data/landmarks/ (this project's own work)
`<TAXON>_<DLCID>_r1.mrk.json` and `_r2.mrk.json` for GMOH_3185, LCAT_6848 and LTAR_1902:
hip, knee, ankle and mt4 points in mm, in 3D Slicer markups format. They were placed by an
AI model on the CT scans listed below and have not been checked by a human. They are
measurements derived from those scans, so the acknowledgement and citation below apply to
any use of them, and they may not be used commercially without the Duke Lemur Center's
approval.

## Not in this repository: the CT scans (data/scans/)

Nothing downloaded from MorphoSource is committed: not the TIFF stacks (about 20.9 GB),
not the `media-manifest-*.csv` files, not the usage agreement PDF.

Reason. Each download came with the "MorphoSource Standard Usage Agreement, Commercial Use
Prohibited, Derivatives Re-archived On MorphoSource, 3D Printing Limited". Its clause (d)
reads: "You will not share, re-archive, or deposit any Content downloaded or accessed from
MorphoSource in a different publicly accessible digital repository without prior written
permission from the Content owner or collection organization". Clause (e) reads: "Content
and derivatives thereof may not be resold or used for commercial purposes without explicit
approval from the Content provider."

The manifests give no licence name (the `license` field is empty). They give
`copyright_statement: http://rightsstatements.org/vocab/InC/1.0/`, `ip_holder: Duke Lemur
Center`, `morphosource_use_agreement_type: Standard` and
`permits_commercial_use: CommercialUseNotPermitted`.

How to get them: README.md, "Getting the CT scans".

| Folder | Specimen | Species | MorphoSource media ID | DOI | Voxel (mm) |
|--------|----------|---------|-----------------------|-----|------------|
| GMOH_3185 | dlc:3185m | Galago moholi | 000016940 | https://doi.org/10.17602/M2/M16940 | 0.05655 |
| HGG_1353 | dlc:1353f | Hapalemur griseus | 000035407 | https://doi.org/10.17602/M2/M35407 | 0.09982 |
| LCAT_6848 | dlc:6848m | Lemur catta | 000020293 | https://doi.org/10.17602/M2/M20293 | 0.11020 |
| MMUR_7019 | dlc:7019m | Microcebus murinus | 000020937 | https://doi.org/10.17602/M2/M20937 | 0.03530 |
| LTAR_1902 | dlc:1902f | Loris tardigradus | 000039783 | https://doi.org/10.17602/M2/M39783 | 0.06909 |

Acknowledgement and citation (required by the agreement for the scans and for anything
derived from them, which here means the landmark files, the segment lengths and the overlay
figures in `results/landmark_review/`). The citation text is the one in each manifest:

- GMOH, HGG, LCAT, MMUR: "The Duke Lemur Center provided access to these data, originally
  appearing in Yapuncich et al. (2019), the collection of which was funded by NSF BCS
  1540421 to Gabriel S. Yapuncich and Doug M. Boyer. The files were downloaded from
  www.MorphoSource.org, Duke University."
- LTAR: "The Duke Lemur Center provided access to these data, originally appearing in
  Yapuncich et al. (2019), the collection of which was funded by NSF BCS 1552848 to Doug M.
  Boyer and NSF BCS 1317525 to Doug M. Boyer and Erik R. Seiffert. The files were
  downloaded from www.MorphoSource.org, Duke University."
- Yapuncich GS et al. 2019. PLoS ONE 14(11):e0219411.

Note on derivatives. Clause (f) of the agreement says a digital derivative used in a
public-facing product "must be archived (but not necessarily openly shared) on MorphoSource
within one year of the release of the product". That has not been done for the landmark
files or overlay figures; it needs a MorphoSource account.
