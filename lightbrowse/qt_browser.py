"""Qt WebEngine observation and typed browser action execution."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote_plus, urlsplit

from PySide6.QtCore import QByteArray, QBuffer, QEventLoop, QIODevice, QPoint, QTimer, QUrl, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWebEngineCore import QWebEngineLoadingInfo, QWebEnginePage, QWebEngineProfile, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView

from .agent_loop import Action, ActionResult, MediaSeek, Observation
from .browser_actions import SUPPORTED_KEYS
from .live_goal_verifier import SEARCH_HOSTS

_SEARCH_PATHS = {
    "youtube": "/results?search_query=",
    "google": "/search?q=",
    "wikipedia": "/w/index.php?search=",
}


_FRAME_DOCUMENTS_JS = r"""
function openShadowRoots(doc) {
  const roots = [doc];
  const seen = new Set(roots);
  let scanned = 0;
  let limited = false;
  for (let index = 0; index < roots.length; index++) {
    // Avoid querySelectorAll('*') materializing the page's entire element tree
    // before the scan limit can take effect on large, script-heavy sites.
    const root = roots[index];
    const walker = doc.createTreeWalker(root, doc.defaultView.NodeFilter.SHOW_ELEMENT);
    let element = walker.nextNode();
    while (element) {
      if (++scanned > 20000) { limited = true; break; }
      const root = element.shadowRoot;
      if (root && !seen.has(root)) { roots.push(root); seen.add(root); }
      element = walker.nextNode();
    }
    if (limited) break;
  }
  return {roots, limited};
}

function* visibleDocuments(doc = document, x = 0, y = 0, depth = 0, scanInfo = {limited: false}) {
  const discovered = openShadowRoots(doc);
  scanInfo.limited ||= discovered.limited;
  for (const root of discovered.roots) yield {doc, root, x, y};
  if (depth >= 4) return;
  const frames = discovered.roots.flatMap(root => [...root.querySelectorAll('iframe')]);
  for (const frame of frames) {
    const child = frame.contentDocument;
    if (!child || !child.defaultView) continue;
    const box = frame.getBoundingClientRect();
    const style = doc.defaultView.getComputedStyle(frame);
    if (style.visibility !== 'visible' || Number(style.opacity) === 0 ||
        box.width <= 0 || box.height <= 0 || box.left >= doc.defaultView.innerWidth ||
        box.top >= doc.defaultView.innerHeight || box.right <= 0 || box.bottom <= 0) continue;
    yield* visibleDocuments(child, x + box.left + frame.clientLeft, y + box.top + frame.clientTop, depth + 1, scanInfo);
  }
}

function findTarget(id) {
  for (const {root, x, y} of visibleDocuments()) {
    for (const element of root.querySelectorAll('[data-lightbrowse-id]')) {
      if (element.getAttribute('data-lightbrowse-id') === id) return {element, x, y};
    }
  }
  return null;
}

function findSameOriginLinkTarget(id) {
  for (const {doc, root, x, y} of visibleDocuments()) {
    for (const element of root.querySelectorAll('a[href][data-lightbrowse-id]')) {
      if (element.getAttribute('data-lightbrowse-id') !== id) continue;
      let target;
      try { target = new URL(element.href); } catch (_) { return null; }
      if (target.origin !== doc.location.origin || !['http:', 'https:'].includes(target.protocol)) return null;
      if (!element.isConnected || element.getAttribute('aria-disabled') === 'true') return null;
      const style = doc.defaultView.getComputedStyle(element);
      const rect = element.getBoundingClientRect();
      if (style.display === 'none' || style.visibility === 'hidden' || Number(style.opacity) === 0 || rect.width <= 0 || rect.height <= 0) return null;
      return {element, x, y, visible: rect.bottom > 0 && rect.right > 0 && rect.top < doc.defaultView.innerHeight && rect.left < doc.defaultView.innerWidth};
    }
  }
  return null;
}

