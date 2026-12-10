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

The recorder presents one fixed prompt at a time, captures up to 12 seconds, and asks whether to keep the clip. Each positive prompt ID is also stored as `fixture_id`, a stable join key for the task-specific browser-state verifier. Preserve natural speech; do not coach speakers toward a known ASR transcript. The current prompts are fixed evaluation data, so do not tune the implementation against results from these speakers/prompts.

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

The collector and freezer are implemented. The freezer checks consent references, exact frozen positive prompt text, matching prompt/fixture IDs, audio/reference hashes, duplicate clips, path containment, and the full 200-record coverage before creating a new held-out manifest. It refuses to overwrite an existing frozen file and pins the SHA-256 of the fixture-contract catalog. The scorer requires each result row to match the manifest fixture ID and catalog hash, and independently checks the supplied observed-state evidence against the fixed contract. A model completion claim without matching evidence counts as a false completion and fails the gate. `scripts/run_voice_holdout.py` runs every frozen record: positive commands go through the production listener/ASR/D1/browser path using local fixture pages, while negative and unknown speech use the idle voice path. It verifies the manifest and every audio hash before starting, refuses outputs inside the repository or overwrites, and does not write transcripts or audio into results. This is a source-tree evaluation runner; it does not establish exact packaged-app privacy or microphone-device behavior.

```powershell
.\.venv\Scripts\python.exe scripts\freeze_voice_holdout.py `
  "$data\collection-manifest.json" `
  $data `
  "$data\held-out-manifest.json"
```

Freeze only the final, consented human collection after implementation tuning stops. Keep its manifest and audio outside Git, then run the positive set and score the sanitized output:

```powershell
.\.venv\Scripts\python.exe scripts\run_voice_holdout.py `
  "$data\held-out-manifest.json" `
  $data `
  "$data\positive-results.json"
.\.venv\Scripts\python.exe scripts\score_voice_holdout.py `
  "$data\held-out-manifest.json" `
  "$data\positive-results.json"
```

The 100 conversation/ambient-noise human negatives are included in this held-out manifest and scored with its positive tasks. `scripts/run_idle_audio_evaluation.py` remains available for separate public or development no-command corpora; keep those results distinct from this 200-record human acceptance set. Preserve the manifest and result SHA-256 values in the release status log, but keep records and full traces private. If the held-out result reveals a defect, preserve it as a failed acceptance run; tune using separate data and collect/freeze a genuinely new holdout before making another acceptance claim.
