"""Build docs/dynamic_gesture_catalogue.{csv,md} from reviewed observations + evidence CSVs.
Training participants only. Official names are NOT verified for any class."""
import csv, pathlib
D = pathlib.Path("docs")
ev = {r["class"]: r for r in csv.DictReader(open(D/"dynamic_gesture_evidence.csv"))}
rel = {r["class"]: r for r in csv.DictReader(open(D/"dynamic_class_reliability_cv.csv"))}
# n: (label, start, direction, fingers, duration_note, confidence, ambiguity, example keys)
C = {
1:("Open palm sweeps to image-right","Raised open palm, fingers spread, facing camera","Toward image-right (95% of videos)","Fingers stay open; palm tilts/sweeps","Short (~0.7 s)","medium","Mirror of 02","c01_u01_t1; c01_u03_t1; c01_u06_t1; c01_u10_t1; c01_u14_t1"),
2:("Open palm sweeps to image-left","Raised open palm, fingers spread, facing camera","Toward image-left (100%)","Fingers stay open; palm tilts/sweeps","Short (~0.6 s)","medium","Mirror of 01; most frequent CV confusion source (3 accepted-wrong)","c02_u01_t1; c02_u03_t1; c02_u06_t1; c02_u10_t1; c02_u14_t1"),
3:("Open palm lifts upward","Open palm, facing camera, low-to-mid height","Upward (100%)","Fingers open throughout","~0.9 s","high","Similar to 16 (palm-up, tilt) in direction only","c03_u01_t1; c03_u03_t1; c03_u06_t1; c03_u10_t1; c03_u14_t1"),
4:("Upright palm folds down to flat palm-down","Upright open palm","Downward (92%)","Fingers foreshortened as palm turns horizontal","~0.8 s","medium","Confused with 17 in CV (4 cases)","c04_u01_t1; c04_u03_t1; c04_u06_t1; c04_u10_t1; c04_u14_t1"),
5:("Two fingers rotate to point image-right","Index+middle together, ring/pinky curled, upright","Rotation toward image-right (67%)","Two-finger group rotates from vertical to horizontal; some hook at end","~0.7 s","low-medium","Start pose varies across participants; pair with 06","c05_u01_t1; c05_u03_t1; c05_u06_t1; c05_u10_t1; c05_u14_t1"),
6:("Two fingers rotate to point image-left","Curled/pinched start, then index+middle","Rotation toward image-left (74%)","Two-finger group ends pointing horizontally","~0.6 s","low-medium","Start pose varies; pair with 05","c06_u01_t1; c06_u03_t1; c06_u06_t1; c06_u10_t1; c06_u14_t1"),
7:("Fist opens to two raised fingers","Closed fist","Slight lift","Index+middle extend together","~0.5 s","medium","Reverse of 08; finger-only (wrist gate cannot see it); low CV acceptance","c07_u01_t1; c07_u03_t1; c07_u06_t1; c07_u10_t1; c07_u14_t1"),
8:("Two raised fingers close toward fist","Index+middle raised","Little translation","Fingers retract toward fist","~0.5 s","medium","Reverse of 07; lowest CV acceptance","c08_u01_t1; c08_u03_t1; c08_u06_t1; c08_u10_t1; c08_u14_t1"),
9:("Index finger bends down and returns (tap)","Index finger raised","In-place finger flex","Index hooks down then returns","~0.9 s","medium-high","Finger-only","c09_u01_t1; c09_u03_t1; c09_u06_t1; c09_u10_t1; c09_u14_t1"),
10:("Palm-up hand swings up, fingers curl (beckon)","Open palm-up, roughly horizontal","Upward (97%) then curl","Fingers curl at end","~1.3 s","medium","Lowest per-class CV recall after 02 (0.897)","c10_u01_t1; c10_u03_t1; c10_u06_t1; c10_u10_t1; c10_u14_t1"),
11:("Fist opens to spread fingers toward camera","Fist","In place","All fingers spread, palm to camera","~0.5 s","medium","Ambiguous with 18 (u01 start from fist)","c11_u01_t1; c11_u03_t1; c11_u06_t1; c11_u10_t1; c11_u14_t1"),
12:("Open hand waves side to side","Open hand raised","Repeated left-right rocking at wrist","Fingers open","~2.9 s (repeated)","high","Long, periodic; amplitude varies","c12_u01_t1; c12_u03_t1; c12_u06_t1; c12_u10_t1; c12_u14_t1"),
13:("Index-up pose formed and held","Fist/curled","Held, near zero movement","Index extended, held ~3 s","~3.2 s","medium","Held static pose; duplicates static one","c13_u01_t1; c13_u03_t1; c13_u06_t1; c13_u10_t1; c13_u14_t1"),
14:("V sign (index+middle spread) held","Curled/relaxed","Held, near zero movement","Index+middle spread","~3.2 s","medium","Held static pose; duplicates static peace; low CV acceptance","c14_u01_t1; c14_u03_t1; c14_u06_t1; c14_u10_t1; c14_u14_t1"),
15:("Three fingers (index, middle, ring) held","Curled/relaxed","Held, near zero movement","Three fingers extended","~3.1 s","medium","Held static pose; near static three","c15_u01_t1; c15_u03_t1; c15_u06_t1; c15_u10_t1; c15_u14_t1"),
16:("Palm-up hand rises/tilts upward","Palm-up hand held forward","Upward (100%), large","Fingers open","~0.9 s","high","Direction similar to 03","c16_u01_t1; c16_u03_t1; c16_u06_t1; c16_u10_t1; c16_u14_t1"),
17:("Raised open hand lowers to flat palm-down","Raised open hand","Downward (100%), large","Fingers open, hand flattens","~1.0 s","high","Confused with 04 (4 cases); 2 accepted-wrong in CV","c17_u01_t1; c17_u03_t1; c17_u06_t1; c17_u10_t1; c17_u14_t1"),
18:("Open palm pushed toward camera","Open palm (u01 starts from fist)","Toward camera (size +60%)","Fingers open","~1.1 s","low-medium","Ambiguous with 11","c18_u01_t1; c18_u03_t1; c18_u06_t1; c18_u10_t1; c18_u14_t1"),
19:("Low palm-up hand flips to upright open hand","Low palm-up hand","Upward, axis turn ~57 deg","Fingers open","~0.7 s","medium","1 accepted-wrong in CV","c19_u01_t1; c19_u03_t1; c19_u06_t1; c19_u10_t1; c19_u14_t1"),
20:("Two-finger hand oscillates (variant A)","Index+middle together","Repeated oscillation/tilt","Two fingers together","~3.1 s","low","Hard to distinguish from 21; top CV confusion (5 and 9)","c20_u01_t1; c20_u03_t1; c20_u06_t1; c20_u10_t1; c20_u14_t1"),
21:("Two-finger hand oscillates (variant B)","Index+middle together","Repeated oscillation/wiggle/vertical","Two fingers together","~3.0 s","low","Hard to distinguish from 20; 1 accepted-wrong","c21_u01_t1; c21_u03_t1; c21_u06_t1; c21_u10_t1; c21_u14_t1"),
22:("Two raised fingers fold to forward-pointing hand","Two raised fingers (fist in some)","Toward camera","Fingers fold, thumb flexes","~0.9 s","low-medium","Start pose varies","c22_u01_t1; c22_u03_t1; c22_u06_t1; c22_u10_t1; c22_u14_t1"),
23:("Open hand closes to fist and reopens (about 2 cycles)","Open spread hand","In place, repeated","Open-close cycles","~1.1 s","high","1 accepted-wrong in CV","c23_u01_t1; c23_u03_t1; c23_u06_t1; c23_u10_t1; c23_u14_t1"),
24:("Thumbs-up held","Fist/curled","Held, near zero movement","Thumb extended up, held ~3 s","~3.2 s","medium","Held static pose; duplicates static like","c24_u01_t1; c24_u03_t1; c24_u06_t1; c24_u10_t1; c24_u14_t1"),
25:("OK sign (thumb-index ring) held","Relaxed","Held, near zero movement","Thumb-index ring, held ~3 s","~3.3 s","medium","Held static pose; duplicates static ok","c25_u01_t1; c25_u03_t1; c25_u06_t1; c25_u10_t1; c25_u14_t1"),
26:("Fist with thumb out moves to image-right","Open hand closing to fist","Rightward (100%)","Thumb extended pointing right","~1.1 s","high","Mirror of 27","c26_u01_t1; c26_u03_t1; c26_u06_t1; c26_u10_t1; c26_u14_t1"),
27:("Fist with thumb out moves to image-left","Open hand closing to fist","Leftward (100%)","Thumb extended pointing left","~1.1 s","high","Mirror of 26; lowest CV acceptance (0.44)","c27_u01_t1; c27_u03_t1; c27_u06_t1; c27_u10_t1; c27_u14_t1"),
}
hdr=["dataset_class_id","class_key","official_name","name_status","project_descriptive_label","starting_position","movement_direction","finger_articulation","duration_characteristics","median_duration_ms","median_wrist_dx_hand_sizes","median_wrist_dy_hand_sizes","training_videos_for_stats","visual_examples_reviewed","representative_training_videos","description_confidence","ambiguity_notes","cv_top1_recall","cv_share_accepted_at_threshold","cv_accepted_wrong","human_verification_status"]
rows=[]
for n,(lab,st,dr,fi,du,cf,am,ex) in C.items():
    k=f"class_{n:02d}"; e=ev[k]; r=rel[k]
    rows.append([n,k,"not verified","official name unknown (dataset publishes numbers only)",lab+" [project-created label]",st,dr,fi,du,e["duration_ms_median"],e["dx_median"],e["dy_median"],e["videos_used"],5,ex,cf,am,r["top1_recall_cv"],r["share_accepted_at_threshold"],r["accepted_wrong_count"],"not verified - needs human review"])
