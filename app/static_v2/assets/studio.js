/* /v2 사운드 스튜디오
   - 기존 /api/recipe/fuzz 로 레시피(신호 체인)를 불러온다.
   - 파라미터 값을 입력칸으로 수정할 수 있다. AI 기본값과 다른 값만 수정 기록으로 저장된다.
   - 저장: 검색 화면에서 분석한 곡(sessionStorage) + 수정값을 기존 POST /api/library/save 로 보낸다.
*/
(function () {
  var chainEl = document.getElementById('chain');
  if (!chainEl) return;
  var gearSel = document.getElementById('gear');
  var msg = document.getElementById('g-msg');
  var mName = document.getElementById('m-name');
  var mType = document.getElementById('m-type');
  var mParams = document.getElementById('m-params');
  var saveBar = document.getElementById('save-bar');
  var recipe = null;
  var baseline = null;          // AI 기본값 스냅샷 (장비 변경 시 비교용)
  var selectedIdx = 0;
  var edits = {};               // key: "order|param" -> { module_order, param_name, user_value }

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

  function lastAnalysis() {
    try { return JSON.parse(sessionStorage.getItem('sc_v2_last_analysis') || 'null'); } catch (_) { return null; }
  }

  // 탭 세션에 없으면 서버에 저장된 최근 분석을 불러온다 (로그인 상태에서만 동작)
  function restoreAnalysis() {
    if (lastAnalysis()) return Promise.resolve(lastAnalysis());
    return fetch('/api/v2/analysis', { credentials: 'same-origin' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (d && d.analysis) {
          try { sessionStorage.setItem('sc_v2_last_analysis', JSON.stringify(d.analysis)); } catch (_) {}
          return d.analysis;
        }
        return null;
      })
      .catch(function () { return null; });
  }

  function renderChain() {
    chainEl.innerHTML = '';
    recipe.signal_chain.forEach(function (block, idx) {
      if (idx > 0) {
        var arr = document.createElement('span'); arr.className = 'arrow'; arr.textContent = '→';
        chainEl.appendChild(arr);
      }
      var m = document.createElement('div');
      m.className = 'module';
      m.dataset.index = String(idx);
      m.innerHTML = '<div class="mname">' + esc(block.module_name) + '</div>' +
        '<div class="mdesc">' + esc(block.module_type) + '</div>';
      m.addEventListener('click', function () { select(idx); });
      chainEl.appendChild(m);
    });
    select(0);
  }

  function editKey(order, name) { return order + '|' + name; }

  // "+2.5", "-48", "8.5" 같은 값에서 숫자만 뽑는다. 숫자가 아니면 null.
  function parseNumber(v) {
    var s = String(v).trim();
    if (!/^[+-]?\d+(\.\d+)?$/.test(s)) return null;
    return parseFloat(s);
  }

  // 서버가 준 장비별 범위(/api/v2/recipe-ranges). key: "order|param"
  var rangeMap = {};

  // 범위 정보가 없을 때만 쓰는 임시 범위 (기본값 기준)
  function fallbackRange(base) {
    var span = Math.max(Math.abs(base), 1) * 2;
    return { min: base - span, max: base + span, step: span / 100, source: 'estimated' };
  }

  // 드래그 / 휠 / 화살표 키로 조작하는 노브.
  function makeKnob(p, base, current, format, commit, rangeInfo) {
    var range = rangeInfo || fallbackRange(base);
    var value = parseFloat(current);
    var step = range.step || (range.max - range.min) / 200;
    var wrap = document.createElement('div');
    wrap.className = 'knob-wrap';
    wrap.innerHTML =
      '<div class="row" style="justify-content:space-between"><b style="font-size:14px">' + esc(p.name) +
      '</b><span class="cite">AI 기본값 ' + esc(p.value) + ' ' + esc(p.unit) + '</span></div>' +
      '<div style="font-size:13px;color:#6b6572">' + esc(p.purpose) + '</div>' +
      '<div style="font-size:12.5px;color:#a29da8;margin:2px 0 6px">팁: ' + esc(p.tuning_tip) + '</div>';
    var knob = document.createElement('div');
    knob.className = 'knob-ui';
    knob.tabIndex = 0;
    knob.setAttribute('role', 'slider');
    knob.setAttribute('aria-label', p.name);
    var dial = document.createElement('div'); dial.className = 'knob-dial';
    var readout = document.createElement('div'); readout.className = 'knob-read';
    knob.appendChild(dial); knob.appendChild(readout);
    wrap.appendChild(knob);
    var srcLabel = { spec: '사양 기준 범위', 'spec+widened': '사양 범위(기본값 포함하도록 확장)', estimated: '추정 범위 (사양 문서에 없음)' }[range.source] || '추정 범위';
    var rangeTxt = document.createElement('div');
    rangeTxt.className = 'cite';
    rangeTxt.style.marginTop = '4px';
    rangeTxt.textContent = srcLabel + ': ' + range.min + ' ~ ' + range.max + (p.unit ? ' ' + p.unit : '');
    wrap.appendChild(rangeTxt);

    function clamp(v) { return Math.min(range.max, Math.max(range.min, v)); }
    function paint() {
      var t = (value - range.min) / (range.max - range.min);
      var deg = -135 + t * 270;
      dial.style.transform = 'rotate(' + deg + 'deg)';
      knob.setAttribute('aria-valuenow', String(value));
      readout.textContent = format(value);
    }
    // format(value)는 표시와 저장에 같은 문자열을 쓴다 (원래 값의 소수 자릿수 기준).
    function apply(next) {
      // 부동소수 오차 제거: 표시 자릿수에 맞춰 반올림한 값을 상태로 쓴다
      value = parseFloat(format(clamp(next)));
      paint();
      commit(format(value));
    }
    paint();

    var dragStartY = null, dragStartVal = null;
    knob.addEventListener('pointerdown', function (e) {
      dragStartY = e.clientY; dragStartVal = value; knob.setPointerCapture(e.pointerId);
    });
    knob.addEventListener('pointermove', function (e) {
      if (dragStartY === null) return;
      apply(dragStartVal + (dragStartY - e.clientY) * step);
    });
    knob.addEventListener('pointerup', function () { dragStartY = null; });
    knob.addEventListener('wheel', function (e) {
      e.preventDefault();
      apply(value + (e.deltaY < 0 ? step * 4 : -step * 4));
    }, { passive: false });
    // 더블클릭: AI 기본값으로 되돌린다 (수정 기록도 제거)
    knob.addEventListener('dblclick', function () {
      value = base;
      paint();
      commit(String(p.value));
    });
    knob.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowUp' || e.key === 'ArrowRight') { e.preventDefault(); apply(value + step * 4); }
      if (e.key === 'ArrowDown' || e.key === 'ArrowLeft') { e.preventDefault(); apply(value - step * 4); }
    });
    return wrap;
  }

  function select(idx) {
    selectedIdx = idx;
    Array.prototype.forEach.call(chainEl.querySelectorAll('.module'), function (el) {
      el.classList.toggle('sel', Number(el.dataset.index) === idx);
    });
    var block = recipe.signal_chain[idx];
    if (!block) { selectedIdx = null; mName.textContent = ''; mType.textContent = ''; mParams.innerHTML = ''; return; }
    mName.textContent = block.module_name;
    mType.textContent = block.module_type;
    mParams.innerHTML = '';
    block.parameters.forEach(function (p) {
      var key = editKey(block.order, p.name);
      var current = edits[key] ? edits[key].user_value : String(p.value);
      var row = document.createElement('div');
      row.style.cssText = 'margin:0 0 14px';
      row.innerHTML =
        '<div class="row" style="justify-content:space-between"><b style="font-size:14px">' + esc(p.name) +
        '</b><span class="cite">AI 기본값 ' + esc(p.value) + ' ' + esc(p.unit) + '</span></div>' +
        '<div style="font-size:13px;color:#6b6572">' + esc(p.purpose) + '</div>' +
        '<div style="font-size:12.5px;color:#a29da8;margin:2px 0 6px">팁: ' + esc(p.tuning_tip) + '</div>';
      function commit(v) {
        v = String(v).trim();
        if (v === '' || v === String(p.value)) {
          delete edits[key];
        } else {
          edits[key] = { module_order: block.order, param_name: p.name, user_value: v };
        }
        updateSaveBar();
      }

      var num = parseNumber(current);
      if (num !== null) {
        var decimals = (String(p.value).split('.')[1] || '').length;
        var format = function (v) { return v.toFixed(decimals); };
        var info = rangeMap[editKey(block.order, p.name)] || null;
        row.appendChild(makeKnob(p, num, current, format, commit, info));
      } else {
        var input = document.createElement('input');
        input.className = 'field';
        input.style.height = '38px';
        input.value = current;
        input.setAttribute('aria-label', p.name);
        input.addEventListener('input', function () { commit(input.value); });
        row.appendChild(input);
      }
      mParams.appendChild(row);
    });
  }

  function renderSide() {
    var order = document.getElementById('tune-order');
    var notes = document.getElementById('notes');
    order.innerHTML = (recipe.tuning_order || []).map(function (t) { return '<li>' + esc(t) + '</li>'; }).join('');
    notes.innerHTML = (recipe.adjustment_notes || []).map(function (t) { return '<li>' + esc(t) + '</li>'; }).join('') || '<li>조정 메모가 없습니다.</li>';
  }

  function updateSaveBar() {
    var n = Object.keys(edits).length;
    var analysis = lastAnalysis();
    var txt = n ? ('수정한 값 ' + n + '개') : '수정한 값이 없습니다';
    saveBar.querySelector('[data-count]').textContent = txt;
    var btn = saveBar.querySelector('button.primary');
    btn.disabled = !analysis || !!(recipe && recipe.unset);
    saveBar.querySelector('[data-hint]').textContent = analysis
      ? ('저장 대상: ' + analysis.track_title + ' · ' + analysis.artist)
      : '먼저 "음악 검색"에서 곡을 분석해 주세요. 분석한 곡이 있어야 사운드를 저장할 수 있습니다.';
  }

  // 저장 시 함께 보낼 사운드 메모
  function memoText() {
    var el = document.getElementById('sound-memo');
    return el ? el.value.trim() : '';
  }

  function findKeySound(soundId) {
    var analysis = lastAnalysis();
    if (!analysis || !Array.isArray(analysis.key_sounds)) return null;
    for (var i = 0; i < analysis.key_sounds.length; i++) {
      if (analysis.key_sounds[i] && analysis.key_sounds[i].sound_id === soundId) {
        return analysis.key_sounds[i];
      }
    }
    return null;
  }

  function load() {
    showMsg('레시피를 불러오는 중...');
    var getJSON = function (url) {
      return fetch(url, { credentials: 'same-origin' }).then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (d) {
          if (!r.ok) {
            var err = new Error(d.detail || ('HTTP ' + r.status));
            err.status = r.status;
            throw err;
          }
          return d;
        });
      });
    };
    // ?sound=<sound_id> 가 있으면 그 사운드의 레시피를 연다 (없으면 기본 Fuzz 레시피)
    var soundId = currentSoundId();
    var recipeUrl = soundId
      ? '/api/v2/sound-recipe?sound_id=' + encodeURIComponent(soundId) + '&gear=' + encodeURIComponent(gearSel.value)
      : '/api/recipe/fuzz?gear=' + encodeURIComponent(gearSel.value);

    getJSON(recipeUrl)
      .then(function (d) {
        // 사운드 템플릿이 아직 지정되지 않은 경우: 체인을 비우고 안내한다
        if (d.status === 'unset') {
          recipe = { signal_chain: [], sound_id: soundId, sound_name: d.sound_name || '', unset: true };
          baseline = JSON.parse(JSON.stringify(recipe));
          edits = {};
          rangeMap = {};
          showMsg('이 사운드(' + (d.sound_name || soundId) + ')는 ' + gearSel.options[gearSel.selectedIndex].text +
            ' 기본 템플릿이 아직 지정되지 않았습니다. 아래 "AI 추천 시작값" 패널에서 바로 추천값을 만들어 보세요.');
          renderChain(); renderSide(); updateSaveBar();
          return null;
        }
        recipe = d.recipe || d;
        baseline = JSON.parse(JSON.stringify(recipe));
        edits = {};   // 장비가 바뀌면 이전 장비의 수정값은 적용하지 않는다
        return getJSON('/api/v2/recipe-ranges?gear=' + encodeURIComponent(gearSel.value)).then(function (rd) {
          rangeMap = {};
          rd.params.forEach(function (x) {
            if (x.range) rangeMap[editKey(x.module_order, x.param_name)] = x.range;
          });
          showMsg('');
          renderChain();
          renderSide();
          updateSaveBar();
        });
      })
      .catch(function (err) {
        if (soundId && err.status === 404) {
          var ks = findKeySound(soundId);
          var label = (ks && ks.name) ? ks.name : soundId;
          recipe = { signal_chain: [], sound_id: soundId, sound_name: label, unset: true };
          baseline = JSON.parse(JSON.stringify(recipe));
          edits = {};
          rangeMap = {};
          showMsg('이 사운드(' + label + ')는 기본 템플릿이 없습니다. 아래 "AI 추천 시작값" 패널에 사운드 설명을 채워 두었으니 바로 추천값을 생성해 보세요.');
          renderChain(); renderSide(); updateSaveBar();
          return;
        }
        showMsg('레시피를 불러오지 못했습니다: ' + err.message, 'err');
      });
  }

  function currentSoundId() {
    try { return new URLSearchParams(location.search).get('sound') || ''; } catch (_) { return ''; }
  }

  // 피드백 튜닝: 기본 레시피에 피드백을 적용하고, AI 기본값과 달라진 값만 수정값으로 기록한다.
  function sendFeedback(key) {
    if (!recipe) return;
    fetch('/api/recipe/tune', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin',
      body: JSON.stringify({ gear: gearSel.value, feedback: key })
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (!r.ok) throw new Error(d.detail || ('HTTP ' + r.status));
        return d;
      });
    }).then(function (d) {
      d.recipe.signal_chain.forEach(function (block) {
        block.parameters.forEach(function (p) {
          var base = baseline.signal_chain.filter(function (b) { return b.order === block.order; })[0];
          var bp = base && base.parameters.filter(function (x) { return x.name === p.name; })[0];
          var k = editKey(block.order, p.name);
          if (bp && String(bp.value) !== String(p.value)) {
            edits[k] = { module_order: block.order, param_name: p.name, user_value: String(p.value) };
          } else {
            delete edits[k];
          }
        });
      });
      recipe = d.recipe;
      renderChain();
      if (selectedIdx !== null && recipe.signal_chain[selectedIdx]) select(selectedIdx);
      updateSaveBar();
      var fn = document.getElementById('fb-notes');
      fn.textContent = (d.adjustment_notes && d.adjustment_notes.length) ? d.adjustment_notes.join(' | ') : '';
      fn.hidden = !fn.textContent;
    }).catch(function (err) { showMsg('피드백을 적용하지 못했습니다: ' + err.message, 'err'); });
  }

  // 기본값 복원: 모든 수정값을 지우고 AI 기본 레시피로 되돌린다.
  function resetEdits() {
    edits = {};
    if (baseline) { recipe = JSON.parse(JSON.stringify(baseline)); renderChain(); if (selectedIdx !== null) select(selectedIdx); }
    updateSaveBar();
  }

  Array.prototype.forEach.call(document.querySelectorAll('[data-fb]'), function (btn) {
    btn.addEventListener('click', function () { sendFeedback(btn.getAttribute('data-fb')); });
  });

  function save() {
    if (recipe && recipe.unset) { showMsg('이 사운드는 레시피 값이 아직 없어서 저장할 수 없습니다.', 'err'); return; }
    var analysis = lastAnalysis();
    if (!analysis) { showMsg('저장할 분석 결과가 없습니다. 음악 검색에서 먼저 분석해 주세요.', 'err'); return; }
    var overrides = Object.keys(edits).map(function (k) { return edits[k]; });
    var base = {
      analysis: analysis,
      gear: gearSel.value,
      overrides: overrides,
      recipe_memo: memoText()
    };
    showMsg('확인 중...');
    // 같은 곡·장비·사운드가 이미 있으면 덮어쓸지 묻는다
    fetch('/api/library/check-duplicate?' + new URLSearchParams({
      title: analysis.track_title, artist: analysis.artist, gear: gearSel.value, sound_id: recipe.sound_id
    }), { credentials: 'same-origin' }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (!r.ok) throw new Error(d.detail || ('HTTP ' + r.status));
        return d;
      });
    }).then(function (dup) {
      if (dup.exists) {
        var ok = window.confirm('이미 저장된 사운드입니다. 기존 항목을 이 내용으로 덮어쓸까요?\n(취소를 누르면 저장하지 않습니다)');
        if (!ok) { showMsg('저장을 취소했습니다.'); return null; }
        base.overwrite_recipe_id = dup.recipe_id;
      }
      return postSave(base);
    }).then(function (d) {
      if (!d) return;
      showMsg('저장했습니다. 라이브러리 기록 ID: ' + d.track_id + ' / 사운드 ID: ' + d.recipe_id +
        (base.overrides.length ? ' (수정값 ' + base.overrides.length + '개 포함)' : '') +
        (base.overwrite_recipe_id ? ' · 기존 항목 덮어씀' : ''));
    }).catch(function (err) { showMsg('저장에 실패했습니다: ' + err.message, 'err'); });
  }

  function postSave(body) {
    showMsg('저장 중...');
    return fetch('/api/library/save', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin', body: JSON.stringify(body)
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (!r.ok) throw new Error(d.detail || ('HTTP ' + r.status));
        return d;
      });
    });
  }

  // 저장 바 (스튜디오 하단)
  saveBar.innerHTML =
    '<div class="card" style="margin-top:18px">' +
    '<div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap">' +
    '<div style="flex:1;min-width:220px"><div style="font-weight:800" data-count></div>' +
    '<div class="cite" data-hint style="margin-top:2px"></div></div>' +
    '<button class="btn ghost" type="button" data-reset>기본값으로 되돌리기</button>' +
    '<button class="btn primary" type="button">이 사운드 저장</button></div>' +
    '<label for="sound-memo" style="display:block;font-size:13px;color:#6b6572;font-weight:700;margin:14px 0 6px">사운드 메모 (선택)</label>' +
    '<textarea id="sound-memo" class="field" style="height:auto;min-height:64px;border-radius:14px;padding:10px 14px" placeholder="예: 후반 코러스에서만 드라이브를 올림"></textarea>' +
    '</div>';
  saveBar.querySelector('button.primary').addEventListener('click', save);
  saveBar.querySelector('[data-reset]').addEventListener('click', resetEdits);

  document.getElementById('load-recipe').addEventListener('click', load);
  gearSel.addEventListener('change', load);
  load();
  // 탭 세션이 비어 있으면 서버 저장본으로 저장 바를 갱신
  restoreAnalysis().then(function () { updateSaveBar(); });
})();
