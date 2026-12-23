import * as THREE from 'three';
import { Reflector } from 'three/examples/jsm/objects/Reflector.js';

export const POND_CENTER = { x: 0.0, z: -13.5 };
export const POND_RADII = { x: 6.3, z: 4.3 };
export const POND_Y = -0.06;

/**
 * Deterministic rolling snow terrain with flat plaza and sunken pond basin,
 * matching the Python Ursina scene geometry.
 */
export function terrainHeight(x, z) {
  const r = Math.hypot(x, z);
  const px = (x - POND_CENTER.x) / POND_RADII.x;
  const pz = (z - POND_CENTER.z) / POND_RADII.z;
  const pr2 = px * px + pz * pz;

  const pondDip = pr2 < 2.2 ? -0.82 * Math.exp(-Math.max(0.0, pr2) * 2.15) : 0.0;
  const pondRim =
    pr2 < 2.8 ? 0.14 * Math.exp(-Math.pow(Math.sqrt(pr2) - 1.15, 2) * 14.0) : 0.0;

  let plazaBlend = Math.max(0.0, Math.min(1.0, (r - 12.5) / 11.0));
  plazaBlend = plazaBlend * plazaBlend * (3.0 - 2.0 * plazaBlend);

  const pondClear =
    pr2 < 4.5 ? 1.0 - Math.exp(-Math.max(0.0, pr2 - 0.5) * 0.8) : 1.0;

  const hills =
    1.65 * Math.sin(x * 0.065 + 0.4) * Math.cos(z * 0.06 - 0.3) +
    1.05 * Math.sin(x * 0.11 - z * 0.09 + 1.2) +
    0.45 * Math.cos(x * 0.19 + z * 0.17);

  const outerRise = Math.pow(Math.max(0.0, (r - 24.0) * 0.12), 1.25);
  const hillHeight = (hills + outerRise) * plazaBlend * pondClear;

  const micro =
    0.03 *
    Math.sin(x * 0.45) *
    Math.cos(z * 0.42) *
    Math.min(1.0, Math.max(0.0, (r - 5.2) / 5.0));

  return pondDip + pondRim + hillHeight + micro;
}

function makeSeededRandom(seed) {
  let s = seed % 2147483647;
  if (s <= 0) s += 2147483646;
  return () => {
    s = (s * 16807) % 2147483647;
    return (s - 1) / 2147483646;
  };
}