with open(D/"dynamic_gesture_catalogue.csv","w",newline="",encoding="utf-8") as f:
    w=csv.writer(f); w.writerow(hdr); w.writerows(rows)
md=["# Dynamic gesture catalogue (DHG, 27 classes)\n",
"**Status: draft from automated + visual review of TRAINING recordings only. No class is human-verified.**\n",
"## Method and limits\n",
"- Source: original DHG videos (Fronteddu, Porcu, Floris, Atzori; Zenodo 16040322; CC BY 4.0). Training participants only {1,2,3,4,6,9,10,12,14,16,17,18,19}; contact sheets use participants 1,3,6,10,14 (7 frames over the annotated interval, 5 examples per class). Sealed-test and validation videos were not used for descriptions.",
"- Quantities come from stored landmarks of 39 training videos per class (`docs/dynamic_gesture_evidence.csv`): medians of duration, wrist displacement in hand sizes (dx>0 = image-right, dy<0 = up), finger extension. Left/right are **image coordinates** as recorded (all hands are tagged MediaPipe \"Right\"; images are unmirrored).",
"- **Names:** the dataset publishes class numbers only (`Info.docx`); the paper was not reachable. Every official name is therefore *not verified*. The \"project-created label\" is a descriptive phrase for the UI and is **not** an author name. Classes stay `class_01..class_27`.",
"- Reliability columns come from cross-validation on training data (`docs/dynamic_class_reliability_cv.csv`), not from the sealed test.\n",
"## Catalogue\n",
"| ID | Project label (not official) | Start | Direction | Fingers | Duration | Confidence | CV recall | CV accepted | Ambiguity |","|---|---|---|---|---|---|---|---|---|---|"]
for r in rows:
    md.append(f"| {r[0]} | {r[4].replace(' [project-created label]','')} | {r[5]} | {r[6]} | {r[7]} | {r[8]} (median {r[9]} ms) | {r[15]} | {r[17]} | {r[18]} | {r[16]} |")
