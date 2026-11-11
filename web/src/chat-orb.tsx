import { useEffect, useRef, type CSSProperties } from "react";

import { buildCoreNodes, coreRGB, TAU } from "./core-sphere";

// The sphere behind the chat reacts to the conversation. idle breathes at
// rest; thinking sustains a brighter, faster-spinning plateau with sparks
// converging inward along the ring (the documents being searched); settled
// fires one brief flash on top of that plateau, then eases back down to idle.
export type ChatPhase = "idle" | "thinking" | "settled";

const THINK_PLATEAU = 3.1;
const SETTLE_KICK = 2.6;

// Labels sit in two columns outside the conversation column (760px wide,
// centered like the sphere), following the curve of the ring: the middle
// label of each side is pushed further out.
const LABEL_INSET_PX = 420;
const LABEL_BULGE_PX = 52;
const LABEL_SPREAD = 34; // % of the sphere's height between rows

function orbLabelStyle(i: number, total: number): CSSProperties {
  const perSide = Math.ceil(total / 2);
  const left = i < perSide;
  const count = left ? perSide : total - perSide;
  const row = (left ? i : i - perSide) - (count - 1) / 2;
  const bulge = Math.max(0, 1 - Math.abs(row)) * LABEL_BULGE_PX;
  const offset = LABEL_INSET_PX + bulge;
  return {
    top: `${50 + row * LABEL_SPREAD}%`,
    left: `calc(50% ${left ? "-" : "+"} ${offset}px)`,
    transform: left ? "translate(-100%, -50%)" : "translate(0, -50%)",
  };
}

