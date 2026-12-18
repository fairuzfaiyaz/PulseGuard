# PulseGuard - what is left to do

Tick each box when done. Owner = who in the group does it.

## A. Data round 2 (most important, 2-3 days)
- [ ] Fix ECG hum: charger unplugged, fresh gel pads, green right-leg pad on, short twisted leads, power bank only. ECG on the dashboard shows clear spikes.
- [ ] Fix the MPU6050 and MAX30102 together on one small board/strap on the hand.
- [ ] Re-sign consent with the new form (`docs/dataset_protocol.md`, section 7).
- [ ] Move pilot recordings to `ml/dataset/pilot_round1/` (keeps them, but out of training).
- [ ] Record 6-8 people, IDs `P01`-`P08`: Model 1 all 4 conditions x 2 (60 s each), Model 2 RESTED 2 min + NOT_RESTED 2 min.
- [ ] Every recording >= 15 windows; bad ones logged in `ml/dataset/discard_log.md`.
- [ ] Re-run the notebook, update `docs/results.md` and the README results table, push.

## B. Documentation for the course
- [ ] **Final report** (follow `docs/research_paper_outline.md`): abstract, introduction, related work (15 references, titles checked in `docs/references_check.md`), system design (`docs/system_architecture.md`), hardware + wiring (`docs/wiring_guide.md` + photos), firmware (FreeRTOS tasks), ML method (`docs/ml_pipeline.md`), results (`docs/results.md`), limitations, conclusion.
- [ ] **Proposal amendment** sent to the teacher (`docs/proposal_amendment.md`) and the reply kept.
- [ ] **Circuit diagram** (Fritzing, EasyEDA or draw.io) from the pin table in `docs/wiring_guide.md`, saved in `media/`.
- [ ] **Photos** of the hardware (top view, close-ups of sensors, the person wearing it) in `media/hardware_photos/`.
- [ ] **Bill of materials** with real prices you paid (table in the report).
- [ ] **Individual contribution table** (who did what) for the report.

## C. Presentation and demo
- [ ] **Slides** (10-12): problem, idea, block diagram, hardware photo, FreeRTOS tasks, ML pipeline, live demo, results with limits, what we learned, next steps.
- [ ] **Demo video** (2-3 min, screen + phone camera) in `media/demo/`, link in the README.
- [ ] **Rehearse** the 12-minute script in `START_TO_END_GUIDE.md` Part 7, twice, with timing.
- [ ] **Backup**: one good recording ready for REPLAY, phone hotspot configured, charged power bank, spare pads.
- [ ] **Teacher Q&A**: each member reads `START_TO_END_GUIDE.md` 7.4 and can answer at least 5 questions.

## D. Repository polish
- [ ] GitHub "About": description + topics.
- [ ] Add the demo video link and circuit diagram to the README.
- [ ] Tag the submitted version: `git tag v1.0-submission` then `git push --tags`.
