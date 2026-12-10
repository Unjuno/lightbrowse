"""Fixed page-side JavaScript used by the Qt browser adapter.

These scripts only collect bounded observations or resolve previously offered
targets. Typed browser actions remain dispatched by ``QtBrowser``.
"""

_FRAME_DOCUMENTS_JS = r"""
function openShadowRoots(doc) {
  const roots = [doc];
  const seen = new Set(roots);
  let scanned = 0;
  let limited = false;
  for (let index = 0; index < roots.length; index++) {
    for (const element of roots[index].querySelectorAll('*')) {
      if (++scanned > 20000) { limited = true; break; }
      const root = element.shadowRoot;
      if (root && !seen.has(root)) { roots.push(root); seen.add(root); }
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
    let label = (referencedLabel || el.getAttribute('aria-label') || nativeLabel || visibleLabel
        || el.getAttribute('placeholder') || el.getAttribute('title') || '').trim().replace(/\s+/g, ' ').slice(0, 120);
    // Some rich-text editors hide their labeled textarea and expose an
    // unlabeled contenteditable surface beside it. Inherit the hidden field's
    // accessible name only when the nearest shared wrapper has exactly one
    // named hidden text control; do not guess across unrelated controls.
    if (!label && el.isContentEditable) {
      let wrapper = el.parentElement;
      for (let depth = 0; wrapper && depth < 8 && !label; depth++, wrapper = wrapper.parentElement) {
        const namedHiddenControls = [...wrapper.querySelectorAll('textarea,input:not([type]),input[type="text"]')]
          .filter(control => {
            if (control === el) return false;
            const controlStyle = doc.defaultView.getComputedStyle(control);
            const controlRect = control.getBoundingClientRect();
            const hidden = controlStyle.display === 'none' || controlStyle.visibility === 'hidden'
              || controlRect.width <= 0 || controlRect.height <= 0;
            if (!hidden) return false;
            const ids = (control.getAttribute('aria-labelledby') || '').split(/\s+/);
            const labelled = ids.map(id => (root.getElementById?.(id) || doc.getElementById(id))?.textContent?.trim() || '')
              .filter(Boolean).join(' ');
            const native = Array.from(control.labels || [], item => item.textContent.trim()).filter(Boolean).join(' ');
            return Boolean((labelled || control.getAttribute('aria-label') || native
              || control.getAttribute('placeholder') || control.getAttribute('title') || '').trim());
          });
        if (namedHiddenControls.length === 1) {
          const control = namedHiddenControls[0];
          const ids = (control.getAttribute('aria-labelledby') || '').split(/\s+/);
          const labelled = ids.map(id => (root.getElementById?.(id) || doc.getElementById(id))?.textContent?.trim() || '')
            .filter(Boolean).join(' ');
          const native = Array.from(control.labels || [], item => item.textContent.trim()).filter(Boolean).join(' ');
          label = (labelled || control.getAttribute('aria-label') || native
            || control.getAttribute('placeholder') || control.getAttribute('title') || '').trim();
        }
      }
      label = label.replace(/\s+/g, ' ').slice(0, 120);
    }
    if (candidates.length >= 120) { omitted++; continue; }
    const id = `${token}:e${candidates.length}`;
    el.setAttribute('data-lightbrowse-id', id);
    const options = tag === 'select' ? [...el.options].filter(o => !o.disabled).map(o => o.textContent.trim()).slice(0, 30) : [];
    const media = ['VIDEO','AUDIO'].includes(el.tagName) ? {paused: el.paused, currentTime: el.currentTime, duration: Number.isFinite(el.duration) ? el.duration : null, readyState: el.readyState, networkState: el.networkState, errorCode: el.error?.code ?? null, muted: el.muted, volume: el.volume, primary: el.tagName === 'VIDEO' && Boolean(el.closest('#movie_player'))} : null;
    let linkHost = '';
    let linkPath = '';
    if (tag === 'a' && el.href) {
      try {
        const u = new URL(el.href);
        if ((u.protocol === 'http:' || u.protocol === 'https:') && u.origin === location.origin) {
          linkHost = u.host;
          linkPath = u.pathname.slice(0, 180);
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
    // Test the center of the portion that is actually inside this document's
    // viewport. A large editor can extend below the fold while remaining
    // directly clickable; using its offscreen geometric center makes
    // elementFromPoint return null and incorrectly marks the whole control as
    // occluded.
    const hitLeft = Math.max(rect.left, 0);
    const hitTop = Math.max(rect.top, 0);
    const hitRight = Math.min(rect.right, doc.defaultView.innerWidth);
    const hitBottom = Math.min(rect.bottom, doc.defaultView.innerHeight);
    const hit = hitRight > hitLeft && hitBottom > hitTop
      ? doc.elementFromPoint((hitLeft + hitRight) / 2, (hitTop + hitBottom) / 2)
      : null;
    const rootNode = el.getRootNode();
    const shadowHost = rootNode && rootNode.host;
    const centerReceivesPointer = Boolean(hit && (hit === el || el.contains(hit) || hit === shadowHost));
    candidates.push({id, role, label, tag, type: el.getAttribute('type') || '', linkHost, linkPath, searchSameOrigin, formValue, rect: {x: rect.x + x, y: rect.y + y, width: rect.width, height: rect.height}, options, media, occluded: !centerReceivesPointer});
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
        linkPath: destination.pathname.slice(0, 180), searchSameOrigin: null, formValue: null, occluded: false,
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
