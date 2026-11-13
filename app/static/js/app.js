let currentGear = "guitar_rig";
let currentRecipe = null;
let knobInstances = {};

async function loadRecipe(gearName) {
  currentGear = gearName;
  const res = await fetch(`/api/recipe/fuzz?gear=${gearName}`);
  const data = await res.json();
  if (data.status === "success") {
    currentRecipe = data.recipe;
    renderUI();
  }
}

function renderUI() {
  if (!currentRecipe) return;

  // 1. 헤더 및 배너 정보
  document.getElementById("recipe-title").innerText = currentRecipe.sound_name;
  document.getElementById("target-gear-label").innerText = currentRecipe.target_gear;
  document.getElementById("orig-gear-text").innerText = currentRecipe.original_gear_reference;
  document.getElementById("alt-strategy-text").innerText = currentRecipe.alternative_strategy;

  // 2. 신호 흐름 체인 렌더링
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

  // 3. 모듈별 노브 랙 렌더링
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

  // 첫 번째 주요 파라미터 선택 활성화
  if (firstParam) {
    selectParameter(firstParam.moduleName, firstParam.param, firstParam.item);
  }

  // 4. 권장 조절 순서 렌더링
  const tuningList = document.getElementById("tuning-order-list");
  tuningList.innerHTML = "";
  currentRecipe.tuning_order.forEach(step => {
    const li = document.createElement("li");
    li.innerText = step;
    tuningList.appendChild(li);
  });

  // 피드백 노트 숨김 초기화
  const notesEl = document.getElementById("feedback-notes");
  notesEl.style.display = "none";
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
    
    // 노브 값 동적 업데이트 및 시각적 애니메이션
    currentRecipe.signal_chain.forEach(block => {
      block.parameters.forEach(p => {
        const kObj = knobInstances[`${block.module_name}_${p.name}`];
        if (kObj) {
          kObj.knob.update(p.value, p.tuning_tip);
          kObj.valEl.innerText = `${p.value} ${p.unit}`;
          if (p.tuning_tip.includes("피드백 반영")) {
            kObj.itemEl.style.animation = "none";
            kObj.itemEl.offsetHeight; // trigger reflow
            kObj.itemEl.style.animation = "pulse 1.2s ease";
            kObj.valEl.style.color = "#38bdf8";
          }
        }
      });
    });

    // 피드백 노트 배너 표시
    const notesEl = document.getElementById("feedback-notes");
    if (data.adjustment_notes && data.adjustment_notes.length > 0) {
      notesEl.innerText = data.adjustment_notes.join(" | ");
      notesEl.style.display = "block";
    }
  }
}

// 탭 전환 이벤트 리스너
document.querySelectorAll(".gear-tab-btn").forEach(btn => {
  btn.onclick = () => {
    document.querySelectorAll(".gear-tab-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    loadRecipe(btn.dataset.gear);
  };
});

// 피드백 버튼 리스너
document.querySelectorAll(".feedback-btn").forEach(btn => {
  btn.onclick = () => {
    sendFeedback(btn.dataset.fb);
  };
});

// 초기 로드
window.onload = () => {
  loadRecipe("guitar_rig");
};
