/* /v2 라이브러리: 기존 GET /api/library, GET /api/library/{id} 를 호출해 곡, 사운드, 수정값을 보여준다. */
(function () {
  var list = document.getElementById('track-list');
  if (!list) return;
  var detail = document.getElementById('detail');
  var msg = document.getElementById('l-msg');
  var empty = document.getElementById('l-empty');
  var filter = document.getElementById('l-filter');
  var tracks = [];
  var activeId = null;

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

  function getJSON(url) {
    return fetch(url, { credentials: 'same-origin' }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (!r.ok) throw new Error(d.detail || ('HTTP ' + r.status));
        return d;
      });
    });
  }

  function renderList() {
    var q = filter.value.trim().toLowerCase();
    var shown = tracks.filter(function (t) {
      return !q || (t.title + ' ' + t.artist).toLowerCase().indexOf(q) !== -1;
    });
    list.innerHTML = '';
    empty.hidden = tracks.length > 0;
    shown.forEach(function (t) {
      var li = document.createElement('li');
      li.style.cursor = 'pointer';
      if (t.id === activeId) li.style.borderColor = 'var(--pink)';
      li.innerHTML = '<div style="font-weight:800">' + esc(t.title) + '</div>' +
        '<div class="cite">' + esc(t.artist) + ' · 사운드 ' + esc(t.recipe_count) + '개</div>';
      li.addEventListener('click', function () { openTrack(t.id); });
      list.appendChild(li);
    });
    if (tracks.length && !shown.length) {
      list.innerHTML = '<li class="cite">검색 결과가 없습니다.</li>';
    }
  }

  function loadTracks() {
    getJSON('/api/library').then(function (d) {
      tracks = d.tracks || [];
      renderList();
      if (tracks.length && activeId === null) openTrack(tracks[0].id);
    }).catch(function (e) { showMsg('목록을 불러오지 못했습니다: ' + e.message, 'err'); });
  }

  function openTrack(id) {
    activeId = id;
    renderList();
    getJSON('/api/library/' + id).then(function (d) {
      var track = d.track || d;
      renderDetail(track);
      attachDetailActions(track);
    }).catch(function (e) { showMsg('곡 정보를 불러오지 못했습니다: ' + e.message, 'err'); });
  }

  function renderDetail(t) {
    var recipes = t.recipes || [];
    var html = '<h3 style="margin:0 0 4px;font-size:20px;font-weight:800">' + esc(t.title) +
      ' <span style="color:#6b6572;font-weight:600;font-size:15px">· ' + esc(t.artist) + '</span></h3>' +
      '<div class="cite" style="margin-bottom:14px">' + esc(t.release_year || '') + ' ' + esc(t.genre || '') + '</div>';
    if (!recipes.length) {
      html += '<p class="sub">이 곡에 저장된 사운드가 없습니다.</p>';
    }
    recipes.forEach(function (r) {
      html += '<div class="sound-block" data-recipe="' + r.id + '">' +
        '<div style="font-weight:800;margin-bottom:4px">' + esc(r.sound_name) + ' <span class="cite">· ' + esc(r.target_gear) + '</span></div>' +
        '<label class="field-label" for="memo-' + r.id + '">사운드 메모</label>' +
        '<textarea class="field memo-edit" id="memo-' + r.id + '" rows="2">' + esc(r.memo || '') + '</textarea>' +
        '<div class="row" style="margin-top:8px"><button class="btn mint sm" type="button" data-save-memo="' + r.id + '">메모 저장</button>' +
        '<span class="cite" data-memo-status="' + r.id + '"></span></div>';
      if (r.overrides && r.overrides.length) {
        html += '<ul class="list" style="margin-top:10px">';
        r.overrides.forEach(function (o) {
          html += '<li><div class="row"><span class="badge inferred">수정</span><b>' + esc(o.module_name) + ' · ' + esc(o.param_name) + '</b></div>' +
            '<div>AI 기본값 <span class="cite">' + esc(o.ai_value) + '</span> → 내 값 <b>' + esc(o.user_value) + '</b> ' + esc(o.unit) + '</div></li>';
        });
        html += '</ul>';
      } else {
        html += '<div class="cite" style="margin-top:8px">AI 기본값 그대로 저장됨 (수정 없음)</div>';
      }
      html += '</div>';
    });
    detail.innerHTML = html;

    // 메모 저장: 기존 PUT /api/library/recipes/{id} (memo + 현재 수정값 전체)
    Array.prototype.forEach.call(detail.querySelectorAll('[data-save-memo]'), function (btn) {
      btn.addEventListener('click', function () {
        var rid = Number(btn.getAttribute('data-save-memo'));
        var rec = recipes.filter(function (x) { return x.id === rid; })[0];
        var memo = document.getElementById('memo-' + rid).value;
        var status = detail.querySelector('[data-memo-status="' + rid + '"]');
        status.textContent = '저장 중...';
        var overrides = (rec.overrides || []).map(function (o) {
          return { module_order: o.module_order, param_name: o.param_name, user_value: o.user_value };
        });
        fetch('/api/library/recipes/' + rid, {
          method: 'PUT', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin',
          body: JSON.stringify({ memo: memo, overrides: overrides })
        }).then(function (r) {
          return r.json().catch(function () { return {}; }).then(function (d) {
            if (!r.ok) throw new Error(d.detail || ('HTTP ' + r.status));
            rec.memo = memo;
            status.textContent = '저장했습니다';
          });
        }).catch(function (e) { status.textContent = '실패: ' + e.message; });
      });
    });
  }

  // 파일 내려받기 (엑셀). 응답 Content-Disposition 의 파일명을 쓴다.
  function download(url, fallbackName) {
    return fetch(url, { credentials: 'same-origin' }).then(function (r) {
      if (!r.ok) return r.json().catch(function () { return {}; }).then(function (d) { throw new Error(d.detail || ('HTTP ' + r.status)); });
      var cd = r.headers.get('Content-Disposition') || '';
      var m = cd.match(/filename="?([^";]+)"?/);
      return r.blob().then(function (blob) {
        var a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = m ? m[1] : fallbackName;
        document.body.appendChild(a);
        a.click();
        setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 0);
      });
    });
  }

  function jsonFetch(url, method) {
    return fetch(url, { method: method, credentials: 'same-origin' }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (!r.ok) throw new Error(d.detail || ('HTTP ' + r.status));
        return d;
      });
    });
  }

  document.getElementById('export-all').addEventListener('click', function () {
    showMsg('엑셀 파일을 만드는 중...');
    download('/api/library/export.xlsx', 'soundcraft_library.xlsx')
      .then(function () { showMsg(''); })
      .catch(function (e) { showMsg('내보내기에 실패했습니다: ' + e.message, 'err'); });
  });

  // 곡 메모 + 곡 삭제, 사운드 삭제, 곡별 엑셀을 상세 영역에 붙인다.
  function attachDetailActions(t) {
    var head = detail.querySelector('h3');
    if (!head) return;
    var bar = document.createElement('div');
    bar.className = 'row';
    bar.style.cssText = 'margin:0 0 14px;flex-wrap:wrap;gap:8px';
    bar.innerHTML =
      '<button class="btn ghost sm" type="button" data-track-xlsx>이 곡 엑셀</button>' +
      '<button class="btn ghost sm" type="button" data-track-delete style="color:#c4576f">곡 삭제</button>';
    head.parentNode.insertBefore(bar, head.nextSibling);

    // 곡 메모: 기존 PUT /api/library/{id}/memo
    var memoBox = document.createElement('div');
    memoBox.style.cssText = 'margin:0 0 14px';
    memoBox.innerHTML =
      '<label class="field-label" for="track-memo">곡 메모</label>' +
      '<textarea class="field memo-edit" id="track-memo" rows="2">' + esc(t.memo || '') + '</textarea>' +
      '<div class="row" style="margin-top:8px"><button class="btn mint sm" type="button" id="track-memo-save">곡 메모 저장</button>' +
      '<span class="cite" id="track-memo-status"></span></div>';
    bar.parentNode.insertBefore(memoBox, bar.nextSibling);
    memoBox.querySelector('#track-memo-save').addEventListener('click', function () {
      var st = document.getElementById('track-memo-status');
      var memo = document.getElementById('track-memo').value;
      st.textContent = '저장 중...';
      fetch('/api/library/' + t.id + '/memo', {
        method: 'PUT', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin',
        body: JSON.stringify({ memo: memo })
      }).then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (d) {
          if (!r.ok) throw new Error(d.detail || ('HTTP ' + r.status));
          t.memo = memo;
          st.textContent = '저장했습니다';
        });
      }).catch(function (e) { st.textContent = '실패: ' + e.message; });
    });

    bar.querySelector('[data-track-xlsx]').addEventListener('click', function () {
      download('/api/library/export.xlsx?track_id=' + t.id, 'soundcraft_track_' + t.id + '.xlsx')
        .catch(function (e) { showMsg('내보내기에 실패했습니다: ' + e.message, 'err'); });
    });
    bar.querySelector('[data-track-delete]').addEventListener('click', function () {
      if (!window.confirm('"' + t.title + '" 곡과 저장된 사운드를 모두 삭제할까요? 되돌릴 수 없습니다.')) return;
      jsonFetch('/api/library/' + t.id, 'DELETE').then(function () {
        showMsg('곡을 삭제했습니다.');
        activeId = null;
        detail.innerHTML = '<p class="sub" style="margin:0">왼쪽에서 곡을 고르세요.</p>';
        loadTracks();
      }).catch(function (e) { showMsg('삭제하지 못했습니다: ' + e.message, 'err'); });
    });

    Array.prototype.forEach.call(detail.querySelectorAll('[data-recipe]'), function (box) {
      var rid = Number(box.getAttribute('data-recipe'));
      var del = document.createElement('button');
      del.className = 'btn ghost sm';
      del.type = 'button';
      del.style.cssText = 'color:#c4576f;margin-top:8px';
      del.textContent = '이 사운드 삭제';
      del.addEventListener('click', function () {
        if (!window.confirm('이 사운드를 삭제할까요?')) return;
        jsonFetch('/api/library/recipes/' + rid, 'DELETE').then(function () {
          openTrack(t.id);
        }).catch(function (e) { showMsg('사운드를 삭제하지 못했습니다: ' + e.message, 'err'); });
      });
      box.appendChild(del);
    });
  }

  filter.addEventListener('input', renderList);
  loadTracks();
})();
