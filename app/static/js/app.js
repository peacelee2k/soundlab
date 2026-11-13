let currentGear = "guitar_rig";
let currentRecipe = null;
let currentAnalysis = null;
let knobInstances = {};

// 1. 음악 검색 및 5대 차원 분석 함수
async function performSearch(title, artist) {
  if (!title || !artist) return;

  const btnText = document.getElementById("search-btn-text");
  const spinner = document.getElementById("search-spinner");
  btnText.innerText = "분석 중...";
  spinner.style.display = "inline-block";

  try {
    const res = await fetch("/api/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title, artist })
    });
    const data = await res.json();
    if (data.status === "success") {
      currentAnalysis = data.data;
      renderAnalysisUI();
    } else {
      alert("분석 실패: " + (data.detail || "오류가 발생했습니다."));
    }
  } catch (err) {
    alert("서버 통신 오류: " + err.message);
  } finally {
    btnText.innerText = "🔍 음악 분석 시작";
    spinner.style.display = "none";
  }
}

// 2. 음악 분석 결과 렌더링
function renderAnalysisUI() {
  if (!currentAnalysis) return;

  // 1) 트랙 개요 & 팩트 카드
  const ovCard = document.getElementById("overview-card");
  ovCard.style.display = "block";
  document.getElementById("ov-title").innerText = currentAnalysis.track_title;
  document.getElementById("ov-artist").innerText = currentAnalysis.artist;
  document.getElementById("ov-meta-sub").innerText = `${currentAnalysis.release_year || '발매연도 미상'} · ${currentAnalysis.genre || '장르 미상'}`;

  const factsGrid = document.getElementById("facts-grid");
  factsGrid.innerHTML = "";
  if (currentAnalysis.raw_facts_collected && currentAnalysis.raw_facts_collected.length > 0) {
    currentAnalysis.raw_facts_collected.forEach(f => {
      const item = document.createElement("div");
      item.className = "fact-item";
      item.innerHTML = `
        <div class="fact-item-label">${f.category.toUpperCase()} · ${f.field}</div>
        <div class="fact-item-val">${f.value}</div>
        <div class="fact-item-src">출처: ${f.source}</div>
      `;
      factsGrid.appendChild(item);
    });
  } else {
    factsGrid.innerHTML = `<div style="color: var(--text-muted); font-size: 0.85rem;">확인된 공식 데이터베이스 크레딧 없음 (추정 기반 분석 진행)</div>`;
  }

  // 2) 5대 다차원 분석 그리드
  const analysisSec = document.getElementById("analysis-section");
  analysisSec.style.display = "block";
  const dimGrid = document.getElementById("dimensions-grid");
  dimGrid.innerHTML = "";

  const dimDefs = [
    {
      title: "1. 화성 (Harmony)",
      items: [
        { label: "조성 (Key)", obj: currentAnalysis.harmony.key },
        { label: "코드 진행", obj: currentAnalysis.harmony.progression },
        { label: "화성 특징", obj: currentAnalysis.harmony.characteristics }
      ]
    },
    {
      title: "2. 리듬 (Rhythm)",
      items: [
        { label: "템포 (BPM)", obj: currentAnalysis.rhythm.bpm },
        { label: "박자 (Time Sig)", obj: currentAnalysis.rhythm.time_signature },
        { label: "그루브 스타일", obj: currentAnalysis.rhythm.groove_style }
      ]
    },
    {
      title: "3. 악기 구성 (Instruments)",
      items: [
        { label: "주요 악기군", obj: currentAnalysis.instruments.primary_instruments },
        { label: "레이어링 구조", obj: currentAnalysis.instruments.layering },
        { label: "보컬 스타일", obj: currentAnalysis.instruments.vocal_style }
      ]
    },
    {
      title: "4. 사운드 질감 (Sound Texture)",
      items: [
        { label: "톤 밸런스", obj: currentAnalysis.sound.tonal_balance },
        { label: "디스토션/새추레이션", obj: currentAnalysis.sound.saturation_distortion },
        { label: "공간계 (Reverb/Delay)", obj: currentAnalysis.sound.spatial_reverb_delay }
      ]
    },
    {
      title: "5. 프로덕션 (Production)",
      items: [
        { label: "믹스 밸런스", obj: currentAnalysis.production.mix_balance },
        { label: "프로듀서/엔지니어", obj: currentAnalysis.production.producer_engineer },
        { label: "스튜디오 및 장비", obj: currentAnalysis.production.recording_gear_studio }
      ]
    }
  ];

  dimDefs.forEach(d => {
    const card = document.createElement("div");
    card.className = "dim-card";
    
    let itemsHtml = "";
    d.items.forEach(it => {
      const statusBadge = it.obj.status === "FACT" 
        ? `<span class="badge badge-fact">FACT</span>`
        : (it.obj.status === "INFERRED" ? `<span class="badge badge-inferred">INFERRED</span>` : `<span class="badge badge-unverified">UNVERIFIED</span>`);

      const srcText = it.obj.source ? ` (출처: ${it.obj.source})` : "";

      itemsHtml += `
        <div class="dim-item">
          <div class="dim-item-header">
            <span class="dim-item-name">${it.label}</span>
            ${statusBadge}
          </div>
          <div class="dim-item-content">${it.obj.content}</div>
          ${it.obj.details ? `<div class="dim-item-details">└ ${it.obj.details}${srcText}</div>` : ""}
        </div>
      `;
    });

    card.innerHTML = `
      <div class="dim-card-title">${d.title}</div>
      <div>${itemsHtml}</div>
    `;
    dimGrid.appendChild(card);
  });

  // 3) 대표 사운드 목록 렌더링
  const soundSec = document.getElementById("key-sounds-section");
  soundSec.style.display = "block";
  const soundGrid = document.getElementById("key-sounds-grid");
  soundGrid.innerHTML = "";

  if (currentAnalysis.key_sounds && currentAnalysis.key_sounds.length > 0) {
    currentAnalysis.key_sounds.forEach((ks, idx) => {
      const card = document.createElement("div");
      card.className = "sound-card";
      card.innerHTML = `
        <div>
          <div class="sound-card-header">
            <div>
              <div class="sound-card-title">${idx + 1}. ${ks.name}</div>
              <div class="sound-card-inst">${ks.instrument_type} · [${ks.is_verified ? '공식 크레딧 확인됨' : '청각적/장르적 추정'}]</div>
            </div>
            <span class="badge badge-diagram">${ks.sound_id}</span>
          </div>
          <div class="sound-card-body">
            <p><strong>믹스 내 역할:</strong> ${ks.role_in_mix}</p>
            <p><strong>음색 및 질감:</strong> ${ks.tonal_characteristics}</p>
            <p><strong>연주 기법:</strong> ${ks.playing_technique}</p>
            <p><strong>적용된 핵심 이펙트:</strong> ${ks.effects_applied.join(", ")}</p>
          </div>
        </div>
        <button class="sound-card-btn" onclick="openRecipeForSound('${ks.sound_id}', '${ks.name}')">
          🎛️ 내 장비로 사운드 구현하기 (Go to Recipe) ➔
        </button>
      `;
      soundGrid.appendChild(card);
    });
  }

  // 검색 완료 후 결과 영역으로 스크롤
  ovCard.scrollIntoView({ behavior: "smooth", block: "start" });
}

