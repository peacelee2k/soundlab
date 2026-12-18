/* /v2 예시 결과 페이지: 고정 예시 JSON(sample_analysis.json)만 읽어 보여준다.
   - 네트워크 호출은 예시 파일 읽기 한 번뿐이다. AI, 외부 자료, DB, 키를 쓰지 않는다. */
(function () {
  var box = document.getElementById('sample-result');
  if (!box) return;

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function badge(status) {
    var cls = { FACT: 'fact', INFERRED: 'inferred', UNVERIFIED: 'unverified' }[status] || 'unverified';
    return '<span class="badge ' + cls + '">' + esc(status) + '</span>';
  }

  function render(d) {
    var head = '<div class="card" style="margin-bottom:16px"><h4 style="font-size:18px">' +
      esc(d.track_title) + ' <span style="color:#6b6572;font-weight:600">· ' + esc(d.artist) + '</span></h4>' +
      '<div class="cite">' + esc(d.release_year) + ' · ' + esc(d.genre) + ' · ' + esc(d.analyzer_provider) + '</div></div>';

    var facts = (d.raw_facts_collected || []).map(function (f) {
      return '<li><div class="cite">' + esc(String(f.category).toUpperCase()) + ' · ' + esc(f.field) + '</div>' +
        '<div>' + esc(f.value) + '</div><div class="cite">출처: ' + esc(f.source) + '</div></li>';
    }).join('');
    var credits = '<div class="card" style="margin-bottom:16px"><h4>공식 데이터 크레딧 (예시)</h4><ul class="list">' + facts + '</ul></div>';

    var sections = (d.sections || []).map(function (sec) {
      var rows = (sec.items || []).map(function (it) {
        return '<li><div class="row">' + badge(it.status) + '<b>' + esc(it.label) + '</b></div><div>' + esc(it.content) + '</div></li>';
      }).join('');
      return '<div class="card" style="margin-bottom:16px"><h4>' + esc(sec.title) + '</h4><ul class="list">' + rows + '</ul></div>';
    }).join('');

    var sounds = (d.key_sounds || []).map(function (ks) {
      return '<div class="card"><h4 style="margin:0 0 4px">' + esc(ks.name) + '</h4>' +
        '<div class="cite">' + esc(ks.instrument_type) + ' · 예시</div>' +
        '<ul class="list" style="margin-top:10px">' +
        '<li><b>믹스 내 역할</b><div>' + esc(ks.role_in_mix) + '</div></li>' +
        '<li><b>음색 및 질감</b><div>' + esc(ks.tonal_characteristics) + '</div></li>' +
        '<li><b>연주 기법</b><div>' + esc(ks.playing_technique) + '</div></li>' +
        '<li><b>핵심 이펙트</b><div>' + esc((ks.effects_applied || []).join(', ')) + '</div></li></ul>' +
        '<a class="btn mint sm" style="margin-top:12px" href="studio.html?sound=' + encodeURIComponent(ks.sound_id || '') + '">이 사운드 스튜디오에서 구현</a>' +
        '</div>';
    }).join('');

    box.innerHTML = head + credits + sections +
      '<h2 style="font-size:17px;margin:0 0 10px">대표 사운드</h2><div class="grid-2">' + sounds + '</div>';
  }

  fetch('assets/sample_analysis.json', { cache: 'no-store' })
    .then(function (r) { return r.json(); })
    .then(render)
    .catch(function () {
      box.innerHTML = '<div class="note" style="background:#ffeef4;color:#c4576f">예시 데이터를 불러오지 못했습니다.</div>';
    });
})();
