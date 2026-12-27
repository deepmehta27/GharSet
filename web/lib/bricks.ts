/** The plan of the house: where every brick, tile and slab belongs. No 3D library here. */

export type Part = "floor" | "walls" | "roof";

export interface Brick {
  part: Part;
  at: [number, number, number];
  size: [number, number, number];
  /** Tilt around the x axis. Only roof tiles use it. */
  tilt: number;
  color: string;
}

type Span = [number, number];
interface Opening {
  along: Span;
  up: Span;
}

const LENGTH = 4;
const DEPTH = 2.8;
const COURSE = 0.2; // Height of one row of bricks.
const PLINTH = 0.2;
const ROWS = 10;
const RISE = 1.1;
const GAP = 0.018;

const EAVES = PLINTH + ROWS * COURSE;
const PITCH = Math.atan2(RISE, DEPTH / 2);

const LIME = ["#ecc987", "#e6bf78", "#f0d198", "#e2b86e"];
const CLAY = ["#b4502c", "#a94728", "#c05c35", "#9d4125"];
const STONE = ["#8d9a8f", "#839086", "#98a499"];
const GREEN = "#2a5a46";

export const DOOR: Opening = { along: [-1.15, -0.35], up: [PLINTH, PLINTH + 1.4] };
export const WINDOW: Opening = { along: [0.4, 1.3], up: [1, 1.7] };
export const SIDE_WINDOW: Opening = { along: [-0.4, 0.4], up: [1, 1.7] };
/** The lower edge of the roof at the front, where lights can hang. */
const SLOPE = 8 * 0.272;
export const EDGE = {
  length: 13 * 0.36,
  y: EAVES + RISE + 0.04 - SLOPE * Math.sin(PITCH),
  z: SLOPE * Math.cos(PITCH) + 0.03,
};
export const FRONT = DEPTH / 2 - 0.1;
export const SIDE = LENGTH / 2 - 0.1;

/** The same "random" numbers every time, so the house never changes between visits. */
export function seeded(seed: number): () => number {
  return () => {
    seed = (seed * 1664525 + 1013904223) % 4294967296;
    return seed / 4294967296;
  };
}

/** One row of bricks, cut around doors and windows. Every other row is shifted by half. */
function course(length: number, row: number, y: number, openings: Opening[]): Span[] {
  const spans: Span[] = [];
  const half = length / 2;
  for (let start = -half - (row % 2) * 0.2; start < half; start += 0.4) {
    let pieces: Span[] = [[Math.max(start, -half), Math.min(start + 0.4, half)]];
    for (const { along, up } of openings) {
      if (y < up[0] || y > up[1]) continue;
      pieces = pieces.flatMap(([a, b]): Span[] => [
        [a, Math.min(b, along[0])],
        [Math.max(a, along[1]), b],
      ]);
    }
    spans.push(...pieces.filter(([a, b]) => b - a > 0.06));
  }
  return spans;
}

export function buildHouse(): Brick[] {
  const random = seeded(7);
  const pick = (colors: string[]) => colors[Math.floor(random() * colors.length)];
  const bricks: Brick[] = [];

  for (let x = 0; x < 10; x++) {
    for (let z = 0; z < 8; z++) {
      bricks.push({
        part: "floor",
        at: [-2.25 + x * 0.5, PLINTH / 2, -1.66 + z * 0.475],
        size: [0.5 - GAP, PLINTH, 0.475 - GAP],
        tilt: 0,
        color: pick(STONE),
      });
    }
  }

  const wall = (axis: "x" | "z", fixed: number, y: number, [a, b]: Span) => {
    const middle = (a + b) / 2;
    const long = b - a - GAP;
    bricks.push({
      part: "walls",
      at: axis === "x" ? [middle, y, fixed] : [fixed, y, middle],
      size: axis === "x" ? [long, COURSE - GAP, 0.2] : [0.2, COURSE - GAP, long],
      tilt: 0,
      color: pick(LIME),
    });
  };
  for (let row = 0; row < ROWS; row++) {
    const y = PLINTH + (row + 0.5) * COURSE;
    course(LENGTH, row, y, [DOOR, WINDOW]).forEach((span) => wall("x", FRONT, y, span));
    course(LENGTH, row, y, []).forEach((span) => wall("x", -FRONT, y, span));
    for (const side of [SIDE, -SIDE]) {
      course(DEPTH - 0.4, row, y, side > 0 ? [SIDE_WINDOW] : []).forEach((span) =>
        wall("z", side, y, span),
      );
    }
  }
  // The triangles under the roof.
  for (let row = 0; row < 5; row++) {
    const y = EAVES + (row + 0.5) * COURSE;
    const length = DEPTH * (1 - ((row + 0.9) * COURSE) / RISE);
    for (const side of [SIDE, -SIDE]) {
      course(length, row, y, []).forEach((span) => wall("z", side, y, span));
    }
  }

  const trim = (at: Brick["at"], size: Brick["size"]) =>
    bricks.push({ part: "walls", at, size, tilt: 0, color: GREEN });
  for (const x of [-0.95, -0.55]) {
    trim([x, PLINTH + 0.7, FRONT], [0.4 - GAP, 1.4 - GAP, 0.08]);
  }
  const middle = (WINDOW.along[0] + WINDOW.along[1]) / 2;
  for (const x of [...WINDOW.along, middle]) trim([x, 1.35, FRONT + 0.1], [0.06, 0.76, 0.06]);
  for (const y of WINDOW.up) trim([middle, y, FRONT + 0.1], [0.96, 0.06, 0.06]);
  for (const z of [...SIDE_WINDOW.along, 0]) trim([SIDE + 0.1, 1.35, z], [0.06, 0.76, 0.06]);
  for (const y of SIDE_WINDOW.up) trim([SIDE + 0.1, y, 0], [0.06, 0.06, 0.86]);

  for (let column = 0; column < 13; column++) {
    const x = (column - 6) * 0.36;
    for (let row = 0; row < 8; row++) {
      const down = (row + 0.5) * 0.272;
      for (const side of [1, -1]) {
        bricks.push({
          part: "roof",
          at: [x, EAVES + RISE + 0.09 - down * Math.sin(PITCH), side * down * Math.cos(PITCH)],
          size: [0.34, 0.07, 0.35],
          tilt: side * (PITCH - 0.1),
          color: pick(CLAY),
        });
      }
    }
    bricks.push({
      part: "roof",
      at: [x, EAVES + RISE + 0.13, 0],
      size: [0.35, 0.1, 0.24],
      tilt: 0,
      color: pick(CLAY),
    });
  }
  return bricks;
}
