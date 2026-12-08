"""Bilingual prompt text for the continuous-microphone intent gate."""

from __future__ import annotations

from collections.abc import Sequence


def build_voice_intent_prompt(
    input_language: str | None,
    alternatives: Sequence[str],
) -> tuple[dict[str, str], str]:
    """Return the fixed intent choices and instructions for a voice request."""
    choices = {
        "browser_request": "CLEAR COMMAND: the utterance asks the browser to do something. Examples: 'Search YouTube for cats', 'find a video about birds', 'open Python downloads', 'pause the video', 'rewind ten seconds', 'lower the video volume', 'scroll to the end', 'Type cat video into a Search box'.",
        "not_browser_request": "NO COMMAND: a greeting, acknowledgement, question to the assistant, commentary, or statement that does not ask the browser to act.",
        "unclear": "INCOMPLETE COMMAND: the speaker is trying to control the browser, but the requested action or its target is missing or ambiguous.",
    }
    instructions = (
        "Classify the original utterance for a continuously listening voice-controlled browser. "
        "The ASR transcript in state.asr_transcript is the words recognized from the attached audio; "
        "original_utterance is the same text for convenience. Use both the audio and transcript. "
        "Select exactly one category. A clear imperative browser command is browser_request even if phrased politely, "
        "and even when the user says only 'search for X' without naming YouTube or a browser. "
        "For example, 'Search YouTube for cat videos' is browser_request, not unclear. "
        "Greetings, acknowledgements, questions to the assistant, commentary, and statements without a browser command "
        "are not_browser_request and should be silently ignored. "
        "Use unclear only for an attempted but incomplete browser command, such as 'open that one' when no item is identifiable. "
        "Judge whether the utterance requests browser action, not whether the target is currently visible or the action can be completed immediately. "
        "An explicit action and intended object make it a browser_request even when the page must first be found or opened; "
        "the action planner can decide the next step or ask about genuinely missing details. "
        "Do not infer a request from the current webpage or topic keywords. "
        "The speaker does not need to mention a browser or website: a clear imperative goal such as "
        "finding a video, playing media, opening a page, searching for a topic, or entering text "
        "is a browser request. For example, 'Type cat video into the Search box' is browser_request, not unclear. "
        "Direct commands to pause, resume, stop, seek, mute, or change the volume of visible media are also browser requests; "
        "for example, 'Pause the video' and 'Rewind ten seconds' are clear commands, not conversation. "
        "In Japanese, phrases like 「動画を再生して」, 「この話題を調べて」, "
        "and 「前のページに戻って」 are clear requests even without mentioning a browser. "
        "Filling a field, selecting an option, selecting or replacing text, pressing a key, and scrolling to a named part "
        "of a page are also explicit browser requests; for example, 'Set the sample carrier to Blue insulated case', "
        "'Select all text in the current field', 'Press Enter to continue', and 'Reach the end of the planting journal'. "
        "In Japanese, 「検索ボックスに猫の動画と入力して」 is a clear request to enter the exact value 「猫の動画」 in a search field. "
        "Use the original spoken audio "
        "as the source of truth; the machine translation is only a possibly inaccurate aid. "
        "Machine translation may mistranslate short Japanese action verbs; do not reject an "
        "otherwise clear request because its translation sounds awkward."
    )
    if input_language == "ja":
        choices = {
            "browser_request": "明確なブラウザー操作の依頼。例:「YouTubeで猫の動画を検索して」「動画を再生して」「動画を一時停止して」「10秒戻して」「音量を下げて」「検索欄に猫の動画と入力して」「下までスクロールして」。",
            "not_browser_request": "ブラウザー操作の依頼ではない。挨拶、相づち、アシスタントへの質問、雑談、操作を求めていない説明。",
            "unclear": "ブラウザーを操作する意図はあるが、対象や操作が不足または曖昧。例:対象が分からない「それを開いて」。",
        }
        instructions = (
            "常時待機する音声操作ブラウザーのため、元の発話を次の3種類のどれか1つに分類してください。"
            "state.asr_transcriptは音声認識の文字起こし、original_utteranceは同じ発話のテキストです。"
            "添付音声と文字起こしの両方を使い、発話者がブラウザーに操作を求めたかを判定してください。"
            "明確な操作と対象があればbrowser_requestです。丁寧な言い方や短い命令でも依頼として扱います。"
            "ブラウザーやサイトの名前を言う必要はありません。例えば「YouTubeで猫の動画を検索して」や"
            "「検索ボックスに猫の動画と入力して」は明確なブラウザー操作の依頼です。"
            "「ダウンロードのページを開いて」「前のページに戻って」のような短いページ移動の依頼もbrowser_requestです。"
            "ページ内の入力、選択、テキスト置換、キー入力、スクロールもブラウザー操作です。"
            "表示中の動画や音声の再生、一時停止、停止、シーク、ミュート、音量変更も明確な操作依頼です。"
            "例えば「動画を一時停止して」「動画を10秒戻して」「音量を下げて」はbrowser_requestです。"
            "対象ページをまだ開いていないことや対象が現在画面に見えないことを理由にunclearにしないでください。"
            "挨拶、相づち、アシスタントへの質問、雑談、操作を求めていない説明はnot_browser_requestです。"
            "操作の依頼だが対象や必要な詳細が特定できない場合だけunclearにしてください。"
            "現在のページや話題だけから操作依頼を推測しないでください。添付された元音声を優先し、"
            "機械翻訳が不自然でも、明確な日本語の依頼を拒否しないでください。"
        )
    if alternatives:
        alternatives_text = " | ".join(alternatives[:2])
        instructions += (
            " 独立した音声認識器による別候補がstate.asr_alternative_transcriptsにあります。"
            "文字起こし同士で一致するかではなく、元音声と発話の意味から操作対象を判断してください。"
            "候補が異なる内容語を示す場合、どちらも自動的に正しいと扱わず、音声で区別できなければunclearです。"
            f" 別候補: {alternatives_text}。"
        )
    return choices, instructions


