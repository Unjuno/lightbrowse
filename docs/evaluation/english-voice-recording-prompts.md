# English voice-command recording prompts

Record each of the 25 prompts once with each of two or more consenting English speakers. The minimum is 50 positive command utterances for English; more speakers or repetitions may be added without changing the frozen minimum. Use pseudonymous speaker IDs and retain raw clips only in the local evaluation workspace, not in the repository. Reserve these recordings for the frozen evaluation. Preserve natural pacing and ordinary pronunciation; do not ask speakers to imitate synthesized speech. Record the intended fixture ID and reference text separately from audio. Document the recording conditions and consent basis before scoring.

Pair these cases with the Japanese prompt set in `japanese-voice-recording-prompts.md`. The equivalent task and fixture state must be used in both languages. Use only isolated local fixtures; no live accounts, passwords, personal information, or public submissions are needed.

| ID | Prompt | Expected observation |
| --- | --- | --- |
| en01 | Open the map page. | The named map page is open |
| en02 | Search for the museum's opening hours. | Search results show the query for museum hours |
| en03 | Search YouTube for sign language greetings. | YouTube results show the requested query |
| en04 | Go back to the previous page. | The previous entry from the initial history is current |
| en05 | Go forward to the page I was just on. | The next entry from the initial history is current |
| en06 | Reload this page. | The same page finishes a new load |
| en07 | Stop loading the page. | The ongoing request is cancelled before the delayed response |
| en08 | Enter Spring Letter in the title field. | The named title field contains the exact text |
| en09 | Change the notes field to next Tuesday. | The named notes field contains the replacement text |
| en10 | Choose Store pickup for delivery method. | The named select shows the requested option |
| en11 | Select all the text in this field. | The entire focused field value is selected |
| en12 | Move to the next input field. | The next eligible field has keyboard focus |
| en13 | Scroll to the bottom of the page. | The viewport reaches the bottom |
| en14 | Go back to the top. | The viewport returns to the top |
| en15 | Click the blue circle in the lower-right corner. | The designated visual target receives the click |
| en16 | Open the link called Timetable. | The timetable page is visibly loaded |
| en17 | Pause the video. | The selected video is paused |
| en18 | Play the video. | The selected video's media clock advances |
| en19 | Rewind the video by ten seconds. | The selected video clock seeks back ten seconds or to zero |
| en20 | Set the volume to 35 percent. | The selected player volume is 0.35 |
| en21 | Mute the video. | The selected player is muted |
| en22 | No, search for South Hall instead of North Hall. | The corrected query is used |
| en23 | Open Settings and change the display style to List. | The settings page is open and its select shows the requested option |
| en24 | Scroll to the editor and write Tomorrow's schedule as a draft. | The editor contains the exact draft |
| en25 | Enter Central Avenue in the address field, submit the test form, and check that it says Received. | The expected value was submitted to the local fixture and a fresh confirmation is visible |

Run every actual recording through the full listener, model, and application path. Judge semantic success from fixture state, not from the model's completion claim. Preserve failures and latency; a prompt card without a unique recorded human utterance contributes zero observations. Across both languages, add at least 100 separate human non-command recordings: at least 25 per language and per condition, across Japanese conversation, Japanese speech over ambient noise, English conversation, and English speech over ambient noise. The scorer reports each stratum separately. The release minimum is 100 positive human commands (50 per language) plus these separate 100 negative clips. Do not count TTS as human speech.
