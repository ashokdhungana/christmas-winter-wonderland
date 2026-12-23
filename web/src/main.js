import * as THREE from 'three';
import { buildWinterWonderland, terrainHeight } from './sceneBuilder.js';
import { SmokeSystem, SnowSystem, updateFairyLights } from './effects.js';

const canvas = document.getElementById('scene-canvas');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.08;

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x060b18);
scene.fog = new THREE.FogExp2(0x091329, 0.0145);

const camera = new THREE.PerspectiveCamera(56, window.innerWidth / window.innerHeight, 0.1, 220);

const { starGroup, fairyLights, skySign, chimneyTops } = buildWinterWonderland(scene);
const snowSystem = new SnowSystem(scene, 1200);
const smokeSystem = new SmokeSystem(scene, chimneyTops);

// Camera controller matching Python controls (Auto-Cinematic Orbit + Free Explore)
const HERO_ANGLE = (-101.0 * Math.PI) / 180;
const HERO_RADIUS = 30.0;
const HERO_HEIGHT = 6.8;
const TARGET = new THREE.Vector3(0.0, 5.6, -2.5);

const state = {
  mode: 'auto', // 'auto' | 'free'
  orbitPaused: false,
  orbitAngle: HERO_ANGLE,
  orbitRadius: HERO_RADIUS,
  orbitTime: 0,
  yaw: 0,
  pitch: -0.1,
  dragging: false,
  lastMouseX: 0,
  lastMouseY: 0,
  hudVisible: true,
};

const keys = new Set();

function applyAutoPose(dt) {
  if (!state.orbitPaused) {
    state.orbitTime += dt;
    state.orbitAngle += dt * 0.145;
  }
  const r = state.orbitRadius + 2.2 * Math.sin(state.orbitTime * 0.24);
  const h = HERO_HEIGHT + 1.6 * Math.sin(state.orbitTime * 0.31 + 0.4);
  const cx = TARGET.x + r * Math.cos(state.orbitAngle);
  const cz = TARGET.z + r * Math.sin(state.orbitAngle);
  const cy = Math.max(terrainHeight(cx, cz) + 2.2, h);

  camera.position.set(cx, cy, cz);
  camera.lookAt(TARGET);
}

function syncYawPitchFromCamera() {
  const euler = new THREE.Euler().setFromQuaternion(camera.quaternion, 'YXZ');
  state.yaw = euler.y;
  state.pitch = euler.x;
}

function resetHero() {
  state.mode = 'auto';
  state.orbitPaused = false;
  state.orbitAngle = HERO_ANGLE;
  state.orbitRadius = HERO_RADIUS;
  state.orbitTime = 0;
  applyAutoPose(0);
  updateHudLabels();
}

function toggleMode() {
  if (state.mode === 'auto') {
    state.mode = 'free';
    syncYawPitchFromCamera();
  } else {
    state.mode = 'auto';
    const dx = camera.position.x - TARGET.x;
    const dz = camera.position.z - TARGET.z;
    state.orbitAngle = Math.atan2(dz, dx);
    state.orbitRadius = Math.max(13, Math.min(44, Math.hypot(dx, dz)));
  }
  updateHudLabels();
}

function togglePause() {
  if (state.mode === 'auto') {
    state.orbitPaused = !state.orbitPaused;
    updateHudLabels();
  }
}

function toggleHud() {
  state.hudVisible = !state.hudVisible;
  document.getElementById('hud').classList.toggle('hidden', !state.hudVisible);
  document.getElementById('hud-show-btn').classList.toggle('hidden', state.hudVisible);
}

function updateHudLabels() {
  const label = document.getElementById('mode-label');
  const btnMode = document.getElementById('btn-mode');
  const btnPause = document.getElementById('btn-pause');

  if (state.mode === 'auto') {
    label.textContent = state.orbitPaused
      ? 'Mode: Auto-Cinematic Orbit (Paused)'
      : 'Mode: Auto-Cinematic Orbit';
    btnMode.textContent = 'Explore (F)';
    btnPause.style.display = 'inline-block';
    btnPause.textContent = state.orbitPaused ? 'Resume (Space)' : 'Pause (Space)';
  } else {
    label.textContent = 'Mode: Free Explore (WASD + Drag)';
    btnMode.textContent = 'Auto Orbit (F)';
    btnPause.style.display = 'none';
  }
}

