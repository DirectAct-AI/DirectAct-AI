import { useEffect, useRef } from 'react';
import {
  ACESFilmicToneMapping, AdditiveBlending, BufferGeometry, CanvasTexture, Color, DirectionalLight, ExtrudeGeometry,
  Float32BufferAttribute, Group, LineBasicMaterial, LineLoop, Mesh, MeshBasicMaterial, MeshPhysicalMaterial, PerspectiveCamera,
  PlaneGeometry, PMREMGenerator, PointLight, Points, PointsMaterial, Raycaster, Scene, Shape, SphereGeometry, Sprite,
  SpriteMaterial, SRGBColorSpace, TorusGeometry, Vector2, WebGLRenderer,
} from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';

/*
 * "The Act Core": the Direct Act mark rebuilt as a real 3D object.
 *
 * The obsidian glass tile and the ember chevron are the logo, extruded. The teal sphere is the
 * live node the action starts from. Three orbit rings carry seven beads, one for each stage a task
 * goes through (instruction → understanding → planning → inspection → action → verification →
 * done). A star field gives depth. The object follows the pointer, floats, eases in on load,
 * reacts on hover, and a click or tap on it sends out the same ripple the logo makes when it acts.
 *
 * Performance: one draw-light scene, pixel ratio capped (lower on weak devices, lowered again if
 * frames are slow), rendering paused off-screen and in background tabs, everything disposed on
 * unmount. With reduced motion a single still frame is drawn.
 */

const EMBER = '#ff5b1f';
const ICE = '#9fe7ff';
const TEAL = '#2fd6c0';
const S = 0.085; // logo units (64×64 viewBox) → scene units

function isLowPower() {
  const cores = navigator.hardwareConcurrency || 4;
  const mem = navigator.deviceMemory || 8;
  return cores <= 4 || mem <= 4 || matchMedia('(max-width: 767px)').matches;
}

function radialTexture(inner, outer = 'rgba(0,0,0,0)', size = 128) {
  const c = document.createElement('canvas');
  c.width = c.height = size;
  const g = c.getContext('2d');
  const grd = g.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  grd.addColorStop(0, inner);
  grd.addColorStop(1, outer);
  g.fillStyle = grd;
  g.fillRect(0, 0, size, size);
  const t = new CanvasTexture(c);
  t.colorSpace = SRGBColorSpace;
  return t;
}

/** Logo path M19 18h14.5L48 32 33.5 46H19l14.5-14z, centred and flipped into scene space. */
function chevronShape() {
  const p = (x, y) => [(x - 32) * S, (32 - y) * S];
  const s = new Shape();
  s.moveTo(...p(19, 18));
  s.lineTo(...p(33.5, 18));
  s.lineTo(...p(48, 32));
  s.lineTo(...p(33.5, 46));
  s.lineTo(...p(19, 46));
  s.lineTo(...p(33.5, 32));
  s.closePath();
  return s;
}

function roundedRect(size, r) {
  const h = size / 2;
  const s = new Shape();
  s.moveTo(-h + r, -h);
  s.lineTo(h - r, -h);
  s.quadraticCurveTo(h, -h, h, -h + r);
  s.lineTo(h, h - r);
  s.quadraticCurveTo(h, h, h - r, h);
  s.lineTo(-h + r, h);
  s.quadraticCurveTo(-h, h, -h, h - r);
  s.lineTo(-h, -h + r);
  s.quadraticCurveTo(-h, -h, -h + r, -h);
  return s;
}

const easeOutExpo = (x) => (x >= 1 ? 1 : 1 - 2 ** (-10 * x));
const damp = (a, b, lambda, dt) => a + (b - a) * (1 - Math.exp(-lambda * dt));