// 3. 대표 사운드 클릭 시 사운드 구현 랙 열기
function openRecipeForSound(soundId, soundName) {
  const recipeSec = document.getElementById("recipe-section");
  recipeSec.style.display = "block";
  loadRecipe(currentGear);
  recipeSec.scrollIntoView({ behavior: "smooth", block: "start" });
}

// 4. 사운드 구현 레시피 로드 (2~3단계 기능 연동)
async function loadRecipe(gearName) {
  currentGear = gearName;
  const res = await fetch(`/api/recipe/fuzz?gear=${gearName}`);
  const data = await res.json();
  if (data.status === "success") {
    currentRecipe = data.recipe;
    renderRecipeUI();
  }
}

function renderRecipeUI() {
  if (!currentRecipe) return;

  document.getElementById("recipe-title").innerText = currentRecipe.sound_name;
  document.getElementById("target-gear-label").innerText = currentRecipe.target_gear;
  document.getElementById("orig-gear-text").innerText = currentRecipe.original_gear_reference;
  document.getElementById("alt-strategy-text").innerText = currentRecipe.alternative_strategy;

  // 신호 체인
  const chainFlow = document.getElementById("chain-flow");
  chainFlow.innerHTML = "";
  currentRecipe.signal_chain.forEach((block, idx) => {
    const node = document.createElement("div");
    node.className = "chain-node" + (idx === 1 || idx === 2 ? " active" : "");
    node.innerHTML = `
      <div class="node-order">STEP ${block.order}</div>
      <div class="node-name">${block.module_name}</div>
      <div class="node-type">${block.module_type}</div>
    `;
    node.onclick = () => {
      document.querySelectorAll(".chain-node").forEach(n => n.classList.remove("active"));
      node.classList.add("active");
      const targetCard = document.getElementById(`module-${block.order}`);
      if (targetCard) targetCard.scrollIntoView({ behavior: "smooth", block: "center" });
    };
    chainFlow.appendChild(node);

    if (idx < currentRecipe.signal_chain.length - 1) {
      const arrow = document.createElement("div");
      arrow.className = "chain-arrow";
      arrow.innerHTML = "➔";
      chainFlow.appendChild(arrow);
    }
  });

  // 노브 랙
  const rackModules = document.getElementById("rack-modules");
  rackModules.innerHTML = "";
  knobInstances = {};
  let firstParam = null;

  currentRecipe.signal_chain.forEach(block => {
    const card = document.createElement("div");
    card.className = "module-card";
    card.id = `module-${block.order}`;
    card.innerHTML = `
      <div class="module-header">
        <span class="module-title">Step ${block.order}. ${block.module_name}</span>
        <span class="badge badge-diagram">${block.module_type}</span>
      </div>
      <div class="knob-grid" id="grid-${block.order}"></div>
    `;
    rackModules.appendChild(card);

    const grid = card.querySelector(`#grid-${block.order}`);
    block.parameters.forEach(p => {
      const item = document.createElement("div");
      item.className = "knob-item";
      item.id = `param-item-${block.order}-${p.name.replace(/[^a-zA-Z0-9]/g, "_")}`;

      const dialDiv = document.createElement("div");
      dialDiv.className = "knob-dial";

      const labelDiv = document.createElement("div");
      labelDiv.className = "knob-label";
      labelDiv.innerText = p.name;

      const valDiv = document.createElement("div");
      valDiv.className = "knob-value";
      valDiv.innerText = `${p.value} ${p.unit}`;

      item.appendChild(dialDiv);
      item.appendChild(labelDiv);
      item.appendChild(valDiv);
      grid.appendChild(item);

      const knob = new AudioKnob(dialDiv, {
        name: p.name,
        value: p.value,
        unit: p.unit,
        purpose: p.purpose,
        tuningTip: p.tuning_tip,
        onClick: () => {
          selectParameter(block.module_name, p, item);
        }
      });

      knobInstances[`${block.module_name}_${p.name}`] = {
        knob: knob,
        valEl: valDiv,
        itemEl: item
      };

      if (!firstParam && (block.order === 2 || block.order === 3)) {
        firstParam = { moduleName: block.module_name, param: p, item: item };
      }
    });
  });

  if (firstParam) {
    selectParameter(firstParam.moduleName, firstParam.param, firstParam.item);
  }

  // 권장 조절 순서
  const tuningList = document.getElementById("tuning-order-list");
  tuningList.innerHTML = "";
  currentRecipe.tuning_order.forEach(step => {
    const li = document.createElement("li");
    li.innerText = step;
    tuningList.appendChild(li);
  });

  document.getElementById("feedback-notes").style.display = "none";
}