// Input handlers
window.addEventListener('keydown', (e) => {
  const code = e.code;
  keys.add(code);
  if (code === 'Space') {
    e.preventDefault();
    togglePause();
  } else if (code === 'KeyF') {
    toggleMode();
  } else if (code === 'KeyR') {
    resetHero();
  } else if (code === 'KeyH') {
    toggleHud();
  }
});

window.addEventListener('keyup', (e) => {
  keys.delete(e.code);
});

canvas.addEventListener('mousedown', (e) => {
  state.dragging = true;
  state.lastMouseX = e.clientX;
  state.lastMouseY = e.clientY;
});

window.addEventListener('mouseup', () => {
  state.dragging = false;
});

window.addEventListener('mousemove', (e) => {
  if (!state.dragging) return;
  const dx = e.clientX - state.lastMouseX;
  const dy = e.clientY - state.lastMouseY;
  state.lastMouseX = e.clientX;
  state.lastMouseY = e.clientY;

  if (state.mode === 'auto') {
    state.orbitAngle -= dx * 0.005;
  } else {
    state.yaw -= dx * 0.004;
    state.pitch = Math.max(-1.45, Math.min(1.45, state.pitch - dy * 0.004));
    camera.quaternion.setFromEuler(new THREE.Euler(state.pitch, state.yaw, 0, 'YXZ'));
  }
});

canvas.addEventListener(
  'wheel',
  (e) => {
    e.preventDefault();
    const delta = Math.sign(e.deltaY);
    if (state.mode === 'auto') {
      state.orbitRadius = Math.max(13, Math.min(44, state.orbitRadius + delta * 1.8));
    } else {
      const forward = new THREE.Vector3(0, 0, -1).applyQuaternion(camera.quaternion);
      camera.position.addScaledVector(forward, -delta * 2.0);
    }
  },
  { passive: false }
);

// HUD buttons
document.getElementById('btn-mode').addEventListener('click', toggleMode);
document.getElementById('btn-pause').addEventListener('click', togglePause);
document.getElementById('btn-reset').addEventListener('click', resetHero);
document.getElementById('btn-hide').addEventListener('click', toggleHud);
document.getElementById('hud-show-btn').addEventListener('click', toggleHud);

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

// Initialize
applyAutoPose(0);
updateHudLabels();

const clock = new THREE.Clock();

function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.05);
  const elapsed = clock.elapsedTime;

  if (state.mode === 'auto') {
    applyAutoPose(dt);
  } else {
    const speed = (keys.has('ShiftLeft') || keys.has('ShiftRight') ? 14 : 7) * dt;
    const forward = new THREE.Vector3(0, 0, -1).applyQuaternion(camera.quaternion);
    const right = new THREE.Vector3(1, 0, 0).applyQuaternion(camera.quaternion);

    if (keys.has('KeyW')) camera.position.addScaledVector(forward, speed);
    if (keys.has('KeyS')) camera.position.addScaledVector(forward, -speed);
    if (keys.has('KeyD')) camera.position.addScaledVector(right, speed);
    if (keys.has('KeyA')) camera.position.addScaledVector(right, -speed);
    if (keys.has('KeyE')) camera.position.y += speed;
    if (keys.has('KeyQ')) camera.position.y -= speed;

    const minY = terrainHeight(camera.position.x, camera.position.z) + 1.2;
    if (camera.position.y < minY) camera.position.y = minY;
  }

  // Scene animations
  starGroup.rotation.y += dt * 0.85;
  skySign.lookAt(camera.position);
  skySign.position.y = 12.6 + Math.sin(elapsed * 1.4) * 0.18;

  updateFairyLights(fairyLights, elapsed);
  snowSystem.update(dt);
  smokeSystem.update(dt);

  renderer.render(scene, camera);
}

animate();
