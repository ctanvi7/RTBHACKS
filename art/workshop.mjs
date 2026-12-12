// Original TinyCorp miniature model workshop. Units are metres, Y is up.
// Bake mesh parts at build time into indexed, vertex-coloured GLB assemblies.
import * as T from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import { GLTFExporter } from "three/examples/jsm/exporters/GLTFExporter.js";
import {
  mergeGeometries,
  mergeVertices,
} from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { gzipSync } from "node:zlib";
import { writeFileSync, mkdirSync } from "node:fs";
globalThis.FileReader = class {
  async readAsArrayBuffer(blob) {
    this.result = await blob.arrayBuffer();
    this.onloadend();
  }
};
const root = new T.Scene(),
  mat = new T.MeshStandardMaterial({ vertexColors: true, roughness: 0.85 });
let parts = [];
const walnut = "#754434",
  oak = "#c7824a",
  honey = "#e9ad6e",
  ink = "#23303b",
  dark = "#171e28",
  cream = "#ffedd0",
  gold = "#eeb458",
  green = "#226457",
  red = "#b5393a",
  blue = "#365681",
  steel = "#75808a",
  tau = Math.PI * 2;
const sin = Math.sin,
  cos = Math.cos;
let seed = 921;
function rand() {
  return (seed = (seed * 16807) % 2147483647) / 2147483647;
}
function place(geometry, c, x, y, z, rx = 0, ry = 0, rz = 0) {
  let g = geometry.index ? geometry.toNonIndexed() : geometry;
  g.deleteAttribute("uv");
  g.deleteAttribute("uv1");
  g.rotateX(rx);
  g.rotateZ(rz);
  g.rotateY(ry);
  g.translate(x, y, z);
  const colors = new Float32Array(g.attributes.position.count * 3),
    color = new T.Color(c);
  for (let i = 0; i < colors.length; i += 3) color.toArray(colors, i);
  g.setAttribute("color", new T.BufferAttribute(colors, 3));
  parts.push(g);
}
function finish(name) {
  const g = mergeVertices(mergeGeometries(parts), 0.0001);
  const mesh = new T.Mesh(g, mat);
  mesh.name = name;
  root.add(mesh);
  parts = [];
}
function plank(c, x, y, z, w, h, d, r = 0, rx = 0, ry = 0, rz = 0) {
  place(
    r ? new RoundedBoxGeometry(w, h, d, 1, r) : new T.BoxGeometry(w, h, d),
    c,
    x,
    y,
    z,
    rx,
    ry,
    rz,
  );
}
function orb(c, x, y, z, w, h = w, d = w, rx = 0, ry = 0, rz = 0, n = 10) {
  place(
    new T.SphereGeometry(0.5, n, Math.max(5, (n * 0.65) | 0)).scale(w, h, d),
    c,
    x,
    y,
    z,
    rx,
    ry,
    rz,
  );
}
function lathe(c, x, y, z, profile, n = 16) {
  place(
    new T.LatheGeometry(
      profile.map(([r, h]) => new T.Vector2(r, h)),
      n,
    ),
    c,
    x,
    y,
    z,
  );
}
function line(c, r, ...pts) {
  place(
    new T.TubeGeometry(
      new T.CatmullRomCurve3(pts.map((p) => new T.Vector3(...p))),
      pts.length * 2,
      r,
      6,
      false,
    ),
    c,
    0,
    0,
    0,
  );
}
function ring(c, x, y, z, r, t, rx = 0, ry = 0) {
  place(new T.TorusGeometry(r, t, 6, 18), c, x, y, z, rx, ry);
}
function mug(x, y, z, c) {
  lathe(c, x, y, z, [
    [0, 0],
    [0.072, 0],
    [0.09, 0.17],
    [0.076, 0.17],
    [0.072, 0.145],
    [0, 0.145],
  ]);
  orb("#46221a", x, y + 0.15, z, 0.15, 0.012, 0.15);
  ring(c, x + 0.085, y + 0.092, z, 0.051, 0.015);
}
// Bentwood swivel chair with a stitched backrest and five rolling casters
for (let i = 0; i < 5; i++) {
  const a = (tau * i) / 5;
  line(
    ink,
    0.038,
    [0, 0.205, 0],
    [0.23 * sin(a), 0.17, 0.23 * cos(a)],
    [0.37 * sin(a), 0.105, 0.37 * cos(a)],
  );
  orb(dark, 0.37 * sin(a), 0.069, 0.37 * cos(a), 0.14, 0.145, 0.1, 0, a);
}
lathe(steel, 0, 0, 0, [
  [0, 0.1],
  [0.084, 0.1],
  [0.084, 0.28],
  [0.05, 0.29],
  [0.05, 0.49],
  [0, 0.49],
]);
plank(ink, 0, 0.51, 0, 0.76, 0.14, 0.69, 0.068);
plank("#446965", 0, 0.6, 0, 0.72, 0.14, 0.67, 0.069);
plank(ink, 0, 0.99, 0.33, 0.72, 0.9, 0.17, 0.08, 0.14);
plank("#3b625e", 0, 1, 0.245, 0.65, 0.78, 0.15, 0.07, 0.14);
for (let s of [-1, 1]) {
  line(
    ink,
    0.036,
    [s * 0.29, 0.5, 0],
    [s * 0.39, 0.57, 0.02],
    [s * 0.39, 0.78, 0.06],
  );
  plank(ink, s * 0.39, 0.8, 0.04, 0.094, 0.078, 0.41, 0.035);
  line(
    "#b08c62",
    0.009,
    [s * 0.29, 0.72, 0.14],
    [s * 0.29, 1, 0.18],
    [s * 0.27, 1.32, 0.22],
  );
}
finish("Caster");
function screen(x, y, z, w) {
  plank(ink, x, y, z, w, 0.66, 0.082, 0.034);
  plank("#192c40", x, y, z + 0.045, w - 0.071, 0.576, 0.012);
  for (let j = 0; j < 7; j++) {
    let len = (0.16 + rand() * 0.33) * w;
    plank(
      [gold, "#7ce2db", "#fff5ee", "#a6bbda"][j % 4],
      x - w * 0.39 + len / 2,
      y + 0.216 - 0.07 * j,
      z + 0.054,
      len,
      0.026,
      0.008,
    );
  }
  for (let j = 0; j < 5; j++)
    plank(
      ["#71d2b7", gold][j % 2],
      x + w * (0.16 + 0.056 * j),
      y - 0.15,
      z + 0.054,
      0.037,
      0.065 + rand() * 0.19,
      0.009,
    );
}
function laptop(x, y, z) {
  plank(steel, x, y, z, 0.78, 0.045, 0.49, 0.019);
  plank(ink, x, y + 0.025, z - 0.06, 0.7, 0.01, 0.29);
  for (let i = 0; i < 4; i++)
    plank("#9ea8b8", x, y + 0.035, z - 0.17 + 0.067 * i, 0.61, 0.008, 0.019);
  plank("#b5c4cc", x, y + 0.027, z + 0.16, 0.21, 0.01, 0.115);
  plank(ink, x, y + 0.27, z - 0.26, 0.78, 0.52, 0.05, 0.021, -0.14);
  plank("#45949e", x, y + 0.27, z - 0.232, 0.714, 0.45, 0.012, 0, -0.14);
  for (let i = 0; i < 3; i++)
    plank(
      cream,
      x - 0.06,
      y + 0.34 - 0.064 * i,
      z - 0.226 + i * 0.01,
      0.4 - i * 0.05,
      0.024,
      0.012,
      0,
      -0.14,
    );
}
for (let version = 0; version < 3; version++) {
  plank(walnut, 0, 0.88, 0, 2.34, 0.105, 1.08, 0.046);
  plank(honey, 0, 0.941, 0, 2.35, 0.052, 1.09, 0.024);
  for (let s of [-1, 1]) {
    for (let z of [-0.4, 0.4])
      plank(ink, s * 1.025, 0.43, z, 0.079, 0.85, 0.083, 0.024);
    plank(ink, s * 1.025, 0.05, 0, 0.1, 0.076, 0.91, 0.021);
  }
  plank(oak, -0.69, 0.48, 0, 0.52, 0.73, 0.9, 0.04);
  for (let j = 0; j < 3; j++) {
    plank(walnut, -0.69, 0.245 + 0.22 * j, 0.46, 0.478, 0.196, 0.036, 0.015);
    plank(gold, -0.69, 0.265 + 0.22 * j, 0.492, 0.146, 0.029, 0.036);
  }
  plank("#38514c", 0, 0.974, 0.196, 1.25, 0.012, 0.57);
  if (version === 2) laptop(0.02, 1, 0.16);
  else {
    for (let x of version ? [0] : [-0.49, 0.49]) {
      plank(ink, x, 1, -0.225, 0.38, 0.04, 0.27);
      plank(steel, x, 1.19, -0.25, 0.068, 0.4, 0.065);
      screen(x, 1.5, -0.235, version ? 1.29 : 0.95);
    }
    plank(ink, 0, 1, 0.259, 0.75, 0.044, 0.25, 0.018);
    for (let i = 0; i < 4; i++)
      for (let j = 0; j < 10; j++)
        plank(
          "#b2b9b6",
          -0.32 + j * 0.071,
          1.026,
          0.173 + i * 0.052,
          0.057,
          0.009,
          0.033,
        );
    orb(cream, 0.5, 1.03, 0.27, 0.125, 0.108, 0.19);
  }
  mug(0.87, 0.976, 0.29, version ? red : cream);
  for (let i = 0; i < 3; i++)
    plank(
      [cream, gold, red][i],
      -0.75,
      1 + 0.046 * i,
      0.27,
      0.315,
      0.042,
      0.35,
      0,
      0,
      i * 0.1,
    );
  lathe(ink, -0.995, 0.98, -0.035, [
    [0, 0],
    [0.13, 0],
    [0.13, 0.052],
    [0, 0.052],
  ]);
  line(
    gold,
    0.023,
    [-0.995, 1, -0.035],
    [-1.09, 1.49, 0],
    [-0.934, 1.76, 0.16],
  );
  lathe(["#d79b45", green, red][version], -0.92, 1.56, 0.16, [
    [0.175, 0],
    [0.18, 0.03],
    [0.09, 0.207],
    [0, 0.215],
  ]);
  orb("#fff1a1", -0.92, 1.56, 0.16, 0.267, 0.106, 0.267);
  finish(["Dual", "Studio", "Writer"][version]);
}
plank(walnut, 0, 0.86, 0, 3.54, 0.15, 1.48, 0.072);
plank(oak, 0, 0.953, 0, 3.58, 0.062, 1.51, 0.03);
for (let s of [-1, 1]) {
  lathe(walnut, s * 0.99, 0, 0, [
    [0, 0.01],
    [0.45, 0.01],
    [0.46, 0.062],
    [0.27, 0.12],
    [0.18, 0.32],
    [0.18, 0.73],
    [0.32, 0.82],
  ]);
  laptop(s * 0.96, 1, 0.31);
  mug(s * 0.47, 0.99, 0.42, s < 0 ? green : red);
  plank(cream, s * 0.75, 0.998, -0.43, 0.42, 0.024, 0.51, 0, 0, 0.16 * s);
}
lathe(green, 0, 0.99, 0, [
  [0, 0],
  [0.12, 0],
  [0.162, 0.18],
  [0.077, 0.29],
  [0.065, 0.4],
  [0, 0.4],
]);
for (let i = 0; i < 6; i++)
  orb(red, 0.138 * sin(i), 1.47 + rand() * 0.15, 0.128 * cos(i), 0.18);
