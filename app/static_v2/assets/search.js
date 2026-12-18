/* /v2 검색 화면: 기존 /api/search 를 그대로 호출하고 결과를 근거 뱃지와 함께 렌더링한다. */
(function () {
  var form = document.getElementById('search-form');
  if (!form) return;
  var msg = document.getElementById('s-msg');
  var result = document.getElementById('s-result');
  var empty = document.getElementById('s-empty');

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function badge(status) {
    var cls = { FACT: 'fact', INFERRED: 'inferred', UNVERIFIED: 'unverified' }[status] || 'unverified';
    return '<span class="badge ' + cls + '">' + esc(status) + '</span>';
  }

  // 분석 항목 한 줄 (AnalysisItem, v2). 내용이 없는 항목은 그리지 않는다.
  function item(it) {
    if (!it || !it.content) return '';
    var src = (it.sources && it.sources.length)
      ? '<div class="cite">출처: ' + esc(it.sources.map(function (s) { return s.title; }).join(', ')) + '</div>' : '';
    return '<li><div class="row">' + badge(it.status) + '<b>' + esc(it.label) + '</b></div>' +
      '<div>' + esc(it.content) + '</div>' + src + '</li>';
  }

  // 섹션 카드. 보여 줄 항목이 없으면 카드 자체를 만들지 않는다.
  function section(sec) {
    var rows = (sec.items || []).map(item).filter(Boolean);
    if (!rows.length) return '';
    return '<div class="card" style="margin-bottom:16px"><h4>' + esc(sec.title) + '</h4><ul class="list">' +
      rows.join('') + '</ul></div>';
  }

  function render(data) {
    var cover = data.cover_url
      ? '<img class="cover" src="' + esc(data.cover_url) + '" alt="앨범 이미지" loading="lazy" onerror="this.remove()">'
      : '<div class="cover placeholder" aria-hidden="true">♪</div>';
    var head = '<div class="card head-card" style="margin-bottom:16px">' + cover +
      '<div><h4 style="font-size:18px;margin:0">' + esc(data.track_title) +
      ' <span style="color:#6b6572;font-weight:600">· ' + esc(data.artist) + '</span></h4>' +
      '<div class="cite">' + esc(data.release_year || '') + ' ' + esc(data.genre || '') +
      ' · 분석 엔진: ' + esc(data.analyzer_provider) + '</div></div></div>';
    var body = (data.sections || []).map(section).join('');
    // 공식 크레딧 (raw_facts_collected): 있으면 출처와 함께, 없으면 추정 기반임을 밝힌다
    var facts = data.raw_facts_collected || [];
    var creditsHtml = '<div class="card" style="margin-bottom:16px"><h4>공식 데이터 크레딧</h4>' +
      (facts.length
        ? '<ul class="list">' + facts.map(function (f) {
            return '<li><div class="cite">' + esc(String(f.category || '').toUpperCase()) + ' · ' + esc(f.field) + '</div>' +
              '<div>' + esc(f.value) + '</div><div class="cite">출처: ' + esc(f.source) + '</div></li>';
          }).join('') + '</ul>'
        : '<p class="sub" style="margin:0">확인된 공식 데이터베이스 크레딧이 없습니다. 추정 기반 분석입니다.</p>') +
      '</div>';

    // 대표 사운드 (key_sounds): 사운드별로 스튜디오를 연다
    var sounds = data.key_sounds || [];
    var notes = data.key_sound_notes || [];
    var soundsHtml = '';
    if (sounds.length) {
      soundsHtml = '<h2 style="font-size:17px;margin:0 0 10px">대표 사운드</h2><div class="grid-2" style="margin-bottom:16px">' +
        sounds.map(function (ks, idx) {
          var srcLabel = ks.evidence_source ? '출처: ' + ks.evidence_source : '출처 없음';
          var quote = ks.evidence_quote ? '<div class="cite">근거 문장: “' + esc(ks.evidence_quote) + '”</div>' : '';
          var fx = (ks.effects_applied || []).join(', ');
          return '<div class="card"><h4 style="margin:0 0 4px">' + (idx + 1) + '. ' + esc(ks.name) + '</h4>' +
            '<div class="cite">' + esc(ks.instrument_type) + ' · [자료 언급 기반] · ' + esc(srcLabel) + '</div>' + quote +
            '<ul class="list" style="margin-top:10px">' +
            '<li><b>믹스 내 역할</b><div>' + esc(ks.role_in_mix) + '</div></li>' +
            '<li><b>음색 및 질감</b><div>' + esc(ks.tonal_characteristics) + '</div></li>' +
            '<li><b>연주 기법</b><div>' + esc(ks.playing_technique) + '</div></li>' +
            '<li><b>핵심 이펙트</b><div>' + esc(fx) + '</div></li></ul>' +
            '<a class="btn mint sm" style="margin-top:12px" href="studio.html?sound=' + encodeURIComponent(ks.sound_id || '') + '">이 사운드 스튜디오에서 구현</a>' +
            '</div>';
        }).join('') + '</div>';
    } else if (notes.length) {
      soundsHtml = '<div class="card" style="margin-bottom:16px"><h4 style="margin:0 0 4px">대표 사운드</h4>' +
        notes.map(function (n) { return '<p class="sub" style="margin:0">' + esc(n) + '</p>'; }).join('') + '</div>';
    }

    if (!body) {
      body = '<div class="card" style="margin-bottom:16px"><p class="sub" style="margin:0">수집된 자료에서 확인된 분석 항목이 없습니다.</p></div>';
    }
    result.innerHTML = head + creditsHtml + soundsHtml + body;
  }

  // 사용자 API 키 입력칸 (선택). 저장소(localStorage, sessionStorage)에는 절대 쓰지 않는다.
  var providerSel = document.getElementById('s-provider');
  var keyInput = document.getElementById('s-apikey');

  function buildBody(title, artist) {
    var body = { title: title, artist: artist };
    var provider = providerSel ? providerSel.value : '';
    var key = keyInput ? keyInput.value.trim() : '';
    if (key) {
      body.provider = provider; // 키가 있으면 제공자도 반드시 함께 보낸다
      body.api_key = key;
    } else if (provider) {
      body.provider = provider; // 키 없이 제공자만 고르면 서버 키 + 로그인 필요
    }
    return body;
  }

  function runSearch(title, artist) {
    msg.hidden = false; msg.textContent = '분석 중입니다. 외부 자료를 수집하므로 몇 초 걸릴 수 있습니다...';
    result.innerHTML = ''; empty && (empty.hidden = true);
    fetch('/api/search', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin',
      body: JSON.stringify(buildBody(title, artist))
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (!r.ok) throw new Error(d.detail || ('HTTP ' + r.status));
        return d;
      });
    }).then(function (d) {
      msg.hidden = true;
      render(d.data);
      // 스튜디오 저장에 쓰도록 분석 결과를 탭 세션에 보관
      try { sessionStorage.setItem('sc_v2_last_analysis', JSON.stringify(d.data)); } catch (_) {}
      // 로그인한 경우 서버에도 보관 (탭을 닫아도 스튜디오에서 다시 불러올 수 있게)
      fetch('/api/v2/analysis', {
        method: 'PUT', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin',
        body: JSON.stringify({ analysis: d.data })
      }).catch(function () { /* 비로그인이거나 네트워크 오류: 탭 세션만 사용 */ });
    }).catch(function (err) {
      msg.hidden = false; msg.textContent = '분석에 실패했습니다: ' + err.message;
    }).then(function () {
      // 요청이 끝나면 입력한 키를 화면에서도 지운다
      if (keyInput) keyInput.value = '';
    });
  }

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    runSearch(document.getElementById('s-title').value.trim(), document.getElementById('s-artist').value.trim());
  });

  // 홈의 샘플 칩 등에서 ?title=&artist= 로 들어오면 바로 분석한다.
  var q = new URLSearchParams(location.search);
  if (q.get('title') && q.get('artist')) {
    document.getElementById('s-title').value = q.get('title');
    document.getElementById('s-artist').value = q.get('artist');
    runSearch(q.get('title'), q.get('artist'));
  }
})();