export default function Core3D({ onReady, onError, className = '' }) {
  const hostRef = useRef(null);
  const cbs = useRef({ onReady, onError });
  cbs.current = { onReady, onError };

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return undefined;
    const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const low = isLowPower();
    const finePointer = matchMedia('(hover: hover) and (pointer: fine)').matches;

    let renderer;
    try {
      renderer = new WebGLRenderer({ antialias: !low, alpha: true, powerPreference: 'high-performance' });
    } catch {
      cbs.current.onError?.();
      return undefined;
    }
    let dprCap = low ? 1.25 : 1.75;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, dprCap));
    renderer.outputColorSpace = SRGBColorSpace;
    renderer.toneMapping = ACESFilmicToneMapping;
    renderer.toneMappingExposure = 0.95;
    renderer.setClearColor(0x000000, 0);
    const canvas = renderer.domElement;
    canvas.setAttribute('aria-hidden', 'true');
    canvas.style.display = 'block';
    canvas.style.width = '100%';
    canvas.style.height = '100%';
    canvas.style.touchAction = 'pan-y';
    host.appendChild(canvas);

    const scene = new Scene();
    const pmrem = new PMREMGenerator(renderer);
    const roomEnv = new RoomEnvironment();
    const envTex = pmrem.fromScene(roomEnv, 0.04).texture;
    scene.environment = envTex;

    const camera = new PerspectiveCamera(32, 1, 0.1, 100);
    camera.position.set(0, 0, 16.5);

    // ── Lights: warm key, cool rim, ember fill near the chevron tip
    const key = new DirectionalLight('#ffe6d6', 0.9);
    key.position.set(5, 6, 8);
    const rim = new PointLight('#7fd8ff', 60, 30, 2);
    rim.position.set(-6, 3, -5);
    const fill = new PointLight(EMBER, 8, 14, 2);
    fill.position.set(3.5, -1, 3);
    scene.add(key, rim, fill);

    // ── The core: tile + chevron + node
    const core = new Group();
    scene.add(core);

    const tileGeo = new ExtrudeGeometry(roundedRect(64 * S, 16 * S), {
      depth: 0.32, bevelEnabled: true, bevelThickness: 0.12, bevelSize: 0.12, bevelSegments: low ? 2 : 5, curveSegments: low ? 6 : 14,
    });
    tileGeo.center();
    const tileMat = new MeshPhysicalMaterial({
      color: '#0d1219', metalness: 0.25, roughness: 0.14, clearcoat: 1, clearcoatRoughness: 0.06,
      iridescence: low ? 0 : 0.35, iridescenceIOR: 1.3, envMapIntensity: 1.15, transparent: true, opacity: 0.92,
    });
    const tile = new Mesh(tileGeo, tileMat);
    tile.position.z = -0.35;
    core.add(tile);

    // light-catching edge around the tile face
    const edgePts = roundedRect(64 * S + 0.18, 16 * S + 0.1).getPoints(low ? 10 : 24);
    const edgeGeo = new BufferGeometry().setFromPoints(edgePts);
    const edgeMat = new LineBasicMaterial({ color: ICE, transparent: true, opacity: 0.35, blending: AdditiveBlending, depthWrite: false });
    const edge = new LineLoop(edgeGeo, edgeMat);
    edge.position.z = -0.1;
    core.add(edge);

    const chevGeo = new ExtrudeGeometry(chevronShape(), {
      depth: 0.55, bevelEnabled: true, bevelThickness: 0.07, bevelSize: 0.06, bevelSegments: low ? 2 : 4,
    });
    const chevMat = new MeshPhysicalMaterial({
      color: '#ff5014', metalness: 0.45, roughness: 0.3, clearcoat: 1, clearcoatRoughness: 0.08,
      emissive: '#ff3a00', emissiveIntensity: 0.12, envMapIntensity: 0.9,
    });
    const chevron = new Mesh(chevGeo, chevMat);
    chevron.position.z = 0.05;
    core.add(chevron);

    const nodePos = [(19 - 32) * S, 0, 0.45];
    const nodeGeo = new SphereGeometry(4.5 * S, low ? 20 : 40, low ? 14 : 28);
    const nodeMat = new MeshPhysicalMaterial({ color: TEAL, emissive: TEAL, emissiveIntensity: 1.6, roughness: 0.2, clearcoat: 1 });
    const node = new Mesh(nodeGeo, nodeMat);
    node.position.set(...nodePos);
    core.add(node);

    const haloTex = radialTexture('rgba(47,214,192,0.9)');
    const halo = new Sprite(new SpriteMaterial({ map: haloTex, color: TEAL, transparent: true, blending: AdditiveBlending, depthWrite: false, opacity: 0.75 }));
    halo.position.set(nodePos[0], nodePos[1], nodePos[2] + 0.1);
    halo.scale.setScalar(2.2);
    core.add(halo);

    const tipTex = radialTexture('rgba(255,120,60,0.9)');
    const tipGlow = new Sprite(new SpriteMaterial({ map: tipTex, transparent: true, blending: AdditiveBlending, depthWrite: false, opacity: 0.5 }));
    tipGlow.position.set((48 - 32) * S, 0, 0.7);
    tipGlow.scale.setScalar(2.4);
    core.add(tipGlow);

    // ── Orbits: three rings, seven stage beads
    const orbits = new Group();
    scene.add(orbits);
    const ringDefs = [
      { r: 4.7, tilt: [1.22, 0.18, 0], speed: 0.09, opacity: 0.38 },
      { r: 5.5, tilt: [1.05, -0.5, 0.3], speed: -0.05, opacity: 0.22 },
      { r: 3.95, tilt: [1.4, 0.7, -0.2], speed: 0.13, opacity: 0.16 },
    ];
    const rings = ringDefs.map((d, i) => {
      const geo = new TorusGeometry(d.r, i === 0 ? 0.014 : 0.01, 6, low ? 120 : 240);
      const mat = new MeshBasicMaterial({ color: i === 0 ? ICE : i === 1 ? '#c7d6ea' : TEAL, transparent: true, opacity: d.opacity, blending: AdditiveBlending, depthWrite: false });
      const ring = new Mesh(geo, mat);
      ring.rotation.set(...d.tilt);
      const pivot = new Group();
      pivot.add(ring);
      orbits.add(pivot);
      return { ring, pivot, ...d };
    });
    const beadGeo = new SphereGeometry(0.075, 12, 10);
    const beads = [];
    for (let i = 0; i < 7; i += 1) {
      const active = i === 4; // the "action" stage
      const mat = new MeshBasicMaterial({ color: active ? EMBER : i < 4 ? TEAL : ICE, transparent: true, opacity: 0.95 });
      const bead = new Mesh(beadGeo, mat);
      const a = (i / 7) * Math.PI * 2;
      bead.position.set(Math.cos(a) * rings[0].r, Math.sin(a) * rings[0].r, 0);
      if (active) {
        bead.scale.setScalar(1.8);
        const g = new Sprite(new SpriteMaterial({ map: tipTex, transparent: true, blending: AdditiveBlending, depthWrite: false, opacity: 0.85 }));
        g.scale.setScalar(0.9);
        bead.add(g);
      }
      rings[0].ring.add(bead);
      beads.push(bead);
    }

    // ── Depth: star field in a shell around the core
    const count = low ? 260 : 900;
    const pos = new Float32Array(count * 3);
    for (let i = 0; i < count; i += 1) {
      const r = 7 + Math.random() * 14;
      const th = Math.random() * Math.PI * 2;
      const ph = Math.acos(2 * Math.random() - 1);
      pos[i * 3] = r * Math.sin(ph) * Math.cos(th);
      pos[i * 3 + 1] = r * Math.sin(ph) * Math.sin(th) * 0.7;
      pos[i * 3 + 2] = r * Math.cos(ph) - 6;
    }
    const starGeo = new BufferGeometry();
    starGeo.setAttribute('position', new Float32BufferAttribute(pos, 3));
    const starTex = radialTexture('rgba(255,255,255,1)', 'rgba(255,255,255,0)', 32);
    const stars = new Points(starGeo, new PointsMaterial({
      size: 0.075, map: starTex, color: new Color('#bfe9ff'), transparent: true, opacity: 0.7, depthWrite: false, blending: AdditiveBlending,
    }));
    scene.add(stars);

    // ── Contact shadow under the floating object
    const shadowTex = radialTexture('rgba(0,0,0,0.85)');
    const shadow = new Mesh(new PlaneGeometry(7, 7), new MeshBasicMaterial({ map: shadowTex, transparent: true, depthWrite: false, opacity: 0.6 }));
    shadow.rotation.x = -Math.PI / 2;
    shadow.position.y = -4.3;
    scene.add(shadow);
    const floorGlow = new Sprite(new SpriteMaterial({ map: tipTex, transparent: true, blending: AdditiveBlending, depthWrite: false, opacity: 0.18 }));
    floorGlow.scale.set(9, 2.2, 1);
    floorGlow.position.set(0, -4.25, 0);
    scene.add(floorGlow);

    // ── Click ripples (the logo's "act" ring)
    const rippleGeo = new TorusGeometry(1, 0.025, 6, 96);
    const ripples = Array.from({ length: 3 }, () => {
      const m = new Mesh(rippleGeo, new MeshBasicMaterial({ color: '#ff8a4c', transparent: true, opacity: 0, blending: AdditiveBlending, depthWrite: false }));
      m.position.set((48 - 32) * S, 0, 0.7);
      m.visible = false;
      core.add(m);
      return { m, t: -1 };
    });
    let rippleIdx = 0;
    let pulse = 0;
    const fireRipple = () => {
      const r = ripples[rippleIdx];
      rippleIdx = (rippleIdx + 1) % ripples.length;
      r.t = 0;
      r.m.visible = true;
      pulse = 1;
    };

    // ── Interaction state
    const pointer = { x: 0, y: 0, tx: 0, ty: 0 };
    let excite = 0;
    let exciteTarget = 0;
    let scrollP = 0;
    const ndc = new Vector2();
    const ray = new Raycaster();
    let hoverCheck = false;

    const onWindowMove = (e) => {
      pointer.tx = (e.clientX / window.innerWidth) * 2 - 1;
      pointer.ty = (e.clientY / window.innerHeight) * 2 - 1;
    };
    const toNdc = (e) => {
      const r = canvas.getBoundingClientRect();
      ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    };
    const hitCore = () => {
      ray.setFromCamera(ndc, camera);
      return ray.intersectObjects([chevron, tile, node], false).length > 0;
    };
    const onCanvasMove = (e) => { toNdc(e); hoverCheck = true; };
    const onCanvasLeave = () => { exciteTarget = 0; canvas.style.cursor = ''; };
    const onCanvasDown = (e) => {
      toNdc(e);
      if (hitCore()) {
        fireRipple();
        if (reduced || still) frame(performance.now());
      }
    };
    const onScroll = () => {
      const h = host.getBoundingClientRect();
      scrollP = Math.min(1, Math.max(0, -h.top / Math.max(1, h.height)));
    };
    if (finePointer && !reduced) window.addEventListener('pointermove', onWindowMove, { passive: true });
    canvas.addEventListener('pointermove', onCanvasMove);
    canvas.addEventListener('pointerleave', onCanvasLeave);
    canvas.addEventListener('pointerdown', onCanvasDown);
    window.addEventListener('scroll', onScroll, { passive: true });

    // ── Size
    let narrow = false;
    const resize = () => {
      const w = host.clientWidth;
      const h = host.clientHeight;
      if (!w || !h) return;
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      narrow = camera.aspect < 1;
      camera.updateProjectionMatrix();
      if (reduced || still) frame(performance.now());
    };
    const ro = new ResizeObserver(resize);
    ro.observe(host);

    // ── Loop
    const start = performance.now();
    let last = start;
    let raf = 0;
    let running = false;
    let visible = true;
    let frames = 0;
    let slowTime = 0;
    let readySent = false;
    let still = false;

    function frame(now) {
      const t = reduced ? 6 : (now - start) / 1000;
      const rawDt = (now - last) / 1000;
      const dt = reduced ? 1 : Math.min(0.05, rawDt);
      last = now;

      const intro = reduced ? 1 : easeOutExpo(Math.min(1, t / 1.8));

      // hover check once per frame, only after the pointer moved on the canvas
      if (hoverCheck) {
        hoverCheck = false;
        const hit = hitCore();
        exciteTarget = hit ? 1 : 0;
        canvas.style.cursor = hit ? 'pointer' : '';
      }
      excite = damp(excite, exciteTarget, 4, dt);
      pulse = Math.max(0, pulse - dt * 1.4);

      pointer.x = damp(pointer.x, pointer.tx, 3, dt);
      pointer.y = damp(pointer.y, pointer.ty, 3, dt);

      // core pose: idle float + pointer follow + entrance turn
      core.rotation.y = -0.42 + pointer.x * 0.42 + Math.sin(t * 0.35) * 0.14 - (1 - intro) * 1.2;
      core.rotation.x = 0.1 + pointer.y * 0.26 + Math.sin(t * 0.5) * 0.04;
      core.rotation.z = Math.sin(t * 0.27) * 0.03;
      core.position.y = Math.sin(t * 0.8) * 0.14 + (1 - intro) * -0.6;
      core.scale.setScalar(0.8 + 0.2 * intro + excite * 0.03);

      orbits.rotation.y = core.rotation.y * 0.5;
      orbits.rotation.x = core.rotation.x * 0.5;
      for (const r of rings) r.ring.rotation.z += dt * r.speed * (1 + excite * 2.2);
      orbits.scale.setScalar(0.6 + 0.4 * intro);

      halo.scale.setScalar(2.1 + Math.sin(t * 2.4) * 0.18 + excite * 0.7 + pulse * 1.2);
      nodeMat.emissiveIntensity = 1.4 + excite * 0.8 + pulse;
      chevMat.emissiveIntensity = 0.1 + excite * 0.28 + pulse * 0.6;
      tipGlow.material.opacity = 0.22 + excite * 0.25 + pulse * 0.5;
      edgeMat.opacity = 0.26 + excite * 0.3;
      fill.intensity = 8 + excite * 10 + pulse * 26;

      for (const r of ripples) {
        if (r.t < 0) continue;
        r.t += dt;
        const k = r.t / 1.1;
        if (k >= 1) { r.t = -1; r.m.visible = false; continue; }
        r.m.scale.setScalar(0.3 + easeOutExpo(k) * 5.5);
        r.m.material.opacity = (1 - k) * 0.9;
      }

      stars.rotation.y = t * 0.012 - pointer.x * 0.08;
      stars.rotation.x = pointer.y * 0.05;

      shadow.material.opacity = (0.55 - core.position.y * 0.6) * intro;
      shadow.scale.setScalar(1 - core.position.y * 0.15);
      floorGlow.material.opacity = (0.14 + excite * 0.1 + pulse * 0.2) * intro;

      // camera eases back as the hero scrolls away; wider framing on tall, narrow screens
      const baseZ = narrow ? 19.5 : 16.5;
      camera.position.z = baseZ + scrollP * 4;
      camera.position.y = -scrollP * 1.4;
      camera.lookAt(0, 0, 0);

      renderer.render(scene, camera);

      if (!readySent) { readySent = true; cbs.current.onReady?.(); }

      // adaptive quality, measured on real frame times early on: slow → pixel ratio 1;
      // very slow (software rendering, weak GPU) → keep this still frame and stop the loop.
      frames += 1;
      if (frames > 20 && frames <= 80) slowTime += rawDt;
      if (frames === 80) {
        const avg = slowTime / 60;
        if (avg > 1 / 22) { still = true; pause(); }
        else if (avg > 1 / 45 && dprCap > 1) { dprCap = 1; renderer.setPixelRatio(1); resize(); }
      }
    }

    const loop = (now) => {
      frame(now);
      if (running) raf = requestAnimationFrame(loop);
    };
    const play = () => {
      if (running || reduced || still || !visible || document.hidden) return;
      running = true;
      last = performance.now();
      raf = requestAnimationFrame(loop);
    };
    const pause = () => { running = false; cancelAnimationFrame(raf); };

    const io = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      if (visible) play(); else pause();
    }, { rootMargin: '80px' });
    io.observe(host);
    const onVis = () => (document.hidden ? pause() : play());
    document.addEventListener('visibilitychange', onVis);

    resize();
    if (reduced) frame(0); else play();

    return () => {
      pause();
      io.disconnect();
      ro.disconnect();
      document.removeEventListener('visibilitychange', onVis);
      window.removeEventListener('pointermove', onWindowMove);
      window.removeEventListener('scroll', onScroll);
      canvas.removeEventListener('pointermove', onCanvasMove);
      canvas.removeEventListener('pointerleave', onCanvasLeave);
      canvas.removeEventListener('pointerdown', onCanvasDown);
      scene.traverse((o) => {
        o.geometry?.dispose?.();
        const mats = Array.isArray(o.material) ? o.material : o.material ? [o.material] : [];
        for (const m of mats) { m.map?.dispose?.(); m.dispose(); }
      });
      [haloTex, tipTex, starTex, shadowTex].forEach((tx) => tx.dispose());
      envTex.dispose();
      pmrem.dispose();
      roomEnv.traverse?.((o) => { o.geometry?.dispose?.(); o.material?.dispose?.(); });
      renderer.dispose();
      canvas.remove();
    };
  }, []);

  return <div ref={hostRef} className={className} />;
}
