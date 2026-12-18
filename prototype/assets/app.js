/* SoundCraft Prototype 공통 스크립트 - 디자인 검토용, 백엔드 호출 없음 */
(function () {
  // 1) 현재 페이지 메뉴 하이라이트
  var page = (location.pathname.split('/').pop() || 'index.html');
  document.querySelectorAll('.rail a.item').forEach(function (a) {
    if (a.getAttribute('href') === page) a.classList.add('active');
  });

  // 2) 탭 전환 (data-tabs 그룹)
  document.querySelectorAll('[data-tabs] button').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var group = btn.closest('[data-tabs]');
      group.querySelectorAll('button').forEach(function (b) { b.classList.remove('on'); });
      btn.classList.add('on');
      var target = btn.getAttribute('data-target');
      if (target) {
        document.querySelectorAll('[data-tab-panel]').forEach(function (p) {
          p.hidden = p.getAttribute('data-tab-panel') !== target;
        });
      }
    });
  });

  // 3) 체인 모듈 선택 -> 인스펙터 갱신 (샘플 데이터)
  var inspector = document.querySelector('[data-inspector]');
  document.querySelectorAll('.chain .module').forEach(function (m) {
    m.addEventListener('click', function () {
      document.querySelectorAll('.chain .module').forEach(function (x) { x.classList.remove('sel'); });
      m.classList.add('sel');
      if (inspector) {
        inspector.querySelector('[data-i-name]').textContent = m.dataset.name;
        inspector.querySelector('[data-i-purpose]').textContent = m.dataset.purpose;
        inspector.querySelector('[data-i-tip]').textContent = m.dataset.tip;
      }
    });
  });

  // 4) 노브 시뮬레이션: 클릭 시 값 증가 (시각 검토용 샘플 동작)
  document.querySelectorAll('.knob').forEach(function (k) {
    var dial = k.querySelector('.dial');
    var vEl = k.querySelector('.kval');
    var val = parseInt(k.dataset.value || '50', 10);
    function paint() {
      dial.style.setProperty('--v', (val * 2.7 + 225) % 360 + 'deg');
      dial.style.setProperty('--rot', (val * 2.7 - 135) + 'deg');
      vEl.textContent = val + ' / 100 (샘플)';
    }
    paint();
    k.addEventListener('click', function () { val = (val + 10) % 110; if (val > 100) val = 100; paint(); });
  });

  // 5) 피드백 칩 토글
  document.querySelectorAll('.feedback-chips .chip').forEach(function (c) {
    c.addEventListener('click', function () { c.classList.toggle('on'); c.style.borderColor = c.classList.contains('on') ? 'var(--accent)' : ''; c.style.color = c.classList.contains('on') ? 'var(--accent)' : ''; });
  });
})();
