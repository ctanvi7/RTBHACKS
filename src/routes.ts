export type Point = [number, number];
export const seats: Point[] = [
  [-5.6, 3.8],
  [-5.65, -2],
  [-1.38, 2.68],
  [1.38, 2.68],
  [1.42, 5.1],
  [5.8, -2],
  [4.2, 2],
  [7.75, 2],
  [-7.5, 1.25],
  [-4.2, 1.15],
  [4.1, -1.45],
  [7.8, -1.55],
  [-7.8, -1.5],
];
// Keep doorways on the central cross aisle clear. Workstation paths follow
// side aisles and return along the same polyline if approval changes mid-walk.
export const paths: Point[][] = [
  [
    [-5.6, 3.8],
    [-4.05, 3.8],
    [-4.05, 0.86],
    [-6.06, 0.86],
    [-6.06, -0.64],
    [-1.28, -0.64],
    [-1.28, -1.2],
  ],
  [
    [-5.65, -2],
    [-5.65, -0.64],
    [-2.39, -0.64],
    [-2.39, -4.83],
    [-1.28, -4.83],
  ],
  [
    [-1.38, 2.68],
    [0, 2.68],
    [0, -1.2],
  ],
  [
    [1.38, 2.68],
    [0, 2.68],
    [0, 0],
    [1.28, 0],
    [1.28, -1.2],
  ],
  [
    [1.42, 5.1],
    [0, 5.1],
    [0, 0],
    [2.39, 0],
    [2.39, -4.83],
    [0, -4.83],
  ],
  [
    [5.8, -2],
    [5.8, -0.64],
    [2.39, -0.64],
    [2.39, -4.83],
    [1.28, -4.83],
  ],
];
export function route(i: number) {
  return paths[i] ?? [seats[i]];
}
export function lengthOf(path: Point[]) {
  return path
    .slice(1)
    .reduce(
      (n, [x, z], i) => n + Math.hypot(x - path[i][0], z - path[i][1]),
      0,
    );
}
export function along(path: Point[], distance: number): Point {
  for (let i = 1; i < path.length; i++) {
    const [x, z] = path[i - 1],
      dx = path[i][0] - x,
      dz = path[i][1] - z,
      d = Math.hypot(dx, dz);
    if (distance <= d)
      return [x + (dx * distance) / d, z + (dz * distance) / d];
    distance -= d;
  }
  return path.at(-1)!;
}
