# Authoritative names of the 27 DHG classes: investigation (Task 13)

**Result: the names could not be verified. All 27 classes stay `class_01` to `class_27`. No name appears anywhere in code, configuration or documents.**

## What the dataset is
Fronteddu, Porcu, Floris, Atzori (University of Cagliari), "A dynamic hand gesture recognition dataset for human-computer interfaces", *Computer Networks* 205, 108781 (2022), DOI 10.1016/j.comnet.2022.108781; data: [Zenodo 16040322](https://zenodo.org/records/16040322) (CC BY 4.0), also IEEE DataPort. This is **not** the skeleton-based DHG-14/28 dataset of De Smedt et al., so that dataset's gesture names (Grab, Tap, Swipe ...) must not be assumed.

## What was checked
| Source | Result |
|---|---|
| The dataset's own `Info.docx` and `stats_gestures.xlsx` (local, `data/raw/dhg/`) | Class numbers only; no gesture named (checked earlier, Task 06 preparation) |
| [Zenodo record](https://zenodo.org/records/16040322) (read 2026-12-18) | "27 dynamic hand gesture types"; folders `class_01` to `class_27`, users `User01_` to `User21_`; frame archives `HGD_VideoFrames_class_XX.zip`; **no gesture names or descriptions**. Confirms that class numbers are the folder numbers. |
| Authors' accepted manuscript on the University of Cagliari repository (IRIS) | **HTTP 403, refused automated access.** Not read. Not retried. |
| ScienceDirect article page (S1389128622000172) | Refused earlier. Not read. |
| arXiv 2408.08035 (a search result) | Returned an unreadable PDF; it is not known whether it uses this dataset; **nothing taken from it** |

Update (Task 13, second attempt): the authors' lab repository ([Net4uCA/DATASET-FOR-DYNAMIC-HAND-GESTURE-RECOGNITION-SYSTEMS](https://github.com/Net4uCA/DATASET-FOR-DYNAMIC-HAND-GESTURE-RECOGNITION-SYSTEMS)) was read: README only, **no gesture names, no figure, no licence statement**; it repeats that classes are numbered 01 to 27. A web search also found no text listing the names. Still unverified, so all 27 stay `class_NN`.

Figure 2 of the paper (where the user says the gestures are drawn) is an image; it has not been seen by anyone in this project.

## Proposed decision and how to close this
1. **Decision:** keep `class_NN` until a name is read from Figure 2 (or the paper text) and recorded with a citation.
2. **How:** download the paper in a browser (institutional access, or the repository's PDF), save it **outside Git** (suggested `data/raw/dhg/paper/`, which is not committed) and tell me the path. A PDF and its figure can be read directly. Then fill `docs/dhg_class_names.csv` (columns `class, name, source, figure_or_page, quoted_text, verified_by`); a row without `source` and `quoted_text` is rejected by the label table test planned as F2 in the checklist.
3. Whether the figure numbering equals the folder numbering must be stated by the paper or checked on sample videos; the Zenodo page states only that folders are 01 to 27. Do not assume.
4. Until then the report writes "class 7", not a name, and the robot-command mapping stays inactive (see `docs/proposed_dynamic_command_mapping.md`).
