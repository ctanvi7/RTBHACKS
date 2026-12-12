import test from "node:test";
import assert from "node:assert/strict";
import { paths, along, lengthOf, seats } from "../src/routes.ts";
const obstacles = [];
function block(x, z, w, d, name) {
  obstacles.push({ x, z, w, d, name });
}
for (const s of [-1, 1]) {
  for (const k of [-1, 1]) {
    block(6.06 * s + 1.89 * k, 0, 2.16, 0.24, "sliding panel");
    block(3 * s, 4.61 * k, 0.23, 2.9, "partition");
  }
  for (const x of [-1.18, 0, 1.18])
    block(x, -3 + s * 1.09, 0.57, 0.57, "conference chair");
}
block(0, -3, 3.6, 1.54, "conference");
block(-8.11, 3.79, 1.17, 2.46, "founder sofa");
block(-1.66, 4.63, 2.35, 1.16, "studio sofa");
block(-6.17, -5.23, 4.22, 0.77, "bookcase");
for (const [x, z] of [
  [-6, -3.1],
  [6, -3.13],
  [-6, 2.72],
  [-1.5, 1.32],
  [1.5, 1.32],
  [1.5, 4.03],
]) {
  block(x, z, 2.14, 1, "desk");
  block(x + Math.sign(x) * 0.675, z + 1.066, 0.66, 0.66, "caster");
}
for (const [x, z] of [
  [-8.32, -4.36],
  [-3.61, -5.21],
  [3.67, -5.14],
  [8.1, -4.76],
  [-8.31, 1.1],
  [8.23, 1.06],
  [-4, 5.38],
  [3.77, 5.19],
])
  block(x, z, 0.72, 0.72, "fern");
for (const [i, path] of paths.entries())
  test("walking clearance for employee " + i, () => {
    assert.deepEqual(path[0], seats[i]);
    const length = lengthOf(path);
    for (let j = 0; j <= 500; j++) {
      const [x, z] = along(path, (j / 500) * length);
      for (const b of obstacles) {
        const dx = Math.max(0, Math.abs(x - b.x) - b.w / 2),
          dz = Math.max(0, Math.abs(z - b.z) - b.d / 2);
        assert.ok(Math.hypot(dx, dz) > 0.35, [i, b.name, x, z].join(" "));
      }
    }
  });
