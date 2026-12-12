import * as T from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { gunzipSync } from "fflate";
const kit = new Map<string, T.BufferGeometry>();
export async function loadKit() {
  const data = new Uint8Array(
    await (await fetch("./models/winter.glb.gz")).arrayBuffer(),
  );
  const bytes = data[0] === 31 ? gunzipSync(data) : data;
  const file = await new GLTFLoader().parseAsync(
    bytes.buffer as ArrayBuffer,
    "",
  );
  file.scene.traverse((node) => {
    if (node instanceof T.Mesh) kit.set(node.name, node.geometry);
  });
}
const cream = "#f9e2ba",
  gold = "#edb857",
  ink = "#25313b",
  pine = "#23564c",
  red = "#ac3b36",
  wood = "#724230",
  oak = "#bc7b4e",
  ice = "#bcd6ed",
  glow = "#fff192",
  tau = Math.PI * 2;
const { sin, cos } = Math;
export const floor = 0.172;
const shapes: Record<string, T.BufferGeometry> = {
  box: new T.BoxGeometry(),
  soft: new RoundedBoxGeometry(1, 1, 1, 1, 0.15),
  pearl: new T.SphereGeometry(0.5, 7, 5),
  disc: new T.CylinderGeometry(0.5, 0.5, 1, 24),
  light: new T.SphereGeometry(0.5, 6, 4),
  glass: new T.BoxGeometry(),
};
const mats = new Map<string, T.Material>();
function material(key: string) {
  if (!mats.has(key))
    mats.set(
      key,
      key === "light"
        ? new T.MeshBasicMaterial({ toneMapped: false })
        : new T.MeshStandardMaterial({
            roughness: 0.86,
            vertexColors: kit.has(key),
            ...(key === "glass"
              ? { transparent: true, opacity: 0.21, depthWrite: false }
              : {}),
          }),
    );
  return mats.get(key)!;
}
export function build(festive: boolean, quality: number) {
  const world = new T.Group(),
    bins = new Map<string, { m: T.Matrix4; c: string }[]>(),
    lights: T.Vector3[] = [];
  const spots: number[][] = [];
  let seed = 32;
  const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  function put(
    key: string,
    c: string,
    x: number,
    y: number,
    z: number,
    w = 1,
    h = w,
    d = w,
    a = 0,
    tilt = 0,
  ) {
    const t = new T.Object3D();
    t.position.set(x, y, z);
    t.rotation.set(0, a, tilt);
    t.scale.set(w, h, d);
    t.updateMatrix();
    if (!bins.has(key)) bins.set(key, []);
    bins.get(key)!.push({ m: t.matrix, c });
  }
  const box = (
    c: string,
    x: number,
    y: number,
    z: number,
    w: number,
    h: number,
    d: number,
    a = 0,
  ) => put("box", c, x, y, z, w, h, d, a);
  const model = (k: string, x: number, z: number, s = 1, a = 0, y = floor) =>
    put(k, "white", x, y, z, s, s, s, a);
  function lamp(x: number, y: number, z: number, r = 0.093) {
    put("light", glow, x, y, z, r);
    lights.push(new T.Vector3(x, y, z));
  }
  function shadow(x: number, z: number, w: number, d: number, c = "#633d31") {
    spots.push([x, z, w, d]);
  }
  // Snow bank and stone plinth
  put("soft", "#203448", 0, -1.06, 0, 25.4, 1.48, 18.3);
  put("soft", ice, 0, -0.58, 0, 25.6, 0.74, 18.45);
  box("#b78151", 0, -0.09, 0, 18.48, 0.43, 12.43);
  for (let i = 0; i < 40; i++)
    for (let j = 0; j < 7; j++) {
      const start = Math.max(-9, -9 - ((i * 7) % 3) + j * 3.33),
        end = Math.min(9, -9 - ((i * 7) % 3) + (j + 1) * 3.33);
      if (end <= start) continue;
      const z = -5.85 + i * 0.3;
      box(
        ["#e3aa71", "#d5945e", "#dca16b", "#efb47b"][(rand() * 4) | 0],
        (start + end) / 2,
        0.124,
        z,
        end - start - 0.012,
        0.062,
        0.293,
      );
      if (quality && end - start > 1)
        box(
          "#c78857",
          (start + end) / 2,
          0.156,
          z + rand() * 0.19 - 0.1,
          rand() * 0.77,
          0.002,
          0.011,
        );
    }
  // Woven kilims, inset borders and hand-laid motifs
  function rug(x: number, z: number, w: number, d: number, c: string) {
    for (let i = 0; i < 4; i++)
      box(
        [c, "#f0c88c", c, c][i],
        x,
        0.158 + i * 0.002,
        z,
        w - i * 0.107,
        0.002,
        d - i * 0.107,
      );
    for (let s of [-1, 1])
      for (let j = -5; j <= 5; j++) {
        box(
          "#d6a96d",
          x + (j * w) / 13,
          0.166,
          z + s * (d / 2 - 0.29),
          0.098,
          0.002,
          0.098,
          Math.PI / 4,
        );
        box(
          cream,
          x + (j * w) / 12,
          0.162,
          z + (s * d) / 2,
          0.061,
          0.006,
          0.159,
        );
      }
  }
  rug(-6, -3.63, 4.19, 3.67, "#3d716a");
  rug(0, -3, 4.81, 4.13, "#ab4240");
  rug(-6, 3.41, 4.73, 3.94, "#a94138");
  rug(6, 3.45, 4.55, 4, "#39645d");
  rug(6, -3.44, 4.15, 3.68, "#41596e");
  for (let x of [-1.49, 1.49]) rug(x, 3.1, 2.67, 4.96, "#4c7468");
  // Inlaid compass medallion on the meeting room carpet
  for (let i = 0; i < 8; i++) {
    const a = (i * tau) / 8;
    box(
      "#cf8357",
      1.54 * sin(a),
      0.167,
      -3 + 1.54 * cos(a),
      0.18,
      0.002,
      0.18,
      a + Math.PI / 4,
    );
  }
  // Alpine facade, wainscot, window panes and mullions
  box(pine, 0, 1.94, -6, 18.45, 3.66, 0.24);
  for (let j = 0; j < 9; j++) {
    const x = -8 + j * 2;
    box(wood, x, 2.14, -5.86, 1.93, 2.79, 0.18);
    box("#45728a", x, 2.17, -5.747, 1.69, 2.47, 0.065);
    for (let s of [-1, 1]) {
      box("#6d93a7", x + s * 0.394, 2.69, -5.708, 0.704, 1.04, 0.023);
      box(cream, x + s * 0.852, 2.12, -5.654, 0.057, 2.64, 0.083);
    }
    box(cream, x, 2.144, -5.631, 1.78, 0.078, 0.088);
    box(cream, x, 2.16, -5.632, 0.062, 2.56, 0.088);
    box(oak, x, 0.852, -5.621, 2, 0.112, 0.345);
    box(wood, x, 0.486, -5.764, 2, 0.595, 0.23);
    if (festive)
      for (let i = 0; i < 7; i++) {
        const u = i / 7;
        lamp(x - 1 + 2 * u, 3.58 - 0.3 * sin(u * Math.PI), -5.44, 0.117);
      }
  }
  box(wood, 0, 3.828, -6, 18.74, 0.293, 0.502);
  put("soft", ice, 0, 4.029, -6, 18.86, 0.21, 0.56);
  for (let s of [-1, 1]) {
    for (let z of [-5, -3, -1, 1, 3, 5]) {
      const h = s === 1 ? 1.23 : z > 2 ? 1.59 : 3.43;
      box(wood, s * 9, 0.53, z, 0.23, 0.808, 2);
      box("#608b9f", s * 9, (h + 0.92) / 2, z, 0.145, h - 0.92, 1.97);
      box(oak, s * 9, h, z, 0.331, 0.134, 2.05);
      for (let side of [-1, 1])
        box(wood, s * 9, h / 2, z + side * 0.95, 0.239, h, 0.116);
      if (festive)
        for (let j = -1; j < 2; j++) lamp(8.9 * s, h + 0.12, z + j * 0.58);
    }
    for (let z of [-4.62, 4.61]) {
      const x = s * 3,
        h = z < 0 ? 2.42 : 1.52;
      box(wood, x, 0.34, z, 0.172, 0.37, 2.82);
      put("glass", "#80b8c6", x, h * 0.5 + 0.24, z, 0.047, h - 0.47, 2.76);
      box(oak, x, h, z, 0.127, 0.096, 2.88);
      for (let j of [-1, 0, 1])
        box(wood, x, h / 2, z + j * 1.38, 0.108, h, 0.106);
      box(gold, x, 0.55, z, 0.173, 0.052, 2.78);
    }
    // sliding glass doors parked clear of the central aisle
    for (let j of [-1, 1]) {
      let x = s * (6.06 + j * 1.89);
      box(wood, x, 0.42, 0, 2.16, 0.54, 0.16);
      box(oak, x, 0.73, 0, 2.18, 0.08, 0.22);
      put("glass", "#92c2c8", x, 1.19, 0, 2.09, 0.86, 0.053);
      for (let edge of [-1, 1])
        box(wood, x + edge * 1.025, 0.932, 0, 0.083, 1.56, 0.121);
      box(wood, x, 1.72, 0, 2.15, 0.068, 0.146);
      box(gold, x - j * s * 0.897, 1.17, 0.097, 0.049, 0.37, 0.067);
    }
    box(wood, 5.42 * s, 0.378, 6.06, 7.34, 0.456, 0.231);
    box(oak, 5.42 * s, 0.621, 6.06, 7.4, 0.079, 0.286);
    for (let j = 0; j < 31; j++) {
      const x = s * (1.82 + 0.235 * j);
      put("pearl", pine, x, 0.75, 6.09, 0.375, 0.26, 0.331);
      if (festive && j % 2 === 0) lamp(x, 0.753, 6.243, 0.098);
    }
  }
  // Built-in bookcase, boardroom and quality studio
  for (let x of [-7.22, -5.12]) model("Library", x, -5.23);
  model("Conference", 0, -3);
  for (let s of [-1, 1])
    for (let x of [-1.18, 0, 1.18])
      model("Caster", x, -3 + s * 1.09, 0.72, s < 0 ? Math.PI : 0);
  for (let x of [0, 6]) {
    put("soft", ink, x, 2.19, -5.392, 3.69, 1.932, 0.186);
    box("#163e43", x, 2.18, -5.282, 3.47, 1.736, 0.05);
    if (x === 6) {
      for (let j = 0; j < 3; j++)
        for (let k = 0; k < 3; k++) {
          box(
            [cream, gold, "#72bcbc"][(k + j) % 3],
            x - 1.04 + j * 1.036,
            2.658 - 0.478 * k,
            -5.242,
            0.85,
            0.373,
            0.034,
          );
          box(
            ink,
            x - 1.12 + j * 1.036,
            2.691 - 0.478 * k,
            -5.221,
            0.446,
            0.042,
            0.018,
          );
          box(
            ink,
            x - 1.2 + j * 1.036,
            2.589 - 0.478 * k,
            -5.221,
            0.288,
            0.033,
            0.018,
          );
        }
      continue;
    }
    for (let j = 0; j < 8; j++) {
      let h = 0.24 + rand() * 0.92;
      box(
        [gold, "#66c4aa", "#ed8973"][j % 3],
        x + 0.06 + j * 0.192,
        1.5 + h / 2,
        -5.237,
        0.137,
        h,
        0.035,
      );
    }
    for (let j = 0; j < 5; j++)
      box(
        j === 0 ? cream : "#76b4ac",
        x - 0.922,
        2.646 - 0.22 * j,
        -5.24,
        j === 0 ? 1.26 : 0.78 + rand() * 0.46,
        0.077,
        0.038,
      );
  }
  model("Wreath", -6.2, -4.91, 0.79, 0, 3.2);
  for (let x of [-2.53, 2.53]) model("Wreath", x, -5.31, 0.78, 0, 2.46);
  const stations: [string, number, number][] = [
    ["Writer", -6, -3.1],
    ["Dual", 6, -3.13],
    ["Studio", -6, 2.72],
    ["Dual", -1.5, 1.32],
    ["Studio", 1.5, 1.32],
    ["Writer", 1.5, 4.03],
  ];
  for (const [name, x, z] of stations) {
    shadow(x, z, 2.47, 1.39);
    model(name, x, z, 0.904);
    model("Caster", x + Math.sign(x) * 0.675, z + 1.066, 0.86, -0.58);
    model("Fern", x + 0.854, z - 0.27, 0.288, 0, 1.065);
    lamp(x - 0.831, 1.581, z + 0.145, 0.119);
  }
  model("Sofa", -8.11, 3.79, 0.878, Math.PI / 2);
  model("Sofa", -1.66, 4.63, 0.859, Math.PI);
  for (let [x, z] of [
    [-8.32, -4.36],
    [-3.61, -5.21],
    [3.67, -5.14],
    [8.1, -4.76],
    [-8.31, 1.1],
    [8.23, 1.06],
    [-4, 5.38],
    [3.77, 5.19],
  ]) {
    shadow(x, z, 0.84, 0.71);
    model("Fern", x, z, 0.94 + rand() * 0.35);
  }
  // Hearth, ceramic stockings and parcel collection
  box("#a54a36", 8.54, 1.02, 3.94, 0.86, 1.87, 2.39);
  box(ink, 8.08, 0.821, 3.94, 0.081, 1.079, 1.59);
  box(wood, 8.45, 2.032, 3.94, 1.23, 0.162, 2.66);
  for (let k = -1; k <= 1; k++) {
    let z = 3.96 + 0.47 * k;
    put("soft", red, 7.889, 1.613, z, 0.167, 0.574, 0.278);
    put("soft", cream, 7.881, 1.847, z, 0.186, 0.15, 0.318);
    put("soft", red, 7.873, 1.401, z + 0.117, 0.193, 0.202, 0.371);
    lamp(7.989, 0.595, z, 0.3);
  }
  model("Noel", 5.83, 2.48, 0.931);
  for (let j = 0; j < 10; j++)
    model(
      "Parcel" + (j % 3),
      4.53 + (j % 5) * 0.693,
      4.207 + Math.floor(j / 5) * 0.74,
      0.63 + rand() * 0.433,
      rand() * 0.41,
    );
  function fairy(x: number, z: number, s: number, n: number) {
    for (let i = 0; i < n; i++) {
      let u = i / n,
        a = u * 21,
        r = (1.116 - 0.932 * u) * s;
      lamp(x + sin(a) * r, 0.14 + (0.75 + 3.07 * u) * s, z + cos(a) * r, 0.082);
    }
  }
  if (festive) fairy(5.83, 2.48, 0.938, 43);
  function fir(x: number, z: number, h: number, lit: boolean) {
    model("Alpine", x, z, h, rand() * tau, -0.212);
    if (lit && festive) fairy(x, z, h, 18);
  }
  for (let i = 0; i < 12; i++)
    fir(-11.45 + i * 2.064, -7.65, 1.04 + rand() * 0.496, i % 3 === 0);
  for (let s of [-1, 1]) {
    for (let i = 0; i < 7; i++)
      fir(
        s * (10.55 + rand() * 0.827),
        -5.68 + i * 2.062,
        0.56 + rand() * 0.294 + (6 - i) * 0.106,
        i % 3 === 1,
      );
    fir(s * 8.83, 7.57, 0.709, true);
    fir(s * 7.24, 7.719, 0.494, false);
    for (let j = 0; j < 26; j++)
      put(
        "pearl",
        "#dbeafb",
        s * (2.12 + rand() * 9),
        -0.17,
        6.7 + rand() * 1.53,
        1.13,
        0.32,
        0.83,
      );
    for (let j = 0; j < 3; j++) {
      let x = s * (1.776 + j * 2.072),
        z = j === 0 ? 6.3 : 7.49;
      put("disc", ink, x, -0.161, z, 0.38, 0.12, 0.38);
      put("disc", gold, x, -0.052, z, 0.197, 0.12, 0.197);
      box(wood, x, 0.514, z, 0.092, 1.46, 0.092);
      box(ink, x, 1.231, z, 0.382, 0.098, 0.376);
      put("light", "#ffdb80", x, 1.473, z, 0.278, 0.395, 0.278);
      for (let a of [-1, 1])
        for (let b of [-1, 1])
          box(ink, x + a * 0.137, 1.46, z + b * 0.137, 0.033, 0.42, 0.033);
      put("soft", ink, x, 1.724, z, 0.422, 0.148, 0.433);
      put("pearl", ice, x, 1.8, z, 0.431, 0.15, 0.427);
      lamp(x, 1.522, z, 0.222);
    }
  }
  for (let k = 0; k < 6; k++)
    box(
      k % 2 ? oak : "#d79861",
      0,
      0.065 - 0.047 * k,
      6.5 + k * 0.453,
      3.17,
      0.183,
      0.43,
    );
  box(pine, 0, 0.694, 6.285, 3.27, 0.826, 0.197);
  for (let s of [-1, 1])
    box(gold, 0, 0.695 + s * 0.367, 6.391, 3.234, 0.029, 0.034);
  for (let sign of [-1, 1]) {
    for (let k = 0; k < 5; k++)
      box(
        wood,
        sign * 1.56,
        0.174 - 0.061 * k,
        6.56 + 0.46 * k,
        0.095,
        0.099,
        0.459,
      );
    for (let j = 0; j < 5; j++)
      if (festive) lamp(sign * 1.552, 0.265 - j * 0.059, 6.56 + j * 0.46, 0.09);
  }
  for (let j = 0; j < 16; j++)
    if (festive) lamp(-1.484 + j * 0.197, 1.163, 6.312, 0.074);
  spots.push(
    [0, -3, 4.66, 2.74],
    [-8.13, 3.79, 1.41, 3.22],
    [-1.66, 4.71, 3.04, 1.59],
    [5.84, 2.48, 2.85, 2.25],
    [5.92, 4.62, 4.39, 1.92],
  );
  for (let [k, group] of bins) {
    const obj = new T.InstancedMesh(
      kit.get(k) ?? shapes[k],
      material(k),
      group.length,
    );
    obj.name = k;
    obj.castShadow = !["glass", "light", "pearl"].includes(k);
    obj.receiveShadow = k !== "light";
    group.forEach(({ m, c }, i) => {
      obj.setMatrixAt(i, m);
      obj.setColorAt(i, new T.Color(c));
    });
    world.add(obj);
  }
  return { world, lights, spots };
}
export function character(i: number, color: string) {
  const root = new T.Group();
  function part(name: string, x: number, y: number, z: number, tint = "white") {
    const obj = new T.Mesh(
      kit.get(name),
      new T.MeshStandardMaterial({ vertexColors: true, color: tint }),
    );
    obj.name = name;
    obj.castShadow = true;
    obj.position.set(x, y, z);
    root.add(obj);
    return obj;
  }
  const head = part("Face" + (i % 6), 0, 1.661, 0);
  part("Knit", 0, 1.012, 0, color);
  part("Collar" + (i % 3), 0, 0, 0);
  const limbs = [-1, 1].map((s) => {
    const arm = part("Sleeve", s * 0.303, 1.179, 0, color),
      leg = part("Boot", s * 0.127, 0.669, 0);
    arm.add(part("Hand" + (i % 6), 0, 0, 0));
    return { arm, leg, s };
  });
  root.scale.setScalar(0.915);
  return { root, head, limbs };
}
