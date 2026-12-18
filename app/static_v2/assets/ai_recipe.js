/* /v2 사운드 스튜디오: AI 추천 시작값 패널
   - POST /api/v2/recipe/generate 로 추천 시작값을 받는다.
   - 결과는 읽기 전용으로 표시한다. 기존 노브/저장 흐름(studio.js)과 섞지 않는다.
   - 항상 "원곡 설정 아님" 라벨을 보여준다. 거부된 항목과 실패 사유를 숨기지 않는다.
*/
(function () {
  var gearSel = document.getElementById('gear');
  var descEl = document.getElementById('ai-desc');
  var countEl = document.getElementById('ai-count');
  var btn = document.getElementById('ai-generate');
  var msg = document.getElementById('ai-msg');
  var out = document.getElementById('ai-result');
  var gearLabel = document.getElementById('ai-gear-label');
  if (!btn || !descEl) return;

  var GEAR_NAMES = { guitar_rig: 'Guitar Rig', ableton: 'Ableton', kurzweil: 'Kurzweil' };
  var ERROR_TEXT = {
    no_api_key: 'AI 키가 설정되지 않았습니다. 관리자에게 .env 설정을 요청해 주세요.',
    timeout: 'AI 응답 시간이 초과되었습니다. 잠시 후 다시 시도해 주세요.',
    network: 'AI 서버에 연결하지 못했습니다. 네트워크를 확인해 주세요.',
    auth: 'AI 인증에 실패했습니다. 키 설정을 확인해 주세요.',
    rate_limit: 'AI 사용량 한도에 도달했습니다. 잠시 후 다시 시도해 주세요.',
    http_error: 'AI 요청이 실패했습니다.',
    bad_response: 'AI 응답 형식이 예상과 다릅니다. 다시 시도해 주세요.',
    invalid_json: 'AI 응답을 해석하지 못했습니다. 다시 시도해 주세요.',
    no_valid_parameters: 'AI가 제안한 값이 허용 목록과 범위 검증을 통과하지 못했습니다. 다시 생성해 보세요.',
    gear_not_supported: '지원하지 않는 장비입니다.',
    empty_description: '사운드 설명을 입력해 주세요.',
    unsupported_provider: '지원하지 않는 AI 설정입니다.'
  };

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function setMsg(text, kind) {
    msg.hidden = !text;
    msg.textContent = text || '';
    msg.style.background = kind === 'err' ? '#ffeef4' : '';
    msg.style.color = kind === 'err' ? '#c4576f' : '';
  }

  function list(items) {
    if (!items || !items.length) return '<li>없음</li>';
    return items.map(function (t) { return '<li>' + esc(t) + '</li>'; }).join('');
  }

  var REASON_TEXT = {
    module_not_in_whitelist: '허용 목록에 없는 모듈',
    not_in_whitelist: '허용 목록에 없는 파라미터',
    out_of_range: '허용 범위를 벗어남',
    not_numeric: '숫자가 아닌 값',
    not_in_enum: '허용되지 않은 선택값',
    empty: '값이 비어 있음',
    duplicate: '중복 항목',
    invalid_block: '형식이 잘못된 모듈',
    invalid_param: '형식이 잘못된 파라미터',
    gear_not_supported: '지원하지 않는 장비',
    no_signal_chain: '신호 체인이 없음'
  };

  function renderResult(d) {
    var html = '';
    // 라벨은 항상 표시한다
    html += '<div class="card" style="margin-top:14px;border-style:dashed">';
    html += '<div class="row" style="gap:8px;flex-wrap:wrap">' +
      '<span class="badge inferred">AI 추천 시작값</span>' +
      '<span class="cite">' + esc(d.label) + '</span></div>';

    if (d.status === 'error') {
      var code = d.error && d.error.code;
      html += '<p style="color:#c4576f;margin:10px 0 0;font-size:14px">' +
        esc(ERROR_TEXT[code] || (d.error && d.error.message) || '생성에 실패했습니다.') + '</p>';
      if (d.rejected && d.rejected.length) html += rejectedHtml(d.rejected);
      html += '</div>';
      out.innerHTML = html;
      return;
    }

    if (d.notice) setMsg(d.notice, '');

    html += '<h4 style="margin:12px 0 6px">추천 체인 (' + esc(d.gear_label) + ')</h4>';
    (d.recipe.signal_chain || []).forEach(function (block) {
      html += '<div style="margin:0 0 10px"><b>' + esc(block.module_name) + '</b>' +
        ' <span class="cite">' + esc(block.module_type) + '</span><ul style="margin:4px 0 0;padding-left:20px;font-size:14px;color:#6b6572">';
      block.parameters.forEach(function (p) {
        // AI 가 값에 이미 단위를 넣은 경우("3.5 dB")에는 단위를 한 번 더 붙이지 않는다
        var valueText = String(p.value == null ? '' : p.value);
        var unitText = p.unit && valueText.toLowerCase().indexOf(String(p.unit).toLowerCase()) === -1 ? ' ' + p.unit : '';
        html += '<li><b>' + esc(p.name) + '</b> = ' + esc(valueText) + esc(unitText) +
          (p.source === 'estimated' ? ' <span class="cite">(추정 범위)</span>' : '') +
          (p.purpose ? '<br><span class="cite">' + esc(p.purpose) + '</span>' : '') + '</li>';
      });
      html += '</ul></div>';
    });

    if (d.info_blocks && d.info_blocks.length) {
      html += '<h4 style="margin:12px 0 6px">설명 항목 (파라미터 아님)</h4><ul style="margin:0;padding-left:20px;font-size:14px;color:#6b6572">' +
        d.info_blocks.map(function (b) { return '<li>' + esc(b.module_name) + (b.parameters && b.parameters.length ? ': ' + esc(b.parameters.map(function (p) { return p.name + ' ' + p.value; }).join(', ')) : '') + '</li>'; }).join('') +
        '</ul>';
    }

    html += '<h4 style="margin:12px 0 6px">불확실한 점</h4><ul style="margin:0;padding-left:20px;font-size:14px;color:#6b6572">' + list(d.uncertainty) + '</ul>';
    html += '<h4 style="margin:12px 0 6px">근거</h4><ul style="margin:0;padding-left:20px;font-size:14px;color:#6b6572">' + list(d.basis) + '</ul>';
    if (d.rejected && d.rejected.length) html += rejectedHtml(d.rejected);
    html += '<p class="cite" style="margin:12px 0 0">이 값은 시작점입니다. 노브로 조정하고, 저장 전에 직접 들어 보세요.</p>';
    html += '</div>';
    out.innerHTML = html;
  }

  function rejectedHtml(rej) {
    return '<details style="margin-top:12px"><summary style="cursor:pointer;font-size:14px;color:#6b6572">제외된 항목 ' + rej.length + '개</summary>' +
      '<ul style="margin:6px 0 0;padding-left:20px;font-size:13px;color:#6b6572">' +
      rej.map(function (r) {
        return '<li>' + esc(r.module_name || '-') + ' / ' + esc(r.param_name || '-') + ' = ' + esc(r.value || '') +
          ' <span class="cite">(' + esc(REASON_TEXT[r.reason] || r.reason) + ')</span></li>';
      }).join('') + '</ul></details>';
  }

  function updateCount() {
    countEl.textContent = descEl.value.length + ' / 1000';
  }

  function syncGear() {
    gearLabel.textContent = GEAR_NAMES[gearSel.value] || gearSel.value;
  }

  function generate() {
    var desc = descEl.value.trim();
    if (!desc) { setMsg('사운드 설명을 입력해 주세요.', 'err'); return; }
    btn.disabled = true;
    setMsg('AI가 추천 값을 만드는 중입니다. 최대 1분 정도 걸릴 수 있습니다...');
    out.innerHTML = '';
    var providerSel = document.getElementById('ai-provider');
    var keyInput = document.getElementById('ai-apikey');
    var payload = { gear: gearSel.value, description: desc };
    var provider = providerSel ? providerSel.value : '';
    var key = keyInput ? keyInput.value.trim() : '';
    if (key) { payload.provider = provider || 'pickle'; payload.api_key = key; }
    else if (provider) { payload.provider = provider; }
    fetch('/api/v2/recipe/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify(payload)
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (r.status === 401) throw new Error('로그인 후 사용할 수 있습니다.');
        if (r.status === 422) throw new Error('입력을 확인해 주세요 (1000자 이하).');
        if (!r.ok) throw new Error(d.detail || ('HTTP ' + r.status));
        return d;
      });
    }).then(function (d) {
      if (d.status === 'ready' || d.status === 'partial') {
        setMsg(d.status === 'partial' ? d.notice : '');
      } else {
        setMsg('');
      }
      renderResult(d);
    }).catch(function (err) {
      setMsg('추천 값을 만들지 못했습니다: ' + err.message, 'err');
    }).then(function () {
      btn.disabled = false;
      if (keyInput) keyInput.value = ''; // 키는 요청이 끝나면 화면에서도 지운다
    });
  }

  function buildSoundDescription(analysis, soundId) {
    if (!analysis || !Array.isArray(analysis.key_sounds)) return '';
    var ks = null;
    for (var i = 0; i < analysis.key_sounds.length; i++) {
      if (analysis.key_sounds[i] && analysis.key_sounds[i].sound_id === soundId) {
        ks = analysis.key_sounds[i];
        break;
      }
    }
    if (!ks) return '';
    var parts = [];
    if (analysis.track_title || analysis.artist) {
      parts.push((analysis.track_title || '') + (analysis.artist ? ' - ' + analysis.artist : ''));
    }
    var head = ks.name || soundId;
    if (ks.instrument_type && ks.instrument_type !== 'Unknown') head += ' (' + ks.instrument_type + ')';
    parts.push('대표 사운드: ' + head);
    if (ks.role_in_mix) parts.push('역할: ' + ks.role_in_mix);
    if (ks.tonal_characteristics) parts.push('음색/질감: ' + ks.tonal_characteristics);
    if (ks.playing_technique) parts.push('연주 기법: ' + ks.playing_technique);
    if (Array.isArray(ks.effects_applied) && ks.effects_applied.length) {
      parts.push('이펙트: ' + ks.effects_applied.join(', '));
    }
    return parts.join('. ').slice(0, 1000);
  }

  function prefillFromSoundParam() {
    var soundId = '';
    try { soundId = new URLSearchParams(location.search).get('sound') || ''; } catch (_) {}
    if (!soundId || descEl.value.trim()) return;

    function applyAnalysis(analysis) {
      if (descEl.value.trim()) return;
      var text = buildSoundDescription(analysis, soundId);
      if (text) {
        descEl.value = text;
        updateCount();
      }
    }

    var cached = null;
    try { cached = JSON.parse(sessionStorage.getItem('sc_v2_last_analysis') || 'null'); } catch (_) {}
    if (cached) {
      applyAnalysis(cached);
      return;
    }
    fetch('/api/v2/analysis', { credentials: 'same-origin' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { if (d && d.analysis) applyAnalysis(d.analysis); })
      .catch(function () {});
  }

  descEl.addEventListener('input', updateCount);
  gearSel.addEventListener('change', syncGear);
  btn.addEventListener('click', generate);
  prefillFromSoundParam();
  updateCount();
  syncGear();
})();
