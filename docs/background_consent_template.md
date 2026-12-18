# Background recording: protocol review and consent form template (DRAFT)

**Status.** A template for review. It is not legal advice and is not approved. Before any recording it needs the supervisor's and, if the university requires it, the ethics office's review and signature on the final text. No recording tool exists and no one has been recorded. Bracketed items [ ] are for you to fill in.

## A. Review of the earlier protocol (`docs/dynamic_background_data.md`) and changes proposed
| Point | Finding | Proposed change |
|---|---|---|
| Stored data | "Landmarks only" is right, but the capture pipeline sees camera frames while it runs | State that frames are processed in memory by the existing sandboxed pipeline and **never saved**; only landmark coordinates and timestamps are written |
| Review of examples | Marking an example `reviewed` needs a look at what the hand did | Review on a rendered landmark skeleton, not on video, so no image of a person exists |
| Adults and voluntariness | Not stated | Participants are 18 or older, volunteer, are not pressured, and can stop at any time |
| Withdrawal after training | Deleting data is easy; undoing a trained model is not | Decide and state: [options: (a) data are deleted and excluded from future training; models already trained are retrained when the thesis experiments are repeated; (b) data can only be withdrawn before [date]]. The form below uses (a); change it if you choose (b) |
| Quotas | Earlier text left them open | Decide with the supervisor before recording: participants [N], minutes per category [M]; not set here |
| Split | Whole participant to one subset | Keep. Recorded volunteers go to train or validation only (never to the sealed test) and the choice is recorded before recording |
| Key file | Pseudonym key must exist somewhere | Kept on one encrypted drive, outside the repository, deleted when the project ends |
| DHG participants | Their consent is the dataset's own (CC BY 4.0) | No change; nothing new is recorded about them |

## B. Consent form (template)
**Hand movement recording for a gesture-recognition project**

**Who is asking.** [Your name], student of [programme], [institution]. Supervisor: [name, contact]. Contact for questions: [email].

**Purpose.** To collect examples of ordinary hand movements and poses that are *not* control gestures, so that a hand-gesture recognition system for a virtual robot can learn not to react to them.

**What will happen.** You will sit in front of a camera for about [minutes] minutes and move your hand as you normally would: resting, reaching, scratching, typing, picking up objects, moving the hand into and out of view, and [other categories]. You will not be asked to do anything uncomfortable.

**What is stored.** A program reads the camera image and keeps only the positions of 21 points on your hand, with time stamps and a code name (for example `bg_p07`). **No video, photograph, sound, or image of your face is saved.** The camera image is processed in the computer's memory and discarded.

**Where and how long.** On the project computer only, [encrypted: yes/no]. Not uploaded to any website, repository, or cloud service. Kept until [date: e.g. end of the project/thesis assessment] and then deleted. Only [names/roles] can access it. The list linking your name to your code name is kept separately and deleted on the same date.

**Use.** For training and testing the recognition system and for describing the results in the thesis in summary form (counts, charts). Your coordinates will not be shown or published individually unless you tick the optional box below.

**Your rights.** Taking part is voluntary. You can stop at any time, and you can ask me to delete your data at any time by contacting [email], without giving a reason and without any consequence. If you ask, your data will be deleted and not used in any further training or analysis. [If option (a): Models already trained might have used your data; they will be retrained without it when the experiments are repeated.] You can ask what was recorded.

**Risks and benefits.** No known risk beyond ordinary computer use. No payment [or: [compensation]]. The benefit is a more reliable system.

**Please tick:**
- [ ] I am 18 or older and I have read this form and had my questions answered.
- [ ] I agree to the recording and storage described above.
- [ ] (optional) I agree that anonymised hand-coordinate plots from my recording may appear in the thesis.

Participant: code name [bg_pXX] (filled in by the researcher)  Signature: ______  Date: ______
Researcher: [name]  Signature: ______  Date: ______

## C. Consent record (kept outside the repository)
`consent_ref` (e.g. `C-007`) | pseudonym | date | scope ticked | assigned subset (train/validation) | withdrawn (date or blank). The manifest stores only `consent_ref` and the pseudonym, never a name.

## D. Open decisions for you
Number of volunteers and minutes per category; option (a) or (b) for withdrawal; retention date; encryption; whether the ethics office must approve; compensation; camera and room to use.
