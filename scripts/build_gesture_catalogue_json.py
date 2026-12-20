"""Write configs/dynamic_gesture_catalogue.json: the ONE source of truth for the 27 dynamic gestures.
Descriptions come from docs/dynamic_gesture_catalogue.md (training recordings only). All names are provisional."""
import csv, json, pathlib
R = pathlib.Path(__file__).resolve().parents[1]
rel = {r["class"]: r for r in csv.DictReader(open(R/"docs/dynamic_class_reliability_cv.csv"))}
# Functional layer (Task 18): what the user wants the robot to do. n: (functional name, interaction category, intent, robot action or None, mapping state, note)
NO_ARMS = "The virtual robot has no arm movement, so this has no robot action yet (needs a new robot capability)."
F = {
1:("Turn Right (swipe)","navigation","Turn right","rotate","disabled","Held back: accepted only 49% of the time in cross-validation. The robot cannot slide sideways; turning is its way to face right."),
2:("Turn Left (swipe)","navigation","Turn left","rotate_left","disabled","Held back: wrongly accepted 3 times in cross-validation. The robot cannot slide sideways."),
3:("Raise Arms","robot_movement","Raise arms",None,"disabled",NO_ARMS),
4:("Lower Arms (fold)","experimental","Lower arms",None,"disabled","Often confused with class 17; "+NO_ARMS),
5:("Turn Right (two fingers)","experimental","Turn right",None,"disabled","Duplicate of the swipe and of the static Two up; start pose varied between people."),
6:("Turn Left (two fingers)","experimental","Turn left",None,"disabled","Duplicate of the swipe and of the static Two up, inverted; start pose varied between people."),
7:("Open Two Fingers","experimental",None,None,"disabled","No clear robot meaning; finger-only and rarely accepted."),
8:("Close Two Fingers","experimental",None,None,"disabled","No clear robot meaning; finger-only and rarely accepted."),
9:("Confirm (tap)","social","Confirm: the robot nods yes","confirm","proposed","Finger-only: usable only in the timed test, not by the live movement gate."),
10:("Come Closer","robot_movement","Come closer",None,"disabled","The robot moves on a grid along its heading; it cannot come toward the user. No robot action."),
11:("Open Hand Wide","experimental",None,None,"disabled","Easily mixed up with class 18; no clear robot meaning."),
12:("Greet (wave)","social","Say hello","greet","proposed","Pilot candidate: expressive and low consequence."),
13:("Point Up (hold)","experimental",None,None,"disabled","A held pose; the static One gesture already does this."),
14:("V-Sign (hold)","experimental",None,None,"disabled","A held pose; the static Peace gesture already does this."),
15:("Three Fingers (hold)","experimental",None,None,"disabled","A held pose; a static three-finger gesture already exists."),
16:("Lift","robot_movement","Lift",None,"disabled","Similar to class 3. "+NO_ARMS),
17:("Lower Arms","robot_movement","Lower arms",None,"disabled","Confused with class 4 in cross-validation (and wrongly accepted twice). "+NO_ARMS),
18:("Push Away","experimental",None,None,"disabled","Not 'Move Back': the hand comes toward the camera, it is easily mixed up with class 11, and the robot already goes backward from the static Peace, inverted gesture."),
19:("Flip Palm Up","experimental",None,None,"disabled","No clear robot meaning."),
20:("Two-Finger Wiggle A","experimental",None,None,"disabled","Often confused with class 21."),
21:("Two-Finger Wiggle B","experimental",None,None,"disabled","Often confused with class 20."),
22:("Two-Finger Fold","experimental",None,None,"disabled","No clear robot meaning; start pose varied between people."),
23:("Celebrate (pulse)","social","Celebrate","celebrate","proposed","Pilot candidate: expressive and low consequence. Finger-only: usable in the timed test."),
24:("Approve (thumbs-up)","experimental","Approve",None,"disabled","A held pose; the static Like gesture already makes the robot happy, and there is no 'approve' action."),
25:("Confirm (OK sign)","experimental","Confirm",None,"disabled","A held pose; the static OK gesture already means Continue, so mapping Confirm here would conflict."),
26:("Next","experimental","Next",None,"disabled","The robot has no next or previous action."),
27:("Previous","experimental","Previous",None,"disabled","The robot has no next or previous action; lowest acceptance in cross-validation."),
}
# n: (name, cat, motion, summary, start, move, orientation, meaning, extra limitation)
G = {
1:("Palm Sweep Right","N","sweep_right","Open palm sweeps to the right of the camera image.","Hand raised, fingers spread, palm facing the camera.","Sweep or tilt the whole hand toward the right side of the image in about 0.7 s, then pause.","Palm toward camera.","Move right (candidate).","Low acceptance in cross-validation: often rejected."),
2:("Palm Sweep Left","N","sweep_left","Open palm sweeps to the left of the camera image.","Hand raised, fingers spread, palm facing the camera.","Sweep or tilt the whole hand toward the left side of the image in about 0.6 s, then pause.","Palm toward camera.","Move left (candidate).","Was wrongly accepted 3 times in cross-validation: do not map to a robot action."),
3:("Palm Raise","N","up","Open palm lifts straight up.","Open palm facing the camera at chest height.","Lift the open hand upward in about 0.9 s.","Palm toward camera.","Move up (candidate).",""),
4:("Palm Fold Down","S","fold_down","Upright palm folds over to a flat palm-down hand moving down.","Upright open palm.","Pivot the hand at the wrist until the palm faces down while moving down, about 0.8 s.","Upright, ending palm-down.","Distinctive movement (no action proposed).","Often confused with Palm Lower (class 17)."),
5:("Two-Finger Turn Right","S","rotate_right","Two joined fingers rotate from upright to pointing right.","Index and middle fingers together, upright; other fingers curled.","Rotate the two fingers from vertical to horizontal, pointing toward the right of the image, in about 0.7 s.","Fingers upright then sideways.","Rotation right (candidate).","Start pose varied between people; needs human review."),
6:("Two-Finger Turn Left","S","rotate_left","Two joined fingers rotate to point left.","Fingers curled or pinched, then index and middle together.","End with the two fingers pointing toward the left of the image, in about 0.6 s.","Fingers ending sideways.","Rotation left (candidate).","Start pose varied between people; needs human review."),
7:("Fist to Two Fingers","U","finger_open","A closed fist opens to two raised fingers.","Closed fist.","Raise index and middle fingers together in about 0.5 s.","Fist then two fingers up.","None yet.","Finger-only: the live movement gate cannot see it; low acceptance."),
8:("Two Fingers to Fist","U","finger_close","Two raised fingers close back toward a fist.","Index and middle fingers raised.","Curl the fingers back toward a fist in about 0.5 s.","Fingers up then curled.","None yet.","Finger-only; lowest acceptance in cross-validation."),
9:("Index Tap","A","tap","The raised index finger bends down and returns, like a tap.","Index finger raised, other fingers curled.","Bend the index finger down and back up once in about 0.9 s.","Hand steady, finger moves.","Select / confirm (candidate).","Finger-only: the live movement gate cannot see it."),
10:("Palm Beckon","I","beckon","A palm-up hand swings up and the fingers curl, like calling someone over.","Open palm facing up, roughly horizontal.","Swing the hand upward then curl the fingers, about 1.3 s.","Palm up, ending upright.","Call / attract attention (candidate).","Lower cross-validation recall than most classes."),
11:("Fist Burst Open","U","finger_open","A fist opens to spread fingers toward the camera.","Closed fist.","Open all fingers wide, palm to the camera, in about 0.5 s.","Palm toward camera.","None yet.","Easily mixed up with Palm Push (class 18); finger-only."),
12:("Wave","I","wave","The open hand waves from side to side.","Open hand raised, palm toward the camera.","Rock the hand left and right at the wrist several times, about 3 s.","Palm toward camera.","Greet (proposed).","Longer, periodic gesture; amplitude varies."),
13:("Index Point Hold","U","hold","An index finger is raised and held still.","Fist or relaxed hand.","Raise the index finger and keep it still for about 3 s.","Finger up.","None: overlaps the static 'one' gesture.","Held pose, not a movement."),
14:("V-Sign Hold","U","hold","Index and middle fingers are spread in a V and held still.","Relaxed hand.","Make a V and keep it still for about 3 s.","Fingers up.","None: overlaps the static 'peace' gesture.","Held pose; low acceptance."),
15:("Three-Finger Hold","U","hold","Three fingers are raised and held still.","Relaxed hand.","Raise index, middle and ring fingers and hold about 3 s.","Fingers up.","None: overlaps a static three-finger gesture.","Held pose, not a movement."),
16:("Palm-Up Rise","N","up","A hand held palm-up rises and tilts upward.","Palm up, held out in front.","Raise and tilt the hand upward in about 0.9 s.","Palm up.","Move up (candidate).","Direction is similar to Palm Raise (class 3)."),
17:("Palm Lower","N","down","A raised open hand lowers to flat, palm down.","Raised open hand.","Lower the hand until it is flat, palm down, in about 1 s.","Ends palm down.","Move down (candidate).","Confused with Palm Fold Down (class 4); 2 wrong acceptances in cross-validation."),
18:("Palm Push","U","push","An open palm is pushed toward the camera.","Open palm (some people start from a fist).","Push the open hand toward the camera in about 1.1 s.","Palm toward camera.","None yet.","Easily mixed up with Fist Burst Open (class 11)."),
19:("Palm Flip Up","S","flip","A low palm-up hand flips to an upright open hand.","Low hand, palm up.","Rotate the hand to upright while lifting it, about 0.7 s.","Palm up to upright.","Distinctive movement (no action proposed).",""),
20:("Two-Finger Wiggle A","U","wiggle","Two joined fingers oscillate repeatedly (variant A).","Index and middle together.","Move the two fingers back and forth for about 3 s.","Varies.","None yet.","Often confused with variant B (class 21); needs review."),
21:("Two-Finger Wiggle B","U","wiggle","Two joined fingers oscillate repeatedly (variant B).","Index and middle together.","Move the two fingers back and forth for about 3 s.","Varies.","None yet.","Often confused with variant A (class 20); needs review."),
22:("Two-Finger Fold","U","finger_close","Two raised fingers fold into a forward-pointing hand.","Two raised fingers (a fist for some people).","Fold the fingers forward toward the camera in about 0.9 s.","Toward camera.","None yet.","Start pose varied between people; needs review."),
23:("Open-Close Pulse","A","pulse","An open hand closes to a fist and reopens, about twice.","Open hand, fingers spread.","Close and open the hand about two times in about 1.1 s.","Palm toward camera.","Celebrate (proposed).","Finger-only: the live movement gate cannot see it."),
24:("Thumbs-Up Hold","U","hold","A thumbs-up held still.","Fist.","Raise the thumb and hold about 3 s.","Thumb up.","None: overlaps the static 'like' gesture.","Held pose, not a movement."),
25:("OK Sign Hold","U","hold","The OK sign (thumb and index ring) held still.","Relaxed hand.","Form the ring and hold about 3 s.","Palm toward camera.","None: overlaps the static 'ok' gesture.","Held pose, not a movement."),
26:("Thumb Swipe Right","N","sweep_right","A fist with the thumb out moves to the right.","Open hand closing to a fist.","Close the fist, thumb out, and move it toward the right of the image, about 1.1 s.","Thumb pointing right.","Move right (candidate).",""),
27:("Thumb Swipe Left","N","sweep_left","A fist with the thumb out moves to the left.","Open hand closing to a fist.","Close the fist, thumb out, and move it toward the left of the image, about 1.1 s.","Thumb pointing left.","Move left (candidate).","Lowest acceptance in cross-validation: often rejected."),
}

