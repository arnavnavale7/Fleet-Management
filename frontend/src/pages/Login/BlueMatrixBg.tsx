import React, { useEffect, useRef } from 'react';

const CHARS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789$&@#/<>[]{}*+=;:?!';

export default function BlueMatrixBg() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const prefersReducedMotion =
      typeof window !== 'undefined' &&
      window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

    const fontSize = 18;
    const colWidth = 14;
    const rowHeight = 24;

    let cols = 0;
    let rows = 0;
    let grid: string[] = [];
    let intensities: number[] = [];
    let rafId = 0;
    let lastTick = 0;

    const initGrid = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const w = window.innerWidth;
      const h = window.innerHeight;
      canvas.width = w * dpr;
      canvas.height = h * dpr;
      canvas.style.width = `${w}px`;
      canvas.style.height = `${h}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      cols = Math.ceil(w / colWidth) + 1;
      rows = Math.ceil(h / rowHeight) + 1;
      const total = cols * rows;
      grid = Array.from({ length: total }, () => CHARS[Math.floor(Math.random() * CHARS.length)]);
      intensities = Array.from({ length: total }, () => 0.15 + Math.random() * 0.32);
    };

    const draw = () => {
      const w = window.innerWidth;
      const h = window.innerHeight;

      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, w, h);

      ctx.font = `500 ${fontSize}px "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace`;
      ctx.textBaseline = 'top';

      for (let r = 0; r < rows; r++) {
        const y = r * rowHeight;
        // Soft bottom fade like reference image
        const edgeFade = y > h * 0.82 ? Math.max(0.15, 1 - (y - h * 0.82) / (h * 0.18)) : 1;
        for (let c = 0; c < cols; c++) {
          const idx = r * cols + c;
          const alpha = intensities[idx] * edgeFade;
          ctx.fillStyle = `rgba(37, 99, 235, ${alpha.toFixed(3)})`;
          ctx.fillText(grid[idx], c * colWidth, y);
        }
      }
    };

    const tick = (now: number) => {
      if (now - lastTick >= 90) {
        lastTick = now;
        // Mutate ~5% of cells each tick for subtle living matrix effect
        const mutations = Math.max(8, Math.floor(grid.length * 0.05));
        for (let i = 0; i < mutations; i++) {
          const idx = Math.floor(Math.random() * grid.length);
          grid[idx] = CHARS[Math.floor(Math.random() * CHARS.length)];
          intensities[idx] = 0.14 + Math.random() * 0.42;
        }
        draw();
      }
      rafId = requestAnimationFrame(tick);
    };

    initGrid();
    draw();

    if (!prefersReducedMotion) {
      rafId = requestAnimationFrame(tick);
    }

    window.addEventListener('resize', initGrid);
    return () => {
      window.removeEventListener('resize', initGrid);
      if (rafId) cancelAnimationFrame(rafId);
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      style={{
        position: 'fixed',
        inset: 0,
        pointerEvents: 'none',
        zIndex: 0,
      }}
    />
  );
}
