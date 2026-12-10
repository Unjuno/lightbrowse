# Japanese voice-command recording prompts

Record each of the 25 prompts once with each of two or more consenting Japanese speakers. The minimum is 50 positive command recordings for Japanese; more speakers or repetitions may be added without changing the frozen minimum. Use pseudonymous speaker IDs and retain raw clips locally. Reserve these recordings for evaluation. Preserve natural pacing and do not ask speakers to mimic syllable boundaries or voice synthesis. Record the intended fixture ID and reference text separately from the audio. Include some ordinary room noise and pauses, and document those conditions before scoring.

The outcomes below describe the intended action and should be bound to concrete fixture state before recording. The examples use test data. No live site account, password, or personal information is required.

| ID | Prompt | Expected observation |
| --- | --- | --- |
| jp01 | 地図のページを開いて | The named map page is open |
| jp02 | 博物館の開館時間を検索して | Search results show the query for museum hours |
| jp03 | YouTubeで手話のあいさつを検索して | YouTube results show the requested query |
| jp04 | 前のページに戻って | The previous entry from the initial history is current |
| jp05 | さっきの続きに進んで | The next entry from the initial history is current |
| jp06 | このページをもう一度読み込んで | The same page finishes a new load |
| jp07 | 読み込みを止めて | The ongoing request is cancelled before the delayed response |
| jp08 | タイトル欄に春の便りと入力して | The named title field contains the exact text |
| jp09 | メモ欄を来週の火曜日に変更して | The named notes field contains the replacement text |
| jp10 | 受け取り方法で店頭受取を選んで | The named select shows the requested option |
| jp11 | 入力欄の文字を全部選択して | The entire focused field value is selected |
| jp12 | 次の入力欄に移動して | The next eligible field has keyboard focus |
| jp13 | ページの一番下までスクロールして | The viewport reaches the bottom |
| jp14 | 一番上に戻して | The viewport returns to the top |
| jp15 | 右下の青い丸をクリックして | The designated visual target receives the click |
| jp16 | 時刻表というリンクを開いて | The timetable page is visibly loaded |
| jp17 | 動画を一時停止して | The selected video is paused |
| jp18 | 動画を再生して | The selected video's media clock advances |
| jp19 | 動画を10秒戻して | The selected video clock seeks back ten seconds or to zero |
| jp20 | 音量を35パーセントにして | The selected player volume is 0.35 |
| jp21 | 動画の音を消して | The selected player is muted |
| jp22 | いや、北館じゃなくて南館で検索して | The corrected query is used |
| jp23 | 設定ページを開いて、表示形式を一覧にして | The settings page is open and its select shows the requested option |
| jp24 | 編集欄までスクロールして、下書きに明日の予定と書いて | The editor contains the exact draft |
| jp25 | 住所欄に中央通りと入れて、テストフォームを送信して、受付完了と表示されたことを確認して | The expected value was submitted to the local fixture and a fresh confirmation is visible |

Run the recordings through the full listener, model and application path. Use fixture state for semantic success and compare ASR output with the reference for character error rate. Keep results per prompt and speaker, including failures and latency. Across both languages, add at least 100 separate human non-command recordings: at least 25 per language and per condition, across Japanese conversation, Japanese speech over ambient noise, English conversation, and English speech over ambient noise. The scorer reports each stratum separately. The release minimum is 100 positive human commands (50 per language) plus these separate 100 negative clips. A prompt card without a recorded utterance contributes zero observations; TTS is not eligible as human speech.