# Naming pass: every name says what the hand does or what the robot does, in plain words.
PHYS = {1:"Open-Palm Swipe (image right)",2:"Open-Palm Swipe (image left)",3:"Palm Lift",4:"Palm Fold Down",5:"Two-Finger Point Right",6:"Two-Finger Point Left",
 7:"Fist to Two Fingers",8:"Two Fingers to Fist",9:"Index Tap",10:"Palm Beckon",11:"Fist Opens Wide",12:"Hand Wave",13:"Index Up Hold",14:"V-Sign Hold",
 15:"Three-Finger Hold",16:"Palm-Up Rise",17:"Palm Lower",18:"Palm Push",19:"Palm Flip Upright",20:"Two-Finger Oscillation A",21:"Two-Finger Oscillation B",
 22:"Two-Finger Fold",23:"Open-Close Pulse",24:"Thumbs-Up Hold",25:"OK-Sign Hold",26:"Thumb-Out Swipe (image right)",27:"Thumb-Out Swipe (image left)"}
FUNC = {3:"Raise Arms (palm lift)",4:"Fold Palm Down",5:"Point Right (two fingers)",6:"Point Left (two fingers)",7:"Show Two Fingers",8:"Hide Two Fingers",
 10:"Come Closer (beckon)",11:"Spread Fingers",13:"Hold Index Up",14:"Hold V-Sign",15:"Hold Three Fingers",16:"Lift Palm Up",17:"Lower Arms (palm lower)",
 18:"Push Palm Forward",19:"Flip Palm Upright",20:"Shake Two Fingers (A)",21:"Shake Two Fingers (B)",22:"Fold Fingers Forward",24:"Hold Thumbs-Up",25:"Hold OK Sign",
 26:"Next (thumb swipe right)",27:"Previous (thumb swipe left)"}
