// Interactive halftone dot-matrix canvas effects with spring-physics cursor distortion.
// 1. mountAfricaDotMap(canvas): Sub-Saharan Africa halftone burden map for the main hero.
// 2. mountAmbientDotHero(canvas): Subtle interactive dot-grid backdrop for page headers.

// Normalized [0..1] polygon for mainland Africa + Madagascar.
const AFRICA_MAINLAND = [
  [0.23, 0.05], [0.35, 0.04], [0.46, 0.05], [0.54, 0.10], [0.64, 0.09],
  [0.73, 0.10], [0.77, 0.18], [0.82, 0.28], [0.86, 0.35], [0.94, 0.36],
  [0.88, 0.47], [0.81, 0.56], [0.78, 0.66], [0.75, 0.77], [0.68, 0.87],
  [0.58, 0.94], [0.51, 0.90], [0.48, 0.80], [0.45, 0.68], [0.44, 0.57],
  [0.42, 0.49], [0.41, 0.44], [0.34, 0.43], [0.25, 0.44], [0.17, 0.42],
  [0.11, 0.37], [0.07, 0.31], [0.09, 0.23], [0.14, 0.14], [0.19, 0.08],
];

const MADAGASCAR = [
  [0.86, 0.67], [0.90, 0.68], [0.88, 0.79], [0.84, 0.84], [0.81, 0.78], [0.83, 0.70],
];

function pointInPolygon(px, py, poly) {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, yi] = poly[i];
    const [xj, yj] = poly[j];
    const intersect =
      yi > py !== yj > py &&
      px < ((xj - xi) * (py - yi)) / (yj - yi + 1e-9) + xi;
    if (intersect) inside = !inside;
  }
  return inside;
}

const SUBREGION_TELEMETRY = {
  west: { label: "West Africa Median", value: "309.7", color: "#d66254" },
  central: { label: "Central Africa Median", value: "231.6", color: "#d6924a" },
  east: { label: "East Africa Median", value: "102.0", color: "#c49e5c" },
  southern: { label: "Southern Africa Median", value: "1.4", color: "#45a89b" },
};

function classifyAfricaPoint(nx, ny) {
  const inMain = pointInPolygon(nx, ny, AFRICA_MAINLAND);
  const inMad = pointInPolygon(nx, ny, MADAGASCAR);
  if (!inMain && !inMad) {
    return null;
  }
  // North Africa / Sahara — quiet cool slate silhouette for continental framing
  if (ny < 0.275) {
    return { key: null, r: 138, g: 150, b: 168, alpha: 0.24, radius: 1.55, glow: 0 };
  }
  // West Africa (highest median malaria incidence ~309.7) — deep terracotta glow
  if (ny <= 0.48 && nx < 0.43) {
    return { key: "west", r: 214, g: 98, b: 84, alpha: 0.94, radius: 2.75, glow: 1 };
  }
  // Central Africa (high median ~231.6) — warm terracotta-ochre
  if (ny <= 0.62 && nx < 0.63) {
    return { key: "central", r: 214, g: 146, b: 74, alpha: 0.88, radius: 2.55, glow: 0.8 };
  }
  // East Africa & Madagascar (moderate ~102.0) — savanna ochre / muted teal blend
  if (ny <= 0.73) {
    return { key: "east", r: 196, g: 158, b: 92, alpha: 0.78, radius: 2.25, glow: 0.5 };
  }
  // Southern Africa (low median ~1.4) — calm clinical teal
  return { key: "southern", r: 69, g: 168, b: 155, alpha: 0.82, radius: 2.05, glow: 0.4 };
}

