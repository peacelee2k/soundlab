/* /v2 내 장비 화면
   - POST /api/gears/research : AI 조사 (초안만 반환, 저장 안 함)
   - POST /api/gears          : 사용자가 확인한 초안 저장
   - GET  /api/gears          : 내 장비 목록 (로그인 필요)
   - DELETE /api/gears/{key}  : 내 장비 삭제
   - 초안은 서버가 검증한 값만 표시한다. 저장 전 사용자 확인 체크가 필요하다.
   - 사용자 API 키 입력은 두지 않는다 (서버 키 사용). */
(function () {
  var gate = document.getElementById('login-required');
  var body = document.getElementById('gear-body');
  if (!body) return;

  var msg = document.getElementById('g-msg');
  var rForm = document.getElementById('research-form');
  var rName = document.getElementById('r-name');
  var rBtn = document.getElementById('r-btn');
  var rStatus = document.getElementById('r-status');
  var draftCard = document.getElementById('draft-card');
  var draftBody = document.getElementById('draft-body');
  var draftNotes = document.getElementById('draft-notes');
  var sForm = document.getElementById('save-form');
  var dKey = document.getElementById('d-key');
  var dLabel = document.getElementById('d-label');
  var dConfirm = document.getElementById('d-confirm');
  var dSave = document.getElementById('d-save');
  var dDiscard = document.getElementById('d-discard');
  var saveMsg = document.getElementById('save-msg');
  var myList = document.getElementById('my-list');
  var myEmpty = document.getElementById('my-empty');
  var seedList = document.getElementById('seed-list');

  var draft = null;
  var seedGears = [
    { label: 'Guitar Rig', key: 'guitar_rig', kind: '가상 앰프/이펙트' },
    { label: 'Ableton Live', key: 'ableton', kind: 'DAW' },
    { label: 'Kurzweil PC3', key: 'kurzweil', kind: '하드웨어 신디사이저' }
  ];

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function showMsg(text, kind) {
    msg.hidden = !text;
    msg.textContent = text || '';
    msg.style.background = kind === 'err' ? '#ffeef4' : '';
    msg.style.color = kind === 'err' ? '#c4576f' : '';
  }

  function req(method, path, body) {
    var opts = { method: method, credentials: 'same-origin', headers: {} };
    if (body !== undefined) { opts.headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(body); }
    return fetch(path, opts).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (!r.ok) {
          var detail = d.detail;
          if (Array.isArray(detail)) detail = detail.map(function (x) { return x.msg; }).join(', ');
          var e = new Error(detail || ('HTTP ' + r.status));
          e.status = r.status;
          throw e;
        }
        return d;
      });
    });
  }

  function badgeFor(evidence) {
    if (evidence === 'verified') return '<span class="badge fact">출처 확인</span>';
    return '<span class="badge inferred">추정</span>';
  }

  function renderDraft(d) {
    var html = '';
    (d.modules || []).forEach(function (m) {
      html += '<div style="margin:0 0 12px"><b>' + esc(m.name) + '</b>' +
        (m.type_label ? ' <span class="cite">' + esc(m.type_label) + '</span>' : '') +
        '<ul class="list" style="margin-top:6px">';
      m.params.forEach(function (p) {
        var range = (p.min_value != null || p.max_value != null)
          ? ' · 범위 ' + (p.min_value != null ? p.min_value : '?') + '~' + (p.max_value != null ? p.max_value : '?') + (p.unit ? ' ' + esc(p.unit) : '')
          : (p.enum ? ' · 선택값 ' + esc(p.enum.join(', ')) : ' · 범위 미확인');
        var src = p.evidence === 'verified' && p.evidence_url
          ? '<div class="cite">출처: <a href="' + esc(p.evidence_url) + '" target="_blank" rel="noopener" style="color:var(--mint)">' + esc(p.evidence_url) + '</a></div>'
          : (p.evidence_note ? '<div class="cite">근거: ' + esc(p.evidence_note) + '</div>' : '');
        html += '<li><div class="row">' + badgeFor(p.evidence) + '<b>' + esc(p.name) + '</b><span class="cite">' + range + '</span></div>' + src + '</li>';
      });
      html += '</ul></div>';
    });
    draftBody.innerHTML =
      '<div class="cite" style="margin-bottom:10px">' + esc(d.vendor || '제조사 미확인') + ' · ' +
      esc(d.model || '모델 미확인') + ' · ' + esc(d.kind) + '</div>' + html;
  }

  function renderNotes(notes) {
    draftNotes.innerHTML = (notes && notes.length)
      ? '<ul style="margin:12px 0 0;padding-left:20px;font-size:13.5px;color:#6b6572">' +
        notes.map(function (n) { return '<li>' + esc(n) + '</li>'; }).join('') + '</ul>'
      : '';
  }

  function suggestKey(name) {
    var k = String(name || '').toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '');
    if (!/^[a-z]/.test(k)) k = 'gear_' + k;
    return k.slice(0, 40).replace(/_+$/, '');
  }

  function setSaveEnabled() {
    dSave.disabled = !(draft && dConfirm.checked && /^[a-z][a-z0-9_]{2,39}$/.test(dKey.value.trim()) && dLabel.value.trim());
  }

  function research(e) {
    e.preventDefault();
    var name = rName.value.trim();
    if (name.length < 2) { showMsg('장비 이름을 2자 이상 입력해 주세요.', 'err'); return; }
    rBtn.disabled = true;
    rStatus.hidden = false;
    rStatus.textContent = 'AI가 장비를 조사하는 중입니다. 최대 1분 정도 걸릴 수 있습니다...';
    draft = null;
    draftCard.hidden = true;
    showMsg('');
    var providerSel = document.getElementById('r-provider');
    var keyInput = document.getElementById('r-apikey');
    var body = { name: name };
    var provider = providerSel ? providerSel.value : '';
    var key = keyInput ? keyInput.value.trim() : '';
    if (key) { body.provider = provider || 'pickle'; body.api_key = key; }
    else if (provider) { body.provider = provider; }
    req('POST', '/api/gears/research', body).then(function (d) {
      draft = d.draft;
      rStatus.hidden = true;
      draftCard.hidden = false;
      renderDraft(draft);
      renderNotes(d.notes);
      dKey.value = suggestKey(draft.model || name);
      dLabel.value = name;
      dConfirm.checked = false;
      saveMsg.hidden = true;
      setSaveEnabled();
      if (!draft.modules || !draft.modules.length) {
        showMsg('저장 가능한 모듈을 찾지 못했습니다. 다른 이름으로 다시 조사해 보세요.', 'err');
      }
    }).catch(function (err) {
      rStatus.hidden = true;
      showMsg('조사에 실패했습니다: ' + err.message, 'err');
    }).then(function () {
      rBtn.disabled = false;
      if (keyInput) keyInput.value = ''; // 키는 요청이 끝나면 화면에서도 지운다
    });
  }

  function save(e) {
    e.preventDefault();
    if (!draft) return;
    var payload = {
      gear_key: dKey.value.trim(),
      label: dLabel.value.trim(),
      vendor: draft.vendor || '',
      model: draft.model || '',
      version: draft.version || '',
      kind: draft.kind || 'plugin',
      modules: draft.modules.map(function (m) {
        return {
          name: m.name,
          type_label: m.type_label || '',
          params: m.params.map(function (p) {
            return {
              name: p.name, unit: p.unit || '', min_value: p.min_value, max_value: p.max_value,
              enum: p.enum, evidence: p.evidence, evidence_url: p.evidence_url, evidence_note: p.evidence_note
            };
          })
        };
      })
    };
    dSave.disabled = true;
    req('POST', '/api/gears', payload).then(function () {
      showMsg('저장했습니다: ' + payload.label);
      draft = null;
      draftCard.hidden = true;
      rName.value = '';
      return loadMine();
    }).catch(function (err) {
      saveMsg.hidden = false;
      saveMsg.textContent = '저장하지 못했습니다: ' + err.message;
      setSaveEnabled();
    });
  }

  function loadMine() {
    return req('GET', '/api/gears').then(function (d) {
      var gears = d.gears || [];
      myList.innerHTML = gears.map(function (g) {
        var src = g.source === 'user_verified' ? '<span class="badge fact">전부 출처 확인</span>'
          : g.source === 'user_estimated' ? '<span class="badge inferred">일부 추정 포함</span>'
          : '<span class="badge unverified">근거 미확인</span>';
        return '<li><div class="row" style="justify-content:space-between">' +
          '<div><b>' + esc(g.label) + '</b> <span class="cite">' + esc(g.gear_key) + '</span> ' + src + '</div>' +
          '<button class="btn ghost sm" data-del="' + esc(g.gear_key) + '">삭제</button></div></li>';
      }).join('');
      myEmpty.hidden = gears.length > 0;
      Array.prototype.forEach.call(myList.querySelectorAll('[data-del]'), function (btn) {
        btn.addEventListener('click', function () {
          var key = btn.getAttribute('data-del');
          if (!confirm('이 장비를 삭제할까요? 되돌릴 수 없습니다.')) return;
          req('DELETE', '/api/gears/' + encodeURIComponent(key)).then(function () {
            showMsg('삭제했습니다: ' + key);
            return loadMine();
          }).catch(function (err) { showMsg('삭제하지 못했습니다: ' + err.message, 'err'); });
        });
      });
    });
  }

  function renderSeeds() {
    seedList.innerHTML = seedGears.map(function (g) {
      return '<li><b>' + esc(g.label) + '</b> <span class="cite">' + esc(g.kind) + ' · 기본 제공 · AI 추천과 스튜디오에서 사용</span></li>';
    }).join('');
  }

  dConfirm.addEventListener('change', setSaveEnabled);
  dKey.addEventListener('input', setSaveEnabled);
  dLabel.addEventListener('input', setSaveEnabled);
  dDiscard.addEventListener('click', function () {
    draft = null; draftCard.hidden = true; saveMsg.hidden = true;
  });
  rForm.addEventListener('submit', research);
  sForm.addEventListener('submit', save);

  renderSeeds();
  // 로그인 상태 확인 후 화면 표시
  fetch('/api/v2/auth/me', { credentials: 'same-origin' }).then(function (r) {
    return r.json().catch(function () { return {}; }).then(function (d) {
      if (!r.ok || !d || !d.user) { gate.hidden = false; return; }
      body.hidden = false;
      return loadMine();
    });
  }).catch(function () { gate.hidden = false; });
})();