for n, v in PHYS.items(): G[n] = (v,) + G[n][1:]
for n, v in FUNC.items(): F[n] = (v,) + F[n][1:]
ROBOT = {12: ("greet", "Proposed pilot: expressive, low consequence."), 23: ("celebrate", "Proposed pilot: expressive, low consequence.")}
out = []
for n, (name, c, motion, summary, start, move, orient, meaning, limit) in G.items():
    r = rel[f"class_{n:02d}"]; acc = float(r["share_accepted_at_threshold"]); wrong = int(r["accepted_wrong_count"])
    level = "low" if acc < 0.55 or wrong >= 3 else "moderate" if acc < 0.75 or wrong >= 1 else "good"
    fname, fcat, intent, action, fstate, note = F[n]
    if fcat == "experimental" and level != "low": level = "experimental"
    mirror = "Left and right are as the camera image shows them. The training recordings may be mirrored relative to your view, so check the clip; this is still to be verified." if motion in ("sweep_right","sweep_left","rotate_right","rotate_left") else ""
    limits = [l for l in (limit, mirror, "Finger-only gestures are not seen by the live wrist-movement gate." if motion in ("finger_open","finger_close","tap","pulse") and "Finger-only" not in limit else "") if l]
    out.append({"class_id": n, "label": f"class_{n:02d}", "name": name, "name_status": "provisional",
        "functional_name": fname, "functional_intent": intent, "category": fcat, "motion": motion, "summary": summary,
        "instructions": [f"Start: {start}", f"Move: {move}", "Finish clearly, then pause for a moment before trying again."],
        "starting_position": start, "movement": move, "orientation": orient, "robot_meaning": meaning,
        "robot": {"state": fstate, "action": None if fstate == "disabled" else action, "candidate_action": action if fstate == "disabled" else None, "note": note},
        "model": "dynamic_svm", "min_confidence": 0.647685, "demonstration_asset": f"/api/v1/dynamic/videos/{n}",
        "verification": "needs_review" if fcat == "experimental" else "provisional",
        "reliability": {"level": level, "cv_recall": float(r["top1_recall_cv"]), "cv_accepted_share": acc, "accepted_wrong": wrong},
        "limitations": limits,
        "evidence": f"docs/dynamic_gesture_catalogue.csv row class_{n:02d} (training recordings only)"})