function createDotSystem(canvas, buildDots, options = {}) {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  const repelRadius = options.repelRadius ?? 92;
  const repelStrength = options.repelStrength ?? 9.5;
  const spring = options.spring ?? 0.085;
  const damping = options.damping ?? 0.82;
  const highlightColor = options.highlightColor ?? [224, 198, 162];

  let width = 0;
  let height = 0;
  let dots = [];
  let floaters = [];
  let rafId = null;
  let visible = true;

  const pointer = {
    x: -9999,
    y: -9999,
    vx: 0,
    vy: 0,
    active: false,
  };

  function resize() {
    const rect = canvas.getBoundingClientRect();
    width = Math.max(120, Math.floor(rect.width));
    height = Math.max(100, Math.floor(rect.height));
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.floor(width * dpr);
    canvas.height = Math.floor(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const built = buildDots(width, height);
    dots = built.dots;
    floaters = built.floaters || [];
  }

  function step(time) {
    if (!visible) {
      rafId = null;
      return;
    }

    ctx.clearRect(0, 0, width, height);

    // Subtle ambient bokeh dust particles (depth like Dribbble shot)
    for (const f of floaters) {
      f.x += f.dx;
      f.y += f.dy;
      if (f.x < 0) f.x = width;
      if (f.x > width) f.x = 0;
      if (f.y < 0) f.y = height;
      if (f.y > height) f.y = 0;
      const pulse = 0.55 + 0.45 * Math.sin(time * 0.0014 + f.phase);
      ctx.beginPath();
      ctx.arc(f.x, f.y, f.radius, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(${f.r}, ${f.g}, ${f.b}, ${(f.alpha * pulse).toFixed(3)})`;
      ctx.fill();
    }

    const rSq = repelRadius * repelRadius;
    const tSec = time * 0.0018;

    for (let i = 0; i < dots.length; i++) {
      const d = dots[i];
      let boost = 0;

      if (pointer.active) {
        const dx = d.x - pointer.x;
        const dy = d.y - pointer.y;
        const distSq = dx * dx + dy * dy;
        if (distSq < rSq && distSq > 0.01) {
          const dist = Math.sqrt(distSq);
          const falloff = 1 - dist / repelRadius;
          const push = falloff * falloff * repelStrength;
          d.vx += (dx / dist) * push + pointer.vx * falloff * 0.16;
          d.vy += (dy / dist) * push + pointer.vy * falloff * 0.16;
          boost = falloff;
        }
      }

      // Spring back to home grid position
      d.vx += (d.hx - d.x) * spring;
      d.vy += (d.hy - d.y) * spring;
      d.vx *= damping;
      d.vy *= damping;
      d.x += d.vx;
      d.y += d.vy;

      // Subtle living shimmer on core dots
      const breathe = d.glow > 0 ? 0.88 + 0.12 * Math.sin(tSec + d.phase) : 1;
      const cr = Math.round(d.r + (highlightColor[0] - d.r) * boost * 0.65);
      const cg = Math.round(d.g + (highlightColor[1] - d.g) * boost * 0.65);
      const cb = Math.round(d.b + (highlightColor[2] - d.b) * boost * 0.65);
      const alpha = Math.min(1, d.alpha * breathe + boost * 0.45);
      const radius = d.radius + boost * 1.15;

      // Soft bloom halo on high-burden hotspot dots or hovered dots
      if ((d.glow >= 0.8 && breathe > 0.95) || boost > 0.35) {
        ctx.beginPath();
        ctx.arc(d.x, d.y, radius * 2.2, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${cr}, ${cg}, ${cb}, ${(alpha * 0.16).toFixed(3)})`;
        ctx.fill();
      }

      ctx.beginPath();
      ctx.arc(d.x, d.y, radius, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(${cr}, ${cg}, ${cb}, ${alpha.toFixed(3)})`;
      ctx.fill();
    }

    // Decay pointer velocity smoothly
    pointer.vx *= 0.8;
    pointer.vy *= 0.8;

    rafId = requestAnimationFrame(step);
  }

  function start() {
    if (rafId === null && visible) {
      rafId = requestAnimationFrame(step);
    }
  }

  const targetEl = options.listenOn || canvas;
  targetEl.addEventListener("pointermove", (ev) => {
    const rect = canvas.getBoundingClientRect();
    const nx = ev.clientX - rect.left;
    const ny = ev.clientY - rect.top;
    if (pointer.active) {
      pointer.vx = Math.max(-24, Math.min(24, nx - pointer.x));
      pointer.vy = Math.max(-24, Math.min(24, ny - pointer.y));
    }
    pointer.x = nx;
    pointer.y = ny;
    pointer.active = true;
  });

  targetEl.addEventListener("pointerleave", () => {
    pointer.active = false;
    pointer.vx = 0;
    pointer.vy = 0;
  });

  if (typeof IntersectionObserver !== "undefined") {
    const io = new IntersectionObserver((entries) => {
      visible = entries.some((e) => e.isIntersecting);
      if (visible) start();
    });
    io.observe(canvas);
  }

  const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(resize) : null;
  if (ro) ro.observe(canvas);
  window.addEventListener("resize", resize);

  resize();
  start();
}

export function mountAfricaDotMap(canvas) {
  if (!canvas) return;
  let lastLayout = { offsetX: 0, offsetY: 0, mapSize: 1 };
  const regionEl = document.getElementById("africa-telemetry-region");
  const valEl = document.getElementById("africa-telemetry-val");
  const dotEl = document.getElementById("africa-telemetry-dot");
  const waveEl = document.getElementById("africa-telemetry-wave");

  function setTelemetry(key) {
    const info = SUBREGION_TELEMETRY[key];
    if (!info || !regionEl || !valEl) return;
    regionEl.textContent = info.label;
    valEl.textContent = info.value;
    if (dotEl) {
      dotEl.style.background = info.color;
      dotEl.style.boxShadow = `0 0 8px ${info.color}`;
    }
    if (waveEl) {
      waveEl.setAttribute("stroke", info.color);
    }
  }

  canvas.addEventListener("pointermove", (ev) => {
    const rect = canvas.getBoundingClientRect();
    const nx = (ev.clientX - rect.left - lastLayout.offsetX) / lastLayout.mapSize;
    const ny = (ev.clientY - rect.top - lastLayout.offsetY) / lastLayout.mapSize;
    if (nx >= 0 && nx <= 1 && ny >= 0 && ny <= 1) {
      const hit = classifyAfricaPoint(nx, ny);
      if (hit && hit.key) {
        setTelemetry(hit.key);
      }
    }
  });

  createDotSystem(
    canvas,
    (w, h) => {
      const dots = [];
      const spacing = Math.max(8, Math.min(10, Math.floor(Math.min(w, h) / 34)));
      const padX = w * 0.08;
      const padY = h * 0.06;
      const mapSize = Math.min(w - padX * 2, h - padY * 2);
      const offsetX = (w - mapSize) / 2;
      const offsetY = (h - mapSize) / 2;
      lastLayout = { offsetX, offsetY, mapSize };

      for (let y = spacing * 0.5; y < h; y += spacing) {
        for (let x = spacing * 0.5; x < w; x += spacing) {
          const nx = (x - offsetX) / mapSize;
          const ny = (y - offsetY) / mapSize;
          const region =
            nx >= 0 && nx <= 1 && ny >= 0 && ny <= 1 ? classifyAfricaPoint(nx, ny) : null;

          if (region) {
            dots.push({
              hx: x,
              hy: y,
              x,
              y,
              vx: 0,
              vy: 0,
              radius: region.radius,
              r: region.r,
              g: region.g,
              b: region.b,
              alpha: region.alpha,
              glow: region.glow,
              phase: (x * 0.03 + y * 0.025) % (Math.PI * 2),
            });
          } else {
            // Subtle dim square-grid background matrix (Dribbble signature)
            dots.push({
              hx: x,
              hy: y,
              x,
              y,
              vx: 0,
              vy: 0,
              radius: 0.95,
              r: 148,
              g: 162,
              b: 180,
              alpha: 0.13,
              glow: 0,
              phase: 0,
            });
          }
        }
      }

      const floaters = Array.from({ length: 16 }, (_, idx) => ({
        x: ((idx * 73) % 100) * 0.01 * w,
        y: ((idx * 41) % 100) * 0.01 * h,
        dx: ((idx % 2 === 0 ? 1 : -1) * (0.06 + (idx % 4) * 0.03)),
        dy: -0.05 - (idx % 3) * 0.03,
        radius: 1.2 + (idx % 3) * 0.7,
        r: idx % 3 === 0 ? 214 : idx % 3 === 1 ? 198 : 69,
        g: idx % 3 === 0 ? 110 : idx % 3 === 1 ? 156 : 168,
        b: idx % 3 === 0 ? 92 : idx % 3 === 1 ? 94 : 155,
        alpha: 0.35,
        phase: idx * 0.7,
      }));

      return { dots, floaters };
    },
    { repelRadius: 88, repelStrength: 10.5, spring: 0.085, damping: 0.8 }
  );
}

export function mountAmbientDotHero(canvas) {
  if (!canvas) return;
  const host = canvas.closest(".hero-dot-wrap") || canvas;
  createDotSystem(
    canvas,
    (w, h) => {
      const dots = [];
      const spacing = 16;
      for (let y = spacing * 0.5; y < h; y += spacing) {
        for (let x = spacing * 0.5; x < w; x += spacing) {
          // Stronger dot constellation on the right side of the hero banner, feathering softly left
          const rightBias = Math.max(0, (x / w - 0.18) / 0.82);
          const wave = 0.5 + 0.5 * Math.sin(x * 0.025) * Math.cos(y * 0.04);
          const alpha = 0.06 + rightBias * (0.14 + wave * 0.22);
          const isWarm = (Math.floor(x / spacing) + Math.floor(y / spacing)) % 5 === 0;
          dots.push({
            hx: x,
            hy: y,
            x,
            y,
            vx: 0,
            vy: 0,
            radius: 1.05 + rightBias * wave * 1.15,
            r: isWarm ? 206 : 162,
            g: isWarm ? 154 : 176,
            b: isWarm ? 104 : 192,
            alpha,
            glow: isWarm && rightBias > 0.5 ? 0.6 : 0,
            phase: (x * 0.02 + y * 0.03) % (Math.PI * 2),
          });
        }
      }
      return { dots, floaters: [] };
    },
    { listenOn: host, repelRadius: 96, repelStrength: 8.5, spring: 0.08, damping: 0.82 }
  );
}

// Auto-mount any dot-matrix canvases on the page.
document.addEventListener("DOMContentLoaded", () => {
  const africaCanvas = document.getElementById("africa-dot-map");
  if (africaCanvas) {
    mountAfricaDotMap(africaCanvas);
  }
  for (const heroCanvas of document.querySelectorAll("canvas[data-ambient-dots]")) {
    mountAmbientDotHero(heroCanvas);
  }
});