function createWoodTexture() {
  const canvas = document.createElement('canvas');
  canvas.width = 256;
  canvas.height = 256;
  const ctx = canvas.getContext('2d');
  const rng = makeSeededRandom(11);
  const plankH = 32;

  for (let row = 0; row < 8; row++) {
    const y0 = row * plankH;
    const tint = Math.floor((rng() - 0.5) * 24);
    ctx.fillStyle = `rgb(${108 + tint}, ${69 + Math.floor(tint / 2)}, ${40 + Math.floor(tint / 3)})`;
    ctx.fillRect(0, y0, 256, plankH - 2);
    ctx.fillStyle = 'rgb(48, 28, 16)';
    ctx.fillRect(0, y0 + plankH - 2, 256, 2);
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function createStoneTexture() {
  const canvas = document.createElement('canvas');
  canvas.width = 256;
  canvas.height = 256;
  const ctx = canvas.getContext('2d');
  const rng = makeSeededRandom(22);

  ctx.fillStyle = 'rgb(64, 70, 84)';
  ctx.fillRect(0, 0, 256, 256);

  const rows = 8;
  const rh = 256 / rows;
  for (let r = 0; r < rows; r++) {
    const offset = (r % 2) * 22;
    const y0 = r * rh;
    for (let c = -1; c < 7; c++) {
      const x0 = c * 44 + offset;
      const shade = Math.floor((rng() - 0.5) * 36);
      ctx.fillStyle = `rgb(${94 + shade}, ${100 + shade}, ${114 + shade})`;
      ctx.beginPath();
      ctx.roundRect(x0 + 2, y0 + 2, 40, rh - 4, 5);
      ctx.fill();
    }
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function createWindowGlowTexture() {
  const canvas = document.createElement('canvas');
  canvas.width = 128;
  canvas.height = 128;
  const ctx = canvas.getContext('2d');
  const grad = ctx.createRadialGradient(64, 64, 8, 64, 64, 76);
  grad.addColorStop(0, '#fff2ba');
  grad.addColorStop(0.55, '#ffc152');
  grad.addColorStop(1, '#d87e28');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 128, 128);

  // Mullions
  ctx.fillStyle = '#382012';
  ctx.fillRect(60, 0, 8, 128);
  ctx.fillRect(0, 60, 128, 8);
  ctx.strokeStyle = '#382012';
  ctx.lineWidth = 10;
  ctx.strokeRect(0, 0, 128, 128);

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function buildTerrain(scene) {
  const size = 135;
  const segments = 120;
  const geo = new THREE.PlaneGeometry(size, size, segments, segments);
  geo.rotateX(-Math.PI / 2);

  const pos = geo.attributes.position;
  const colors = new Float32Array(pos.count * 3);

  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i);
    const z = pos.getZ(i);
    const y = terrainHeight(x, z);
    pos.setY(i, y);

    const r = Math.hypot(x, z);
    const isPlaza = r < 11.5;
    const shade = isPlaza ? 0.88 : 0.94 + Math.min(0.06, Math.max(-0.06, y * 0.02));
    colors[i * 3] = shade * 0.92;
    colors[i * 3 + 1] = shade * 0.96;
    colors[i * 3 + 2] = shade;
  }

  geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  geo.computeVertexNormals();

  const mat = new THREE.MeshStandardMaterial({
    vertexColors: true,
    roughness: 0.88,
    metalness: 0.04,
  });

  const terrain = new THREE.Mesh(geo, mat);
  terrain.receiveShadow = true;
  scene.add(terrain);
}

function buildPondAndBridge(scene, woodTex) {
  // Ice surface using Reflector for live planar reflection
  const iceGeo = new THREE.CircleGeometry(1, 48);
  iceGeo.scale(POND_RADII.x, POND_RADII.z, 1);

  const reflector = new Reflector(iceGeo, {
    clipBias: 0.003,
    textureWidth: 1024,
    textureHeight: 1024,
    color: 0x7da4cc,
  });
  reflector.rotation.x = -Math.PI / 2;
  reflector.position.set(POND_CENTER.x, POND_Y, POND_CENTER.z);
  scene.add(reflector);

  // Translucent icy glaze on top
  const glazeMat = new THREE.MeshStandardMaterial({
    color: 0xaad4ff,
    transparent: true,
    opacity: 0.25,
    roughness: 0.12,
    metalness: 0.2,
  });
  const glaze = new THREE.Mesh(iceGeo, glazeMat);
  glaze.rotation.x = -Math.PI / 2;
  glaze.position.set(POND_CENTER.x, POND_Y + 0.01, POND_CENTER.z);
  glaze.receiveShadow = true;
  scene.add(glaze);

  // Arched wooden footbridge spanning the pond along X
  const bridgeGroup = new THREE.Group();
  bridgeGroup.position.set(POND_CENTER.x, POND_Y + 0.15, POND_CENTER.z);

  const woodMat = new THREE.MeshStandardMaterial({
    map: woodTex,
    roughness: 0.8,
  });
  const snowMat = new THREE.MeshStandardMaterial({
    color: 0xeef5ff,
    roughness: 0.85,
  });

  const span = 8.4;
  const planks = 18;
  for (let i = 0; i < planks; i++) {
    const t = i / (planks - 1) - 0.5;
    const x = t * span;
    const y = Math.cos(t * Math.PI) * 0.92;
    const tilt = -Math.sin(t * Math.PI) * 0.34;

    const plank = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.1, 2.1), woodMat);
    plank.position.set(x, y, 0);
    plank.rotation.z = tilt;
    plank.castShadow = true;
    plank.receiveShadow = true;
    bridgeGroup.add(plank);
  }

  // Posts & handrails
  for (const side of [-0.95, 0.95]) {
    for (let i = 0; i <= 4; i++) {
      const t = i / 4 - 0.5;
      const x = t * span;
      const y = Math.cos(t * Math.PI) * 0.92;

      const post = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.95, 0.14), woodMat);
      post.position.set(x, y + 0.45, side);
      post.castShadow = true;
      bridgeGroup.add(post);

      const snowCap = new THREE.Mesh(new THREE.SphereGeometry(0.1, 8, 8), snowMat);
      snowCap.scale.set(1.1, 0.6, 1.1);
      snowCap.position.set(x, y + 0.95, side);
      bridgeGroup.add(snowCap);
    }
  }

  scene.add(bridgeGroup);
}

