/* SoundCraft v2 공통 스크립트
   - 사이트 설정(theme, texts)을 불러와 화면에 적용
   - 관리자 편집 모드: 요소 클릭 -> 속성 패널 -> 즉시 반영 -> 임시저장(자동) / 게시 / 취소 / 이력 복원
*/
(function () {
  var API = '/api/v2';
  var state = { user: null, config: null, draftDirty: false, selectedKey: null, saveTimer: null };

  function $(sel, root) { return (root || document).querySelector(sel); }
  function $all(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }

  function api(method, path, body) {
    var opts = { method: method, headers: {}, credentials: 'same-origin' };
    if (body !== undefined) { opts.headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(body); }
    return fetch(API + path, opts).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (data) {
        if (!r.ok) { var e = new Error(data.detail || ('HTTP ' + r.status)); e.status = r.status; throw e; }
        return data;
      });
    });
  }

  // ---------- 설정 적용 ----------
  function applyConfig(cfg) {
    state.config = cfg;
    var root = document.documentElement.style;
    var t = cfg.theme || {};
    if (t.bg) root.setProperty('--bg', t.bg);
    if (t.accent) { root.setProperty('--pink', t.accent); root.setProperty('--accent', t.accent); }
    if (t.accent2) { root.setProperty('--mint', t.accent2); root.setProperty('--accent2', t.accent2); }
    if (t.text) root.setProperty('--text', t.text);
    var texts = cfg.texts || {};
    $all('[data-edit]').forEach(function (el) {
      var key = el.getAttribute('data-edit');
      if (key.indexOf('texts.') === 0 && texts[key.slice(6)] !== undefined) {
        var tk = key.slice(6);
        el.textContent = texts[tk];
      }
    });
    var ph = $('[data-placeholder-edit]');
    if (ph && texts['home.placeholder']) ph.setAttribute('placeholder', texts['home.placeholder']);
  }

  // 편집 키 -> 현재 값
  function getValue(key) {
    if (!state.config) return '';
    if (key.indexOf('theme.') === 0) return (state.config.theme || {})[key.slice(6)] || '';
    if (key.indexOf('texts.') === 0) return (state.config.texts || {})[key.slice(6)] || '';
    return '';
  }

  function setValue(key, value) {
    if (!state.config) return;
    if (key.indexOf('theme.') === 0) {
      state.config.theme = state.config.theme || {};
      state.config.theme[key.slice(6)] = value;
    } else if (key.indexOf('texts.') === 0) {
      state.config.texts = state.config.texts || {};
      state.config.texts[key.slice(6)] = value;
    }
    applyConfig(state.config); // 즉시 반영
    markDirty();
  }

  // ---------- 임시저장 (디바운스) ----------
  function markDirty() {
    state.draftDirty = true;
    setStatus('저장 중...', true);
    clearTimeout(state.saveTimer);
    state.saveTimer = setTimeout(saveDraft, 600);
  }

  function saveDraft() {
    if (!state.config) return;
    api('PUT', '/site/draft', { config: state.config }).then(function () {
      state.draftDirty = false;
      setStatus('임시저장됨 (아직 게시 전)', true);
    }).catch(function (e) { setStatus('저장 실패: ' + e.message, true); });
  }

  function setStatus(msg, dirty) {
    var el = $('#edit-status');
    if (el) { el.textContent = msg; el.classList.toggle('dirty', !!dirty); }
  }

  // ---------- 편집 모드 ----------
  function setEditing(on) {
    document.body.classList.toggle('editing', on);
    var btn = $('#toggle-edit');
    if (btn) btn.textContent = on ? '편집 끄기' : '편집 모드';
    if (!on) { select(null); $('#history-panel') && $('#history-panel').classList.remove('open'); }
  }

  function select(key) {
    state.selectedKey = key;
    $all('[data-edit].selected').forEach(function (el) { el.classList.remove('selected'); });
    var panel = $('#inspector');
    if (!key) { panel && panel.classList.remove('open'); return; }
    $all('[data-edit="' + key + '"]').forEach(function (el) { el.classList.add('selected'); });
    if (!panel) return;
    panel.classList.add('open');
    $('#i-label').textContent = key;
    var box = $('#i-box');
    box.innerHTML = '';
    var val = getValue(key);
    if (key.indexOf('theme.') === 0) {
      var row = document.createElement('div'); row.className = 'color-row';
      var picker = document.createElement('input'); picker.type = 'color'; picker.value = normalizeHex(val);
      var hex = document.createElement('input'); hex.type = 'text'; hex.value = val;
      picker.addEventListener('input', function () { hex.value = picker.value; setValue(key, picker.value); });
      hex.addEventListener('change', function () { if (/^#[0-9a-fA-F]{6}$/.test(hex.value)) { picker.value = hex.value; setValue(key, hex.value); } });
      row.appendChild(picker); row.appendChild(hex);
      box.appendChild(row);
    } else {
      var ta = document.createElement('textarea'); ta.value = val;
      ta.addEventListener('input', function () { setValue(key, ta.value); });
      box.appendChild(ta);
    }
  }

  function normalizeHex(v) { return /^#[0-9a-fA-F]{6}$/.test(v) ? v : '#000000'; }

  function confirmDiscard() {
    if (!state.draftDirty) return Promise.resolve(true);
    return Promise.resolve(window.confirm('임시저장된 변경을 버리고 게시된 상태로 되돌릴까요?'));
  }

  function discard() {
    confirmDiscard().then(function (ok) {
      if (!ok) return;
      api('POST', '/site/discard').then(function (d) {
        applyConfig(d.config); setStatus('변경을 취소했습니다. 게시된 상태입니다.', false);
        select(null);
      });
    });
  }

  function publish() {
    clearTimeout(state.saveTimer);
    api('PUT', '/site/draft', { config: state.config }).then(function () {
      return api('POST', '/site/publish');
    }).then(function (d) {
      state.draftDirty = false;
      setStatus('게시 완료. 모든 방문자에게 반영됩니다.', false);
    }).catch(function (e) { setStatus('게시 실패: ' + e.message, true); });
  }

  function toggleHistory() {
    var p = $('#history-panel');
    if (!p) return;
    var open = !p.classList.contains('open');
    p.classList.toggle('open', open);
    if (!open) return;
    api('GET', '/site/history').then(function (d) {
      var list = $('#history-list');
      list.innerHTML = '';
      if (!d.items.length) { list.innerHTML = '<p style="color:#a29da8;font-size:13px">아직 게시 이력이 없습니다.</p>'; return; }
      d.items.forEach(function (h) {
        var row = document.createElement('div'); row.className = 'item';
        var label = document.createElement('div');
        label.innerHTML = '<div>' + h.action + '</div><small>' + h.created_at.replace('T', ' ').slice(0, 16) + '</small>';
        var btn = document.createElement('button'); btn.className = 'btn ghost'; btn.textContent = '불러오기';
        btn.addEventListener('click', function () {
          api('POST', '/site/history/' + h.id + '/restore').then(function (r) {
            applyConfig(r.config); setStatus('이력을 임시저장으로 불러왔습니다. 게시해야 반영됩니다.', true);
          });
        });
        row.appendChild(label); row.appendChild(btn); list.appendChild(row);
      });
    });
  }

  // ---------- 초기화 ----------
  function renderUserArea() {
    var area = $('#user-area');
    if (!area) return;
    area.innerHTML = '';
    if (state.user) {
      var who = document.createElement('span'); who.className = 'who';
      who.textContent = state.user.display_name + (state.user.is_admin ? ' (관리자)' : '');
      area.appendChild(who);
      if (state.user.is_admin) {
        var t = document.createElement('button'); t.className = 'btn'; t.id = 'toggle-edit'; t.textContent = '편집 모드';
        t.addEventListener('click', function () { setEditing(!document.body.classList.contains('editing')); });
        area.appendChild(t);
      }
      var out = document.createElement('button'); out.className = 'btn ghost'; out.textContent = '로그아웃';
      out.addEventListener('click', function () { api('POST', '/auth/logout').then(function () { location.reload(); }); });
      area.appendChild(out);
    } else {
      var a = document.createElement('a'); a.className = 'btn primary'; a.href = 'auth.html'; a.textContent = '로그인 / 가입';
      area.appendChild(a);
    }
  }

  function bindEditor() {
    // 편집 가능한 요소 클릭 -> 선택
    document.addEventListener('click', function (e) {
      if (!document.body.classList.contains('editing')) return;
      var el = e.target.closest('[data-edit]');
      if (!el) return;
      e.preventDefault(); e.stopPropagation();
      select(el.getAttribute('data-edit'));
    }, true);
    var pub = $('#publish'); pub && pub.addEventListener('click', publish);
    var disc = $('#discard'); disc && disc.addEventListener('click', discard);
    var hist = $('#history-btn'); hist && hist.addEventListener('click', toggleHistory);
    var close = $('#inspector-close'); close && close.addEventListener('click', function () { select(null); });
  }

  function init() {
    bindEditor();
    api('GET', '/auth/me').then(function (d) {
      state.user = d.user;
      renderUserArea();
      var wantPreview = !!(state.user && state.user.is_admin);
      return api('GET', '/site' + (wantPreview ? '?preview=1' : ''));
    }).then(function (d) {
      applyConfig(d.config);
      if (d.which === 'draft') setStatus('임시저장된 편집본을 보고 있습니다.', true);
    }).catch(function () {
      renderUserArea();
      return api('GET', '/site').then(function (d) { applyConfig(d.config); });
    });
  }

  window.SC = { api: api, state: state };
  document.addEventListener('DOMContentLoaded', init);
})();
