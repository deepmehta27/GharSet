/**
 * The 3D stage. It shows one thing: how much of the house is standing.
 *
 * Every brick follows the pose of its part. The app decides the poses from the verdict, so the
 * picture always says the same thing as the text next to it.
 */
import * as THREE from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";

import {
  type Brick,
  type Part,
  buildHouse,
  DOOR,
  EDGE,
  FRONT,
  seeded,
  SIDE,
  SIDE_WINDOW,
  WINDOW,
} from "./bricks";

/**
 * set: where it belongs. loose: drifting, not decided. aside: whole, but in the wrong place.
 * fallen: on the ground. call: part of the ring that moves with the phone call.
 */
export type Pose = "set" | "loose" | "aside" | "fallen" | "call";

/** A real yes from a helper lights their own light: front window, side window or car. */
export interface Lights {
  cook: boolean;
  maid: boolean;
  driver: boolean;
}

export interface Scene {
  floor: Pose;
  walls: Pose;
  roof: Pose;
  /** What the ring does during a call. */
  sound: "ringing" | "talking" | "thinking";
  lights: Lights;
  /** The driver's car is there if the request needs a driver, or if they come. */
  car: boolean;
  dark: boolean;
  /** Everyone said yes, so the festival lights along the roof go on. */
  festive: boolean;
}

export interface Stage {
  show(scene: Scene): void;
  dispose(): void;
}

interface Body {
  brick: Brick;
  home: THREE.Quaternion;
  spin: THREE.Quaternion;
  position: THREE.Vector3;
  velocity: THREE.Vector3;
  rotation: THREE.Quaternion;
  scatter: THREE.Vector3;
  phase: number;
  delay: number;
  /** Place on the ring, from 0 to 1. */
  turn: number;
  /** The pose it is in now. It changes a little later than the scene, one brick at a time. */
  pose: Pose;
}

const RING_SIZE: Record<Part, number> = { floor: 1.05, walls: 1.75, roof: 2.45 };
const MIDDLE = new THREE.Vector3(0, 1.7, 0);
const AMBER = new THREE.Color("#ffbe55");
const UNLIT = new THREE.Color("#33453c");
const LAMP = new THREE.Color("#ffb648");
const BULBS = 49;
// In front of the house, with its lights towards us.
const CAR = { x: 1.75, z: 2.95, turn: -2.05 };
const X = new THREE.Vector3(1, 0, 0);
const Y = new THREE.Vector3(0, 1, 0);
const Z = new THREE.Vector3(0, 0, 1);

/** The Indian ringing tone: 0.4s on, 0.2s off, 0.4s on, 2s off. */
function ringingTone(time: number): number {
  const t = time % 3;
  return t < 0.4 || (t > 0.6 && t < 1) ? 1 : 0;
}

