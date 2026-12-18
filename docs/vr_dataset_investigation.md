# Virtual Reality Gesture Recognition Dataset: access and suitability

Checked 2026-12-18 by reading the public IEEE DataPort page (and a search listing). **Nothing was downloaded and no login was attempted.** Extends section 3 of [multi_dataset_audit.md](multi_dataset_audit.md).

| Question | Finding |
|---|---|
| DOI | 10.21227/kyzx-m451, redirects to `ieee-dataport.org/documents/virtual-reality-gesture-recognition-dataset` |
| Access | **Not open.** "Subscription Required": "This dataset requires an IEEE DataPort Subscription to access." Files need a login. |
| Purchase or institutional access | A subscription is needed. Whether the university holds one is **unknown**; ask the library or supervisor. |
| Licence | "Creative Commons Attribution" (CC BY 4.0 link) is shown, separate from the access restriction. |
| Size | one archive, `Dataset_Files.7z`, **3.92 MB** |
| Formats | CSV. Three named files: `gestures_s_split0.csv`, `_split1.csv`, `_split2.csv` (nodes 0 to 2 of a federated-learning setup). Archive contents not visible without login. |
| Gestures | **five** (the page: "five rows, each representing a different hand gesture"). Names not stated. |
| Participants | **not stated.** The page says it has no information on the number of people. |
| Labels | each row is one gesture class; there are no per-sample annotations, timing or sequences. |
| Capture | a specialist "captured snapshots" and measured distances between fingers and palm, "likely obtained using digital measuring tools". No VR headset, sensor, controller or video is described. |
| Other | published 2023-05-30; EU Horizon 2020 grant 957406 (TERMINET); linked article is a federated-learning fairness study, not a gesture study. |

## Suitability for the MediaPipe pipeline

**Not suitable on present evidence.**

* It is a table of finger-to-palm and finger-to-finger distances for five classes: no video, no images, no landmarks, no time axis. Our pipeline needs landmarks (static) or landmark sequences (dynamic).
* Nothing says the numbers came from VR hardware, and the units, the palm reference point, column names, gesture names and sample count are all unknown. Similar-sounding distances are not the same as our `geometry_features`.
* Five unnamed classes cannot drive robot commands, and it adds no movement information.

What could be done once the file is readable: an offline side study on its own columns. Do not merge it with HaGRID or DHG, and do not feed it to E8.

## Blockers and decisions for you

1. Access needs an IEEE DataPort subscription (university library). Do not use a personal or shared account without permission.
2. If the supervisor expects a working "VR" branch of the project, this dataset cannot provide it. Replacing it is a change of the selected datasets and needs approval.
3. After access, read the CSV headers and row counts before any decision.
