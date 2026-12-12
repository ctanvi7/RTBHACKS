import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { Html, OrbitControls } from "@react-three/drei";
import * as T from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import { useMemo, useRef, useEffect, Component, type ReactNode } from "react";
export const rooms = ["Brain", "Plan", "Court", "Founder", "Team", "Vault"];
const coords = [
  [-6, -3],
  [0, -3],
  [6, -3],
  [-6, 3],
  [0, 3],
  [6, 3],
];
const seats = [
  [-6, 3.8],
  [-6, -2.1],
  [-1.35, 2.3],
  [1.35, 2.3],
  [0, 4.6],
  [6, -2.1],
  [5, 3.8],
  [7, 3.8],
  [-7, 1.5],
  [-4.6, 1.4],
  [4.5, -1.3],
  [7.7, -1.4],
  [-7.7, -1.5],
];
const wood = "#a3542c",
  oak = "#e8a568",
  pine = "#195348",
  ink = "#203138",
  snow = "#e8f7ff",
  gold = "#ffbc47",
  red = "#d9463c";
function build(festive: boolean) {
  const g = new T.Group(),
    shapes = [
      new T.BoxGeometry(),
      new T.SphereGeometry(0.5, 12, 8),
      new T.ConeGeometry(0.5, 1, 10),
      new RoundedBoxGeometry(1, 1, 1, 2, 0.12),
      new T.CylinderGeometry(0.5, 0.5, 1, 14),
    ];
  const bins: Record<string, { m: T.Matrix4; c: string }[]> = {};
  let seed = 29;
  const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  function put(
    k: number,
    x: number,
    y: number,
    z: number,
    w: number,
    h: number,
    d: number,
    c: string,
    a = 0,
    lit = false,
  ) {
    const t = new T.Object3D();
    t.position.set(x, y, z);
    t.rotation.y = a;
    t.scale.set(w, h, d);
    t.updateMatrix();
    (bins[k + (lit ? 5 : 0)] ??= []).push({ m: t.matrix, c });
  }
  const box = (
    x: number,
    y: number,
    z: number,
    w: number,
    h: number,
    d: number,
    c: string,
  ) => put(0, x, y, z, w, h, d, c);
  const ball = (
    x: number,
    y: number,
    z: number,
    r: number,
    c: string,
    l = false,
  ) => put(1, x, y, z, r, r, r, c, 0, l);
  function tree(x: number, z: number, h: number, decor = false) {
    put(4, x, 0.28, z, 0.33, 0.8, 0.33, wood);
    for (let i = 0; i < 3; i++) {
      let y = h * (0.34 + i * 0.22),
        r = h * (0.58 - i * 0.105);
      put(2, x, y, z, r, h * 0.48, r, i === 1 ? "#236859" : pine);
      if (!decor)
        put(2, x, y + h * 0.055, z, r * 0.87, h * 0.41, r * 0.87, snow);
      if (decor || (festive && z < 0))
        for (let j = 0; j < 10; j++) {
          let a = j * 0.628 + i;
          ball(
            x + Math.sin(a) * r * 0.404,
            y - h * 0.146,
            z + Math.cos(a) * r * 0.404,
            0.12,
            j % 3 ? "#ffdc7b" : red,
            j % 3 !== 0,
          );
        }
    }
    if (decor) ball(x, h, z, 0.32, gold, true);
  }
  put(3, 0, -1.23, 0, 24, 1.6, 17, "#38586a");
  put(3, 0, -0.53, 0, 24.2, 0.67, 17.2, snow);
  for (let i = 0; i < 12; i++) tree(-10.7 + i * 1.94, -7.25, 2 + rand() * 3);
  for (let s of [-1, 1])
    for (let i = 0; i < 6; i++)
      tree(s * 10.5, -5 + i * 2.34, 2 + rand() * (i < 4 ? 2.3 : 1));
  for (let i = 0; i < 55; i++)
    put(1, rand() * 22 - 11, -0.19, 6.4 + rand() * 1.5, 0.7, 0.32, 0.55, snow);
  box(0, -0.14, 0, 18.6, 0.45, 12.5, wood);
  for (let i = 0; i < 32; i++)
    box(
      0,
      0.09,
      -5.81 + i * 0.375,
      18.12,
      0.08,
      0.365,
      ["#e2a064", "#efa969", "#eaaa71"][i % 3],
    );
  function chair(x: number, z: number, c = pine) {
    put(4, x, 0.38, z, 0.19, 0.55, 0.19, ink);
    put(3, x, 0.61, z, 0.85, 0.23, 0.79, c);
    put(3, x, 1, z + 0.34, 0.85, 0.88, 0.19, c);
    put(4, x, 0.17, z, 0.72, 0.08, 0.72, ink);
  }
  function desk(x: number, z: number, w = 2.25) {
    for (let s of [-1, 1])
      box(x + s * (w / 2 - 0.18), 0.55, z, 0.22, 0.89, 0.92, wood);
    put(3, x, 1, z, w, 0.15, 1.12, oak);
    box(x, 1.39, z - 0.22, 0.11, 0.69, 0.12, ink);
    put(3, x, 1.68, z - 0.23, 1.1, 0.74, 0.12, ink);
    put(0, x, 1.68, z - 0.16, 0.99, 0.61, 0.02, "#82c6c3", 0, true);
    for (let i = 0; i < 3; i++)
      box(
        x - 0.1,
        1.84 - i * 0.14,
        z - 0.14,
        0.59 - i * 0.09,
        0.046,
        0.01,
        snow,
      );
    box(x, 1.1, z + 0.26, 0.75, 0.055, 0.26, ink);
    put(4, x + 0.79, 1.21, z + 0.21, 0.21, 0.3, 0.21, red);
    box(x - 0.86, 1.43, z, 0.05, 0.75, 0.05, ink);
    put(2, x - 0.86, 1.86, z, 0.51, 0.46, 0.51, gold, 0, true);
  }
  for (let x = -8; x <= 8; x += 2) {
    box(x, 1.68, -6, 2, 3.16, 0.2, "#38637a");
    for (let s of [-1, 1])
      box(x + s * 0.93, 1.7, -5.86, 0.13, 3.24, 0.27, wood);
    box(x, 1.8, -5.86, 2, 0.12, 0.26, oak);
    box(x, 0.52, -5.8, 2, 0.8, 0.37, wood);
  }
  box(0, 3.34, -6, 18.5, 0.26, 0.5, snow);
  for (let i = 0; i <= 50; i++)
    ball(
      i * 0.36 - 9,
      3.12 - 0.28 * Math.abs(Math.sin(i * 0.31)),
      -5.55,
      0.145,
      i % 4 ? "#fff3ae" : "#ff7653",
      true,
    );
  for (let s of [-1, 1]) {
    box(s * 9, 1.25, -2, 0.28, 2.35, 8, wood);
    box(s * 9, 2.45, -2, 0.44, 0.15, 8.25, oak);
    for (let z of [-5, -3, -1, 1]) {
      box(s * 8.84, 1.48, z, 0.08, 1.44, 1.7, "#47768a");
      box(s * 8.76, 1.48, z, 0.09, 1.46, 0.09, oak);
    }
    for (let z of [-4, 4.45]) {
      box(s * 3, 0.59, z, 0.18, 0.97, 3.4, wood);
      box(s * 3, 1.1, z, 0.23, 0.1, 3.5, oak);
    }
    box(s * 6.95, 0.53, 0, 4.2, 0.82, 0.2, wood);
    for (let x of [3.1, 8.9]) {
      box(s * x, 0.88, 6, 0.36, 1.6, 0.36, wood);
      ball(s * x, 1.84, 6, 0.38, "#fff2ac", true);
    }
    box(s * 6, 0.42, 6, 5.8, 0.61, 0.22, wood);
  }
  for (let [i, [x, z]] of coords.entries()) {
    put(
      3,
      x,
      0.156,
      z,
      4.97,
      0.044,
      4.65,
      [pine, "#9b433b", "#486769", "#a34c4c", "#49736b", "#b65534"][i],
    );
    put(3, x, 0.182, z, 4.71, 0.014, 4.4, "#efc986");
    put(
      3,
      x,
      0.195,
      z,
      4.63,
      0.018,
      4.32,
      [pine, "#9b433b", "#486769", "#a34c4c", "#49736b", "#b65534"][i],
    );
    put(4, x - 2.22, 0.49, z - 1.7, 0.55, 0.65, 0.55, "#e6cca8");
    for (let j = 0; j < 6; j++)
      put(
        1,
        x - 2.22 + rand() * 0.5 - 0.25,
        1 + rand() * 0.53,
        z - 1.7 + rand() * 0.44,
        0.35,
        0.78,
        0.4,
        j % 2 ? pine : "#6bad58",
      );
  }
  for (let x of [-6, 6]) {
    desk(x, -3);
    chair(x, -1.76);
    if (x > 0) desk(x, -4.77, 3.3);
  }
  for (let i = 0; i < 4; i++) {
    box(-6, 0.48 + i * 0.69, -5.35, 4, 0.12, 0.54, wood);
    for (let j = 0; j < 15; j++)
      box(
        -7.8 + j * 0.255,
        0.82 + i * 0.69,
        -5.35,
        0.21,
        0.44 + rand() * 0.15,
        0.39,
        [red, pine, oak, snow][j % 4],
      );
  }
  desk(-6, 2.95, 3.65);
  chair(-6, 4.25);
  for (let x of [-1.35, 1.35]) {
    desk(x, 1.42);
    chair(x, 2.7);
  }
  desk(0, 3.76);
  chair(0, 5.1);
  put(3, 0, 0.92, -3, 3.53, 0.21, 1.55, oak);
  for (let s of [-1, 1]) {
    for (let x of [-1.15, 0, 1.15]) chair(x, -3 + s * 1.26, "#34494b");
    chair(2.2 * s, -3);
    box(0.92 * s, 1.05, -3, 0.56, 0.05, 0.41, snow);
    box(s, 0.54, -3, 0.32, 0.78, 1, wood);
  }
  box(0, 1.99, -5.49, 3.6, 1.97, 0.2, ink);
  box(0, 2, -5.37, 3.35, 1.72, 0.06, pine);
  tree(6.1, 1.83, 3.92, true);
  put(3, -7.99, 0.56, 3.8, 1.12, 0.79, 2.85, "#e6ab68");
  put(3, -8.44, 1, 3.8, 0.32, 1.12, 2.91, "#efb67f");
  for (let i = 0; i < 10; i++) {
    let x = 4.3 + rand() * 3.9,
      z = 4.22 + rand() * 1.32,
      h = 0.51 + rand() * 0.57;
    box(x, 0.21 + h / 2, z, 0.74, h, 0.71, [pine, red, oak][i % 3]);
    box(x, 0.21 + h / 2, z, 0.14, h + 0.03, 0.73, gold);
    box(x, 0.22 + h / 2, z, 0.76, h + 0.02, 0.12, gold);
  }
  for (let i = 0; i < 4; i++)
    box(0, -0.11, 6.4 + i * 0.54, 3, 0.35 - i * 0.055, 0.51, oak);
  for (let s of [-1, 1]) {
    box(s * 2, 0.98, 6.07, 0.22, 1.94, 0.24, wood);
    ball(s * 2, 2, 6, 0.32, gold, true);
  }
  box(0, 0.69, 6.12, 3.91, 0.76, 0.18, pine);
  for (let [key, items] of Object.entries(bins)) {
    let k = +key;
    let mesh = new T.InstancedMesh(
      shapes[k % 5],
      k >= 5 ? new T.MeshBasicMaterial() : new T.MeshStandardMaterial(),
      items.length,
    );
    items.forEach(({ m, c }, i) => {
      mesh.setMatrixAt(i, m);
      mesh.setColorAt(i, new T.Color(c));
    });
    mesh.castShadow = k < 5;
    mesh.receiveShadow = true;
    g.add(mesh);
  }
  return g;
}
type Props = {
  landing: boolean;
  focus: number;
  team: number[];
  active: number[];
  select: (i: number) => void;
  paused: boolean;
  quality: number;
  festive: boolean;
  labels: string[];
  colors: string[];
  meeting: boolean;
};
function Person({ i, p }: { i: number; p: Props }) {
  const ref = useRef<T.Group>(null!),
    arms = useRef<T.Group>(null!),
    legs = useRef<T.Group>(null!);
  const busy = p.active.includes(i),
    [x, z] = seats[i];
  const skin = ["#edac7f", "#c77c50", "#9c5837", "#ffd2ac"][i % 4],
    hair = ["#5e3424", "#352520", "#262331", "#a64d27"][i % 4];
  const part = (pos: number[], scale: number[], color: string) => (
    <mesh
      position={pos as T.Vector3Tuple}
      scale={scale as T.Vector3Tuple}
      castShadow
    >
      <sphereGeometry args={[0.5, 16, 12]} />
      <meshStandardMaterial color={color} />
    </mesh>
  );
  useFrame(({ clock }, dt) => {
    let obj = ref.current,
      t = clock.elapsedTime * 5 + i;
    let meet = p.meeting && i < 6,
      tx = meet ? ((i % 3) - 1) * 1.17 : x,
      tz = meet ? (i < 3 ? -1.25 : -4.2) : z;
    const moving = Math.hypot(tx - obj.position.x, tz - obj.position.z) > 0.04;
    let a = obj.position;
    const move = (n: number, end: number) =>
      n + Math.sign(end - n) * Math.min(Math.abs(n - end), dt * 3);
    if (moving) {
      if (
        Math.abs(tx - a.x) > 0.01 &&
        Math.abs(a.z) > 0.08 &&
        Math.abs(a.x - x) < 0.01 &&
        meet
      ) {
        a.z = move(a.z, 0);
      } else if (Math.abs(tx - a.x) > 0.01) a.x = move(a.x, tx);
      else a.z = move(a.z, tz);
    }
    obj.rotation.y = busy ? Math.PI : 0.39;
    arms.current.rotation.x = busy ? -0.9 + Math.sin(t * 2) * 0.18 : 0;
    legs.current.rotation.x = moving ? Math.sin(t * 2) * 0.58 : 0;
    a.y =
      0.23 +
      (moving
        ? 0.09 * Math.abs(Math.sin(t * 2))
        : p.paused
          ? 0
          : 0.025 * Math.sin(t));
  });
  return (
    <group
      ref={ref}
      position={[x, 0.24, z]}
      onClick={(e) => {
        e.stopPropagation();
        p.select(i + 6);
      }}
    >
      <group ref={legs}>
        {[-1, 1].map((s) => (
          <group key={s}>
            {part([s * 0.16, 0.28, 0], [0.26, 0.57, 0.34], ink)}
          </group>
        ))}
      </group>
      {part([0, 0.77, 0], [0.7, 0.85, 0.54], p.colors[i])}
      <group ref={arms} position={[0, 0.96, 0]}>
        {[-1, 1].map((s) => (
          <group key={s}>
            {part([s * 0.38, -0.19, 0], [0.23, 0.56, 0.28], p.colors[i])}
            {part([s * 0.38, -0.47, 0], [0.225, 0.24, 0.24], skin)}
          </group>
        ))}
      </group>
      {part([0, 1.48, 0], [0.96, 0.96, 0.91], skin)}
      {part([0, 1.69, -0.1], [1.03, 0.74, 0.93], hair)}
      {part([-0.26, 1.8, 0.25], [0.58, 0.34, 0.4], hair)}
      {[-1, 1].map((s) => (
        <group key={s}>
          {part([s * 0.185, 1.46, 0.416], [0.085, 0.14, 0.06], ink)}
          {part([s * 0.29, 1.36, 0.35], [0.14, 0.065, 0.045], "#df7863")}
        </group>
      ))}
      {i % 3 === 0 && part([0.23, 2, -0.18], [0.45, 0.45, 0.45], hair)}
      {i % 3 === 2 &&
        [-1, 1].map((s) => (
          <group key={s}>
            {part([s * 0.48, 1.55, 0], [0.21, 0.42, 0.38], ink)}
          </group>
        ))}
      {!p.landing && (busy || p.focus === i + 6) && (
        <Html center position={[0, 2.7, 0]}>
          <button className="marker" onClick={() => p.select(i + 6)}>
            {p.labels[i]}
          </button>
        </Html>
      )}
    </group>
  );
}
function Stage(p: Props) {
  const model = useMemo(() => build(p.festive), [p.festive]);
  const controls = useRef<any>(null),
    { camera, size } = useThree();
  const dust = useRef<T.Points>(null!);
  const flakes = useMemo(
    () => Float32Array.from({ length: 1800 }, () => Math.random() * 36 - 18),
    [],
  );
  const goal = useRef(new T.Vector3()),
    changing = useRef(true);
  useEffect(() => {
    let [x, z] =
      p.focus < 0 ? [0, 0] : p.focus < 6 ? coords[p.focus] : seats[p.focus - 6];
    goal.current.set(x, 0.45, z);
    changing.current = true;
    if (p.focus < 0)
      camera.position.set(12, 21, 29).add(controls.current.target);
  }, [p.focus, p.landing, size.width, size.height]);
  useFrame((_, dt) => {
    if (!p.paused)
      dust.current.position.y = (dust.current.position.y - dt * 0.68 + 9) % 9;
    if (changing.current) {
      let target = controls.current.target,
        shift = goal.current.clone().sub(target),
        k = Math.min(dt * 5, 1);
      let zoom = Math.min(
        size.width / (p.focus >= 0 ? 11 : p.landing ? 29 : 34),
        size.height / (p.focus >= 0 ? 10 : 24),
      );
      if (p.landing && size.width > 760) zoom *= 1.01;
      if (shift.length() < 0.01 && Math.abs(camera.zoom - zoom) < 0.1)
        changing.current = false;
      shift.multiplyScalar(k);
      camera.position.add(shift);
      target.add(shift);
      camera.zoom += (zoom - camera.zoom) * k;
      camera.updateProjectionMatrix();
      controls.current.update();
    }
  });
  return (
    <>
      <hemisphereLight args={["#fff3df", "#eed3dc", 1.55]} />
      <directionalLight
        position={[-8, 18, 9]}
        intensity={2.15}
        color="#ffdfae"
        castShadow={p.quality > 0}
        shadow-mapSize={[1024, 1024]}
        shadow-camera-left={-15}
        shadow-camera-right={15}
        shadow-camera-top={15}
        shadow-camera-bottom={-15}
        shadow-bias={-0.0006}
      />
      {[-6, 0, 6].map((x) => (
        <pointLight
          key={x}
          position={[x, 4, 0]}
          intensity={24}
          distance={9}
          color="#ffb353"
        />
      ))}
      <primitive object={model} />
      {coords.map(([x, z], i) => (
        <group key={i} position={[x, 0.1, z]}>
          <mesh
            position={[0, 0.02, 0]}
            onClick={(e) => {
              if (e.delta < 5) {
                e.stopPropagation();
                p.select(i);
              }
            }}
          >
            <boxGeometry args={[5.9, 0.12, 5.9]} />
            <meshBasicMaterial transparent opacity={0} depthWrite={false} />
          </mesh>
          {!p.landing && p.focus < 0 && (
            <Html center position={[0, 0.25, 1.94]}>
              <button className="marker" onClick={() => p.select(i)}>
                {rooms[i]}
              </button>
            </Html>
          )}
        </group>
      ))}
      {p.team.map((i) => (
        <Person key={i} i={i} p={p} />
      ))}
      <Html center position={[0, 0.74, 6.28]} style={{ pointerEvents: "none" }}>
        <strong className="sign">TinyCorp</strong>
      </Html>
      <points ref={dust} visible={p.festive && p.quality > 0}>
        <bufferGeometry>
          <bufferAttribute attach="attributes-position" args={[flakes, 3]} />
        </bufferGeometry>
        <pointsMaterial size={0.075} color="white" transparent opacity={0.76} />
      </points>
      <OrbitControls
        ref={controls}
        makeDefault
        onStart={() => (changing.current = false)}
        minZoom={6}
        maxZoom={155}
        maxPolarAngle={1.36}
        minPolarAngle={0.25}
        enableDamping
      />
    </>
  );
}
class Boundary extends Component<
  { children: ReactNode; p: Props },
  { error: boolean }
