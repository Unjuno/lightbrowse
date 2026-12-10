"""Parse explicit user goals into language-level facts and postconditions.

This module extracts literal destinations, queries, field values, media intent,
and navigation details. It does not choose or execute browser actions.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, parse_qsl, urlsplit

__all__ = [
    "SEARCH_HOSTS",
    "SEARCH_RESULT_HOSTS",
    "explicit_history_step",
    "explicit_media_volume",
    "explicit_scroll_direction",
    "explicit_search_query",
    "explicit_search_site",
    "explicit_url",
    "form_value_postconditions",
    "is_form_entry_only_goal",
    "is_select_all_request",
    "matches_destination",
    "named_open_target",
    "needs_form_values",
    "needs_playback_sample",
    "normalized_target_terms",
    "requests_media_discovery",
    "text_entry_postcondition",
    "with_approved_search_query",
    "_history_step",
]

_URL = re.compile(r"https?://[^\s<>\"'「」『』]+", re.IGNORECASE)

_SPOKEN_DOT = re.compile(r"\s*\b(?:dot)\b\s*|\s*ドット\s*", re.IGNORECASE)

_SPOKEN_SLASH = re.compile(
    r"\s*\b(?:forward\s+slash|slash)\b\s*|\s*スラッシュ\s*", re.IGNORECASE
)

_URL_DOMAIN_PATH = re.compile(
    r"(?<![\w@])(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}"
    r"(?:/[a-z0-9][a-z0-9._~!$&'()*+,;=:@%-]*)*",
    re.IGNORECASE,
)

_SPOKEN_URL_ACTION = re.compile(
    r"\b(?:go\s+to|open|navigate\s+to|visit)\b|"
    r"(?:を|へ|に)?(?:開いて|開く|移動して|アクセスして|表示して)",
    re.IGNORECASE,
)

_SPOKEN_URL_NEGATION = re.compile(
    r"\b(?:do\s+not|don't|never)\b|しないで|しなくていい|するな|ないで",
    re.IGNORECASE,
)

_EN_SEARCH = re.compile(
    r"^\s*(?:please\s+)?(?:search|look\s+up)\s+(?:for\s+)?(.+?)"
    r"(?:\s+on\s+(?:youtube|google|wikipedia|the\s+web))?\s*$",
    re.IGNORECASE,
)

_EN_SEARCH_PROVIDER = re.compile(
    r"^\s*(?:please\s+)?(?:search|look\s+up)\s+(?:(?:on|in)\s+)?"
    r"(youtube|google|wikipedia)\s+(?:for\s+)?(.+?)"
    r"(?:\s+and\s+(?:open\s+(?:that(?:\s+page)?|it|the\s+page)|"
    r"play\s+(?:it|the\s+video|a\s+matching\s+video)))?\s*$",
    re.IGNORECASE,
)

_EN_SEARCH_FIELD_ENTRY = re.compile(
    r"(?:please\s+)?(?:search|look\s+up)\s+for\s+(.+?)\s+in\s+(?:the\s+)?"
    r"(?:search\s+(?:box|field|bar)|searchbox)\s*[.!?]?\s*$",
    re.IGNORECASE,
)

_EN_FIND_PAGE = re.compile(
    r"^(?:please\s+)?find\s+(?:and\s+open\s+)?(.+?)(?:\s+(?:online|on\s+the\s+web))?[.!?]*$",
    re.IGNORECASE,
)

_EN_MEDIA_FIND = re.compile(
    r"^(?:please\s+)?(?:find|look\s+for)\s+.+?\b(?:video|clip|song|track|audio|music)\b"
    r".{0,60}?\b(?:related\s+to|about|featuring|of)\s+['\"“](.+?)['\"”]"
    r"(?:\s*,?\s*(?:open|play|start)\b.*?)?[.!?]*$",
    re.IGNORECASE,
)

_JA_SEARCH = re.compile(r"(.+?)を(?:ウェブ)?検索(?:して(?:ください|下さい)?|する|ください)?[。.!！]?\s*$")

_JA_SEARCH_SITE = re.compile(
    r"^\s*(YouTube|ユーチューブ|ゆーちゅーぶ|Google|グーグル|Wikipedia|ウィキペディア)"
    r"\s*(?:の検索\s*で|で)",
    re.IGNORECASE,
)

_JA_SEARCH_SITE_CANONICAL = {
    "youtube": "youtube",
    "ユーチューブ": "youtube",
    "ゆーちゅーぶ": "youtube",
    "google": "google",
    "グーグル": "google",
    "wikipedia": "wikipedia",
    "ウィキペディア": "wikipedia",
}

_EN_SEARCH_SITE = re.compile(r"\bon\s+(youtube|google|wikipedia)[.!]?\s*$", re.IGNORECASE)

SEARCH_HOSTS = {
    "youtube": "www.youtube.com",
    "google": "www.google.com",
    "wikipedia": "ja.wikipedia.org",
}

SEARCH_RESULT_HOSTS = frozenset({
    "google.com", "www.google.com", "bing.com", "www.bing.com",
    "duckduckgo.com", "www.duckduckgo.com", "html.duckduckgo.com",
    "search.yahoo.com", "www.youtube.com", "en.wikipedia.org", "ja.wikipedia.org",
})

_EN_TITLED_LINK_OPEN = re.compile(
    r"\b(?:please\s+)?(?:open|click|follow)\s+(?:the\s+)?"
    r"(?:[A-Za-z][\w.-]*\s+)*(?:link|entry|item)\s+titled\s+"
    r"(?:['\"\u201c](?P<quoted_target>.+?)['\"\u201d]|(?P<plain_target>[^.!?]+?))[.!]?\s*$",
    re.IGNORECASE,
)

_EN_OPEN = re.compile(
    r"(?:open|visit|go\s+to|navigate\s+to)\s+(?:the\s+)?(?P<target>.+?)"
    r"(?:\s+(?:page|website|site))?"
    r"(?:\s+(?:on|at)\s+(?:the\s+)?(?:official\s+)?[\w.-]+(?:\s+(?:website|site))?)?[.!]?\s*$",
    re.IGNORECASE,
)

_JA_OPEN = re.compile(r"(.+?)(?:のページ|ページ)?(?:を開いて|に移動して|へ移動して|を表示して)(?:ください|下さい)?[。.!！]?\s*$")

_OPEN_STOPWORDS = {
    "the", "a", "an", "page", "website", "site", "official", "の", "ページ",
    "field", "box", "input", "area", "欄", "公式", "サイト", "から",
}

_TARGET_SYNONYMS = {
    "パイソン": "python",
    "ダウンロード": "download",
    "動画": "video",
    "記事": "article",
    "コミュニティ": "community",
    "検索": "search",
    "ドキュメント": "documentation",
    "検索欄": "search",
    "検索ボックス": "search",
    "検索フィールド": "search",
    "query": "search",
    "メッセージ欄": "message",
    "テキスト欄": "text",
}

_EN_TEXT_ENTRY = re.compile(
    r"(?:type|enter|fill|write)\s+[\"'“](.+?)[\"'”]\s+(?:into|in)\s+(?:the\s+)?(.+?)(?:[.!?]|$)",
    re.IGNORECASE,
)

_EN_PUT_TEXT_ENTRY = re.compile(
    r"\bput\s+[\"'“](.+?)[\"'”]\s+in\s+(?:the\s+)?"
    r"(.+?\b(?:search\s+(?:query\s+)?field|search\s+box|search\s+field|"
    r"text\s+box|text\s+field|message\s+box|message\s+field|input\s+box|"
    r"input\s+field|editor|textbox|field|box|input))\b",
    re.IGNORECASE,
)

_EN_UNQUOTED_PUT_TEXT_ENTRY = re.compile(
    r"(?:please\s+)?(?:put|type|enter|write)\s+(.+?)\s+(?:in|into)\s+(?:the\s+)?"
    r"((?:search\s+(?:query\s+)?(?:box|field|bar)|text\s+(?:box|field)|"
    r"message\s+(?:box|field)|input\s+(?:box|field)|editor|textbox))"
    r"\s*[.!?]?\s*$",
    re.IGNORECASE,
)

_EN_FILL_FIELD_WITH_TEXT = re.compile(
    r"(?:please\s+)?fill\s+(?:in\s+)?(?:the\s+)?"
    r"((?:search\s+(?:query\s+)?(?:box|field|bar)|text\s+(?:box|field)|"
    r"message\s+(?:box|field)|input\s+(?:box|field)|editor|textbox))"
    r"\s+with\s+(.+?)[.!?]?\s*$",
    re.IGNORECASE,
)

_EN_TEXT_AS_FIELD = re.compile(
    r"\b(?:type|enter|fill|write)\s+['\"“](?P<value>.+?)['\"”]\s+as\s+(?:the\s+)?"
    r"(?P<target>[A-Za-z][A-Za-z0-9 _-]{0,60}?)(?=\s*(?:[.!?]|$))",
    re.IGNORECASE,
)

_EN_UNQUOTED_TEXT_AS_FIELD = re.compile(
    r"\b(?:type|enter|fill|write)\s+(.+?)\s+as\s+(?:the\s+)?"
    r"((?:search\s+(?:query(?:\s+(?:box|field))?|box|field|bar)|text\s+(?:box|field)|"
    r"message\s+(?:box|field)|input\s+(?:box|field)|editor|textbox))"
    r"\s*[.!?]?\s*$",
    re.IGNORECASE,
)

_EN_SET_QUOTED_FIELD = re.compile(
    r"\b(?:set|and)\s+(?:the\s+)?(?P<target>[A-Za-z][A-Za-z0-9 _-]*?)\s+to\s+"
    r"[\"'“](?P<value>.+?)[\"'”](?=\s+and\s+|\s*[.!?]|$)",
    re.IGNORECASE,
)

_EN_SET_UNQUOTED_FIELD = re.compile(
    r"\b(?:set|and)\s+(?:the\s+)?(?P<target>[A-Za-z][A-Za-z0-9 _-]*?)\s+to\s+"
    r"(?P<value>[A-Za-z0-9][A-Za-z0-9 _-]*?)(?=\s+and\s+|\s+leave\b|[.!?]|$)",
    re.IGNORECASE,
)

_EN_REPLACE_FIELD = re.compile(
    r"\breplace\s+(?:the\s+)?(?P<target>[A-Za-z][A-Za-z0-9 _-]*?)\s+with\s+"
    r"[\"'“](?P<value>.+?)[\"'”](?=\s+and\s+|\s*[.!?]|$)",
    re.IGNORECASE,
)

_EN_FILL_NAMED_FIELD_WITH_TEXT = re.compile(
    r"\bfill\s+(?:in\s+)?(?:the\s+)?(?P<target>[A-Za-z][A-Za-z0-9 _-]{0,60}?)\s+"
    r"(?:field|box|input)\s+with\s+[\"'\u201c](?P<value>.+?)[\"'\u201d](?=\s*[.!?]|$)",
    re.IGNORECASE,
)

_EN_QUOTED_OPTION_SELECT = re.compile(
    r"\b(?:choose|select|pick|set)\s+['\"“].+?['\"”]\s+(?:in|for|as)\s+(?:the\s+)?"
    r"[A-Za-z][^.!?]{0,80}\b(?:field|choice|option|category|region|color|preference|"
    r"theme|zone|type|mode|method|setting|selector|dropdown)\b",
    re.IGNORECASE,
)

_EN_UNQUOTED_TEXT_ENTRY = re.compile(
    r"(?:please\s+)?(?:type|enter|fill|write)[,\s]+(.+?)[,\s]+(?:into|in)\s+(?:the\s+)?"
    r"(.+?\b(?:search\s+box|search\s+field|text\s+box|text\s+field|message\s+box|"
    r"message\s+field|input\s+box|input\s+field|editor|textbox|field|box|input))"
    r"\s*[.!?]?\s*$",
    re.IGNORECASE,
)

_JA_TEXT_ENTRY = re.compile(r"[「『\"](.+?)[」』\"]を(.+?)(?:に入力|に記入|に書き込んで)")

_JA_FIELD_VALUE = re.compile(r"(.+?)(?:に|へ)[「『\"](.+?)[」』\"]を(?:入力|記入)(?:して|してください)?")

_JA_UNQUOTED_VALUE_FIELD_ENTRY = re.compile(
    r"^([^。！？!?、]+?)を([^。！？!?、]+?(?:欄|ボックス|フィールド|エディター|エリア))"
    r"(?:に|へ)(?:入力|記入|書き込んで?|記載)(?:して(?:ください|下さい|おいて|おく|ね)?|ください|下さい)?"
    r"[。.!！]?\s*$"
)

_JA_DICTATED_FIELD_VALUE = re.compile(
    r"^((?:[^。!?、]+)?(?:欄|ボックス|フィールド|エディター|エリア))\s*(?:に|へ)\s*([^。!?、]+?)\s*(?:と|を)?\s*(?:入力|記入)"
    r"(?:して(?:ください|下さい|おいて|おく|ね)?|する)?[。.!！]?\s*$"
)

_JA_SELECT_OPTION = re.compile(
    r"[「『]([^」』]+)[」』]を([^。！？]+?)(?:で|から|として)選(?:択して|んで)(?:ください)?[。.!！]?"
)

_JA_UNQUOTED_SELECT_OPTION = re.compile(
    r"^(.+?(?:欄|方法|形式|場所|項目|設定|種類|色|地域|モード|方式|区分|タイプ))"
    r"(?:で|から)(.+?)(?:を)?選(?:択して|んで)(?:ください|下さい)?[。.!！]?\s*$"
)

_SUBMISSION_INTENT = re.compile(
    r"\b(?:submit|send|post|publish|save)\b|(?:送信|投稿|公開|保存)(?:し|して|する|してください|して下さい)?",
    re.IGNORECASE,
)

_EN_SUBMISSION_CONFIRMATION = re.compile(
    r'\b(?:confirm|verify|check)\s+(?:that\s+)?["“](.+?)["”]',
    re.IGNORECASE,
)

_JA_SUBMISSION_CONFIRMATION = re.compile(
    r'(?:確認(?:して|し|を)?)[\s:：]*[「『"]([^「『」』"]+)[」』"]'
    r'|[「『"]([^「『」』"]+)[」』"](?:が表示(?:された)?(?:ことを)?|を)?確認'
)

_MEDIA_GOALS = (
    (re.compile(r"一時停止|止めて|停止して|\bpause\b|\bstop\s+(?:the\s+)?(?:video|audio|playback)\b", re.I), "paused", True),
    (re.compile(r"再生して|再開して|\bplay\b|\bresume\b|\bstart\s+playback\b|(?:曲|音楽).{0,8}(?:かけて|流して)|(?:かけて|流して).{0,8}(?:曲|音楽)", re.I), "paused", False),
    (re.compile(r"ミュート|消音|音を消して|\bmute\b", re.I), "muted", True),
    (re.compile(r"ミュート解除|音を出して|\bunmute\b", re.I), "muted", False),
)

_MEDIA_DISCOVERY = re.compile(
    r"動画|映像|音声|音楽|曲|歌|ミュージック|music|song|video|audio|track|clip",
    re.IGNORECASE,
)

_NEGATED_MEDIA = re.compile(
    r"(?:\b(?:do\s+not|don't|never|not)\b|しないで|しなくていい|するな|ないで)",
    re.IGNORECASE,
)

_MEDIA_VOLUME = re.compile(
    r"(?:音量(?:を|は)?|\bvolume\b(?:\s+to)?)\s*([0-9０-９]{1,3})\s*(?:[%％]|パーセント|percent\b)",
    re.I,
)

_SEEK_BACK = re.compile(r"(?:動画|映像|音声|再生位置)?(?:を)?\s*(?:10|１０)\s*秒(?:だけ)?(?:戻して|巻き戻して)(?:ください)?[。.!！]?$")

_SEEK_FORWARD = re.compile(r"(?:動画|映像|音声|再生位置)?(?:を)?\s*(?:10|１０)\s*秒(?:だけ)?(?:進めて|早送りして)(?:ください)?[。.!！]?$")

def explicit_media_volume(goal: str) -> int | None:
    match = _MEDIA_VOLUME.search(goal)
    if not match or _NEGATED_MEDIA.search(goal):
        return None
    percent = int(match.group(1))
    return percent if percent <= 100 else None

_SCROLL_BOTTOM = re.compile(
    r"(?:(?:go|move)\s+all\s+the\s+way\s+down\s+to\s+(?:the\s+)?(?:very\s+)?(?:bottom|end)|"
    r"scroll\s+all\s+the\s+way\s+down(?:\s+to\s+(?:the\s+)?(?:very\s+)?(?:bottom|end))?|"
    r"scroll\s+down\s+to\s+(?:the\s+)?(?:very\s+)?(?:bottom|end)|"
    r"scroll\s+(?:all\s+the\s+way\s+)?(?:to\s+)?(?:the\s+)?bottom|"
    r"(?:reach|go|move|scroll)\s+(?:all\s+the\s+way\s+)?(?:to\s+)?(?:the\s+)?(?:very\s+)?(?:bottom|end)"
    r"(?:\s+of\s+(?:the\s+)?(?:page|document|report|log|plan|guide|list|article))?|"
    r"bottom\s+of\s+(?:the\s+)?page|"
    r"一番下までスクロール|最下部までスクロール|ページの一番下(?:まで|に)|"
    r"一番下(?:まで|に)(?:移動|表示)|(?:最後|末尾|最終行)まで(?:スクロール|移動|進んで))",
    re.IGNORECASE,
)

_SCROLL_TOP = re.compile(
    r"(?:scroll\s+(?:all\s+the\s+way\s+)?(?:to\s+)?(?:the\s+)?top|"
    r"(?:return|go|move|scroll)\s+(?:all\s+the\s+way\s+)?(?:back\s+)?(?:to\s+)?(?:the\s+)?(?:very\s+)?beginning"
    r"(?:\s+of\s+(?:the\s+)?(?:page|document|report|log|plan|guide|list|article))?|"
    r"top\s+of\s+(?:the\s+)?page|"
    r"一番上までスクロール|最上部までスクロール|ページの一番上(?:まで|に)|"
    r"一番上(?:まで|に)(?:移動|表示)|先頭まで(?:スクロール|移動|戻って))",
    re.IGNORECASE,
)

_NEGATED_SCROLL = re.compile(
    r"(?:\b(?:do\s+not|don't|never|not)\b|しないで|しなくていい|するな|ないで)",
    re.IGNORECASE,
)

def explicit_scroll_direction(goal: str) -> str | None:
    """Return an unambiguous page-edge target, without turning negation into a command."""
    for direction, pattern in (("bottom", _SCROLL_BOTTOM), ("top", _SCROLL_TOP)):
        match = pattern.search(goal)
        if not match:
            continue
        nearby = goal[max(0, match.start() - 20):match.end() + 16]
        if _NEGATED_SCROLL.search(nearby):
            return None
        return direction
    return None

def _clean_url(value: str) -> str:
    return value.rstrip("。、,.!?！？;:)")

def explicit_url(goal: str) -> str | None:
    matches = _URL.findall(goal)
    if len(matches) == 1:
        url = _clean_url(matches[0])
    elif not matches:
        # Spoken URLs often arrive from ASR as "python.org slash downloads"
        # or "python dot org slash downloads". Normalize only when an explicit
        # URL marker and a navigation verb are present; this does not choose the
        # action or infer a destination from ordinary named-page requests.
        if not (_SPOKEN_DOT.search(goal) or _SPOKEN_SLASH.search(goal)):
            return None
        if not _SPOKEN_URL_ACTION.search(goal) or _SPOKEN_URL_NEGATION.search(goal):
            return None
        normalized = _SPOKEN_DOT.sub(".", goal)
        normalized = _SPOKEN_SLASH.sub("/", normalized)
        spoken_matches = _URL_DOMAIN_PATH.findall(normalized)
        if len(spoken_matches) != 1:
            return None
        url = "https://" + _clean_url(spoken_matches[0])
    else:
        return None
    try:
        return url if urlsplit(url).hostname else None
    except ValueError:
        return None

def needs_playback_sample(goal: str) -> bool:
    return _MEDIA_GOALS[1][0].search(_URL.sub("", goal)) is not None and not _NEGATED_MEDIA.search(goal)

def requests_media_discovery(goal: str) -> bool:
    """Whether a request concerns finding playable media, for candidate enumeration only."""
    return _MEDIA_DISCOVERY.search(_URL.sub("", goal)) is not None

def matches_destination(actual_url: str, destination: str) -> bool:
    expected = urlsplit(destination)
    actual = urlsplit(actual_url)
    query_matches = not expected.query or actual.query == expected.query
    if not query_matches and expected.hostname == SEARCH_HOSTS["youtube"] and expected.path == "/watch":
        requested = parse_qsl(expected.query, keep_blank_values=True)
        if not any(key == "themeRefresh" for key, _ in requested):
            observed = parse_qsl(actual.query, keep_blank_values=True)
            query_matches = requested == [(key, value) for key, value in observed if key != "themeRefresh"]
    return (
        actual.scheme.casefold() == expected.scheme.casefold()
        and actual.netloc.casefold() == expected.netloc.casefold()
        and (actual.path.rstrip("/") or "/") == (expected.path.rstrip("/") or "/")
        and query_matches
        and (not expected.fragment or actual.fragment == expected.fragment)
    )

def explicit_search_query(goal: str) -> str | None:
    text = goal.strip().rstrip(".!")
    provider_match = _EN_SEARCH_PROVIDER.search(text)
    match = provider_match or (
        _JA_SEARCH.search(text)
        or _EN_SEARCH_FIELD_ENTRY.search(text)
        or _EN_SEARCH.search(text)
        or _EN_MEDIA_FIND.search(text)
        or _EN_FIND_PAGE.search(text)
    )
    if not match:
        return None
    query = match.group(2 if provider_match else 1).strip().strip("\"'「」『』")
    query = _JA_SEARCH_SITE.sub("", query).strip()
    return query.strip("\"'「」『』") or None

def explicit_search_site(goal: str) -> str | None:
    text = goal.strip()
    provider_match = _EN_SEARCH_PROVIDER.search(text)
    if provider_match:
        return provider_match.group(1).casefold()
    if _EN_MEDIA_FIND.search(text) and re.search(r"\byoutube\b", text, re.IGNORECASE):
        return "youtube"
    match = _JA_SEARCH_SITE.match(text) or _EN_SEARCH_SITE.search(text)
    if not match or not explicit_search_query(text):
        return None
    site = match.group(1).casefold()
    return _JA_SEARCH_SITE_CANONICAL.get(site, site)

def with_approved_search_query(goal: str, search_site: str, approved_query: str) -> str:
    """Use an audio-approved ASR value only for the explicitly requested provider search."""
    if not search_site or not approved_query or explicit_search_site(goal) != search_site:
        return goal
    current_query = explicit_search_query(goal)
    if not current_query:
        return goal
    return goal.replace(current_query, approved_query, 1)

def named_open_target(goal: str) -> str | None:
    text = goal.strip()
    titled_link = _EN_TITLED_LINK_OPEN.search(text)
    if titled_link:
        target = titled_link.group("quoted_target") or titled_link.group("plain_target")
        return target.strip().strip("\"'「」『』") or None
    match = _EN_OPEN.search(text)
    if not match:
        match = _JA_OPEN.search(text)
    if not match:
        return None
    target = match.groupdict().get("target") or match.group(1)
    # Ignore a source location after the requested page name: "Open RFC 9703
    # from the RFC Editor directory" names the RFC as the destination, not the
    # whole directory phrase as searchable text.
    target = re.sub(
        r"\s+(?:from|via)\s+(?:the\s+)?(?:[\w.-]+\s+)*(?:directory|index|catalog(?:ue)?|list)$",
        "",
        target,
        flags=re.IGNORECASE,
    )
    return target.strip().strip("\"'「」『』") or None

def normalized_target_terms(target: str) -> tuple[str, ...]:
    target = target.replace("公式サイト", " ").replace("から", " ").replace("の", " ")
    terms = re.findall(r"[a-z0-9]+|[ぁ-ゖァ-ヺー一-龯]+", target.casefold())
    terms = [_TARGET_SYNONYMS.get(term, term) for term in terms]
    normalized = [term[:-1] if term.endswith("s") and len(term) > 4 else term for term in terms]
    return tuple(term for term in normalized if term not in _OPEN_STOPWORDS)

def text_entry_postcondition(goal: str) -> tuple[str, str] | None:
    """Return the exact supplied value and explicitly named destination label."""
    search_field_match = _EN_SEARCH_FIELD_ENTRY.search(goal.strip())
    if search_field_match:
        value = search_field_match.group(1).strip().strip("\"'“”「」『』")
        if value:
            return value, "search box"
    match = _EN_TEXT_ENTRY.search(goal)
    if not match:
        match = _EN_PUT_TEXT_ENTRY.search(goal)
    if not match:
        match = _EN_UNQUOTED_PUT_TEXT_ENTRY.search(goal)
        if match:
            value, target = (part.strip().strip("\"'“”「」『』") for part in match.groups())
            return (value.rstrip(".,!?"), target) if value and target else None
    if not match:
        match = _EN_FILL_FIELD_WITH_TEXT.search(goal)
        if match:
            target, value = (part.strip().strip("\"'“”「」『』") for part in match.groups())
            return (value.rstrip(".,!?"), target) if value and target else None
    if not match:
        match = _EN_UNQUOTED_TEXT_ENTRY.search(goal)
    if not match:
        match = _EN_UNQUOTED_TEXT_AS_FIELD.search(goal)
        if match:
            value, target = (part.strip().strip("\"'“”「」『』") for part in match.groups())
            return (value.rstrip(".,!?"), target) if value and target else None
    if match:
        value, target = (part.strip() for part in match.groups())
    else:
        match = _JA_TEXT_ENTRY.search(goal)
        if match:
            value, target = (part.strip() for part in match.groups())
        else:
            match = (
                _JA_FIELD_VALUE.search(goal)
                or _JA_UNQUOTED_VALUE_FIELD_ENTRY.fullmatch(goal.strip())
                or _JA_DICTATED_FIELD_VALUE.fullmatch(goal.strip())
            )
            if not match:
                return None
            if match.re is _JA_UNQUOTED_VALUE_FIELD_ENTRY:
                value, target = (part.strip() for part in match.groups())
            else:
                target, value = (part.strip() for part in match.groups())
    return (value, target) if value and target else None

def form_value_postconditions(goal: str) -> tuple[tuple[str, str], ...]:
    """Extract explicit exact-value form goals without choosing browser actions."""
    conditions: list[tuple[str, str]] = []
    text_entry = text_entry_postcondition(goal)
    if text_entry:
        conditions.append((text_entry[1], text_entry[0]))
    enter_as_field = _EN_TEXT_AS_FIELD.search(goal)
    if enter_as_field:
        pair = (
            " ".join(enter_as_field.group("target").split()).strip(" ,;:"),
            " ".join(enter_as_field.group("value").split()).strip(" ,;:"),
        )
        if all(pair) and pair not in conditions:
            conditions.append(pair)
    for pattern in (
        _EN_SET_QUOTED_FIELD, _EN_SET_UNQUOTED_FIELD,
        _EN_REPLACE_FIELD, _EN_FILL_NAMED_FIELD_WITH_TEXT,
    ):
        for match in pattern.finditer(goal):
            target = " ".join(match.group("target").split()).strip(" ,;:")
            value = " ".join(match.group("value").split()).strip(" ,;:")
            pair = (target, value)
            if target and value and pair not in conditions:
                conditions.append(pair)
    return tuple(conditions)

def needs_form_values(goal: str) -> bool:
    return (
        bool(form_value_postconditions(goal))
        or _JA_SELECT_OPTION.fullmatch(goal.strip()) is not None
        or _JA_UNQUOTED_SELECT_OPTION.fullmatch(goal.strip()) is not None
        or _EN_QUOTED_OPTION_SELECT.search(goal) is not None
    )

def is_form_entry_only_goal(goal: str) -> bool:
    """Whether an audio-approved current field value alone can satisfy the goal."""
    text = goal.strip()
    if not text:
        return False
    has_entry = bool(
        re.search(r"\b(?:type|enter|fill|write)\b", text, re.I)
        or re.search(r"(?:入力|記入|書き込|書き入)", text)
    )
    has_target = bool(
        re.search(r"\b(?:search\s+(?:query\s+)?(?:box|field|bar)|text\s+(?:box|field)|"
                  r"message\s+(?:box|field)|input\s+(?:box|field)|editor|textbox|field|box)\b", text, re.I)
        or re.search(r"(?:欄|ボックス|フィールド|エディター|エリア)", text)
    )
    if not (has_entry and has_target):
        return False
    # A dictated value is only a sufficient postcondition for a simple entry
    # request. Composite tasks still need the full live goal verifier to pass.
    compound = re.search(
        r"\b(?:then|after\s+that|and\s+then|submit|send|post|publish|save|open|click|"
        r"play|pause|navigate|scroll|go\s+back)\b|"
        r"(?:その後|してから|次に|再生|送信|投稿|公開|保存|クリック|押して|開いて|移動|スクロール|戻って)",
        text,
        re.I,
    )
    return compound is None

def is_select_all_request(goal: str) -> bool:
    focused_editable = r"(?:the )?focused(?: [a-z0-9-]+){0,5} (?:textbox|text field|field)(?: \d+)?"
    pattern = (
        r"(?:please )?(?:(?:select|highlight) all(?: the)? text"
        + r"(?: in " + focused_editable + r")?"
        + r"|(?:select|highlight) every character in " + focused_editable
        + r"|(?:select|highlight) the (?:entire|complete|full) (?:value|text) in "
        + focused_editable + r")"
        + r"|(?:(?:入力欄|入力ボックス|入力フィールド|テキスト欄|テキストボックス|テキストフィールド)"
        + r"(?:の(?:中の?)?|内(?:の)?)?)?"
        + r"(?:(?:文字|テキスト|中身|内容))?(?:を)?(?:すべて|全部|全て|全)選択(?:して|してください)?"
    )
    return re.fullmatch(
        pattern,
        goal.strip().rstrip(".。!！"),
        re.I,
    ) is not None

def explicit_history_step(goal: str) -> int:
    prompt = goal.strip().rstrip("。.!！").strip()
    if re.fullmatch(
        r"(?:ブラウザ[ー]?で)?(?:前のページに戻って|直前のページを表示して|一つ前のページに戻って|"
        r"この前に表示したページに戻って|ひとつ前に見ていたページに戻って|直前に見ていたページへ戻って|"
        r"その前に見ていたページに戻(?:って|して)|ひとつ前の閲覧ページに戻って|"
        r"ブラウザ[ー]?で前のページに戻って|直前に見ていたページへ戻って|"
        r"その前に表示したページに戻(?:って|して)|前の画面に戻って|"
        r"直前に表示していたページへ戻(?:って|して)|"
        r"一つ前に開いていたページに戻(?:って|して)|"
        r"前に表示していたページに戻(?:って|して))(?:ください)?|"
        r"(?:以前のウェブページへ戻って|この一つ前のページへ戻って|さっきのページに戻って)(?:ください)?|"
        r"(?:please )?(?:go back(?: to the previous page| to the page visited immediately before this one)?|"
        r"go to the previous page in my browsing history|go back one step in my browsing history|"
        r"step back one item in the browser history|"
        r"show the page that was visible directly before the current one|"
        r"return to the page i had open before arriving here|switch back to the prior page|"
        r"go back to the immediately preceding page|go back to the previously visited page|"
        r"go back to my previous page|"
        r"navigate back to the previous page|return to the preceding page|"
        r"please return to the page that was open before this one|"
        r"show the page i visited just before this one|"
        r"return to the page i viewed immediately before this one|"
        r"go to the page preceding this one|"
        r"return to the page immediately before this one|return to the page you opened just before this one|"
        r"return to the previously visited page|"
        r"take me back to the page i was on just before this one|"
        r"show the page i was on right before this one|"
        r"return to where i was just before this page|"
        r"go back to where i was before this page|"
        r"return to the page opened before the current one|"
        r"please restore the page that preceded this one|"
        r"take me back to the page open before i navigated here|"
        r"show me the browser page that was active just before i arrived here|"
        r"please take me back to the page i had open immediately before this one|"
        r"return to the page titled '.+'; it was open immediately before this one)", prompt, re.I,
    ):
        return -1
    if re.fullmatch(r"(?:ブラウザ[ー]?で)?次のページに進んで(?:ください)?|(?:please )?go forward(?: to the next page)?", prompt, re.I):
        return 1
    return 0

_history_step = explicit_history_step