function buildChristmasTree(scene, woodTex) {
  const treeGroup = new THREE.Group();
  const baseY = terrainHeight(0, 0);
  treeGroup.position.set(0, baseY, 0);

  // Trunk
  const trunk = new THREE.Mesh(
    new THREE.CylinderGeometry(0.42, 0.58, 2.4, 12),
    new THREE.MeshStandardMaterial({ map: woodTex, roughness: 0.9 })
  );
  trunk.position.y = 1.2;
  trunk.castShadow = true;
  treeGroup.add(trunk);

  // Pine tiers + snow-dusted tips
  const pineMat = new THREE.MeshStandardMaterial({
    color: 0x164a28,
    roughness: 0.85,
  });
  const snowMat = new THREE.MeshStandardMaterial({
    color: 0xf0f6ff,
    roughness: 0.8,
  });

  const tiers = [
    { y: 2.3, r: 3.1, h: 2.5 },
    { y: 3.8, r: 2.6, h: 2.3 },
    { y: 5.2, r: 2.1, h: 2.1 },
    { y: 6.5, r: 1.6, h: 1.9 },
    { y: 7.7, r: 1.1, h: 1.6 },
    { y: 8.7, r: 0.65, h: 1.3 },
  ];

  tiers.forEach((t) => {
    const cone = new THREE.Mesh(new THREE.ConeGeometry(t.r, t.h, 16), pineMat);
    cone.position.y = t.y + t.h * 0.5;
    cone.castShadow = true;
    cone.receiveShadow = true;
    treeGroup.add(cone);

    const snowCap = new THREE.Mesh(
      new THREE.ConeGeometry(t.r * 0.86, t.h * 0.48, 16),
      snowMat
    );
    snowCap.position.y = t.y + t.h * 0.78;
    treeGroup.add(snowCap);
  });

  // Ornaments
  const rng = makeSeededRandom(101);
  const ornamentColors = [0xd92626, 0xffc83d, 0xdce6f5, 0x2a7fff];
  const ornamentMats = ornamentColors.map(
    (c) =>
      new THREE.MeshStandardMaterial({
        color: c,
        roughness: 0.18,
        metalness: 0.75,
        emissive: c,
        emissiveIntensity: 0.12,
      })
  );

  for (let i = 0; i < 64; i++) {
    const hNorm = rng();
    const y = 2.4 + hNorm * 6.8;
    const radius = (1 - hNorm * 0.84) * 2.85;
    const angle = rng() * Math.PI * 2;
    const orb = new THREE.Mesh(
      new THREE.SphereGeometry(0.14 + rng() * 0.05, 12, 12),
      ornamentMats[i % ornamentMats.length]
    );
    orb.position.set(Math.cos(angle) * radius, y, Math.sin(angle) * radius);
    treeGroup.add(orb);
  }

  // Spiral fairy lights (160)
  const fairyLights = [];
  const lightPalette = [0xffe07d, 0xff6b57, 0x72c8ff, 0x8cff9e, 0xffb8e6];
  const totalLights = 160;
  for (let i = 0; i < totalLights; i++) {
    const t = i / (totalLights - 1);
    const y = 2.25 + t * 7.2;
    const radius = (1 - t * 0.88) * 3.02;
    const angle = t * Math.PI * 15.0;
    const col = lightPalette[i % lightPalette.length];

    const bulb = new THREE.Mesh(
      new THREE.SphereGeometry(0.065, 8, 8),
      new THREE.MeshBasicMaterial({ color: col })
    );
    bulb.position.set(Math.cos(angle) * radius, y, Math.sin(angle) * radius);
    treeGroup.add(bulb);
    fairyLights.push({ mesh: bulb, phase: i * 0.37, baseColor: new THREE.Color(col) });
  }

  // Rotating 3D Golden Star Topper
  const starGroup = new THREE.Group();
  starGroup.position.set(0, 10.25, 0);
  const starMat = new THREE.MeshStandardMaterial({
    color: 0xffd75e,
    emissive: 0xffb700,
    emissiveIntensity: 1.2,
    roughness: 0.2,
    metalness: 0.8,
  });

  const starCore = new THREE.Mesh(new THREE.OctahedronGeometry(0.48, 0), starMat);
  starCore.scale.set(1, 1.35, 0.45);
  starGroup.add(starCore);

  const starCross = new THREE.Mesh(new THREE.OctahedronGeometry(0.45, 0), starMat);
  starCross.rotation.z = Math.PI / 4;
  starCross.scale.set(1.15, 0.55, 0.45);
  starGroup.add(starCross);

  const starGlow = new THREE.PointLight(0xffcb57, 4.5, 18, 1.6);
  starGroup.add(starGlow);
  treeGroup.add(starGroup);

  // Warm tree body fill light
  const treeGlow = new THREE.PointLight(0xffb44c, 3.2, 16, 1.5);
  treeGlow.position.set(0, 4.5, 0);
  treeGroup.add(treeGlow);

  // Gift boxes around base
  const giftSpecs = [
    { x: 1.8, z: 1.1, w: 0.85, h: 0.65, d: 0.85, box: 0xc92a2a, ribbon: 0xffd43b },
    { x: -1.7, z: 1.3, w: 0.75, h: 0.8, d: 0.75, box: 0x1c7ed6, ribbon: 0xf8f9fa },
    { x: 1.1, z: -1.8, w: 0.9, h: 0.55, d: 0.7, box: 0x2b8a3e, ribbon: 0xff6b6b },
    { x: -1.9, z: -1.2, w: 0.65, h: 0.6, d: 0.65, box: 0xe67700, ribbon: 0xfff3bf },
    { x: 0.2, z: 2.1, w: 0.7, h: 0.5, d: 0.7, box: 0xae3ec9, ribbon: 0xffd43b },
    { x: -0.6, z: -2.0, w: 0.8, h: 0.7, d: 0.8, box: 0xd9480f, ribbon: 0xffffff },
  ];

  giftSpecs.forEach((g, idx) => {
    const gift = new THREE.Group();
    const gy = terrainHeight(g.x, g.z);
    gift.position.set(g.x, gy + g.h / 2, g.z);
    gift.rotation.y = idx * 0.55;

    const boxMat = new THREE.MeshStandardMaterial({ color: g.box, roughness: 0.45 });
    const ribMat = new THREE.MeshStandardMaterial({
      color: g.ribbon,
      roughness: 0.25,
      metalness: 0.35,
    });

    const boxMesh = new THREE.Mesh(new THREE.BoxGeometry(g.w, g.h, g.d), boxMat);
    boxMesh.castShadow = true;
    gift.add(boxMesh);

    const rib1 = new THREE.Mesh(
      new THREE.BoxGeometry(g.w + 0.03, g.h + 0.03, g.d * 0.16),
      ribMat
    );
    const rib2 = new THREE.Mesh(
      new THREE.BoxGeometry(g.w * 0.16, g.h + 0.03, g.d + 0.03),
      ribMat
    );
    gift.add(rib1, rib2);

    const bow = new THREE.Mesh(new THREE.TorusGeometry(0.12, 0.035, 8, 14), ribMat);
    bow.position.y = g.h / 2 + 0.06;
    bow.rotation.x = Math.PI / 2;
    gift.add(bow);

    scene.add(gift);
  });

  scene.add(treeGroup);
  return { starGroup, fairyLights };
}

