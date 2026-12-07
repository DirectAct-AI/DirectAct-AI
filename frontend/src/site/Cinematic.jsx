import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import { LogoMark } from '../components/brand/Logo.jsx';
import { cx } from '../lib/format.js';
import { HERO_VIDEO } from './media.js';

const Core3D = lazy(() => import('./Core3D.jsx'));

/**
 * Hero backdrop. When a real video is configured in media.js it plays muted, looped and inline
 * over the animated layer, fading in only once it can play (a failed or blocked video simply
 * leaves the animated layer showing). Without a video, the original animated scene is used:
 * drifting ember/ice light, a gliding perspective light grid, a horizon line and a vignette.
 */
export function CinematicBackdrop({ className = '' }) {
  const [videoReady, setVideoReady] = useState(false);
  const [videoFailed, setVideoFailed] = useState(false);
  const videoRef = useRef(null);
  const useVideo = HERO_VIDEO && !videoFailed
    && typeof window !== 'undefined'
    && !matchMedia('(prefers-reduced-motion: reduce)').matches
    && !navigator.connection?.saveData;

  useEffect(() => {
    const v = videoRef.current;
    if (!v) return undefined;
    // Pause off-screen to save battery; resume when the hero is visible again.
    const io = new IntersectionObserver(([e]) => {
      if (e.isIntersecting) v.play().catch(() => {}); else v.pause();
    });
    io.observe(v);
    return () => io.disconnect();
  }, [useVideo]);

  return (
    <div className={cx('s49-backdrop', className)} aria-hidden="true">
      <div className="s49-aurora s49-aurora-a" />
      <div className="s49-aurora s49-aurora-b" />
      <div className="s49-aurora s49-aurora-c" />
      <div className="s49-horizon"><div className="s49-horizon-glow" /></div>
      {useVideo && (
        <video
          ref={videoRef}
          className="s49-video"
          data-ready={videoReady}
          poster={HERO_VIDEO.poster}
          autoPlay muted loop playsInline preload="metadata"
          disablePictureInPicture
          onCanPlay={() => setVideoReady(true)}
          onError={() => setVideoFailed(true)}
        >
          {HERO_VIDEO.webm && <source src={HERO_VIDEO.webm} type="video/webm" />}
          {HERO_VIDEO.mp4 && <source src={HERO_VIDEO.mp4} type="video/mp4" />}
        </video>
      )}
      <div className="s49-scanline" />
      <div className="s49-vignette" />
    </div>
  );
}

/** Still image of the core: shown while the 3D scene loads, and kept when WebGL is unavailable. */
function CorePoster({ hidden }) {
  return (
    <div className={cx('s49-core-poster transition-opacity duration-700', hidden && 'opacity-0')} aria-hidden="true">
      <div className="relative">
        <LogoMark size={168} className="relative drop-shadow-[0_30px_60px_rgb(255_91_31/0.35)]" />
      </div>
    </div>
  );
}

function canUseWebGL() {
  try {
    const c = document.createElement('canvas');
    const gl = window.WebGLRenderingContext && (c.getContext('webgl2') || c.getContext('webgl'));
    gl?.getExtension('WEBGL_lose_context')?.loseContext(); // free the probe context right away
    return !!gl;
  } catch {
    return false;
  }
}

/**
 * The interactive 3D centerpiece. Three.js is loaded only after the page has painted (it is a
 * separate chunk), never on devices without WebGL, and the poster stays until the first frame.
 */
export function HeroCore({ className = '' }) {
  const [load, setLoad] = useState(false);
  const [ready, setReady] = useState(false);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!canUseWebGL()) { setFailed(true); return undefined; }
    if ('requestIdleCallback' in window) {
      const id = window.requestIdleCallback(() => setLoad(true), { timeout: 1200 });
      return () => window.cancelIdleCallback(id);
    }
    const id = setTimeout(() => setLoad(true), 250);
    return () => clearTimeout(id);
  }, []);

  return (
    <div className={cx('relative', className)}>
      <CorePoster hidden={ready && !failed} />
      {load && !failed && (
        <Suspense fallback={null}>
          <Core3D
            className={cx('absolute inset-0 transition-opacity duration-1000', ready ? 'opacity-100' : 'opacity-0')}
            onReady={() => setReady(true)}
            onError={() => setFailed(true)}
          />
        </Suspense>
      )}
    </div>
  );
}
