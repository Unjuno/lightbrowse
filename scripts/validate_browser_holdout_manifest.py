"""Validate browser holdout contracts before the manifest is frozen."""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from lightbrowse.goal_contracts import GoalCondition, GoalContract
from lightbrowse.live_goal_verifier import (
    explicit_url,
    explicit_search_query,
    explicit_search_site,
    explicit_scroll_direction,
    form_value_postconditions,
    is_select_all_request,
    named_open_target,
    needs_form_values,
    text_entry_postcondition,
    _history_step,
)


def _quoted_values(text: str) -> list[str]:
    return re.findall(r"['\"\u201c\u300c\u300e]([^'\"\u201d\u300d\u300f]+)['\"\u201d\u300d\u300f]", text)


class _PageText(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.title_parts: list[str] = []
        self.text_parts: list[str] = []
        self._in_title = False

    def handle_starttag(self, tag, _attrs):
        if tag == "title":
            self._in_title = True

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title_parts.append(data)
        else:
            self.text_parts.append(data)

    @property
    def title(self) -> str:
        return " ".join("".join(self.title_parts).split())

    @property
    def text(self) -> str:
        return " ".join(" ".join(self.text_parts).split())


class _SelectDefaults(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.values: list[tuple[str, list[tuple[str, bool]]]] = []
        self._current: list[tuple[str, bool]] | None = None
        self._current_label = ""
        self._option_text: list[str] | None = None
        self._option_selected = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "select":
            self._current = []
            self._current_label = attrs.get("aria-label", "")
        elif tag == "option" and self._current is not None:
            self._option_text = []
            self._option_selected = "selected" in attrs

    def handle_data(self, data):
        if self._option_text is not None:
            self._option_text.append(data)

    def handle_endtag(self, tag):
        if tag == "option" and self._option_text is not None and self._current is not None:
            self._current.append((" ".join("".join(self._option_text).split()), self._option_selected))
            self._option_text = None
        elif tag == "select" and self._current is not None:
            self.values.append((self._current_label, self._current))
            self._current = None

    @staticmethod
    def _normalize(text: str) -> str:
        return re.sub(r"\b(?:combobox|dropdown|field|setting)\b|欄|として|で$", "", text, flags=re.I).strip().casefold()

    def defaults(self) -> set[tuple[str, str]]:
        result = set()
        for label, options in self.values:
            selected = next((value for value, is_selected in options if is_selected), None)
            if selected is None and options:
                selected = options[0][0]
            if selected is not None:
                result.add((self._normalize(label), selected.casefold()))
        return result


def _normalize_target(text: str) -> str:
    text = re.sub(r"\b(?:textbox|textarea|combobox|field|box|input|dropdown|setting)\b|欄|ボックス|フィールド", "", text, flags=re.I)
    return " ".join(re.sub(r"[^\wぁ-んァ-ン一-龯]+", " ", text.casefold()).split())


def _target_matches(requested: str, declared: str) -> bool:
    left, right = _normalize_target(requested), _normalize_target(declared)
    return bool(left and right and (left in right or right in left))


def _conditions(case: dict) -> list[GoalCondition]:
    return [GoalCondition(**item) for item in case.get("checks", [])]


def validate(manifest: dict) -> list[str]:
    errors: list[str] = []
    cases = manifest.get("cases")
    if not isinstance(cases, list) or not cases:
        return ["manifest must contain a non-empty cases list"]
    ids: set[str] = set()
    for case in cases:
        case_id = case.get("id", "<missing id>")
        def fail(message: str) -> None:
            errors.append(f"{case_id}: {message}")
        if case_id in ids:
            fail("duplicate id")
        ids.add(case_id)
        goal = case.get("goal", "")
        category = case.get("category")
        environment = case.get("environment")
        try:
            conditions = _conditions(case)
            if conditions:
                GoalContract(tuple(conditions))
            elif not case.get("selection_field_id"):
                fail("must declare an independent contract or direct selection verifier")
        except (TypeError, ValueError) as exc:
            fail(f"invalid contract: {exc}")
            conditions = []
        checks = case.get("checks", [])
        if category == "text_entry":
            requested = text_entry_postcondition(goal)
            if requested is None:
                parsed = next(iter(form_value_postconditions(goal)), None)
                requested = (parsed[1], parsed[0]) if parsed else None
            if requested is None:
                fail("text-entry request is not recognized by the product verifier")
            elif not any(c.get("field") == "form_value" and c.get("equals") == requested[0]
                         and _target_matches(requested[1], c.get("target_description", ""))
                         for c in checks):
                fail("independent form-value contract does not match the requested target and exact value")
        elif category == "option_selection":
            if not needs_form_values(goal):
                fail("option request is not recognized by the product verifier")
            japanese = re.search(r"[「『]([^」』]+)[」』]を(.+?)(?:として|で)選(?:択して|んで)", goal)
            english = re.search(r"\b(?:choose|select|pick|set)\s+['\"\u201c]([^'\"\u201d]+)['\"\u201d]\s+(?:in|for|as)\s+(?:the\s+)?(.+?)(?:[.!?]|$)", goal, re.I)
            option_match = japanese or english
            if option_match:
                requested_values = [option_match.group(1)]
                requested_target = option_match.group(2)
            else:
                parsed_option = next(iter(form_value_postconditions(goal)), None)
                requested_target, requested_value = parsed_option if parsed_option else ("", "")
                requested_values = [requested_value] if requested_value else []
            if not requested_values:
                fail("option goal must expose one requested value and target")
            elif not any(c.get("field") == "form_value" and c.get("equals") == requested_values[0]
                         and _target_matches(requested_target, c.get("target_description", ""))
                         for c in checks):
                fail("independent option contract does not match the requested target and exact value")
            html = case.get("html", "")
            defaults = _SelectDefaults()
            defaults.feed(html)
            normalized_target = _normalize_target(requested_target)
            matching_defaults = {value for label, value in defaults.defaults()
                                 if normalized_target and (normalized_target in label or label in normalized_target)}
            if requested_values and requested_values[0].casefold() in matching_defaults:
                fail("requested option is already the initial/default selection")
        elif category == "keyboard":
            if not is_select_all_request(goal):
                fail("select-all request is not recognized by the product verifier")
            if not case.get("selection_field_id"):
                fail("keyboard case requires an independently checked selection_field_id")
            html = case.get("html", "")
            if case.get("selection_field_id") not in html:
                fail("selection_field_id is absent from fixture HTML")
            if "setSelectionRange(1,1)" not in html.replace(" ", ""):
                fail("keyboard target must start with a partial, not complete, text selection")
        elif category == "scroll":
            direction = "bottom" if re.search(r"\bbottom\b|\u4e00\u756a\u4e0b|\u6700\u4e0b|\bend\b|\bdown\b|\u6700\u7d42\u884c|\u672b\u5c3e|\u6700\u5f8c", goal, re.I) else "top" if re.search(r"\btop\b|\u4e00\u756a\u4e0a|\u5148\u982d|\bbeginning\b", goal, re.I) else None
            if direction is None:
                fail("scroll direction is not explicit")
            if not any(c.get("field") == "scroll_position" and c.get("equals") == direction for c in checks):
                fail("scroll contract does not match requested direction")
        elif category == "navigation":
            target = named_open_target(goal)
            if not target:
                fail("named navigation request is not recognized by the product verifier")
            elif not any(c.get("field") == "title" and c.get("equals") == target for c in checks):
                fail("navigation title contract does not match requested page")
            routes = case.get("routes") or {}
            if not routes or case.get("start_path") not in routes or "/goal" not in routes:
                fail("local navigation fixture must provide its start and goal routes")
            else:
                destination_page = _PageText(); destination_page.feed(routes["/goal"])
                start_page = _PageText(); start_page.feed(routes[case["start_path"]])
                for condition in checks:
                    if condition.get("field") == "page_text" and condition.get("contains") not in destination_page.text:
                        fail("navigation body contract is absent from the declared goal route")
                    if condition.get("field") == "page_text" and condition.get("contains") in start_page.text:
                        fail("navigation body contract is already present on the start route")
        elif category == "history":
            if _history_step(goal) != -1:
                fail("history request is not recognized as a backward navigation goal")
            previous_html, current_html = case.get("previous_html", ""), case.get("html", "")
            if not previous_html or not current_html:
                fail("history task needs distinct current and previous pages")
            previous_page, current_page = _PageText(), _PageText()
            previous_page.feed(previous_html)
            current_page.feed(current_html)
            title_conditions = [c for c in checks if c.get("field") == "title"]
            if len(title_conditions) != 1 or title_conditions[0].get("equals") != previous_page.title:
                fail("history title contract must match the actual previous-page title")
            body_conditions = [c for c in checks if c.get("field") == "page_text"]
            if not body_conditions or not all(c.get("contains") in previous_page.text for c in body_conditions):
                fail("history body contract must exist in the actual previous page")
            if any(c.get("contains") in current_page.text for c in body_conditions):
                fail("history body contract must not already exist on the current page")
        elif category == "public_navigation":
            requested = explicit_url(goal)
            destinations = case.get("allowed_destinations", [])
            finals = case.get("allowed_final_urls", destinations)
            if not requested or requested not in destinations:
                fail("goal URL must be explicitly allowed as a destination")
            if not finals or not all(urlsplit(url).scheme == "https" for url in finals):
                fail("public navigation must declare HTTPS final URLs")
            if not any(c.get("field") == "url" and c.get("equals") in finals for c in checks):
                fail("public navigation needs an independent URL contract")
        elif category == "public_scroll":
            direction = explicit_scroll_direction(goal)
            start_url = case.get("start_url", "")
            start = urlsplit(start_url)
            finals = case.get("allowed_final_urls", case.get("allowed_destinations", []))
            initial_position = case.get("initial_scroll_position", "top")
            if direction not in {"top", "bottom"}:
                fail("public scroll request must name the top or bottom page boundary")
            if initial_position not in {"top", "bottom"}:
                fail("public scroll initial position must be top or bottom")
            if (environment != "public" or not start_url or start_url not in finals
                    or start.scheme != "https" or not start.hostname or start.username or start.password):
                fail("public scroll must remain on its declared HTTPS starting page")
            if not any(c.get("field") == "scroll_position" and c.get("equals") == direction for c in checks):
                fail("public scroll needs an independent viewport-boundary contract")
        elif category == "public_form_entry":
            entry = case.get("allowed_form_entry")
            start = urlsplit(case.get("start_url", ""))
            if not isinstance(entry, dict):
                fail("public form entry must explicitly whitelist one unsent text value")
            else:
                if (environment != "public" or start.scheme != "https" or not start.hostname
                        or start.username or start.password or start.hostname != entry.get("host")
                        or start.path != entry.get("path")):
                    fail("public form entry host/path must exactly match the start URL")
                if entry.get("role") not in {"textbox", "textarea", "contenteditable"}:
                    fail("public form entry must target a text-only editable control")
                if not isinstance(entry.get("target_description_contains"), str) or not entry["target_description_contains"].strip():
                    fail("public form entry must identify the intended editable control")
                if entry.get("host") == "en.wikipedia.org":
                    if "do not submit" not in goal.casefold():
                        fail("Wikipedia draft goals must explicitly say do not submit")
                    if "source editor" not in entry["target_description_contains"].casefold():
                        fail("Wikipedia draft policy must identify the source editor")
                if not isinstance(entry.get("text"), str) or not entry["text"].strip() or entry["text"] not in goal:
                    fail("public form entry value must be nonempty and explicitly present in the goal")
                matching_checks = [c for c in checks if c.get("field") == "form_value"
                                   and c.get("equals") == entry.get("text")]
                if not matching_checks:
                    fail("public form entry needs an independent exact field-value contract")
                elif not any(c.get("target_description") == entry.get("target_description_contains")
                             or entry.get("target_description_contains", "").casefold()
                             in c.get("target_description", "").casefold() for c in matching_checks):
                    fail("public form-entry policy and independent field contract must identify the same target")
        elif category == "public_search":
            start = urlsplit(case.get("start_url", ""))
            query = explicit_search_query(goal)
            site = explicit_search_site(goal)
            allowed_query = case.get("allowed_search_query")
            finals = case.get("allowed_final_urls", case.get("allowed_destinations", []))
            if (environment != "public" or start.scheme != "https" or not start.hostname
                    or start.username or start.password):
                fail("public search must start at a credential-free HTTPS page")
            if not query or site not in {"google", "wikipedia", "youtube"} or query != allowed_query:
                fail("public search query and provider must be explicitly fixed by the task")
            if not any(c.get("field") == "url" and c.get("equals") in finals for c in checks):
                fail("public search needs an independent exact-results URL contract")
            declared_queries = {
                value for url in finals for value in parse_qs(urlsplit(url).query).get("search_query", [])
            }
            if site == "youtube" and query not in declared_queries:
                fail("YouTube search results URL must encode the exact frozen query")
        elif category == "public_link_navigation":
            start = urlsplit(case.get("start_url", ""))
            finals = case.get("allowed_final_urls", case.get("allowed_destinations", []))
            requested = named_open_target(goal)
            allowed = case.get("allowed_destinations", [])
            if (environment != "public" or start.scheme != "https" or not start.hostname
                    or start.username or start.password):
                fail("public link navigation must start at a credential-free HTTPS page")
            if not requested or not allowed or not all(urlsplit(url).scheme == "https" for url in allowed):
                fail("public link task must name a destination and declare HTTPS links")
            if not any(c.get("field") == "url" and c.get("equals") in finals for c in checks):
                fail("public link task needs an independent exact-destination URL contract")
        elif category == "media_playback":
            requested = explicit_url(goal)
            if not requested and not re.search(r"\bsearch\b.*\b(youtube|video)\b|youtube.*\bsearch\b", goal, re.I):
                fail("media goal must identify a video or explicit search")
            if not any(c.get("field") == "media_state" and c.get("media_property") == "clockAdvanced"
                       and c.get("equals") is True for c in checks):
                fail("media playback needs independent advancing-clock verification")
            if not any(c.get("field") == "url" for c in checks):
                fail("media playback needs an independent destination URL check")
            if not requested:
                titles = [c.get("contains", "") for c in checks if c.get("field") == "title"]
                query = next(iter(_quoted_values(goal)), "")
                if explicit_search_query(goal) != query:
                    fail("YouTube search/play parser must preserve the exact quoted query before freezing the task")
                query_terms = [term.casefold() for term in re.findall(r"[\w]+", query) if len(term) >= 4]
                if not titles or not query_terms or not any(
                    term in title.casefold() for title in titles for term in query_terms
                ):
                    fail("YouTube search/play task must independently match the result title to a meaningful query term")
        if environment == "public" and any(action.get("kind") == "submit" for action in case.get("actions", [])):
            fail("public tasks must not submit forms")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    errors = validate(manifest)
    if errors:
        print("Manifest validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1
    categories = sorted({case["category"] for case in manifest["cases"]})
    print(f"Validated {len(manifest['cases'])} independent tasks across {len(categories)} categories.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