def build_transcript_fidelity_prompt(
    input_language: str | None,
    alternatives: Sequence[str],
) -> tuple[str, dict[str, str]]:
    """Return the audio-vs-ASR fidelity question's instructions and choices."""
    if input_language == "ja":
        instructions = (
            "元の日本語音声と文字起こしを比べてください。文字起こしが、話された依頼の意味と具体的な入力値を保っていればmatchesです。"
            "かな・漢字の表記差や句読点、フィラーの省略は、発音された語と値が同じなら不一致ではありません。"
            "発話された内容語や値が変わった、足りない、または追加された場合はmismatchです。音声が聞き取れない場合はuncertainです。"
        )
        choices = {
            "matches": "音声と文字起こしが同じ依頼と具体的な値を表している。",
            "mismatch": "音声と文字起こしで内容語または具体的な値が異なるか欠けている。",
            "uncertain": "音声が不明瞭で比較できない。",
        }
    else:
        instructions = (
            "Compare only the transcript's meaning and exact values with the original microphone audio. Do not judge whether the request is actionable; "
            "a separate check decides that. For example, if the audio says 'Search YouTube for cats' and the transcript says the same words, choose matches. "
            "Do not require punctuation, capitalization, command verbs, or filler words to match exactly; ASR may omit an action word while preserving "
            "the spoken request. Choose mismatch only when the audio clearly changes, adds, or omits a meaningful topic or exact value. "
            "Choose uncertain only when the audio is unclear or the key value cannot be checked."
        )
        choices = {
            "matches": "The transcript faithfully preserves the spoken request and all relevant exact values.",
            "mismatch": "The transcript changes or omits a relevant spoken word or value.",
            "uncertain": "The speech or transcript comparison is unclear.",
        }
    if alternatives:
        alternatives_text = " | ".join(alternatives[:2])
        instructions += (
            " Independent ASR alternative transcript(s): " + alternatives_text + ". "
            "Compare the primary transcript and each alternative with the attached original audio. "
            "If a content word or exact query is changed, do not mark the primary as matches merely because it sounds similar; "
            "for Japanese homophones, use the surrounding phrase to identify the most natural spoken meaning; "
            "choose uncertain when the audio and context cannot resolve it."
        )
    return instructions, choices
