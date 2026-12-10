import React, { useEffect, useState } from 'react';
import './BluePreloader.css';

export default function BluePreloader() {
  const [progress, setProgress] = useState(0);
  const [hiding, setHiding] = useState(false);
  const [done, setDone] = useState(false);

  useEffect(() => {
    const start = performance.now();
    const duration = 900; // ms
    let rafId = 0;

    const step = (now: number) => {
      const elapsed = now - start;
      const pct = Math.min(100, Math.round((elapsed / duration) * 100));
      setProgress(pct);

      if (pct < 100) {
        rafId = requestAnimationFrame(step);
      } else {
        setTimeout(() => setHiding(true), 120);
        setTimeout(() => setDone(true), 420);
      }
    };

    rafId = requestAnimationFrame(step);
    return () => cancelAnimationFrame(rafId);
  }, []);

  if (done) return null;

  return (
    <div
      className={`blue-preloader ${hiding ? 'hiding' : ''}`}
      role="status"
      aria-label="Loading Eagle Security"
    >
      <div className="diamond-grid" aria-hidden="true">
        <span className="diamond-cell" />
        <span className="diamond-cell" />
        <span className="diamond-cell" />
        <span className="diamond-cell" />
        <span className="diamond-cell" />
        <span className="diamond-cell" />
        <span className="diamond-cell empty" />
        <span className="diamond-cell" />
        <span className="diamond-cell" />
      </div>

      <div className="preloader-label">Loading...</div>
      <div className="preloader-track">
        <div className="preloader-fill" style={{ width: `${progress}%` }} />
      </div>
      <div className="preloader-percent">{progress}%</div>
    </div>
  );
}