finish("Conference");
plank(walnut, 0, 1.45, 0, 1.95, 2.9, 0.45);
for (let s of [-1, 1]) plank(oak, s * 0.976, 1.47, 0, 0.1, 2.94, 0.65, 0.025);
for (let k = 0; k < 5; k++) {
  let y = 0.14 + k * 0.564;
  plank(honey, 0, y, 0, 2, 0.064, 0.63);
  for (let j = 0; j < 11; j++) {
    const h = 0.295 + rand() * 0.19,
      x = -0.84 + j * 0.164;
    plank(
      [green, red, cream, blue, gold, "#693e42"][(rand() * 6) | 0],
      x,
      y + h / 2 + 0.03,
      0.19,
      0.154,
      h,
      0.3,
    );
    plank(gold, x, y + 0.124, 0.35, 0.112, 0.019, 0.02);
  }
}
plank(oak, 0, 2.95, 0, 2.13, 0.13, 0.73, 0.048);
finish("Library");
lathe(cream, 0, 0, 0, [
  [0, 0],
  [0.224, 0],
  [0.328, 0.473],
  [0.343, 0.48],
  [0.34, 0.56],
  [0, 0.56],
]);
for (let i = 0; i < 14; i++) {
  const a = i * 2.4,
    h = 0.54 + rand() * 0.56;
  orb(
    ["#277459", "#69a657", "#42805d"][i % 3],
    0.23 * sin(a),
    0.54 + h * 0.38,
    0.23 * cos(a),
    0.27,
    h,
    0.092,
    0.3 + rand() * 0.82,
    a,
  );
}
finish("Fern");
plank("#7a3831", 0, 0.48, 0, 2.71, 0.59, 1.04, 0.216);
plank("#bd5441", 0, 0.97, -0.42, 2.66, 1.13, 0.37, 0.18, -0.16);
for (let s of [-1, 1]) {
  plank("#cd6044", s * 1.22, 0.775, 0, 0.34, 0.707, 1.16, 0.168);
  plank("#de7955", s * 0.524, 0.738, 0.095, 1.033, 0.27, 0.92, 0.127);
  plank(
    s < 0 ? cream : gold,
    s * 0.8,
    1.124,
    -0.054,
    0.57,
    0.574,
    0.212,
    0.105,
    -0.33,
    0,
    s * 0.21,
  );
  for (let z of [-0.37, 0.37])
    plank(walnut, s * 1.066, 0.15, z, 0.113, 0.28, 0.113);
}
finish("Sofa");
// Sculpted toy heads, interchangeable coats and pivoted limbs
for (let v = 0; v < 6; v++) {
  const skin = [
      "#f1b685",
      "#ba7852",
      "#985939",
      "#ffd5ac",
      "#d69c71",
      "#995936",
    ][v],
    hair = ["#713c26", "#2f2224", "#272634", "#ad4925", "#412922", "#271f20"][
      v
    ];
  orb(skin, 0, 0, 0, 0.82, 0.839, 0.78, 0, 0, 0, 20);
  orb(hair, 0, 0.116, -0.088, 0.884, 0.773, 0.784, 0, 0, 0, 18);
  for (let s of [-1, 1]) {
    orb(skin, s * 0.395, -0.04, 0, 0.148, 0.193, 0.129);
    orb("#3e2222", 0.149 * s, -0.031, 0.36, 0.071, 0.114, 0.052);
    orb(cream, 0.149 * s - 0.009, -0.009, 0.383, 0.024);
    orb("#e28368", 0.236 * s, -0.115, 0.297, 0.103, 0.045, 0.033);
    line(
      hair,
      0.015,
      [s * 0.093, 0.089, 0.376],
      [s * 0.151, 0.112, 0.36],
      [s * 0.222, 0.098, 0.319],
    );
    if (v === 1 || v === 4) ring(ink, s * 0.155, -0.028, 0.389, 0.126, 0.015);
    if (v === 2) {
      orb(ink, s * 0.427, 0.005, 0, 0.157, 0.32, 0.26);
      orb("#5fa4b4", s * 0.485, 0.01, 0, 0.08, 0.221, 0.191);
    }
    if (v === 3)
      orb(hair, s * 0.378, -0.08, -0.144, 0.235, 0.731, 0.49, 0, 0, s * 0.09);
    if (v === 0) orb(gold, s * 0.4, -0.144, 0.055, 0.063, 0.112, 0.063);
  }
  if (v === 1 || v === 4) plank(ink, 0, 0, 0.4, 0.072, 0.026, 0.02);
  if (v === 2)
    line(
      ink,
      0.045,
      [-0.416, 0, 0],
      [-0.366, 0.334, 0],
      [0, 0.507, 0],
      [0.366, 0.334, 0],
      [0.416, 0, 0],
    );
  for (let j = 0; j < 6; j++)
    orb(
      hair,
      -0.32 + 0.122 * j,
      0.264 + sin(j * 0.64) * 0.091,
      0.21,
      0.238,
      0.23 + rand() * 0.13,
      0.291,
      0,
      0,
      0.51,
    );
  if (v === 0 || v === 1) {
    orb(hair, 0.122, 0.438, -0.192, 0.425, 0.38, 0.407);
    ring(gold, 0.12, 0.35, -0.175, 0.166, 0.021, 1.57);
  }
  if (v === 5) {
    for (let j = 0; j < 17; j++)
      orb(
        hair,
        0.352 * sin(j * 2.4),
        0.22 + rand() * 0.115,
        0.313 * cos(j * 2.4),
        0.244,
      );
  }
  line(
    "#883e30",
    0.012,
    [-0.067, -0.154, 0.361],
    [0, -0.175, 0.354],
    [0.067, -0.154, 0.361],
  );
  finish("Face" + v);
  orb(skin, 0, -0.445, 0.014, 0.166, 0.198, 0.159);
  finish("Hand" + v);
}
lathe("#ffffff", 0, 0, 0, [
  [0, -0.295],
  [0.238, -0.295],
  [0.269, -0.23],
  [0.249, 0.136],
  [0.224, 0.206],
  [0.143, 0.263],
  [0, 0.265],
]);
finish("Knit");
lathe("#ffffff", 0, 0, 0, [
  [0, -0.366],
  [0.09, -0.366],
  [0.119, -0.106],
  [0.117, 0.016],
  [0.077, 0.076],
  [0, 0.092],
]);
finish("Sleeve");
for (let v = 0; v < 3; v++) {
  const c = [cream, "#e2a146", red][v];
  ring(c, 0, 1.267, 0, 0.189, 0.072, Math.PI / 2);
  if (v) {
    plank(c, -0.097, 1.124, 0.236, 0.158, 0.354, 0.077, 0.034, 0, 0, -0.15);
    for (let j = 0; j < 2; j++)
      plank(
        cream,
        -0.125,
        0.994 + 0.057 * j,
        0.277,
        0.148,
        0.027,
        0.015,
        0,
        0,
        -0.15,
      );
  }
  for (let j = 0; j < 3; j++) orb(gold, 0.014, 0.858 + j * 0.112, 0.258, 0.041);
  ring(ink, 0, 0.717, 0, 0.229, 0.032, Math.PI / 2);
  finish("Collar" + v);
}
lathe("#344050", 0, 0, 0, [
  [0, -0.514],
  [0.102, -0.514],
  [0.117, -0.04],
  [0.097, 0.078],
  [0, 0.08],
]);
orb("#462e2a", 0, -0.528, 0.051, 0.243, 0.207, 0.379);
plank("#edd4ae", 0, -0.594, 0.057, 0.223, 0.058, 0.327, 0.028);
finish("Boot");
for (let snowy of [true, false]) {
  lathe(walnut, 0, 0, 0, [
    [0, 0],
    [0.147, 0],
    [0.137, 1.4],
    [0, 1.4],
  ]);
  for (let level = 0; level < 5; level++) {
    const r = 1.12 - level * 0.184,
      y = 0.53 + level * 0.58;
    for (let layer = 0; layer < (snowy ? 2 : 1); layer++) {
      const pos = [],
        idx = [],
        n = 24;
      for (let k = 0; k < 3; k++)
        for (let j = 0; j < n; j++) {
          let a = (j * tau) / n + level * 0.58,
            w =
              r *
              [1, 0.514, 0.055][k] *
              (layer ? 0.95 : 1) *
              (j % 2 ? 0.79 : 1);
          pos.push(
            sin(a) * w,
            y +
              [0, 0.557, 1.186][k] +
              (j % 2 ? 0.124 : 0) +
              (layer ? 0.137 : 0),
            cos(a) * w,
          );
          if (k < 2) {
            let b = k * n + j,
              c = k * n + ((j + 1) % n);
            idx.push(b, c, b + n, c, c + n, b + n);
          }
        }
      const g = new T.BufferGeometry();
      g.setAttribute("position", new T.Float32BufferAttribute(pos, 3));
      g.setIndex(idx);
      g.computeVertexNormals();
      place(g, layer ? "#c1def4" : ["#123f40", "#236458"][level % 2], 0, 0, 0);
    }
    if (!snowy)
      for (let j = 0; j < 10; j++) {
        let a = (j * tau) / 10 + level;
        orb(
          [gold, red, cream, red][j % 4],
          0.88 * r * sin(a),
          y + 0.185,
          0.88 * r * cos(a),
          0.146,
        );
      }
  }
  if (!snowy) {
    const shape = new T.Shape();
    for (let j = 0; j < 10; j++) {
      let a = (tau * j) / 10,
        r = j % 2 ? 0.146 : 0.32;
      shape[j ? "lineTo" : "moveTo"](r * sin(a), r * cos(a));
    }
    place(
      new T.ExtrudeGeometry(shape, {
        depth: 0.083,
        bevelThickness: 0.02,
        bevelSize: 0.014,
        bevelSegments: 1,
      }),
      gold,
      0,
      4.22,
      0,
    );
  }
  finish(snowy ? "Alpine" : "Noel");
}
ring(green, 0, 0, 0, 0.48, 0.133);
for (let j = 0; j < 20; j++) {
  const a = (tau * j) / 20;
  orb(
    j % 2 ? "#2c7552" : "#3c9062",
    sin(a) * 0.48,
    cos(a) * 0.48,
    0.053,
    0.284,
    0.17,
    0.216,
    0,
    0,
    -a + 0.42,
  );
  if (j % 2 === 0)
    orb(j % 4 ? red : gold, 0.48 * sin(a), 0.48 * cos(a), 0.165, 0.116);
}
for (let s of [-1, 1])
  orb(red, 0.14 * s, -0.443, 0.22, 0.33, 0.238, 0.13, 0, 0, s * 0.25);
orb(gold, 0, -0.452, 0.28, 0.141);
finish("Wreath");
for (let k = 0; k < 3; k++) {
  plank([red, green, "#cf8252"][k], 0, 0.31, 0, 0.7, 0.62, 0.7, 0.041);
  plank([red, green, "#cf8252"][k], 0, 0.582, 0, 0.737, 0.114, 0.737, 0.026);
  for (let a of [0, Math.PI / 2])
    plank(
      k === 2 ? cream : gold,
      0,
      0.333,
      0,
      0.111,
      0.644,
      0.749,
      0.013,
      0,
      a,
    );
  for (let s of [-1, 1])
    ring(gold, 0.103 * s, 0.72, 0, 0.086, 0.027, 0, s * 0.51);
  finish("Parcel" + k);
}
mkdirSync("public/models", { recursive: true });
const data = await new GLTFExporter().parseAsync(root, { binary: true });
writeFileSync(
  "public/models/winter.glb.gz",
  gzipSync(new Uint8Array(data), { level: 9 }),
);
console.log(root.children.length, "models", data.byteLength, "bytes");