function selectParameter(moduleName, param, itemEl) {
  document.querySelectorAll(".knob-item").forEach(el => el.classList.remove("selected"));
  if (itemEl) itemEl.classList.add("selected");

  document.getElementById("insp-name").innerText = `${moduleName} > ${param.name}`;
  document.getElementById("insp-value").innerText = `${param.value} ${param.unit}`;
  document.getElementById("insp-purpose").innerText = param.purpose;
  document.getElementById("insp-tip").innerText = param.tuning_tip;
}

async function sendFeedback(feedbackKey) {
  const res = await fetch("/api/recipe/tune", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      gear: currentGear,
      feedback: feedbackKey
    })
  });
  const data = await res.json();
  if (data.status === "success") {
    currentRecipe = data.recipe;
    currentRecipe.signal_chain.forEach(block => {
      block.parameters.forEach(p => {
        const kObj = knobInstances[`${block.module_name}_${p.name}`];
        if (kObj) {
          kObj.knob.update(p.value, p.tuning_tip);
          kObj.valEl.innerText = `${p.value} ${p.unit}`;
          if (p.tuning_tip.includes("피드백 반영")) {
            kObj.itemEl.style.animation = "none";
            kObj.itemEl.offsetHeight;
            kObj.itemEl.style.animation = "pulse 1.2s ease";
            kObj.valEl.style.color = "#38bdf8";
          }
        }
      });
    });

    const notesEl = document.getElementById("feedback-notes");
    if (data.adjustment_notes && data.adjustment_notes.length > 0) {
      notesEl.innerText = data.adjustment_notes.join(" | ");
      notesEl.style.display = "block";
    }
  }
}

// 이벤트 리스너 등록
document.getElementById("search-btn").onclick = () => {
  const title = document.getElementById("search-title").value.trim();
  const artist = document.getElementById("search-artist").value.trim();
  performSearch(title, artist);
};

document.querySelectorAll(".sample-chip").forEach(chip => {
  chip.onclick = () => {
    document.getElementById("search-title").value = chip.dataset.title;
    document.getElementById("search-artist").value = chip.dataset.artist;
    performSearch(chip.dataset.title, chip.dataset.artist);
  };
});

document.querySelectorAll(".gear-tab-btn").forEach(btn => {
  btn.onclick = () => {
    document.querySelectorAll(".gear-tab-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    loadRecipe(btn.dataset.gear);
  };
});

document.querySelectorAll(".feedback-btn").forEach(btn => {
  btn.onclick = () => {
    sendFeedback(btn.dataset.fb);
  };
});

window.onload = () => {
  // 기본적으로 검색창을 바로 사용할 수 있도록 준비
};
