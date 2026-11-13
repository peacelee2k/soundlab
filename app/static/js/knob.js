/**
 * SoundCraft Interactive Audio Knob Component (SVG 기반)
 */
class AudioKnob {
  constructor(container, options = {}) {
    this.container = container;
    this.name = options.name || "Param";
    this.value = options.value || "5.0";
    this.unit = options.unit || "";
    this.min = options.min !== undefined ? options.min : 0;
    this.max = options.max !== undefined ? options.max : 10;
    this.purpose = options.purpose || "";
    this.tuningTip = options.tuningTip || "";
    this.size = options.size || 60;
    this.onClick = options.onClick || null;

    this.init();
  }

  normalizeValue(valStr) {
    const num = parseFloat(String(valStr).replace(/[^0-9.-]/g, ""));
    if (isNaN(num)) return 0.5;
    
    // 단위별 자동 min/max 추정
    if (this.unit.includes("0~10")) {
      return Math.max(0, Math.min(1, num / 10));
    } else if (this.unit.includes("0~127")) {
      return Math.max(0, Math.min(1, num / 127));
    } else if (this.unit.includes("%")) {
      return Math.max(0, Math.min(1, num / 100));
    } else if (this.unit.includes("dB")) {
      // dB 대역 (-60 ~ +20)
      return Math.max(0, Math.min(1, (num + 40) / 60));
    } else if (this.unit.includes("kHz")) {
      return Math.max(0, Math.min(1, (num - 1) / 9));
    } else if (this.unit.includes("Hz")) {
      return Math.max(0, Math.min(1, (num - 20) / 480));
    } else if (this.unit.includes("s") || this.unit.includes("ms")) {
      return Math.max(0, Math.min(1, num / 5));
    }
    return 0.5;
  }

  init() {
    const norm = this.normalizeValue(this.value);
    const angle = -135 + norm * 270; // -135도 ~ +135도

    const svg = `
      <svg width="${this.size}" height="${this.size}" viewBox="0 0 100 100">
        <!-- Knob Outer Ring Shadow -->
        <circle cx="50" cy="50" r="44" fill="#1e293b" stroke="#334155" stroke-width="2"/>
        
        <!-- Background Track Arc -->
        <path d="M 18.9 81.1 A 44 44 0 1 1 81.1 81.1" fill="none" stroke="#0f172a" stroke-width="8" stroke-linecap="round"/>
        
        <!-- Active Value Arc -->
        <path id="arc-${this.name}" d="M 18.9 81.1 A 44 44 0 ${norm > 0.5 ? 1 : 0} 1 ${50 + 44 * Math.cos((angle - 90) * Math.PI / 180)} ${50 + 44 * Math.sin((angle - 90) * Math.PI / 180)}" 
              fill="none" stroke="#f59e0b" stroke-width="8" stroke-linecap="round"/>
        
        <!-- Dial Inner Cap -->
        <circle cx="50" cy="50" r="34" fill="#0f172a" stroke="#475569" stroke-width="2"/>
        
        <!-- Rotating Pointer Needle -->
        <g transform="rotate(${angle} 50 50)">
          <line x1="50" y1="20" x2="50" y2="30" stroke="#f59e0b" stroke-width="4" stroke-linecap="round"/>
        </g>
      </svg>
    `;

    this.container.innerHTML = svg;
    this.container.onclick = () => {
      if (this.onClick) this.onClick(this);
    };
  }

  update(newValue, newTip = null) {
    this.value = newValue;
    if (newTip) this.tuningTip = newTip;
    this.init();
  }
}