doc = {"version": 2, "source": "Project-created provisional names. The DHG dataset publishes class numbers only; no official name is verified.",
       "threshold": 0.647685, "gestures": out}
(R/"configs/dynamic_gesture_catalogue.json").write_text(json.dumps(doc, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
print(len(out), "written")

# ---- specification sheet for presenting the gestures ----
CATN = {"navigation": "Navigation", "robot_movement": "Robot movement", "social": "Social interaction", "system": "System control", "experimental": "Experimental"}
STATE = {"proposed": "Proposed (not enabled)", "disabled": "No robot command enabled", "approved": "Approved"}
lines = ["# Gestro dynamic gesture specification sheet", "",
 "Generated from `configs/dynamic_gesture_catalogue.json`. Every name is a **project-defined, provisional** name that says what the hand does (or what the robot does); the DHG dataset publishes class numbers only. Descriptions come from training recordings and are not yet human-verified. Directions follow the camera image (left/right still to be verified against the clips).", ""]
for key in ("navigation", "robot_movement", "social", "experimental"):
    items = [g for g in out if g["category"] == key]
    lines += [f"## {CATN[key]}", "", "| Class | Gestro name | How to perform it | Robot meaning / command | Status | Recognition (cross-validation) |", "|---|---|---|---|---|---|"]
    for g in items:
        r = g["reliability"]
        meaning = g["robot_meaning"] if not g["robot"]["action"] else f"{g['robot_meaning']} (command: {g['robot']['action']})"
        lines.append(f"| {g['class_id']:02d} | **{g['functional_name']}** ({g['name']}) | {g['starting_position']} {g['movement']} | {meaning} | {STATE[g['robot']['state']]} | {r['level']}; {round(r['cv_accepted_share']*100)}% accepted, {r['accepted_wrong']} wrongly accepted |")
    lines.append("")
lines += ["## How to explain it", "", "- Class numbers come from the dataset and never change; names are ours.", "- A name either states the robot's response (e.g. *Greet (wave)*) or plainly states the hand action (e.g. *Hold OK Sign*).", "- Only a few gestures have a robot meaning because the robot has no arms and cannot slide sideways; the others stay experimental and are used to test the model.", ""]
(R/"docs/gesture_specification_sheet.md").write_text("\n".join(lines), encoding="utf-8")