> {
  state = { error: false };
  static getDerivedStateFromError() {
    return { error: true };
  }
  render() {
    return this.state.error ? (
      <Software {...this.props.p} />
    ) : (
      this.props.children
    );
  }
}
const supported = !!document.createElement("canvas").getContext("webgl2");
export default function World(p: Props) {
  if (!supported) return <Software {...p} />;
  return (
    <Boundary p={p}>
      <Canvas
        orthographic
        shadows={p.quality > 0}
        dpr={[1, [1, 1.4, 2][p.quality]]}
        camera={{ position: [12, 21, 29], zoom: 24, near: 0.1, far: 140 }}
      >
        <Stage {...p} />
      </Canvas>
    </Boundary>
  );
}
// Software path for browsers with disabled WebGL. Rasterize the actual scene
// with an orthographic projection and a depth buffer, only when the view changes.
function Software(p: Props) {
  const el = useRef<HTMLCanvasElement>(null!);
  const scene = useMemo(() => build(p.festive), [p.festive]);
  const yaw = useRef(0.41),
    magnify = useRef(1);
  useEffect(() => {
    const canvas = el.current!,
      ctx = canvas.getContext("2d")!;
    const model = scene.clone();
    function orb(
      x: number,
      y: number,
      z: number,
      w: number,
      h: number,
      d: number,
      c: string,
    ) {
      const obj = new T.Mesh(
        new T.SphereGeometry(0.5, 14, 10),
        new T.MeshBasicMaterial({ color: c }),
      );
      obj.scale.set(w, h, d);
      obj.position.set(x, y, z);
      obj.updateMatrix();
      model.add(obj);
    }
    const people = p.team.map((i) => {
      const [x, z] =
        p.meeting && i < 6
          ? [((i % 3) - 1) * 1.17, i < 3 ? -1.24 : -4.1]
          : seats[i];
      const skin = ["#ffbc91", "#ce8963", "#ae6744", "#ffdabb"][i % 4],
        hair = ["#6e3727", "#322423", "#272333", "#9d4d2d"][i % 4];
      orb(x, 1, z, 0.7, 0.98, 0.6, p.colors[i]);
      orb(x, 1.72, z, 1, 1, 0.96, skin);
      orb(x, 1.96, z - 0.1, 1.07, 0.71, 1, hair);
      if (i % 3 === 0) orb(x + 0.27, 2.22, z - 0.17, 0.5, 0.5, 0.5, hair);
      for (let s of [-1, 1]) {
        orb(x + s * 0.16, 0.51, z, 0.29, 0.61, 0.34, ink);
        orb(x + s * 0.385, 0.98, z, 0.23, 0.59, 0.24, p.colors[i]);
        orb(x + s * 0.18, 1.72, z + 0.44, 0.1, 0.16, 0.09, ink);
        orb(x + s * 0.28, 1.59, z + 0.37, 0.14, 0.08, 0.09, "#df7662");
      }
      return { x, z, i };
    });
    const targets: { x: number; y: number; id: number }[] = [];
    let frame = 0;
    function paint() {
      targets.length = 0;
      const w = (canvas.width = Math.round(canvas.clientWidth * 1.45)),
        h = (canvas.height = Math.round(canvas.clientHeight * 1.45));
      if (!w || !h) return;
      const zoom =
        Math.min(w / (p.landing ? 29 : 34), h / 24) *
        (p.focus >= 0 ? 2.3 : 1) *
        magnify.current;
      const [cx, cz] =
        p.focus < 0
          ? [0, 0]
          : p.focus < 6
            ? coords[p.focus]
            : seats[p.focus - 6];
      const cam = new T.OrthographicCamera(
        -w / 2 / zoom,
        w / 2 / zoom,
        h / 2 / zoom,
        -h / 2 / zoom,
        0.1,
        120,
      );
      cam.position.set(
        cx + 30 * Math.sin(yaw.current),
        24,
        cz + 30 * Math.cos(yaw.current),
      );
      cam.lookAt(cx, 0.75, cz);
      cam.updateMatrixWorld();
      const view = new T.Matrix4()
        .makeScale(zoom, -zoom, 1)
        .multiply(cam.matrixWorldInverse);
      view.elements[12] += w / 2;
      view.elements[13] += h / 2;
      const img = ctx.createImageData(w, h),
        out = new Uint32Array(img.data.buffer),
        depth = new Float32Array(w * h).fill(-Infinity);
      const a = new T.Vector3(),
        b = new T.Vector3(),
        c = new T.Vector3(),
        u = new T.Vector3(),
        v = new T.Vector3(),
        light = new T.Vector3(-0.45, -0.4, 0.8).normalize();
      const mat = new T.Matrix4(),
        color = new T.Color();
      function shade(n: number) {
        return Math.min(255, Math.round(n));
      }
      for (const child of model.children) {
        const obj = child as T.InstancedMesh,
          geo = obj.geometry,
          idx = geo.index?.array,
          pos = geo.attributes.position;
        for (let j = 0; j < (obj.count ?? 1); j++) {
          if (obj.isInstancedMesh) {
            obj.getMatrixAt(j, mat);
            obj.getColorAt(j, color);
          } else {
            mat.copy(obj.matrix);
            color.copy((obj.material as T.MeshBasicMaterial).color);
          }
          mat.premultiply(view);
          color.convertLinearToSRGB();
          for (let q = 0; q < (idx?.length || pos.count); q += 3) {
            a.fromBufferAttribute(pos, idx?.[q] ?? q).applyMatrix4(mat);
            b.fromBufferAttribute(pos, idx?.[q + 1] ?? q + 1).applyMatrix4(mat);
            c.fromBufferAttribute(pos, idx?.[q + 2] ?? q + 2).applyMatrix4(mat);
            const dx = b.x - a.x,
              dy = b.y - a.y,
              ex = c.x - a.x,
              ey = c.y - a.y,
              det = dx * ey - ex * dy;
            if (det >= -0.0001) continue;
            const normal = u
              .subVectors(c, a)
              .cross(v.subVectors(b, a))
              .normalize();
            const sun = Math.max(0, normal.dot(light)),
              lit =
                (obj.material as T.MeshBasicMaterial).isMeshBasicMaterial &&
                obj.isInstancedMesh;
            const l = lit ? 1.24 : 0.69 + sun * 0.42;
            const col =
              0xff000000 |
              shade(color.r * 266 * l) |
              (shade(color.g * 253 * l) << 8) |
              (shade(color.b * 244 * l) << 16);
            const x0 = Math.max(0, Math.ceil(Math.min(a.x, b.x, c.x))),
              x1 = Math.min(w - 1, Math.max(a.x, b.x, c.x)),
              y1 = Math.min(h - 1, Math.max(a.y, b.y, c.y));
            for (
              let y = Math.max(0, Math.ceil(Math.min(a.y, b.y, c.y)));
              y <= y1;
              y++
            ) {
              for (let x = x0; x <= x1; x++) {
                const s = ((x - a.x) * ey - (y - a.y) * ex) / det,
                  t = (dx * (y - a.y) - dy * (x - a.x)) / det;
                if (s < 0 || t < 0 || s + t > 1) continue;
                let z = a.z + s * (b.z - a.z) + t * (c.z - a.z),
                  k = y * w + x;
                if (z > depth[k]) {
                  depth[k] = z;
                  out[k] = col;
                }
              }
            }
          }
        }
      }
      // Screen-space contact shading
      const r = Math.max(2, Math.floor(zoom * 0.13));
      for (let k = w * r; k < out.length - w * r; k++)
        if (out[k]) {
          let occlusion = 0;
          for (const offset of [
            r,
            -r,
            r * w,
            -r * w,
            2 * r,
            -2 * r,
            2 * r * w,
            -2 * r * w,
          ])
            if (depth[k + offset] - depth[k] > 0.38) occlusion++;
          if (occlusion)
            for (let n = 0; n < 3; n++)
              img.data[k * 4 + n] *= 1 - occlusion * 0.063;
        }
      ctx.putImageData(img, 0, 0);
      const point = (x: number, y: number, z: number) =>
        new T.Vector3(x, y, z).applyMatrix4(view);
      function label(x: number, y: number, z: number, s: string, size: number) {
        const pos = point(x, y, z);
        ctx.textAlign = "center";
        ctx.font = "bold " + size + "px sans-serif";
        let width = ctx.measureText(s).width + 18;
        ctx.fillStyle = "#10332cef";
        ctx.beginPath();
        ctx.roundRect(pos.x - width / 2, pos.y - size, width, size * 1.55, 8);
        ctx.fill();
        ctx.fillStyle = "#ffdf9d";
        ctx.fillText(s, pos.x, pos.y + size * 0.1);
      }
      label(0, 0.74, 6.25, "TinyCorp", Math.max(13, zoom * 0.46));
      if (!p.landing) {
        coords.forEach(([x, z], i) => {
          targets.push({ ...point(x, 0.3, z), id: i });
          if (p.focus < 0) label(x, 0.32, z + 1.98, rooms[i], 16);
        });
        people.forEach(({ x, z, i }) => {
          targets.unshift({ ...point(x, 1.5, z), id: i + 6 });
          if (p.active.includes(i) || p.focus === i + 6)
            label(x, 2.7, z, p.labels[i], 17);
        });
      }
    }
    function draw() {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(paint);
    }
    const observer = new ResizeObserver(draw);
    observer.observe(canvas);
    let start = 0,
      base = 0;
    canvas.onpointerdown = (e) => {
      start = e.clientX;
      base = yaw.current;
      canvas.setPointerCapture(e.pointerId);
    };
    canvas.onpointermove = (e) => {
      if (canvas.hasPointerCapture(e.pointerId)) {
        yaw.current = base + (start - e.clientX) * 0.007;
        draw();
      }
    };
    canvas.onpointerup = (e) => {
      if (Math.abs(start - e.clientX) > 5) return;
      const rect = canvas.getBoundingClientRect(),
        x = ((e.clientX - rect.x) * canvas.width) / rect.width,
        y = ((e.clientY - rect.y) * canvas.height) / rect.height;
      const dist = (t: (typeof targets)[number]) =>
        Math.hypot(t.x - x, t.y - y);
      const hit =
        targets.find((t) => t.id >= 6 && dist(t) < canvas.width * 0.028) ||
        targets.filter((t) => t.id < 6).sort((a, b) => dist(a) - dist(b))[0];
      if (hit) p.select(hit.id);
    };
    canvas.onwheel = (e) => {
      e.preventDefault();
      magnify.current = T.MathUtils.clamp(
        magnify.current * Math.exp(-e.deltaY * 0.001),
        0.55,
        3,
      );
      draw();
    };
    return () => {
      observer.disconnect();
      cancelAnimationFrame(frame);
    };
  }, [
    scene,
    p.focus,
    p.landing,
    p.meeting,
    p.team,
    p.colors,
    p.active.join(),
    p.labels.join(),
  ]);
  return (
    <canvas
      ref={el}
      style={{
        width: "100%",
        height: "100%",
        touchAction: "none",
        cursor: "grab",
      }}
    />
  );
}