export function ChatOrb({
  phase,
  labels,
  className = "",
}: {
  phase: ChatPhase;
  // Kinds of documents the assistant searches, set just outside the ring.
  labels: string[];
  className?: string;
}) {
  const hostRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const phaseRef = useRef<ChatPhase>(phase);

  useEffect(() => {
    phaseRef.current = phase;
  }, [phase]);

  useEffect(() => {
    const host = hostRef.current;
    const canvas = canvasRef.current;
    if (!host || !canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const reducedQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
    let w = 0;
    let h = 0;
    let raf = 0;
    let running = false;
    let inView = true;
    let time = 0;
    let last = performance.now();

    let spin = 0;
    let prevPhase: ChatPhase = phaseRef.current;

    const coreNodes = buildCoreNodes();

    function resize() {
      const dpr = Math.min(window.devicePixelRatio || 1, 1.75);
      w = host!.clientWidth;
      h = host!.clientHeight;
      canvas!.width = Math.max(1, Math.round(w * dpr));
      canvas!.height = Math.max(1, Math.round(h * dpr));
      ctx!.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    function draw(animate: boolean) {
      const currentPhase = phaseRef.current;
      if (animate) {
        if (currentPhase === "settled" && prevPhase === "thinking") {
          spin += SETTLE_KICK;
        }
        prevPhase = currentPhase;
      }

      ctx!.clearRect(0, 0, w, h);
      const cx = w / 2;
      const cy = h / 2;
      const R = Math.min(w, h) * 0.42;
      const cr = Math.min(w, h) * 0.315;
      const scrollKick = animate ? spin : 0;
      const rot = animate ? time * 0.32 + scrollKick : 0.8;
      const tilt = animate ? Math.sin(time * 0.18) * 0.35 + scrollKick * 0.06 : 0.2;
      const scrollPulse = Math.min(Math.abs(scrollKick) / 5, 1);
      const thinking = animate && currentPhase === "thinking";
      const convergeAmt = thinking ? Math.min(spin / THINK_PLATEAU, 1) : 0;

      const pts = coreNodes.map((n) => {
        const sx = Math.sin(n.phi) * Math.cos(n.theta + rot);
        let sy = Math.cos(n.phi);
        let sz = Math.sin(n.phi) * Math.sin(n.theta + rot);
        const y2 = sy * Math.cos(tilt) - sz * Math.sin(tilt);
        sz = sy * Math.sin(tilt) + sz * Math.cos(tilt);
        sy = y2;
        return { x: cx + sx * cr * n.r, y: cy + sy * cr * n.r * 0.94, z: sz };
      });

      ctx!.lineWidth = 0.9;
      const linkD = cr * 0.55;
      for (let i = 0; i < pts.length; i++) {
        for (let j = i + 1; j < pts.length; j++) {
          const dx = pts[i].x - pts[j].x;
          const dy = pts[i].y - pts[j].y;
          const d = Math.hypot(dx, dy);
          if (d > linkD) continue;
          const depth = (pts[i].z + pts[j].z) / 2;
          const alpha = (1 - d / linkD) * (0.22 + 0.2 * depth);
          if (alpha <= 0.02) continue;
          ctx!.strokeStyle = `rgba(${coreRGB((depth + 1) / 2)}, ${alpha.toFixed(3)})`;
          ctx!.beginPath();
          ctx!.moveTo(pts[i].x, pts[i].y);
          ctx!.lineTo(pts[j].x, pts[j].y);
          ctx!.stroke();
        }
      }

      ctx!.lineWidth = 0.6;
      for (let k = 0; k < 10; k++) {
        const a = pts[(k * 11) % pts.length];
        const b = pts[(k * 29 + 62) % pts.length];
        const depth = (a.z + b.z + 2) / 4;
        ctx!.strokeStyle = `rgba(${coreRGB(depth)}, ${(0.1 + depth * 0.12).toFixed(3)})`;
        ctx!.beginPath();
        ctx!.moveTo(a.x, a.y);
        ctx!.lineTo(b.x, b.y);
        ctx!.stroke();
        if (animate) {
          const tt = (time * (0.25 + (k % 4) * 0.09) + k * 0.37) % 1;
          const sxp = a.x + (b.x - a.x) * tt;
          const syp = a.y + (b.y - a.y) * tt;
          const fade = Math.sin(tt * Math.PI);
          const grad = ctx!.createRadialGradient(sxp, syp, 0, sxp, syp, 5);
          grad.addColorStop(0, `rgba(210, 224, 255, ${(0.8 * fade).toFixed(3)})`);
          grad.addColorStop(1, "rgba(210, 224, 255, 0)");
          ctx!.fillStyle = grad;
          ctx!.beginPath();
          ctx!.arc(sxp, syp, 5, 0, TAU);
          ctx!.fill();
        }
      }

      for (const p of pts) {
        const depth = (p.z + 1) / 2;
        const tw = animate ? 0.85 + 0.15 * Math.sin(time * 2 + p.x * 0.1) : 1;
        ctx!.fillStyle = `rgba(${coreRGB(depth)}, ${(0.28 + depth * 0.62 * tw).toFixed(3)})`;
        ctx!.beginPath();
        ctx!.arc(p.x, p.y, 0.9 + depth * 2.5, 0, TAU);
        ctx!.fill();
      }

      const heart = ctx!.createRadialGradient(cx, cy, 0, cx, cy, cr * 1.25);
      heart.addColorStop(0, "rgba(124, 155, 255, 0.16)");
      heart.addColorStop(1, "rgba(124, 155, 255, 0)");
      ctx!.fillStyle = heart;
      ctx!.beginPath();
      ctx!.arc(cx, cy, cr * 1.25, 0, TAU);
      ctx!.fill();

      const breath = (animate ? Math.sin(time * 1.2) * 2 : 0) + scrollPulse * 5;
      ctx!.lineWidth = 1 + scrollPulse * 0.5;
      ctx!.strokeStyle = `rgba(${coreRGB(0.55 + scrollPulse * 0.35)}, ${(0.32 + scrollPulse * 0.16).toFixed(3)})`;
      ctx!.beginPath();
      ctx!.arc(cx, cy, R + breath, 0, TAU);
      ctx!.stroke();
      const ringGlow = ctx!.createRadialGradient(cx, cy, R * 0.94, cx, cy, R * 1.08);
      ringGlow.addColorStop(0, "rgba(124, 155, 255, 0)");
      ringGlow.addColorStop(0.5, `rgba(124, 155, 255, ${(0.035 + scrollPulse * 0.06).toFixed(3)})`);
      ringGlow.addColorStop(1, "rgba(124, 155, 255, 0)");
      ctx!.fillStyle = ringGlow;
      ctx!.beginPath();
      ctx!.arc(cx, cy, R * 1.08, 0, TAU);
      ctx!.fill();
      for (let k = 0; k < 3; k++) {
        const a = (animate ? time * 0.5 + scrollKick * 0.4 : 0) + (k * TAU) / 3;
        const x = cx + Math.cos(a) * (R + breath);
        const y = cy + Math.sin(a) * (R + breath);
        ctx!.fillStyle = "rgba(214, 226, 255, 0.9)";
        ctx!.beginPath();
        ctx!.arc(x, y, 2.4, 0, TAU);
        ctx!.fill();
      }

      // convergence sparks: while thinking, energy travels inward from the
      // shield ring toward the core, reading as "searching the vault."
      if (convergeAmt > 0.02) {
        const nConv = 7;
        ctx!.lineWidth = 0.8;
        for (let k = 0; k < nConv; k++) {
          const a = (k / nConv) * TAU + time * 0.22;
          const ringX = cx + Math.cos(a) * (R + breath);
          const ringY = cy + Math.sin(a) * (R + breath);
          const tt = (time * (0.8 + (k % 3) * 0.18) + k * 0.53) % 1;
          const sxp = ringX + (cx - ringX) * tt;
          const syp = ringY + (cy - ringY) * tt;
          ctx!.strokeStyle = `rgba(${coreRGB(0.65)}, ${(0.05 * convergeAmt).toFixed(3)})`;
          ctx!.beginPath();
          ctx!.moveTo(ringX, ringY);
          ctx!.lineTo(cx, cy);
          ctx!.stroke();
          const fade = Math.sin(tt * Math.PI);
          const grad = ctx!.createRadialGradient(sxp, syp, 0, sxp, syp, 4.5);
          grad.addColorStop(0, `rgba(214, 226, 255, ${(0.85 * fade * convergeAmt).toFixed(3)})`);
          grad.addColorStop(1, "rgba(214, 226, 255, 0)");
          ctx!.fillStyle = grad;
          ctx!.beginPath();
          ctx!.arc(sxp, syp, 4.5, 0, TAU);
          ctx!.fill();
        }
      }
    }

    function frame(now: number) {
      const dt = Math.min((now - last) / 1000, 0.05);
      last = now;
      time += dt;

      const currentPhase = phaseRef.current;
      const target = currentPhase === "thinking" ? THINK_PLATEAU : 0;
      const rate = currentPhase === "thinking" ? 2.4 : 2.1;
      spin += (target - spin) * Math.min(1, dt * rate);

      draw(true);
      if (running) raf = requestAnimationFrame(frame);
    }

    function start() {
      if (reducedQuery.matches) {
        running = false;
        cancelAnimationFrame(raf);
        draw(false);
        return;
      }
      if (!running && inView && !document.hidden) {
        running = true;
        last = performance.now();
        raf = requestAnimationFrame(frame);
      }
    }

    function stop() {
      running = false;
      cancelAnimationFrame(raf);
    }

    const io = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          inView = entry.isIntersecting;
          if (inView) start();
          else stop();
        }
      },
      { rootMargin: "80px" },
    );

    const ro = new ResizeObserver(() => {
      resize();
      if (reducedQuery.matches || !running) draw(!reducedQuery.matches && running);
      if (reducedQuery.matches) draw(false);
    });

    function onVisibility() {
      if (document.hidden) stop();
      else start();
    }
    const onMotionChange = () => {
      stop();
      start();
    };

    resize();
    draw(!reducedQuery.matches);
    start();
    io.observe(host);
    ro.observe(host);
    document.addEventListener("visibilitychange", onVisibility);
    reducedQuery.addEventListener("change", onMotionChange);

    return () => {
      stop();
      io.disconnect();
      ro.disconnect();
      document.removeEventListener("visibilitychange", onVisibility);
      reducedQuery.removeEventListener("change", onMotionChange);
    };
    // Mounted once: phase updates flow through phaseRef so the animation
    // never restarts (and coreNodes/rotation state never resets) mid-reply.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div ref={hostRef} className={`syn-mini ${className}`.trim()} aria-hidden="true">
      <canvas ref={canvasRef} />
      {labels.map((label, i) => (
        <span
          key={label}
          className="syn-chat-orb-label"
          style={orbLabelStyle(i, labels.length)}
        >
          {label}
        </span>
      ))}
    </div>
  );
}