export function createStage(canvas: HTMLCanvasElement): Stage {
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;

  const world = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(30, 1, 0.1, 60);
  const house = new THREE.Group();
  world.add(house);

  const sky = new THREE.HemisphereLight("#ffffff", "#c9b79a", 1.7);
  const sun = new THREE.DirectionalLight("#fff1da", 3.2);
  sun.position.set(-3.5, 8, 6);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.radius = 5;
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 0.02;
  Object.assign(sun.shadow.camera, { left: -6, right: 6, top: 6, bottom: -6 });
  const lamp = new THREE.PointLight(AMBER, 0, 9, 1.6);
  lamp.position.set(0.6, 1.4, 0);
  const spill = new THREE.PointLight(AMBER, 0, 6, 1.8);
  spill.position.set(0.85, 1.2, 2.3);
  const sideSpill = new THREE.PointLight(AMBER, 0, 6, 1.8);
  sideSpill.position.set(SIDE + 0.9, 1.2, 0);
  world.add(sky, sun);
  house.add(lamp, spill, sideSpill);

  const ground = new THREE.Mesh(
    new THREE.PlaneGeometry(60, 60),
    new THREE.ShadowMaterial({ opacity: 0.16 }),
  );
  ground.rotation.x = -Math.PI / 2;
  ground.receiveShadow = true;
  world.add(ground);

  // --- Bricks
  const random = seeded(21);
  const bricks = buildHouse();
  const mesh = new THREE.InstancedMesh(
    new RoundedBoxGeometry(1, 1, 1, 2, 0.07),
    new THREE.MeshStandardMaterial({ roughness: 0.82 }),
    bricks.length,
  );
  mesh.castShadow = mesh.receiveShadow = true;
  mesh.frustumCulled = false;
  house.add(mesh);

  const seen: Record<Part, number> = { floor: 0, walls: 0, roof: 0 };
  const total: Record<Part, number> = { floor: 0, walls: 0, roof: 0 };
  for (const brick of bricks) total[brick.part]++;
  const bodies = bricks.map((brick, index): Body => {
    mesh.setColorAt(index, new THREE.Color(brick.color));
    const scatter = new THREE.Vector3(random() - 0.5, random() - 0.35, random() - 0.5);
    const axis = new THREE.Vector3(random() - 0.5, random() - 0.5, random() - 0.5).normalize();
    const home = new THREE.Quaternion().setFromAxisAngle(X, brick.tilt);
    return {
      brick,
      home,
      spin: new THREE.Quaternion().setFromAxisAngle(axis, 0.1 + random() * 0.65),
      position: new THREE.Vector3(...brick.at).add(new THREE.Vector3(0, 5 + random() * 5, 0)),
      velocity: new THREE.Vector3(),
      rotation: home.clone(),
      scatter,
      phase: random() * Math.PI * 2,
      // Low bricks move first, so the house is built from the ground up.
      delay: (brick.at[1] / 3.5) * 0.8 + random() * 0.35,
      turn: (seen[brick.part]++ / total[brick.part] + random() * 0.01) % 1,
      pose: "loose",
    };
  });

  // --- Glass, with the light behind it
  const pane = (width: number, height: number, x: number, z: number, turn: number) => {
    const glass = new THREE.MeshBasicMaterial({
      color: UNLIT,
      transparent: true,
      opacity: 0,
      toneMapped: false,
    });
    const plane = new THREE.Mesh(new THREE.PlaneGeometry(width, height), glass);
    plane.position.set(x, 1.35, z);
    plane.rotation.y = turn;
    house.add(plane);
    return glass;
  };
  const [left, right] = WINDOW.along;
  const windows = {
    cook: pane(right - left, 0.7, (left + right) / 2, FRONT, 0),
    maid: pane(SIDE_WINDOW.along[1] - SIDE_WINDOW.along[0], 0.7, SIDE, 0, Math.PI / 2),
  };

  // --- The tulsi plant by the door. It is always there, whatever happens to the house.
  const solidIn = (group: THREE.Group) => (
    geometry: THREE.BufferGeometry,
    color: string,
    x: number,
    y: number,
    z: number,
  ) => {
    const item = new THREE.Mesh(
      geometry,
      new THREE.MeshStandardMaterial({ color, roughness: 0.85 }),
    );
    item.position.set(x, y, z);
    item.castShadow = item.receiveShadow = true;
    group.add(item);
    return item;
  };
  const tulsi = new THREE.Group();
  const solid = solidIn(tulsi);
  solid(new RoundedBoxGeometry(0.62, 0.12, 0.62, 2, 0.02), "#c05c35", 0, 0.06, 0);
  solid(new RoundedBoxGeometry(0.42, 0.5, 0.42, 2, 0.03), "#f3ead9", 0, 0.36, 0);
  solid(new RoundedBoxGeometry(0.54, 0.09, 0.54, 2, 0.02), "#c05c35", 0, 0.64, 0);
  for (let leaf = 0; leaf < 26; leaf++) {
    const angle = leaf * 2.4;
    const spread = 0.24 * Math.sqrt(random());
    const size = 0.07 + random() * 0.06;
    solid(
      new THREE.IcosahedronGeometry(size, 1),
      leaf % 3 ? "#3d7a55" : "#5c9a63",
      Math.cos(angle) * spread,
      0.8 + random() * 0.42,
      Math.sin(angle) * spread,
    );
  }
  tulsi.position.set(-2.25, 0, 2.55);
  house.add(tulsi);

  // --- Its lamp. It burns whenever it is dark, so the house never looks left alone.
  solid(new THREE.CylinderGeometry(0.085, 0.05, 0.05, 16), "#b4502c", 0.1, 0.71, 0.24);
  const flameSkin = new THREE.MeshBasicMaterial({ color: "#ffd27a", toneMapped: false, transparent: true });
  const flame = new THREE.Mesh(new THREE.SphereGeometry(0.035, 12, 10), flameSkin);
  flame.position.set(0.1, 0.78, 0.24);
  const flameLight = new THREE.PointLight(AMBER, 0, 3.2, 1.7);
  flameLight.position.set(0.15, 0.95, 0.5);
  tulsi.add(flame, flameLight);

  // --- The lamp next to the door. It is on in the evening, whoever comes.
  const lantern = new THREE.Group();
  solidIn(lantern)(new RoundedBoxGeometry(0.16, 0.05, 0.16, 2, 0.02), "#1f3a2f", 0, 0.13, 0);
  solidIn(lantern)(new RoundedBoxGeometry(0.12, 0.04, 0.12, 2, 0.015), "#1f3a2f", 0, -0.12, 0);
  const glow = new THREE.MeshBasicMaterial({ color: UNLIT, toneMapped: false });
  lantern.add(new THREE.Mesh(new RoundedBoxGeometry(0.1, 0.2, 0.1, 2, 0.02), glow));
  lantern.position.set(DOOR.along[0] - 0.24, 1.42, FRONT + 0.2);
  const welcome = new THREE.PointLight(AMBER, 0, 5, 1.7);
  welcome.position.set(0.05, -0.05, 0.62);
  lantern.add(welcome);
  house.add(lantern);

  // --- The festival lights. Small bulbs on a line that hangs along the edge of the roof.
  const colors = ["#ffc23d", "#ff7a2e", "#ffe08a", "#ff5748"].map((color) => new THREE.Color(color));
  const bulbs = new THREE.InstancedMesh(
    new THREE.SphereGeometry(0.056, 10, 8),
    new THREE.MeshBasicMaterial({ toneMapped: false, transparent: true, opacity: 0 }),
    BULBS,
  );
  bulbs.frustumCulled = false;
  bulbs.visible = false;
  for (let bulb = 0; bulb < BULBS; bulb++) {
    const along = bulb / (BULBS - 1);
    // Six bows between seven nails.
    const hang = Math.abs(Math.sin(along * Math.PI * 6)) * 0.16;
    const at = new THREE.Matrix4().setPosition((along - 0.5) * EDGE.length, EDGE.y - hang, EDGE.z);
    bulbs.setMatrixAt(bulb, at);
  }
  house.add(bulbs);

  // --- The driver's car. It drives in along its own x axis.
  const car = new THREE.Group();
  const metal = solidIn(car);
  metal(new RoundedBoxGeometry(1.5, 0.3, 0.72, 3, 0.09), "#f4efe2", 0, 0.32, 0);
  metal(new RoundedBoxGeometry(0.82, 0.3, 0.62, 3, 0.1), "#33453c", -0.12, 0.58, 0);
  metal(new RoundedBoxGeometry(0.7, 0.05, 0.6, 2, 0.02), "#f4efe2", -0.12, 0.74, 0);
  for (const x of [-0.46, 0.46]) {
    for (const z of [-0.34, 0.34]) {
      metal(new THREE.CylinderGeometry(0.16, 0.16, 0.12, 20), "#26302b", x, 0.16, z).rotation.x =
        Math.PI / 2;
    }
  }
  const headlight = new THREE.MeshBasicMaterial({ color: UNLIT, toneMapped: false });
  const beam = new THREE.MeshBasicMaterial({
    color: AMBER,
    transparent: true,
    opacity: 0,
    vertexColors: true,
    depthWrite: false,
    side: THREE.DoubleSide,
    toneMapped: false,
  });
  // Bright at the lamp and gone at the far end. A cone stands with its tip up.
  const ray = new THREE.ConeGeometry(0.34, 1.7, 32, 12, true);
  const points = ray.getAttribute("position");
  const fade = new Float32Array(points.count * 4).fill(1);
  for (let point = 0; point < points.count; point++) {
    fade[point * 4 + 3] = Math.max(0, points.getY(point) / 1.7 + 0.5) ** 1.5;
  }
  ray.setAttribute("color", new THREE.BufferAttribute(fade, 4));
  for (const z of [-0.24, 0.24]) {
    const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.075, 16, 12), headlight);
    bulb.position.set(0.74, 0.35, z);
    const cone = new THREE.Mesh(ray, beam);
    cone.rotation.z = Math.PI / 2 - 0.12;
    cone.position.set(1.6, 0.25, z);
    car.add(bulb, cone);
  }
  car.rotation.y = CAR.turn;
  car.visible = false;
  house.add(car);

  // --- State
  let scene: Scene = {
    floor: "loose",
    walls: "loose",
    roof: "loose",
    sound: "ringing",
    lights: { cook: false, maid: false, driver: false },
    car: false,
    dark: false,
    festive: false,
  };
  let changedAt = -10;
  const roles = ["cook", "maid", "driver"] as const;
  /** How bright each light is, and when it was switched on. */
  const light = { cook: 0, maid: 0, driver: 0 };
  const litAt = { cook: 0, maid: 0, driver: 0 };
  let arrived = 0;
  let night = 0;
  let porch = 0;
  let party = 0;
  let partyAt = 0;
  let loudness = 0;
  let time = 0;
  let frame = 0;
  const pointer = new THREE.Vector2();
  const lean = new THREE.Vector2();
  const goal = new THREE.Vector3();
  const face = new THREE.Quaternion();
  const matrix = new THREE.Matrix4();
  const size = new THREE.Vector3();
  const rollGroup = new THREE.Quaternion().setFromAxisAngle(Z, -0.17);
  const roll = new THREE.Quaternion();
  const shine = new THREE.Color();
  const facing = new THREE.Quaternion();

  function place(body: Body): void {
    const { brick, scatter, phase } = body;
    const [x, y, z] = brick.at;
    const drift = calm ? 0 : 1;
    switch (body.pose) {
      case "set":
        goal.set(x, y, z);
        face.copy(body.home);
        return;
      case "aside":
        // The whole roof, lifted off and hanging to one side.
        goal.set(x, y - 3, z).applyQuaternion(rollGroup);
        goal.x += 0.75;
        goal.y += 3.85 + Math.sin(time * 1.1) * 0.06 * drift;
        face.copy(rollGroup).multiply(body.home);
        return;
      case "loose":
        // Pulled apart, but you can still tell it wants to be a house.
        goal.set(
          x * 1.14 + scatter.x * 0.75 + Math.sin(time * 0.5 + phase) * 0.08 * drift,
          y * 1.2 + 0.15 + scatter.y * 0.6 + Math.sin(time * 0.7 + phase * 2) * 0.1 * drift,
          z * 1.14 + scatter.z * 0.75 + Math.cos(time * 0.45 + phase) * 0.08 * drift,
        );
        if (brick.part === "roof") goal.y += 0.3;
        roll.setFromAxisAngle(Y, Math.sin(time * 0.3 + phase) * 0.3 * drift);
        face.copy(roll).multiply(body.spin).multiply(body.home);
        return;
      case "fallen":
        // A heap, higher in the middle.
        goal.set(x * 0.7 + scatter.x * 1.7, 0, z * 0.75 + scatter.z * 1.6 + 0.2);
        goal.y = 0.07 + body.turn * Math.max(0, 1.25 - goal.length() * 0.42);
        roll.setFromAxisAngle(Y, phase);
        face.copy(roll).multiply(body.spin);
        return;
      case "call": {
        const spin = brick.part === "walls" ? -0.12 : 0.12;
        const angle = body.turn * Math.PI * 2 + time * spin * drift;
        const wave = Math.sin(angle * 7 - time * 9) * 0.6 + Math.sin(angle * 3 + time * 5) * 0.4;
        const radius =
          RING_SIZE[brick.part] + scatter.z * 0.42 + wave * loudness * 0.3 + loudness * 0.12;
        goal.set(Math.cos(angle) * radius, Math.sin(angle) * radius, scatter.x * 0.5);
        goal.applyQuaternion(facing).add(MIDDLE).setY(goal.y + 0.75);
        roll.setFromAxisAngle(Z, angle + Math.PI / 2);
        face.copy(facing).multiply(roll);
      }
    }
  }

  function step(delta: number): void {
    time += delta;
    // With reduced motion nothing eases or drifts. It is simply there.
    const ease = (speed: number) => (calm ? 1 : Math.min(1, delta * speed));
    const sinceChange = time - changedAt;
    const inCall = scene.walls === "call";
    const target = !inCall || calm
      ? 0
      : scene.sound === "ringing"
        ? ringingTone(sinceChange)
        : scene.sound === "talking"
          ? 0.45 + 0.4 * Math.sin(time * 5.3) * Math.sin(time * 2.1)
          : 0.12;
    loudness += (target - loudness) * ease(12);
    for (const role of roles) {
      const on = scene.lights[role] && (calm || time - litAt[role] > 1.3);
      light[role] += ((on ? 1 : 0) - light[role]) * ease(3);
    }
    arrived += ((scene.car ? 1 : 0) - arrived) * ease(1.8);
    // During a call the bricks need more light than the house at night.
    night += ((scene.dark ? (inCall ? 0.5 : 1) : 0) - night) * ease(2.2);

    bodies.forEach((body, index) => {
      if (sinceChange > body.delay || calm) body.pose = scene[body.brick.part];
      place(body);
      if (calm) {
        body.position.copy(goal);
        body.rotation.copy(face);
      } else {
        const pull = body.pose === "fallen" ? 34 : body.pose === "set" ? 62 : 26;
        const drag = body.pose === "set" ? 11.5 : 8.5;
        body.velocity.addScaledVector(goal.sub(body.position), pull * delta);
        body.velocity.multiplyScalar(Math.exp(-drag * delta));
        body.position.addScaledVector(body.velocity, delta);
        body.rotation.slerp(face, 1 - Math.exp(-7 * delta));
      }
      mesh.setMatrixAt(
        index,
        matrix.compose(body.position, body.rotation, size.set(...body.brick.size)),
      );
    });
    mesh.instanceMatrix.needsUpdate = true;

    sky.intensity = 1.7 - night * 1.2;
    sun.intensity = 3.2 - night * 2.35;
    sun.color.set("#fff1da").lerp(new THREE.Color("#9fc0ff"), night * 0.7);
    (ground.material as THREE.ShadowMaterial).opacity = 0.16 + night * 0.22;
    lamp.intensity = Math.max(light.cook, light.maid) * 26;
    spill.intensity = light.cook * 9;
    sideSpill.intensity = light.maid * 9;
    const glazed = scene.walls === "set" && (calm || sinceChange > 0.9);
    for (const role of ["cook", "maid"] as const) {
      const glass = windows[role];
      glass.color.copy(UNLIT).lerp(AMBER, light[role]);
      // A light that is on is seen, even before the wall around it stands.
      const shown = glazed || light[role] > 0.05;
      glass.opacity += ((shown ? 1 : 0) - glass.opacity) * ease(6);
    }
    const flicker = calm ? 1 : 0.88 + 0.12 * Math.sin(time * 9) * Math.sin(time * 5.3);
    flameSkin.opacity = night;
    flame.scale.set(1, (1.5 + flicker * 0.5) * Math.max(night, 0.01), 1);
    flameLight.intensity = night * flicker * 3.4;
    // It hangs on the wall, so it is only there while the wall is.
    const hung = scene.walls === "set" && (calm || sinceChange > 0.7) ? 1 : 0;
    porch += (hung - porch) * ease(6);
    lantern.visible = porch > 0.02;
    lantern.scale.setScalar(Math.max(porch, 0.01));
    glow.color.copy(UNLIT).lerp(LAMP, night);
    welcome.intensity = porch * night * 4.2;
    // They go on last, when the windows are lit, and then one after the other from the left.
    const on = scene.festive && (calm || time - partyAt > 2.1);
    party += ((on ? 1 : 0) - party) * ease(1.6);
    bulbs.visible = party > 0.01;
    if (bulbs.visible) {
      (bulbs.material as THREE.MeshBasicMaterial).opacity = Math.min(1, party * 1.4);
      for (let bulb = 0; bulb < BULBS; bulb++) {
        const reached = Math.min(1, Math.max(0, party * 1.3 * BULBS - bulb));
        const twinkle = calm ? 1 : 0.72 + 0.28 * Math.sin(time * 2.6 + bulb * 1.7);
        bulbs.setColorAt(bulb, shine.copy(colors[bulb % 4]).multiplyScalar(reached * twinkle));
      }
      bulbs.instanceColor!.needsUpdate = true;
    }
    headlight.color.copy(UNLIT).lerp(AMBER, light.driver);
    beam.opacity = light.driver * (0.3 + night * 0.25);
    car.visible = arrived > 0.01;
    const away = (1 - arrived) * 7;
    car.position.set(CAR.x - Math.cos(CAR.turn) * away, 0, CAR.z + Math.sin(CAR.turn) * away);

    lean.lerp(pointer, ease(3));
    house.rotation.y = calm ? 0 : Math.sin(time * 0.22) * 0.07 + lean.x * 0.12;
    facing.setFromAxisAngle(Y, Math.atan2(camera.position.x, camera.position.z));
    renderer.render(world, camera);
  }

  /**
   * On a wide screen the house stands in the space to the right of the text. On a phone it
   * stands above it. Either way the camera steps back until the whole house fits.
   */
  function resize(): void {
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    if (!width || !height) return;
    const wide = width >= 1000;
    const text = wide ? 630 : 0;
    const header = 56;
    const room = { width: width - text, height: wide ? height - header : height * 0.38 };
    const unitsPerScreen = 2 * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
    const fit = (units: number, pixels: number) => (units * height) / (unitsPerScreen * pixels);
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    const distance = Math.max(fit(7.4, room.width), fit(6.2, room.height));
    camera.position.set(0.5, 0.36, 0.86).multiplyScalar(distance);
    camera.lookAt(0, 1.75, 0);
    const x = width / 2 - (text + room.width / 2);
    const y = height / 2 - (header + room.height / 2);
    camera.setViewOffset(width, height, x, y, width, height);
    camera.updateProjectionMatrix();
  }

  const onPointer = (event: PointerEvent) =>
    pointer.set(
      (event.clientX / window.innerWidth) * 2 - 1,
      (event.clientY / window.innerHeight) * 2 - 1,
    );
  let last = performance.now();
  const loop = (now: number) => {
    step(Math.min((now - last) / 1000, 1 / 30));
    last = now;
    frame = requestAnimationFrame(loop);
  };
  const observer = new ResizeObserver(resize);
  observer.observe(canvas);
  window.addEventListener("pointermove", onPointer);
  resize();
  frame = requestAnimationFrame(loop);

  return {
    show(next) {
      const moved = (["floor", "walls", "roof", "sound"] as const).some(
        (key) => next[key] !== scene[key],
      );
      for (const role of roles) {
        if (next.lights[role] && !scene.lights[role]) litAt[role] = time;
      }
      if (next.festive && !scene.festive) partyAt = time;
      scene = next;
      if (moved) changedAt = time;
    },
    dispose() {
      cancelAnimationFrame(frame);
      observer.disconnect();
      window.removeEventListener("pointermove", onPointer);
      world.traverse((item) => {
        if (item instanceof THREE.Mesh) {
          item.geometry.dispose();
          (item.material as THREE.Material).dispose();
        }
      });
      renderer.dispose();
    },
  };
}