function buildMerryChristmasSign(scene) {
  const canvas = document.createElement('canvas');
  canvas.width = 1024;
  canvas.height = 256;
  const ctx = canvas.getContext('2d');

  ctx.clearRect(0, 0, 1024, 256);
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';

  // Soft outer glow
  ctx.shadowColor = 'rgba(255, 200, 75, 0.95)';
  ctx.shadowBlur = 28;
  ctx.font = 'bold 104px Georgia, "Times New Roman", serif';
  ctx.fillStyle = '#ffe58a';
  ctx.fillText('Merry Christmas', 512, 128);

  // Crisp gold highlight
  ctx.shadowBlur = 0;
  ctx.lineWidth = 3;
  ctx.strokeStyle = '#fff5cc';
  ctx.strokeText('Merry Christmas', 512, 128);

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;

  const mat = new THREE.MeshBasicMaterial({
    map: tex,
    transparent: true,
    side: THREE.DoubleSide,
    depthWrite: false,
  });

  const sign = new THREE.Mesh(new THREE.PlaneGeometry(14.5, 3.6), mat);
  sign.position.set(0, 12.6, 0.5);
  scene.add(sign);
  return sign;
}

function buildCottages(scene, woodTex, stoneTex, windowTex) {
  const cottages = [
    { x: -13.0, z: 3.5, rot: 0.45, w: 3.8, h: 2.5, d: 3.2 },
    { x: 12.8, z: 4.2, rot: -0.5, w: 4.0, h: 2.6, d: 3.4 },
    { x: -11.5, z: -7.5, rot: 1.15, w: 3.5, h: 2.4, d: 3.0 },
    { x: 11.8, z: -6.8, rot: -1.1, w: 3.7, h: 2.5, d: 3.2 },
    { x: -6.5, z: 12.5, rot: 0.15, w: 4.1, h: 2.7, d: 3.5 },
    { x: 7.2, z: 12.2, rot: -0.2, w: 3.8, h: 2.5, d: 3.2 },
  ];

  const wallMat = new THREE.MeshStandardMaterial({ map: woodTex, roughness: 0.82 });
  const roofMat = new THREE.MeshStandardMaterial({ color: 0xeef5ff, roughness: 0.85 });
  const stoneMat = new THREE.MeshStandardMaterial({ map: stoneTex, roughness: 0.9 });
  const winMat = new THREE.MeshStandardMaterial({
    map: windowTex,
    emissive: 0xffb347,
    emissiveMap: windowTex,
    emissiveIntensity: 1.4,
    roughness: 0.3,
  });
  const wreathMat = new THREE.MeshStandardMaterial({ color: 0x1e6b34, roughness: 0.7 });

  const chimneyTops = [];

  cottages.forEach((c) => {
    const group = new THREE.Group();
    const y = terrainHeight(c.x, c.z);
    group.position.set(c.x, y, c.z);
    group.rotation.y = c.rot;

    // Cabin body
    const body = new THREE.Mesh(new THREE.BoxGeometry(c.w, c.h, c.d), wallMat);
    body.position.y = c.h / 2;
    body.castShadow = true;
    body.receiveShadow = true;
    group.add(body);

    // Pitched snowy roof (triangular prism via 4-sided cylinder)
    const roofH = c.h * 0.75;
    const roof = new THREE.Mesh(
      new THREE.CylinderGeometry(0, Math.max(c.w, c.d) * 0.76, roofH, 4),
      roofMat
    );
    roof.rotation.y = Math.PI / 4;
    roof.position.y = c.h + roofH / 2 - 0.1;
    roof.castShadow = true;
    group.add(roof);

    // Stone chimney
    const chimX = c.w * 0.25;
    const chimZ = -c.d * 0.2;
    const chimH = c.h + roofH * 0.95;
    const chimney = new THREE.Mesh(new THREE.BoxGeometry(0.62, chimH, 0.62), stoneMat);
    chimney.position.set(chimX, chimH / 2, chimZ);
    chimney.castShadow = true;
    group.add(chimney);

    // World position of chimney top for smoke
    const topWorld = new THREE.Vector3(chimX, chimH + 0.15, chimZ);
    group.updateMatrixWorld(true);
    topWorld.applyMatrix4(group.matrixWorld);
    chimneyTops.push(topWorld);

    // Front glowing windows & door
    const win1 = new THREE.Mesh(new THREE.PlaneGeometry(0.75, 0.75), winMat);
    win1.position.set(-c.w * 0.26, c.h * 0.52, c.d / 2 + 0.02);
    const win2 = new THREE.Mesh(new THREE.PlaneGeometry(0.75, 0.75), winMat);
    win2.position.set(c.w * 0.26, c.h * 0.52, c.d / 2 + 0.02);
    group.add(win1, win2);

    // Side windows
    const sideWinL = new THREE.Mesh(new THREE.PlaneGeometry(0.75, 0.75), winMat);
    sideWinL.rotation.y = -Math.PI / 2;
    sideWinL.position.set(-c.w / 2 - 0.02, c.h * 0.52, 0);
    const sideWinR = new THREE.Mesh(new THREE.PlaneGeometry(0.75, 0.75), winMat);
    sideWinR.rotation.y = Math.PI / 2;
    sideWinR.position.set(c.w / 2 + 0.02, c.h * 0.52, 0);
    group.add(sideWinL, sideWinR);

    // Door + wreath
    const door = new THREE.Mesh(
      new THREE.BoxGeometry(0.72, 1.35, 0.08),
      new THREE.MeshStandardMaterial({ color: 0x4b2814, roughness: 0.75 })
    );
    door.position.set(0, 0.68, c.d / 2 + 0.02);
    group.add(door);

    const wreath = new THREE.Mesh(new THREE.TorusGeometry(0.18, 0.055, 8, 16), wreathMat);
    wreath.position.set(0, 1.0, c.d / 2 + 0.08);
    group.add(wreath);

    // Warm window spill light
    const spill = new THREE.PointLight(0xffa94d, 2.2, 11, 1.8);
    spill.position.set(0, c.h * 0.6, c.d / 2 + 0.9);
    group.add(spill);

    scene.add(group);
  });

  return chimneyTops;
}

