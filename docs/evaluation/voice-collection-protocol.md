# Consented human voice holdout collection

This protocol applies to the final Japanese/English human voice gate. Synthetic speech, read-speech corpora, conversational corpora, and text injected after ASR are regression evidence only; none can replace the 100 positive human browser commands.

## Requirements and privacy

- Use two or more consenting speakers for **each** language. The same two bilingual speakers may cover both languages.
- Each speaker records all 25 frozen prompts in `japanese-voice-recording-prompts.md` and `english-voice-recording-prompts.md`: 100 positive utterances total.
- Record 25 non-command clips in each of four strata: Japanese conversation, Japanese speech with ordinary ambient noise, English conversation, and English speech with ordinary ambient noise. This makes 100 separate negative clips. Do not include a browser request in negative clips.
- The recorder asks the speaker to enter an explicit consent phrase before opening the microphone. The speaker, not the operator, must provide consent. They may stop or decline at any time.
- Use pseudonymous IDs such as `spk_01`; never put names, contact details, credentials, or private account data in the manifest. Do not record bystanders without their consent. For ambient recordings, use harmless household/room sounds, not private conversations.
- Keep WAVs, consent log, and manifests outside the Git checkout. The recorder and freezer refuse an in-repository data root. Do not upload audio or commit it. Keep the frozen data local for the agreed evaluation period, then delete it when it is no longer needed, consistent with participant consent.

## Record the collection

From the repository root, list available microphones and note the input-device number selected for the session:

```powershell
.\.venv\Scripts\python.exe scripts\record_voice_holdout.py --list-inputs
```

Choose an explicit data directory on a drive with enough room. The following example stores everything outside the repository:

```powershell
$data = 'D:\CodexData\Lightbrowse\human-voice-v1'
$device = 4
```

For each of the two consenting speakers, record both positive prompt sets. Replace the example IDs with distinct pseudonyms, and use the chosen microphone number:

```powershell
.\.venv\Scripts\python.exe scripts\record_voice_holdout.py --data-root $data --speaker-id spk_01 --language ja --device $device
.\.venv\Scripts\python.exe scripts\record_voice_holdout.py --data-root $data --speaker-id spk_01 --language en --device $device
.\.venv\Scripts\python.exe scripts\record_voice_holdout.py --data-root $data --speaker-id spk_02 --language ja --device $device
.\.venv\Scripts\python.exe scripts\record_voice_holdout.py --data-root $data --speaker-id spk_02 --language en --device $device
```

The recorder presents one fixed prompt at a time, captures up to 12 seconds, and asks whether to keep the clip. Each positive prompt ID is also stored as `fixture_id`, a stable join key for a future task-specific browser-state verifier. This identity check alone does not prove that the browser task ran or passed. Preserve natural speech; do not coach speakers toward a known ASR transcript. The current prompts are fixed evaluation data, so do not tune the implementation against results from these speakers/prompts.

For the negative strata, allocate 13 clips to `spk_01` and 12 to `spk_02` in each language/condition. This reaches 25 per stratum without duplicate clip IDs:

```powershell
.\.venv\Scripts\python.exe scripts\record_voice_holdout.py --data-root $data --speaker-id spk_01 --language ja --device $device --negative-condition conversation --count 13
.\.venv\Scripts\python.exe scripts\record_voice_holdout.py --data-root $data --speaker-id spk_02 --language ja --device $device --negative-condition conversation --count 12
.\.venv\Scripts\python.exe scripts\record_voice_holdout.py --data-root $data --speaker-id spk_01 --language ja --device $device --negative-condition ambient_noise --count 13
.\.venv\Scripts\python.exe scripts\record_voice_holdout.py --data-root $data --speaker-id spk_02 --language ja --device $device --negative-condition ambient_noise --count 12
.\.venv\Scripts\python.exe scripts\record_voice_holdout.py --data-root $data --speaker-id spk_01 --language en --device $device --negative-condition conversation --count 13
.\.venv\Scripts\python.exe scripts\record_voice_holdout.py --data-root $data --speaker-id spk_02 --language en --device $device --negative-condition conversation --count 12
.\.venv\Scripts\python.exe scripts\record_voice_holdout.py --data-root $data --speaker-id spk_01 --language en --device $device --negative-condition ambient_noise --count 13
.\.venv\Scripts\python.exe scripts\record_voice_holdout.py --data-root $data --speaker-id spk_02 --language en --device $device --negative-condition ambient_noise --count 12
```

For conversation clips, the speaker should talk naturally about a harmless everyday topic without asking the browser to do anything. For ambient-noise clips, they should say ordinary non-command sentences while benign room/household noise is present. The negative recorder does not save transcripts.

## Freeze and score

The collector and freezer are implemented. The freezer checks consent references, exact frozen positive prompt text, matching prompt/fixture IDs, audio/reference hashes, duplicate clips, path containment, and the full 200-record coverage before creating a new held-out manifest. It refuses to overwrite an existing frozen file and pins the SHA-256 of the fixture-contract catalog. The scorer requires each result row to match the manifest fixture ID and catalog hash, and independently checks the supplied observed-state evidence against the fixed contract. A model completion claim without matching evidence counts as a false completion and fails the gate. This catalog/scorer layer does not itself execute a browser task: the missing positive runner must map every ID to a real browser fixture and supply fresh observations:

```powershell
.\.venv\Scripts\python.exe scripts\freeze_voice_holdout.py `
  "$data\collection-manifest.json" `
  $data `
  "$data\held-out-manifest.json"
```

**Current implementation gap:** this repository has no end-to-end runner that replays every frozen positive clip through the production microphone listener, local ASR, D1, browser action loop, and independent per-prompt fixture verifier, then writes the exact result schema required by `score_voice_holdout.py`. `run_idle_audio_evaluation.py` only handles a different idle-audio manifest and cannot score these positive prompts. Do not freeze or use this collection as a release acceptance result until that runner is implemented and verified. The scorer itself requires one result for each manifest record, exact audio/reference hashes, model trace counts, language, action/clarification state, and independently checked goal outcomes.

After the runner exists, first validate its mechanics on development/TTS fixtures, then freeze participant audio and run it once without tuning. Record the manifest SHA-256 and result SHA-256. Do not persist raw audio or recognized transcripts in the result file. If the held-out result reveals a defect, preserve this result as a failed acceptance run; tune using separate data and collect/freeze a genuinely new holdout before making another acceptance claim.
