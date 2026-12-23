import * as THREE from 'three';

export class SnowSystem {
  constructor(scene, count = 1200) {
    this.count = count;
    const positions = new Float32Array(count * 3);
    this.speeds = new Float32Array(count);
    this.swayOffsets = new Float32Array(count);

    for (let i = 0; i < count; i++) {
      positions[i * 3] = (Math.random() - 0.5) * 68;
      positions[i * 3 + 1] = Math.random() * 26;
      positions[i * 3 + 2] = (Math.random() - 0.5) * 68;
      this.speeds[i] = 1.4 + Math.random() * 1.9;
      this.swayOffsets[i] = Math.random() * Math.PI * 2;
    }

    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));

    const mat = new THREE.PointsMaterial({
      color: 0xf2f7ff,
      size: 0.16,
      transparent: true,
      opacity: 0.85,
      depthWrite: false,
    });

    this.points = new THREE.Points(geo, mat);
    scene.add(this.points);
    this.time = 0;
  }

  update(dt) {
    this.time += dt;
    const pos = this.points.geometry.attributes.position;
    for (let i = 0; i < this.count; i++) {
      let x = pos.getX(i) + Math.sin(this.time * 1.2 + this.swayOffsets[i]) * dt * 0.45;
      let y = pos.getY(i) - this.speeds[i] * dt;
      if (y < -0.5) {
        y = 26;
        x = (Math.random() - 0.5) * 68;
      }
      pos.setX(i, x);
      pos.setY(i, y);
    }
    pos.needsUpdate = true;
  }
}

export class SmokeSystem {
  constructor(scene, chimneyTops) {
    this.chimneyTops = chimneyTops;
    this.particles = [];

    const geo = new THREE.SphereGeometry(0.18, 6, 6);
    const mat = new THREE.MeshBasicMaterial({
      color: 0xd0d9e8,
      transparent: true,
      opacity: 0.35,
      depthWrite: false,
    });

    chimneyTops.forEach((origin) => {
      for (let i = 0; i < 6; i++) {
        const mesh = new THREE.Mesh(geo, mat.clone());
        scene.add(mesh);
        this.particles.push({
          mesh,
          origin,
          age: (i / 6) * 3.0,
          life: 3.0,
        });
      }
    });
  }

  update(dt) {
    this.particles.forEach((p) => {
      p.age += dt;
      if (p.age >= p.life) p.age = 0;
      const t = p.age / p.life;
      p.mesh.position.set(
        p.origin.x + Math.sin(t * 4.0) * 0.25,
        p.origin.y + t * 3.4,
        p.origin.z + t * 0.6
      );
      p.mesh.scale.setScalar(0.6 + t * 1.8);
      p.mesh.material.opacity = (1 - t) * 0.35;
    });
  }
}

export function updateFairyLights(fairyLights, elapsed) {
  for (let i = 0; i < fairyLights.length; i++) {
    const item = fairyLights[i];
    const pulse = 0.55 + 0.45 * Math.sin(elapsed * 3.2 + item.phase);
    item.mesh.material.color.copy(item.baseColor).multiplyScalar(0.65 + pulse * 0.75);
  }
}