md+=["\n## Representative training videos\n","Keys follow `cNN_uPP_tT` (class, participant, take); archive member `hand_gesture_dataset_videos/class_NN/User{P}_/User{P}_{T}.avi`. Per class the five reviewed participants are u01, u03, u06, u10, u14 (take 1). Full list per class in the CSV column `representative_training_videos`.\n",
"## Ambiguities and cautions\n",
"- **Held static-like poses (13, 14, 15, 24, 25):** ~3 s, near-zero wrist movement; they resemble static E8 gestures (one, peace, three, like, ok). A movement gate cannot see them and they add no complementary value over static recognition.",
"- **Finger/hand-shape classes (07, 08, 09, 11, 22, 23):** wrist barely moves, so the live movement gate rarely triggers; the SVM sees them only in timed capture.",
"- **Mirror pairs (01/02, 05/06, 26/27):** differ only by direction; image-left/right depends on camera mirroring - confirm before showing users.",
"- **Confusable pairs:** 20 vs 21 (CV: 9 and 5 confusions), 04 vs 17 (4), 11 vs 18 (visual). 05/06 and 22 start poses vary by participant.",
"- **Periodic classes (12, 20, 21, 23):** duration depends on number of repetitions performed.",
"- Descriptions are from 5 visual examples per class plus landmark statistics; participant variation is real, so confidence is at most medium-high.\n",
"## Human verification needed\n","Every row requires a human to watch the clips and confirm or correct the description and direction wording. Official names require the paper or the authors."]
(D/"dynamic_gesture_catalogue.md").write_text("\n".join(md),encoding="utf-8")