function buildStreetLamps(scene) {
  const lampPositions = [
    [-5.8, -5.2],
    [5.8, -5.2],
    [-8.2, 5.2],
    [8.2, 5.2],
    [-5.2, -11.5],
    [5.2, -11.5],
  ];

  const postMat = new THREE.MeshStandardMaterial({
    color: 0x1e2430,
    roughness: 0.5,
    metalness: 0.6,
  });
  const lanternMat = new THREE.MeshBasicMaterial({ color: 0xffe08a });

  lampPositions.forEach(([x, z]) => {
    const y = terrainHeight(x, z);
    const lamp = new THREE.Group();
    lamp.position.set(x, y, z);

    const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.09, 2.8, 8), postMat);
    pole.position.y = 1.4;
    pole.castShadow = true;
    lamp.add(pole);

    const head = new THREE.Mesh(new THREE.SphereGeometry(0.2, 10, 10), lanternMat);
    head.position.y = 2.9;
    lamp.add(head);

    const light = new THREE.PointLight(0xffcf70, 2.0, 10, 1.8);
    light.position.y = 2.9;
    lamp.add(light);

    scene.add(lamp);
  });
}

function buildPineForestAndMountains(scene) {
  const rng = makeSeededRandom(303);
  const pineMat = new THREE.MeshStandardMaterial({ color: 0x153e24, roughness: 0.9 });
  const snowMat = new THREE.MeshStandardMaterial({ color: 0xeaf2ff, roughness: 0.85 });

  // Outer pine forest
  for (let i = 0; i < 85; i++) {
    const angle = rng() * Math.PI * 2;
    const radius = 18.5 + rng() * 26.0;
    const x = Math.cos(angle) * radius;
    const z = Math.sin(angle) * radius;
    const y = terrainHeight(x, z);
    const scale = 0.8 + rng() * 1.1;

    const tree = new THREE.Group();
    tree.position.set(x, y, z);
    tree.scale.setScalar(scale);

    const c1 = new THREE.Mesh(new THREE.ConeGeometry(1.3, 2.5, 8), pineMat);
    c1.position.y = 1.4;
    const c2 = new THREE.Mesh(new THREE.ConeGeometry(0.95, 2.0, 8), pineMat);
    c2.position.y = 2.6;
    const cap = new THREE.Mesh(new THREE.ConeGeometry(0.75, 1.1, 8), snowMat);
    cap.position.y = 3.15;

    tree.add(c1, c2, cap);
    scene.add(tree);
  }

  // Distant snowy alpine mountains
  const mountainMat = new THREE.MeshStandardMaterial({ color: 0x26344f, roughness: 0.95 });
  for (let i = 0; i < 18; i++) {
    const angle = (i / 18) * Math.PI * 2 + 0.15;
    const dist = 54 + rng() * 10;
    const x = Math.cos(angle) * dist;
    const z = Math.sin(angle) * dist;
    const h = 16 + rng() * 14;
    const r = 10 + rng() * 6;

    const mtn = new THREE.Mesh(new THREE.ConeGeometry(r, h, 7), mountainMat);
    mtn.position.set(x, h * 0.42, z);
    scene.add(mtn);

    const peak = new THREE.Mesh(new THREE.ConeGeometry(r * 0.45, h * 0.45, 7), snowMat);
    peak.position.set(x, h * 0.72, z);
    scene.add(peak);
  }
}