function isEmptySearchSubmit(element) {
  if (!element) return false;
  const tag = element.tagName?.toLowerCase();
  const type = (element.getAttribute?.('type') || '').toLowerCase();
  const isSubmit = (tag === 'button' && (!type || type === 'submit'))
    || (tag === 'input' && ['submit', 'image'].includes(type));
  if (!isSubmit) return false;
  const form = element.form || element.closest?.('form');
  if (!form) return false;
  const controls = [...form.querySelectorAll('input:not([type=hidden]),textarea')];
  const fieldLabel = field => [
    field.type, field.name, field.id, field.placeholder, field.getAttribute('aria-label'),
    ...Array.from(field.labels || [], label => label.textContent),
  ].join(' ').toLowerCase();
  const searchFields = controls.filter(field =>
    field.type === 'search' || field.getAttribute('role') === 'searchbox'
    || /search|query|(?:^|\\s)q(?:$|\\s)/i.test(fieldLabel(field))
  );
  const buttonLabel = [element.innerText, element.value, element.getAttribute('aria-label')]
    .filter(Boolean).join(' ').trim();
  const isSearchForm = form.getAttribute('role') === 'search' || searchFields.length > 0
    || /\\bsearch\\b/i.test(buttonLabel);
  if (!isSearchForm) return false;
  const queryFields = searchFields.length ? searchFields : controls.filter(field =>
    ['text', ''].includes((field.type || '').toLowerCase())
  );
  return queryFields.length > 0 && queryFields.every(field => !String(field.value || '').trim());
}
"""

_OBSERVE_JS = "(() => {\n" + _FRAME_DOCUMENTS_JS + r"""
  const token = __TOKEN__;
  const includeFormValues = __INCLUDE_FORM_VALUES__;
  const includeSearchValues = __INCLUDE_SEARCH_VALUES__;
  const selector = 'a[href],button,input:not([type=hidden]),textarea,select,[role=button],[role=link],[contenteditable=true],video,audio';
  const candidates = [];
  let omitted = 0;
  const scanInfo = {limited: false};
  const contexts = [...visibleDocuments(document, 0, 0, 0, scanInfo)];
  for (const {doc, root, x, y} of contexts) {
  for (const el of root.querySelectorAll(selector)) {
    // Once the offered control budget is full, keep counting omitted nodes but
    // skip layout/style work for each remaining control. Those calls dominate
    // observation time on pages with thousands of interactive descendants.
    if (candidates.length >= 120) { omitted++; continue; }
    const style = doc.defaultView.getComputedStyle(el);
    const rect = el.getBoundingClientRect();
    if (style.display === 'none' || style.visibility === 'hidden' || Number(style.opacity) === 0 || rect.width <= 0 || rect.height <= 0) continue;
    if (rect.bottom <= 0 || rect.right <= 0 || rect.top >= doc.defaultView.innerHeight || rect.left >= doc.defaultView.innerWidth ||
        rect.bottom + y <= 0 || rect.right + x <= 0 || rect.top + y >= innerHeight || rect.left + x >= innerWidth) continue;
    // Do not offer a submit control when its recognized search query is empty.
    // The executor repeats this check because the field may change after observe().
    if (isEmptySearchSubmit(el)) continue;
    const tag = el.tagName.toLowerCase();
    const declaredRole = el.getAttribute('role');
    const nativeRole = ({a:'link',button:'button',input:el.type === 'search' ? 'searchbox' : 'textbox',textarea:'textarea',select:'combobox',video:'video',audio:'audio'}[tag]);
    // An input-backed combobox remains editable even without a native select's options.
    const role = (tag === 'input' && declaredRole === 'combobox' ? nativeRole : declaredRole)
        || nativeRole || (el.isContentEditable ? 'contenteditable' : tag);
    // Never put an input's current value into the textual DOM summary by default.
    // The screenshot is still available in memory for visual reference; do not
    // copy possibly sensitive values into the general textual observation.
    const referencedLabel = (el.getAttribute('aria-labelledby') || '').split(/\s+/)
        .map(id => (root.getElementById?.(id) || doc.getElementById(id))?.textContent?.trim() || '').filter(Boolean).join(' ');
    const nativeLabel = Array.from(el.labels || [], label => {
      if (!label.contains(el)) return label.textContent.trim();
      const copy = label.cloneNode(true);
      copy.querySelectorAll('input, select, textarea, button').forEach(control => control.remove());
      return copy.textContent.trim();
    }).filter(Boolean).join(' ');
    const visibleLabel = tag === 'textarea' || el.isContentEditable ? '' : el.innerText;
    const label = (referencedLabel || el.getAttribute('aria-label') || nativeLabel || visibleLabel
        || el.getAttribute('placeholder') || el.getAttribute('title') || '').trim().replace(/\s+/g, ' ').slice(0, 120);
    const id = `${token}:e${candidates.length}`;
    el.setAttribute('data-lightbrowse-id', id);
    const options = tag === 'select' ? [...el.options].filter(o => !o.disabled).map(o => o.textContent.trim()).slice(0, 30) : [];
    const media = ['VIDEO','AUDIO'].includes(el.tagName) ? {paused: el.paused, currentTime: el.currentTime, duration: Number.isFinite(el.duration) ? el.duration : null, readyState: el.readyState, errorCode: el.error?.code ?? null, muted: el.muted, volume: el.volume, primary: el.tagName === 'VIDEO' && Boolean(el.closest('#movie_player'))} : null;
    let linkHost = '';
    let linkPath = '';
    let videoId = '';
    if (tag === 'a' && el.href) {
      try {
        const u = new URL(el.href);
        if ((u.protocol === 'http:' || u.protocol === 'https:') && u.origin === location.origin) {
          linkHost = u.host;
          linkPath = u.pathname.slice(0, 180);
          if (u.hostname === 'www.youtube.com' && u.pathname === '/watch') videoId = u.searchParams.get('v') || '';
        }
      } catch (_) {}
    }
    let formValue = null;
    let searchSameOrigin = null;
    if (role === 'searchbox' && el.form) {
      try { searchSameOrigin = new URL(el.form.action || location.href, location.href).origin === location.origin; }
      catch (_) { searchSameOrigin = false; }
    }
    const isPassword = tag === 'input' && (el.getAttribute('type') || '').toLowerCase() === 'password';
    if ((includeFormValues || (includeSearchValues && role === 'searchbox')) && !isPassword && (['input','textarea','select'].includes(tag) || el.isContentEditable)) {
      if (tag === 'select') formValue = el.selectedOptions?.[0]?.textContent?.trim() || '';
      else if (el.isContentEditable) formValue = el.innerText || '';
      else if ('value' in el) formValue = String(el.value || '').slice(0, 500);
    }
    candidates.push({id, role, label, tag, type: el.getAttribute('type') || '', linkHost, linkPath, videoId, searchSameOrigin, formValue, rect: {x: rect.x + x, y: rect.y + y, width: rect.width, height: rect.height}, options, media});
  }
  }
  const matchedOffscreenLinks = [];
  const targetTerms = __TARGET_TERMS__;
  if (targetTerms.length) {
    const normalize = value => String(value || '').toLocaleLowerCase().normalize('NFKC').replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
    const terms = [...new Set(targetTerms.map(normalize).filter(term => term.length > 1))].slice(0, 8);
    const visibleLabels = new Set(candidates.filter(item => item.tag === 'a').map(item => normalize(item.label)));
    let scannedLinks = 0;
    for (const {doc, root} of contexts) {
      for (const el of root.querySelectorAll('a[href]')) {
        if (++scannedLinks > 12000) break;
        const existingId = el.getAttribute('data-lightbrowse-id') || '';
        if (existingId.startsWith(`${token}:`)) continue;
        let destination;
        try { destination = new URL(el.href); } catch (_) { continue; }
        if (destination.origin !== doc.location.origin || !['http:', 'https:'].includes(destination.protocol)) continue;
        const style = doc.defaultView.getComputedStyle(el);
        const rect = el.getBoundingClientRect();
        if (style.display === 'none' || style.visibility === 'hidden' || Number(style.opacity) === 0 || rect.width <= 0 || rect.height <= 0) continue;
        const label = (el.innerText || el.getAttribute('aria-label') || el.title || '').trim().replace(/\s+/g, ' ').slice(0, 140);
        if (!label || visibleLabels.has(normalize(label))) continue;
        const searchable = normalize(`${label} ${destination.pathname.split('/').pop().replace(/[-_.]/g, ' ')}`);
        const searchableText = searchable.split(/\s+/);
        const score = terms.reduce((total, term) => total + (searchable.includes(term) ? 1 : 0), 0);
        if (!score) continue;
        matchedOffscreenLinks.push({el, label, destination, rect, score,
          wordMatches: terms.reduce((total, term) => total + (searchableText.includes(term) ? 1 : 0), 0)});
      }
      if (scannedLinks > 12000) break;
    }
    matchedOffscreenLinks.sort((a, b) => b.score - a.score || b.wordMatches - a.wordMatches);
    for (const [index, match] of matchedOffscreenLinks.slice(0, 8).entries()) {
      const {el, label, destination, rect} = match;
      const id = `${token}:o${index}`;
      el.setAttribute('data-lightbrowse-id', id);
      candidates.push({id, role: 'link', label, tag: 'a', linkHost: destination.host,
        linkPath: destination.pathname.slice(0, 180), videoId: '', searchSameOrigin: null, formValue: null,
        rect: {x: rect.x, y: rect.y, width: rect.width, height: rect.height}, options: [], media: null, visible: false});
    }
  }
  let focused = document.activeElement;
  while (focused?.shadowRoot?.activeElement) focused = focused.shadowRoot.activeElement;
  const active = focused?.getAttribute('data-lightbrowse-id') || null;
  const selectedAll = Boolean(active && focused.type !== 'password'
    && typeof focused.value === 'string' && focused.value.length > 0
    && focused.selectionStart === 0 && focused.selectionEnd === focused.value.length);
  const statusMessages = contexts.flatMap(({root}) => [...root.querySelectorAll('[role="status"],[role="alert"],[aria-live]')])
    .filter(el => { const r=el.getBoundingClientRect(), s=el.ownerDocument.defaultView.getComputedStyle(el); return r.width>0&&r.height>0&&s.display!=='none'&&s.visibility!=='hidden'; })
    .map(el => (el.innerText || el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 300))
    .filter(Boolean).slice(0, 20);
  return {url: location.href, title: document.title, width: innerWidth, height: innerHeight,
    scrollY, scrollHeight: document.documentElement.scrollHeight, active, selectedAll,
    text: (document.body?.innerText || '').slice(0, 3500),
    statusMessages,
    formValues: Object.fromEntries(candidates.filter(x => x.formValue !== null).map(x => [x.id, x.formValue])),
    candidates, omitted, shadowScanLimited: scanInfo.limited};
})()"""

_PAGE_QUIET_STATE_KEY = "__lightbrowsePageQuietObserver_v1"


def _mark_visual_grid(image: QImage) -> None:
    painter = QPainter(image)
    painter.setPen(QColor("#345678"))
    width, height = image.width(), image.height()
    for edge in (1, 2):
        painter.drawLine(width * edge // 3, 0, width * edge // 3, height)
        painter.drawLine(0, height * edge // 3, width, height * edge // 3)
    for row, vertical in enumerate(("top", "middle", "bottom")):
        for column, horizontal in enumerate(("left", "center", "right")):
            painter.drawText(width * column // 3 + 18, height * row // 3 + 21, f"{vertical} {horizontal}")
    painter.end()


def _image_has_visual_content(image: QImage) -> bool:
    """Return false for null or uniform captures that cannot help visual decisions."""
    if image.isNull() or image.width() < 1 or image.height() < 1:
        return False
    first_color = image.pixel(0, 0) & 0x00FFFFFF
    for y in range(0, image.height(), 3):
        for x in range(0, image.width(), 3):
            if (image.pixel(x, y) & 0x00FFFFFF) != first_color:
                return True
    return False


@dataclass
class _PendingJs:
    result: Any = None
    timed_out: bool = False
    completed: bool = False


class QtBrowser:
    def __init__(self, view: QWebEngineView, profile: QWebEngineProfile) -> None:
        self.view = view
        self.profile = profile
        self.address_bar = None
        self._last_media_seek: MediaSeek | None = None
        page = QWebEnginePage(profile, view)
        # A page must not outlive its profile. Making the profile a page child
        # keeps QObject destruction order valid when the window closes.
        profile.setParent(page)
        view.setPage(page)
        # Keep the browser single-tab while honoring links and script-created
        # windows: open their destination in the current isolated page.
        page.newWindowRequested.connect(lambda request: request.openIn(page))
        self._page_load_failed = False
        self._successful_page_loads = 0
        self._load_attempt = 0
        self._page_load_error: str | None = None
        self._stopped_load_attempt: int | None = None
        view.loadFinished.connect(self._record_load_result)
        page.loadingChanged.connect(self._record_load_status)

    def _record_load_status(self, info: QWebEngineLoadingInfo) -> None:
        status = info.status()
        if status == QWebEngineLoadingInfo.LoadStatus.LoadStartedStatus:
            self._load_attempt += 1
            self._page_load_error = None
        elif status == QWebEngineLoadingInfo.LoadStatus.LoadFailedStatus:
            domain = QWebEngineLoadingInfo.ErrorDomain
            self._page_load_error = {
                domain.ConnectionErrorDomain: "Connection failed",
                domain.CertificateErrorDomain: "Certificate validation failed",
                domain.DnsErrorDomain: "DNS lookup failed",
                domain.HttpErrorDomain: "HTTP request failed",
                domain.HttpStatusCodeDomain: "Unexpected HTTP status",
            }.get(info.errorDomain(), "Page loading failed")
        elif status == QWebEngineLoadingInfo.LoadStatus.LoadStoppedStatus:
            self._stopped_load_attempt = self._load_attempt

    def _record_load_result(self, succeeded: bool) -> None:
        self._page_load_failed = not succeeded
        if succeeded:
            self._successful_page_loads += 1

    def navigate(self, destination: str, mode: str = "url", *, search_site: str | None = None) -> None:
        value = destination.strip()
        if mode == "search":
            base_url = (
                f"https://{SEARCH_HOSTS[search_site]}{_SEARCH_PATHS[search_site]}"
                if search_site else "https://html.duckduckgo.com/html/?q="
            )
            self.view.setUrl(QUrl(base_url + quote_plus(value)))
            return
        if value.casefold() == "about:blank":
            self.view.setUrl(QUrl("about:blank"))
            return
        if not _is_http_url(value):
            raise ValueError("Only explicit http(s) URLs or about:blank may be opened as URLs")
        self.view.setUrl(QUrl(value))

    def observe(
        self, timeout_ms: int = 15000, *, include_form_values: bool = False, mark_visual_grid: bool = False,
        sample_playback: bool = False, include_search_values: bool = False,
        matched_link_terms: tuple[str, ...] = (),
    ) -> Observation:
        observation_id = __import__("uuid").uuid4().hex
        script = _OBSERVE_JS.replace("__TOKEN__", json.dumps(observation_id)).replace(
            "__INCLUDE_FORM_VALUES__", "true" if include_form_values else "false"
        ).replace(
            "__INCLUDE_SEARCH_VALUES__", "true" if include_search_values else "false"
        ).replace(
            "__TARGET_TERMS__", json.dumps(list(matched_link_terms), ensure_ascii=False)
        )
        for attempt in range(3):
            try:
                payload = self._run_js(script, timeout_ms)
                break
            except (TimeoutError, ValueError) as error:
                if isinstance(error, ValueError) and str(error) != "page JavaScript returned invalid JSON data":
                    raise
                if self.view.page().isLoading():
                    # A navigation can temporarily starve page JavaScript. Do
                    # not expose stale controls or fail the whole loop: return
                    # an action-poor snapshot so the planner can wait or stop.
                    return Observation(
                        observation_id=observation_id,
                        url=self.view.url().toString(),
                        title="",
                        dom_summary="Page navigation is in progress; page controls are temporarily unavailable.",
                        is_loading=True,
                        page_load_failed=self._page_load_failed,
                        successful_page_loads=self._successful_page_loads,
                        load_attempt=self._load_attempt,
                        stopped_load_attempt=self._stopped_load_attempt,
                        page_load_error=self._page_load_error,
                    )
                if attempt == 2:
                    raise
                # Dynamic sites occasionally monopolize their renderer main
                # thread or interrupt a result during navigation. Observation
                # is read-only apart from ephemeral candidate IDs, so retry
                # twice against the current page before surfacing the error.
                QTest.qWait(100 * (attempt + 1))
        if not isinstance(payload, dict):
            raise RuntimeError("The page did not return a DOM observation")
        # DOM evaluation can finish before Qt WebEngine has submitted its first
        # composited frame after a navigation. Pump the GUI loop briefly before
        # reading the view so D1 never receives an all-white placeholder image.
        frame_loop = QEventLoop()
        QTimer.singleShot(250, frame_loop.quit)
        frame_loop.exec()
        self.view.repaint()
        pixmap = self.view.grab()
        image = pixmap.toImage()
        screenshot = None
        if _image_has_visual_content(image):
            if mark_visual_grid:
                _mark_visual_grid(image)
            buffer = QBuffer()
            buffer.open(QIODevice.OpenModeFlag.WriteOnly)
            if not image.save(buffer, "PNG"):
                raise RuntimeError("Could not encode the browser viewport capture")
            screenshot = bytes(buffer.data())

        candidates = payload.get("candidates", [])
        candidate_ids = tuple(item["id"] for item in candidates)
        candidate_descriptions = {
            item["id"]: f"{item['role']} {item['label'] or item['tag']}"
            + (f" destination={item['linkPath']}" if item.get("linkPath") else "")
            + (f" media_state={item['media']}" if item.get("media") else "")
            for item in candidates
        }
        candidate_roles = {item["id"]: item["role"] for item in candidates}
        candidate_search_same_origin = {
            item["id"]: item["searchSameOrigin"]
            for item in candidates
            if type(item.get("searchSameOrigin")) is bool
        }
        candidate_link_paths = {
            item["id"]: item["linkPath"]
            for item in candidates
            if item.get("linkPath")
        }
        candidate_video_ids = {
            item["id"]: item["videoId"]
            for item in candidates
            if isinstance(item.get("videoId"), str)
            and item["videoId"]
            and item.get("linkHost") == "www.youtube.com"
            and item.get("linkPath") == "/watch"
        }
        candidate_visible = {
            item["id"]: item.get("visible", True) is True
            for item in candidates
        }
        candidate_bounds = {
            item["id"]: (
                float(item["rect"]["x"]),
                float(item["rect"]["y"]),
                float(item["rect"]["width"]),
                float(item["rect"]["height"]),
            )
            for item in candidates
            if isinstance(item.get("rect"), dict)
            and all(key in item["rect"] for key in ("x", "y", "width", "height"))
        }
        candidate_options = {
            item["id"]: tuple(item.get("options", ()))
            for item in candidates
            if item.get("options")
        }
        candidate_media_state = {
            item["id"]: dict(item["media"])
            for item in candidates
            if isinstance(item.get("media"), dict)
        }
        current_url = urlsplit(str(payload.get("url", self.view.url().toString())))
        page_text = str(payload.get("text", "")).casefold()
        unsupported_media_notice = any(
            marker in page_text for marker in (
                "your browser can't play this video",
                "your browser cannot play this video",
                "your browser does not support this video",
                "ご利用のブラウザではこの動画を再生できません",
                "このブラウザではこの動画を再生できません",
            )
        )
        if (current_url.hostname == "www.youtube.com" and current_url.path == "/watch"
                and unsupported_media_notice):
            for state in candidate_media_state.values():
                if (state.get("primary") is True and state.get("readyState") == 0
                        and state.get("errorCode") in {None, 4}):
                    state["playbackUnsupported"] = True
        if sample_playback:
            for candidate_id, state in candidate_media_state.items():
                start = state.get("currentTime")
                if state.get("paused") is not False or type(start) not in (int, float):
                    continue
                encoded_id = json.dumps(candidate_id)
                clock = self._run_target_js(
                    f"(() => {{const e=findTarget({encoded_id})?.element; return e && !e.paused ? e.currentTime : null;}})()",
                    timeout_ms,
                )
                state["clockAdvanced"] = type(clock) in (int, float) and clock > start
        dom_lines = [
            f"{item['id'].rsplit(':', 1)[-1]} {item['role']} {item['label'] or item['tag']}"
            + (f" host={item['linkHost']}" if item.get("linkHost") else "")
            + (f" path={item['linkPath']}" if item.get("linkPath") else "")
            + f" rect={round(item['rect']['x'])},{round(item['rect']['y'])},{round(item['rect']['width'])},{round(item['rect']['height'])}"
            for item in candidates
        ]
        summary = (
            f"Page text (untrusted content):\n{payload.get('text', '')}\n"
            f"Visible actionable elements ({len(candidates)}; omitted={payload.get('omitted', 0)}):\n"
            + "\n".join(dom_lines)
            + ("\nMatched offscreen same-origin links (D1 may select one; selection scrolls it into view before a fresh observation):\n"
               + "\n".join(f"{item['id'].rsplit(':', 1)[-1]} link {item['label']} host={item['linkHost']} path={item['linkPath']}"
                            for item in candidates if item.get("visible") is False)
               if any(item.get("visible") is False for item in candidates) else "")
            + ("\nOpen shadow DOM scan reached its 20000-element limit; some controls may be missing."
               if payload.get("shadowScanLimited") else "")
        )
        return Observation(
            observation_id=observation_id,
            url=str(payload.get("url", self.view.url().toString())),
            title=str(payload.get("title", "")),
            candidates=candidate_ids,
            screenshot=screenshot,
            screenshot_mime="image/png",
            dom_summary=summary,
            viewport_size=(int(payload.get("width", self.view.width())), int(payload.get("height", self.view.height()))),
            candidate_descriptions=candidate_descriptions,
            candidate_roles=candidate_roles,
            candidate_search_same_origin=candidate_search_same_origin,
            candidate_bounds=candidate_bounds,
            candidate_link_paths=candidate_link_paths,
            candidate_video_ids=candidate_video_ids,
            candidate_visible=candidate_visible,
            candidate_options=candidate_options,
            candidate_media_state=candidate_media_state,
            media_seek=self._last_media_seek,
            status_messages=tuple(
                str(message)[:300]
                for message in payload.get("statusMessages", ())
                if isinstance(message, str) and message.strip()
            ),
            history_index=self.view.history().currentItemIndex(),
            original_history_url=self.view.history().currentItem().originalUrl().toString() or None,
            previous_history_url=self.view.history().backItem().url().toString() or None,
            next_history_url=self.view.history().forwardItem().url().toString() or None,
            can_go_back=self.view.history().canGoBack(),
            can_go_forward=self.view.history().canGoForward(),
            can_scroll_up=float(payload.get("scrollY", 0)) > 0,
            can_scroll_down=float(payload.get("scrollY", 0)) + float(payload.get("height", 0)) < float(payload.get("scrollHeight", 0)),
            scroll_y=float(payload.get("scrollY", 0)),
            scroll_height=float(payload.get("scrollHeight", 0)),
            focused_candidate=payload.get("active"),
            focused_text_selected_all=payload.get("selectedAll") is True,
            is_loading=self.view.page().isLoading(),
            page_load_failed=self._page_load_failed,
            successful_page_loads=self._successful_page_loads,
            load_attempt=self._load_attempt,
            stopped_load_attempt=self._stopped_load_attempt,
            page_load_error=self._page_load_error,
            form_values={item["id"]: str(item["formValue"])
                         for item in candidates if item.get("formValue") is not None},
        )

    def execute(self, action: Action, observation: Observation, timeout_ms: int = 10000) -> ActionResult:
        if action.observation_id != observation.observation_id:
            return ActionResult(False, False, "stale observation")
        before_url = self.view.url().toString()
        self._last_media_seek = None
        action_type = action.action_type
        navigation_waited = False
        if action_type == "navigate":
            self._perform_and_wait_for_navigation(
                lambda: self.navigate(
                    str(action.parameters.get("destination", "")),
                    str(action.parameters.get("mode", "url")),
                    search_site=action.parameters.get("search_site"),
                ),
                timeout_ms,
            )
            navigation_waited = True
        elif action_type == "browser_back":
            if not self.view.history().canGoBack():
                return ActionResult(False, False, "no previous page")
            self._perform_and_wait_for_navigation(self.view.back, timeout_ms)
            navigation_waited = True
        elif action_type == "browser_forward":
            if not self.view.history().canGoForward():
                return ActionResult(False, False, "no next page")
            self._perform_and_wait_for_navigation(self.view.forward, timeout_ms)
            navigation_waited = True
        elif action_type == "reload":
            self._perform_and_wait_for_navigation(self.view.reload, timeout_ms)
            navigation_waited = True
        elif action_type == "stop_loading":
            if (not observation.is_loading or not self.view.page().isLoading()
                    or observation.load_attempt != self._load_attempt):
                return ActionResult(False, False, "the observed load is no longer active")
            self.view.stop()
            self._wait_for_navigation(timeout_ms)
            stopped = self._stopped_load_attempt == observation.load_attempt and not self.view.page().isLoading()
            return ActionResult(stopped, stopped, "load cancelled" if stopped else "load cancellation was not observed")
        elif action_type == "scroll":
            direction = str(action.parameters.get("direction", "down"))
            if direction in {"top", "bottom"}:
                goal = "0" if direction == "top" else "document.scrollingElement.scrollHeight"
                self._run_js(f"window.scrollTo({{top:{goal},behavior:'instant'}})", timeout_ms)
            else:
                fraction = min(1.0, max(0.1, float(action.parameters.get("fraction", 0.8))))
                distance = round((observation.viewport_size or (0, 700))[1] * fraction)
                dy = -distance if direction == "up" else distance
                self._run_js(f"window.scrollBy({{top:{dy},behavior:'instant'}})", timeout_ms)
        elif action_type == "click":
            point = action.parameters.get("coordinate")
            if action.target_id:
                if action.target_id not in observation.candidates:
                    return ActionResult(False, False, "target was not in this observation")
                encoded_id = json.dumps(action.target_id)
                if observation.candidate_visible.get(action.target_id) is False:
                    scrolled = self._run_target_js(
                        f"(() => {{ const target=findSameOriginLinkTarget({encoded_id}); if(!target||target.visible!==false)return false; target.element.scrollIntoView({{block:'center',inline:'nearest',behavior:'instant'}}); return true; }})()",
                        timeout_ms,
                    )
                    if scrolled is not True:
                        return ActionResult(False, False, "offscreen link is no longer a safe same-origin target")
                    self._wait_for_page_stability(timeout_ms)
                    return ActionResult(True, True, "scrolled selected same-origin link into view; observe again before clicking")
                empty_search = self._run_target_js(
                    f"(() => {{ const element=findTarget({encoded_id})?.element; return isEmptySearchSubmit(element); }})()",
                    timeout_ms,
                )
                if empty_search is True:
                    return ActionResult(False, False, "search query is empty; enter a query before submitting")
                rect = self._run_target_js(
                    f"(() => {{ const target=findTarget({encoded_id}); const e=target?.element; if(!e||e.disabled) return null; const r=e.getBoundingClientRect(); const s=getComputedStyle(e); if(s.visibility==='hidden'||s.display==='none'||r.width<=0||r.height<=0) return null; return {{x:target.x+r.x+r.width/2,y:target.y+r.y+r.height/2}}; }})()",
                    timeout_ms,
                )
                if not isinstance(rect, dict):
                    return ActionResult(False, False, "target is no longer visible")
                # Use Qt's real pointer-event path for DOM targets as well as
                # screenshot coordinates. element.click() creates an untrusted
                # synthetic event, which some sites reject for user-activation
                # gated controls, links, and media.
                point = rect
            if not isinstance(point, dict):
                if action.target_id:
                    pass
                else:
                    return ActionResult(False, False, "click target is missing")
            else:
                empty_search = self._run_js(
                    f"(() => {{ {_FRAME_DOCUMENTS_JS} const element=document.elementFromPoint({float(point['x'])},{float(point['y'])}); return isEmptySearchSubmit(element); }})()",
                    timeout_ms,
                )
                if empty_search is True:
                    return ActionResult(False, False, "search query is empty; enter a query before submitting")
                description = observation.candidate_descriptions.get(action.target_id or "", "")
                self._perform_and_wait_for_navigation(
                    lambda: self._mouse_click(float(point["x"]), float(point["y"])),
                    timeout_ms,
                    start_grace_ms=400 if description.startswith("link ") else 150,
                )
                navigation_waited = True
        elif action_type == "type_text":
            element_id = self._require_target(action, observation)
            text = str(action.parameters.get("text", ""))
            encoded_id, encoded_text = json.dumps(element_id), json.dumps(text, ensure_ascii=False)
            result = self._run_target_js(
                f"(() => {{ const target=findTarget({encoded_id}); const e=target?.element; if(!e||e.disabled)return false; const r=e.getBoundingClientRect(); if(r.width<=0||r.height<=0||getComputedStyle(e).visibility==='hidden')return false; e.focus(); const text={encoded_text}; if(e.isContentEditable) {{ e.replaceChildren(document.createTextNode(text)); e.dispatchEvent(new InputEvent('input',{{bubbles:true,inputType:'insertText',data:text}})); }} else if('value' in e) {{ const d=Object.getOwnPropertyDescriptor(Object.getPrototypeOf(e),'value'); if(d&&d.set)d.set.call(e,text); else e.value=text; e.dispatchEvent(new InputEvent('input',{{bubbles:true,inputType:'insertText',data:text}})); e.dispatchEvent(new Event('change',{{bubbles:true}})); }} else return false; return true; }})()",
                timeout_ms,
            )
            if result is not True:
                return ActionResult(False, False, "text field is no longer available")
        elif action_type == "submit_search":
            element_id = self._require_target(action, observation)
            query = action.parameters.get("query")
            if not isinstance(query, str) or not query.strip():
                return ActionResult(False, False, "search query is missing")
            encoded_id, encoded_query = json.dumps(element_id), json.dumps(query, ensure_ascii=False)
            result = self._run_target_js(
                f"""(() => {{
                    const target=findTarget({encoded_id}); const e=target?.element;
                    if(!e || !['INPUT','TEXTAREA'].includes(e.tagName) || e.disabled || e.readOnly) return false;
                    const label=[e.getAttribute('aria-label'),e.getAttribute('placeholder'),e.labels?.[0]?.textContent].filter(Boolean).join(' ');
                    const role=e.type==='search' || e.getAttribute('role')==='searchbox' || /search|検索/i.test(label) ? 'searchbox' : null;
                    if(role!=='searchbox' || !e.form) return false;
                    const normalize=s=>String(s??'').trim().replace(/\\s+/g,' ').toLocaleLowerCase();
                    if(normalize(e.value)!==normalize({encoded_query})) return false;
                    const r=e.getBoundingClientRect();
                    if(r.width<=0 || r.height<=0 || getComputedStyle(e).visibility==='hidden') return false;
                    if(typeof e.form.requestSubmit!=='function') return false;
                    e.form.requestSubmit();
                    return true;
                }})()""",
                timeout_ms,
            )
            if result is not True:
                return ActionResult(False, False, "search field changed or no longer matches the requested query")
        elif action_type == "select_option":
            element_id = self._require_target(action, observation)
            option = str(action.parameters.get("option", ""))
            encoded_id, encoded_option = json.dumps(element_id), json.dumps(option, ensure_ascii=False)
            result = self._run_target_js(
                f"(() => {{ const target=findTarget({encoded_id}); const e=target?.element; if(!e||e.disabled||e.tagName!=='SELECT')return false; const r=e.getBoundingClientRect(); if(r.width<=0||r.height<=0)return false; const o=[...e.options].find(x=>x.textContent.trim()==={encoded_option}); if(!o)return false; e.value=o.value; e.dispatchEvent(new Event('input',{{bubbles:true}})); e.dispatchEvent(new Event('change',{{bubbles:true}})); return true; }})()",
                timeout_ms,
            )
            if result is not True:
                return ActionResult(False, False, "select option is no longer available")
        elif action_type == "press_key":
            self._press_key(str(action.parameters.get("key", "")))
        elif action_type == "media":
            element_id = self._require_target(action, observation)
            encoded_id = json.dumps(element_id)
            command = str(action.parameters.get("command", "play_pause"))
            if command in {"play", "pause", "play_pause"}:
                return self._set_media_playback(encoded_id, command, timeout_ms)
            elif command == "set_volume":
                volume = action.parameters.get("volume")
                if type(volume) not in (float, int) or not 0 <= volume <= 1:
                    return ActionResult(False, False, "invalid media volume")
                changed = self._run_target_js(
                    f"(() => {{ const e=findTarget({encoded_id})?.element; if(!e||!['VIDEO','AUDIO'].includes(e.tagName))return false; e.volume={json.dumps(volume)}; return e.volume==={json.dumps(volume)}; }})()",
                    timeout_ms,
                )
                if changed is not True:
                    return ActionResult(False, False, "media volume could not be set")
            elif command in {"seek_back_10", "seek_forward_10"}:
                delta = -10 if command == "seek_back_10" else 10
                seek = self._run_target_js(
                    f"""(() => {{
                        const e=findTarget({encoded_id})?.element;
                        if(!e||!['VIDEO','AUDIO'].includes(e.tagName)||e.readyState===0)return null;
                        const origin=e.currentTime;
                        const duration=Number.isFinite(e.duration)?e.duration:null;
                        e.currentTime=Math.min(duration??Infinity,Math.max(0,origin+({delta})));
                        return {{origin,duration,role:e.tagName.toLowerCase()}};
                    }})()""",
                    timeout_ms,
                )
                if not isinstance(seek, dict):
                    return ActionResult(False, False, "media is not seekable")
                self._wait(50)
                position = self._run_target_js(
                    f"(() => {{const e=findTarget({encoded_id})?.element; return e?.currentTime??null;}})()",
                    timeout_ms,
                )
                if type(position) not in (int, float):
                    return ActionResult(False, False, "media position could not be observed after the seek")
                self._last_media_seek = MediaSeek(observation.observation_id, position=position, **seek)
            else:
                result = self._run_target_js(
                    f"(() => {{ const target=findTarget({encoded_id}); const e=target?.element; if(!e||!['VIDEO','AUDIO'].includes(e.tagName))return false; if({json.dumps(command)}!=='mute')return false; e.muted=!e.muted; return true; }})()",
                    timeout_ms,
                )
                if result is not True:
                    return ActionResult(False, False, "media element is no longer available")
        elif action_type == "wait":
            milliseconds = min(5000, max(100, int(action.parameters.get("milliseconds", 700))))
            if observation.is_loading and self.view.page().isLoading():
                self._wait_for_navigation(timeout_ms)
                navigation_waited = True
            else:
                self._wait(milliseconds)
        elif action_type in {"ask_user", "finish"}:
            return ActionResult(False, False, "control actions are not browser actions")
        else:
            return ActionResult(False, False, f"unsupported browser action: {action_type}")

        if action_type in {"navigate", "browser_back", "browser_forward", "reload", "click"} and not navigation_waited:
            self._wait_for_navigation(timeout_ms)
        if action_type in {
            "navigate", "browser_back", "browser_forward", "reload", "click",
            "type_text", "submit_search", "press_key", "select_option", "scroll",
        } or (action_type == "wait" and navigation_waited):
            self._wait_for_page_stability(timeout_ms)
        after_url = self.view.url().toString()
        return ActionResult(True, after_url != before_url or action_type in {"type_text", "scroll", "select_option", "media"}, f"{action_type} executed")

    def _set_media_playback(self, encoded_id: str, command: str, timeout_ms: int) -> ActionResult:
        find_media = (
            f"const e=findTarget({encoded_id})?.element;"
            "if(!e||!['VIDEO','AUDIO'].includes(e.tagName))return null;"
        )
        paused = self._run_target_js(f"(() => {{ {find_media} return e.paused; }})()", timeout_ms)
        if not isinstance(paused, bool):
            return ActionResult(False, False, "media element is no longer available")
        if command == "pause" or (command == "play_pause" and not paused):
            if paused:
                return ActionResult(True, False, "media is already paused")
            stopped = self._run_target_js(f"(() => {{ {find_media} e.pause(); return e.paused; }})()", timeout_ms)
            return ActionResult(stopped is True, stopped is True, "media pause requested")

        settings = self.view.page().settings()
        gesture = QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture
        required = settings.testAttribute(gesture)
        settings.setAttribute(gesture, False)
        try:
            self._wait(50)
            requested = self._run_target_js(
                f"""(() => {{ {find_media}
                    e.dataset.lightbrowsePlayback = 'pending';
                    e.dataset.lightbrowsePlaybackStart = String(e.ended ? 0 : e.currentTime);
                    e.play().then(
                        () => e.dataset.lightbrowsePlayback = 'playing',
                        error => e.dataset.lightbrowsePlayback = error.name
                    );
                    return true;
                }})()""",
                timeout_ms,
            )
            if requested is not True:
                return ActionResult(False, False, "media element is no longer available")
            status = "pending"
            # Some embedded players need more than a second to advance their
            # media clock after play() resolves. Keep polling bounded, but give
            # slower decoders and first-frame startup up to two seconds.
            for _ in range(40):
                status = self._run_target_js(
                    f"""(() => {{ {find_media}
                        const status = e.dataset.lightbrowsePlayback;
                        if (status !== 'playing') return status ?? 'interrupted';
                        return !e.paused && e.currentTime > Number(e.dataset.lightbrowsePlaybackStart)
                            ? 'playing' : 'pending';
                    }})()""",
                    timeout_ms,
                )
                if status != "pending":
                    break
                self._wait(50)
        finally:
            settings.setAttribute(gesture, required)
        if status == "playing":
            return ActionResult(True, True, "media playback started")
        if status is None or status == "interrupted":
            return ActionResult(False, False, "media target changed during playback startup; observe the page again")
        return ActionResult(False, False, f"media playback did not start ({status})")


    def _require_target(self, action: Action, observation: Observation) -> str:
        if not action.target_id or action.target_id not in observation.candidates:
            raise ValueError("target is not present in the current observation")
        return action.target_id

    def _run_target_js(self, script: str, timeout_ms: int) -> Any:
        return self._run_js(f"(() => {{ {_FRAME_DOCUMENTS_JS} return ({script}); }})()", timeout_ms)

    def _run_js(self, script: str, timeout_ms: int) -> Any:
        pending = _PendingJs()
        loop = QEventLoop()
        timer = QTimer()
        timer.setSingleShot(True)
        timer.timeout.connect(lambda: (setattr(pending, "timed_out", True), loop.quit()))
        def complete(result):
            pending.result = result
            pending.completed = True
            loop.quit()

        # QWebEngine converts primitive JavaScript values to Python reliably; stringify
        # objects first so an Observation cannot silently become an empty QVariant.
        self.view.page().runJavaScript(f"JSON.stringify(({script}) ?? null)", complete)
        timer.start(timeout_ms)
        if not pending.completed:
            loop.exec()
        timer.stop()
        if pending.timed_out:
            raise TimeoutError("page JavaScript did not respond before timeout")
        if pending.result is None:
            return None
        try:
            return json.loads(pending.result)
        except (TypeError, json.JSONDecodeError) as exc:
            raise ValueError("page JavaScript returned invalid JSON data") from exc

    def _mouse_click(self, x: float, y: float) -> None:
        self.view.setFocus()
        point = QPoint(round(x), round(y))
        target = self.view.childAt(point) or self.view.focusProxy() or self.view
        target_point = target.mapFromGlobal(self.view.mapToGlobal(point))
        QTest.mouseClick(
            target,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            target_point,
        )
        QTest.qWait(50)

    def _press_key(self, key: str) -> None:
        if not isinstance(key, str) or key.upper() not in SUPPORTED_KEYS:
            raise ValueError("unsupported key action")
        aliases = {
            "ENTER": Qt.Key.Key_Return,
            "ESC": Qt.Key.Key_Escape,
            "TAB": Qt.Key.Key_Tab,
            "SPACE": Qt.Key.Key_Space,
            "BACKSPACE": Qt.Key.Key_Backspace,
            "DELETE": Qt.Key.Key_Delete,
            "HOME": Qt.Key.Key_Home,
            "END": Qt.Key.Key_End,
            "LEFT": Qt.Key.Key_Left,
            "RIGHT": Qt.Key.Key_Right,
        }
        upper = key.upper()
        if upper == "CTRL+L":
            if self.address_bar is None:
                raise RuntimeError("address bar is not attached")
            self.address_bar.setFocus()
            self.address_bar.selectAll()
            return
        if upper == "CTRL+A":
            result = self._run_js(
                "(() => { const e=document.activeElement; if(e&&e!==document.body&&typeof e.select==='function'){e.select();return true;} if(e&&e!==document.body&&e.isContentEditable){document.execCommand('selectAll');return true;} document.execCommand('selectAll');return true; })()",
                3000,
            )
            if result is not True:
                raise RuntimeError("could not select current page or control text")
            return
        web_actions = {
            "CTRL+C": QWebEnginePage.WebAction.Copy,
            "CTRL+V": QWebEnginePage.WebAction.Paste,
            "CTRL+X": QWebEnginePage.WebAction.Cut,
            "CTRL+Z": QWebEnginePage.WebAction.Undo,
        }
        if upper in web_actions:
            self.view.page().triggerAction(web_actions[upper])
            return
        parts = upper.split("+")
        modifiers = Qt.KeyboardModifier.NoModifier
        modifier_aliases = {
            "CTRL": Qt.KeyboardModifier.ControlModifier,
            "SHIFT": Qt.KeyboardModifier.ShiftModifier,
            "ALT": Qt.KeyboardModifier.AltModifier,
        }
        while len(parts) > 1:
            modifier = modifier_aliases.get(parts.pop(0))
            if modifier is None:
                raise ValueError(f"unsupported key combination: {key}")
            modifiers |= modifier
        key_name = parts[0]
        qt_key = aliases.get(key_name)
        if qt_key is None and len(key_name) == 1 and key_name.isalnum():
            qt_key = getattr(Qt.Key, f"Key_{key_name}", None)
        if qt_key is None:
            raise ValueError(f"unsupported key: {key}")
        QTest.keyClick(self.view, qt_key, modifiers)

    @staticmethod
    def _wait(milliseconds: int) -> None:
        loop = QEventLoop()
        QTimer.singleShot(milliseconds, loop.quit)
        loop.exec()

    def _wait_for_navigation(self, timeout_ms: int) -> None:
        loop = QEventLoop()
        state = {"started": self.view.page().isLoading()}

        def on_started():
            state["started"] = True

        def on_finished(_ok):
            # loadFinished from an older navigation can arrive after a retry.
            # Only treat it as terminal when WebEngine reports no active load.
            if state["started"] and not self.view.page().isLoading():
                loop.quit()

        self.view.loadStarted.connect(on_started)
        self.view.loadFinished.connect(on_finished)
        QTimer.singleShot(150, lambda: None if state["started"] else loop.quit())
        QTimer.singleShot(timeout_ms, loop.quit)
        loop.exec()
        try:
            self.view.loadStarted.disconnect(on_started)
            self.view.loadFinished.disconnect(on_finished)
        except RuntimeError:
            pass

    def _perform_and_wait_for_navigation(self, operation, timeout_ms: int, *, start_grace_ms: int = 400) -> None:
        """Observe navigation signals before triggering an action.

        Connecting after a click can miss fast or delayed navigation starts and
        return an observation from the old page. Keep a short start grace period
        for client-side navigation, then wait for loadFinished if it starts.
        """
        loop = QEventLoop()
        state = {"started": False, "finished": False}
        start_timer = QTimer()
        start_timer.setSingleShot(True)
        start_timer.timeout.connect(loop.quit)
        timeout_timer = QTimer()
        timeout_timer.setSingleShot(True)
        timeout_timer.timeout.connect(loop.quit)

        def on_started():
            state["started"] = True
            start_timer.stop()

        def on_loading_changed(info):
            status = info.status()
            terminal_statuses = {
                QWebEngineLoadingInfo.LoadStatus.LoadSucceededStatus,
                QWebEngineLoadingInfo.LoadStatus.LoadFailedStatus,
                QWebEngineLoadingInfo.LoadStatus.LoadStoppedStatus,
            }
            if state["started"] and status in terminal_statuses:
                state["finished"] = True
                loop.quit()

        self.view.loadStarted.connect(on_started)
        self.view.page().loadingChanged.connect(on_loading_changed)
        try:
            operation()
            if not state["started"]:
                start_timer.start(start_grace_ms)
            timeout_timer.start(timeout_ms)
            if not state["finished"]:
                loop.exec()
        finally:
            start_timer.stop()
            timeout_timer.stop()
            try:
                self.view.loadStarted.disconnect(on_started)
                self.view.page().loadingChanged.disconnect(on_loading_changed)
            except RuntimeError:
                pass

    def _wait_for_page_stability(self, timeout_ms: int) -> None:
        """Wait briefly for a dynamic page to stop changing before re-observation."""
        key = json.dumps(_PAGE_QUIET_STATE_KEY)
        start = f"""(() => {{
            const key = {key};
            try {{ window[key]?.observer?.disconnect(); }} catch (_) {{}}
            if (!document.documentElement || typeof MutationObserver === 'undefined') return false;
            const state = {{lastMutation: performance.now(), observer: null}};
            state.observer = new MutationObserver(() => {{ state.lastMutation = performance.now(); }});
            state.observer.observe(document.documentElement, {{
                subtree: true, childList: true, characterData: true, attributes: true,
                attributeFilter: ['href', 'aria-label', 'role', 'hidden', 'disabled', 'src', 'value']
            }});
            window[key] = state;
            return true;
        }})()"""
        poll = f"""(() => {{
            const state = window[{key}];
            return state ? performance.now() - state.lastMutation : null;
        }})()"""
        stop = f"""(() => {{
            const key = {key};
            const state = window[key];
            if (state?.observer) state.observer.disconnect();
            try {{ delete window[key]; }} catch (_) {{}}
            return true;
        }})()"""

        try:
            started_observer = self._run_js(start, min(timeout_ms, 2000))
        except (RuntimeError, TimeoutError, ValueError):
            return
        if started_observer is not True:
            return
        started = time.monotonic()
        max_wait_ms = min(3500, max(750, timeout_ms))
        minimum_wait_ms = min(750, max_wait_ms)
        quiet_interval_ms = min(500, max_wait_ms // 2)
        try:
            while True:
                elapsed_ms = (time.monotonic() - started) * 1000
                remaining_ms = max_wait_ms - elapsed_ms
                if remaining_ms <= 0:
                    break
                try:
                    quiet_ms = self._run_js(poll, min(timeout_ms, 1000))
                except (RuntimeError, TimeoutError, ValueError):
                    break
                if not isinstance(quiet_ms, (int, float)):
                    break
                elapsed_ms = (time.monotonic() - started) * 1000
                if elapsed_ms >= minimum_wait_ms and quiet_ms >= quiet_interval_ms:
                    break
                self._wait(max(20, min(100, int(max_wait_ms - elapsed_ms))))
        finally:
            try:
                self._run_js(stop, min(timeout_ms, 1000))
            except (RuntimeError, TimeoutError, ValueError):
                pass


def create_off_the_record_profile(parent) -> QWebEngineProfile:
    profile = QWebEngineProfile(parent)
    profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.NoCache)
    profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies)
    return profile


def _is_http_url(value: str) -> bool:
    parts = urlsplit(value.strip())
    return parts.scheme in {"http", "https"} and bool(parts.netloc)
