# D1 Omni visual-coordinate smoke (2026-11-24)

## Fixture and method

`scripts/d1_visual_action_smoke.py` opens a local off-the-record Qt WebEngine page. The screenshot contains a yellow square drawn on a canvas at `(760..880, 60..180)`. The canvas has no accessible action target or DOM element for the square; the only DOM candidate is an unrelated Documentation link. D1 receives the screenshot, DOM summary, and observation-bound screen-coordinate choices. The fixture blocks external navigation. After the selected click, the loop re-observes the page and checks the declared title and visible-text contract.

## Stronger visual-grounding run

Goal: “Click the yellow square that is visible on the page and stop when it is selected.” The instruction does not say where the square is. D1 selected the top-right 3x3 grid coordinate `(833, 116)`, which landed inside the canvas square. The page changed to `Selection verified`; the independent fixture contract passed after one action. The run took **22.037 seconds**. The profile was off-the-record and external navigation was blocked.

This provides evidence that D1 used the screenshot to locate a DOM-invisible, off-center target: its location was not present in the DOM summary or the user goal, and the selected coordinate matched the visible object.

## Grid-size experiment and limits

Earlier centered-target runs succeeded with a 3x3 grid, but the location was already stated in the goal and was weak evidence for visual grounding. A 5x5 candidate experiment then produced four runs where D1 proposed `finish` and subsequently `ask_user`; the independent checker correctly refused to mark those as successful. The trials included prompt and fixture-state changes, so they do not isolate grid size as the cause. The application was returned to 3x3, which then succeeded on the off-center, no-location-hint case above.

The successful run is still one controlled fixture, not a general visual accuracy rate. The application currently offers only nine screenshot click points, so small targets may fall between them. The fixture uses a declared `ContractGoalVerifier`; the app's live independent verifier has a narrower set of contracts. More off-center targets, small controls, scrolling, zoom, and public pages remain untested. Release remains **NOT READY**.