function buildSkyAndMoon(scene) {
  // Starfield
  const starCount = 900;
  const positions = new Float32Array(starCount * 3);
  const rng = makeSeededRandom(777);

  for (let i = 0; i < starCount; i++) {
    const theta = rng() * Math.PI * 2;
    const phi = Math.acos(0.15 + rng() * 0.85);
    const r = 88;
    positions[i * 3] = r * Math.sin(phi) * Math.cos(theta);
    positions[i * 3 + 1] = r * Math.cos(phi);
    positions[i * 3 + 2] = r * Math.sin(phi) * Math.sin(theta);
  }

  const starGeo = new THREE.BufferGeometry();
  starGeo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  const starMat = new THREE.PointsMaterial({
    color: 0xe6f0ff,
    size: 0.45,
    sizeAttenuation: true,
    fog: false,
  });
  scene.add(new THREE.Points(starGeo, starMat));

  // Moon
  const moon = new THREE.Mesh(
    new THREE.SphereGeometry(3.2, 24, 24),
    new THREE.MeshBasicMaterial({ color: 0xfff4d6, fog: false })
  );
  moon.position.set(-28, 36, 46);
  scene.add(moon);
}

export function buildWinterWonderland(scene) {
  const woodTex = createWoodTexture();
  const stoneTex = createStoneTexture();
  const windowTex = createWindowGlowTexture();

  // Lighting: cool moonlight + warm ambient
  const hemi = new THREE.HemisphereLight(0x6f96d6, 0x1b2640, 0.75);
  scene.add(hemi);

  const moonLight = new THREE.DirectionalLight(0xa8c9ff, 1.15);
  moonLight.position.set(-24, 34, 38);
  moonLight.castShadow = true;
  moonLight.shadow.mapSize.set(2048, 2048);
  moonLight.shadow.camera.near = 5;
  moonLight.shadow.camera.far = 100;
  const d = 28;
  moonLight.shadow.camera.left = -d;
  moonLight.shadow.camera.right = d;
  moonLight.shadow.camera.top = d;
  moonLight.shadow.camera.bottom = -d;
  scene.add(moonLight);

  buildSkyAndMoon(scene);
  buildTerrain(scene);
  buildPondAndBridge(scene, woodTex);
  const { starGroup, fairyLights } = buildChristmasTree(scene, woodTex);
  const skySign = buildMerryChristmasSign(scene);
  const chimneyTops = buildCottages(scene, woodTex, stoneTex, windowTex);
  buildStreetLamps(scene);
  buildPineForestAndMountains(scene);

  return { starGroup, fairyLights, skySign, chimneyTops };
}
