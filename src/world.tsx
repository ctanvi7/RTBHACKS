import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { Html, OrbitControls } from "@react-three/drei";
import * as T from "three";
import { build, character, loadKit, floor } from "./lodge";
import { seats, route, lengthOf, along } from "./routes";
import { useState, use } from "react";
const assets = loadKit().then(
  () => true,
  () => false,
);
import { useMemo, useRef, useEffect, Component, type ReactNode } from "react";
const computers = [
  [-1.5, 1.32, 2],
  [6, -3.13, 5],
] as const;
export const rooms = ["Brain", "Plan", "Court", "Founder", "Team", "Vault"];
const coords = [
  [-6, -3],
  [0, -3],
  [6, -3],
  [-6, 3],
  [0, 3],
  [6, 3],
];
function destination(p: Props, i: number) {
  return p.meeting ? route(i).at(-1)! : seats[i];
}
function aim(p: Props) {
  const [x, z] =
    p.focus < 0
      ? [0, 0]
      : p.focus < 6
        ? coords[p.focus]
        : destination(p, p.focus - 6);
  return [x, z];
}
type Props = {
  reset: number;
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
  const { root, head, limbs } = useMemo(
    () => character(i, p.colors[i]),
    [i, p.colors[i]],
  );
  useEffect(
    () => () =>
      root.traverse((child) => {
        if (child instanceof T.Mesh) child.material.dispose();
      }),
    [root],
  );
  const path = route(i),
    total = lengthOf(path);
  const position = useRef(0),
    angle = useRef(0.38),
    blend = useRef(0),
    typing = useRef(0);
  const [hover, highlight] = useState(false),
    active = p.active.includes(i);
  useFrame(({ clock }, delta) => {
    const dt = Math.min(delta, 0.075),
      t = clock.elapsedTime + i * 1.47;
    const old = position.current,
      goal = p.meeting ? total : 0;
    position.current =
      old + Math.sign(goal - old) * Math.min(Math.abs(goal - old), dt * 2.46);
    const [x, z] = along(path, position.current),
      [u, v] = along(path, old);
    const walking = old !== position.current;
    const facing = walking
      ? Math.atan2(x - u, z - v)
      : p.meeting && i < 6
        ? z < -3
          ? 0
          : Math.PI
        : active
          ? Math.PI - 0.28
          : 0.36 + Math.sin(i * 2) * 0.44;
    angle.current +=
      Math.atan2(
        Math.sin(facing - angle.current),
        Math.cos(facing - angle.current),
      ) *
      (1 - Math.exp(-dt * 11));
    root.rotation.y = angle.current;
    blend.current = T.MathUtils.damp(blend.current, walking ? 1 : 0, 13, dt);
    typing.current = T.MathUtils.damp(
      typing.current,
      active && !walking ? 1 : 0,
      10,
      dt,
    );
    const walk = blend.current,
      work = typing.current,
      stride = Math.sin(t * 10.3) * walk;
    root.position.set(
      x,
      floor +
        0.049 * Math.abs(stride) +
        (p.paused ? 0 : 0.012 * Math.sin(t * 2.2)),
      z,
    );
    head.rotation.y = p.paused ? 0 : 0.156 * Math.sin(t * 1.07) * (1 - walk);
    head.rotation.x = 0.13 * work + (p.paused ? 0 : 0.048 * Math.cos(t * 2.3));
    for (const { arm, leg, s } of limbs) {
      leg.rotation.x = s * stride * 0.62;
      arm.rotation.x =
        -s * stride * 0.54 - work * (1.27 + 0.14 * s * Math.sin(t * 13));
      arm.rotation.z = s * (0.085 + 0.081 * work);
    }
  });
  return (
    <group
      onPointerOver={(e) => {
        e.stopPropagation();
        highlight(true);
      }}
      onPointerOut={() => highlight(false)}
      onClick={(e) => {
        if (e.delta < 5) {
          e.stopPropagation();
          p.select(6 + i);
        }
      }}
    >
      <primitive object={root}>
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.03, 0]}>
          <ringGeometry args={[0.44, 0.493, 36]} />
          <meshBasicMaterial
            color={hover || p.focus === 6 + i ? "#ffdf90" : "#233c32"}
            transparent
            opacity={hover || p.focus === 6 + i ? 0.96 : 0.14}
          />
        </mesh>
        {!p.landing && (hover || active || p.focus === i + 6) && (
          <Html center zIndexRange={[5, 1]} position={[0, 2.65, 0]}>
            <button className="marker person" onClick={() => p.select(i + 6)}>
              {p.labels[i]}
            </button>
          </Html>
        )}
      </primitive>
    </group>
  );
}
function Contacts({ spots }: { spots: number[][] }) {
  const map = useMemo(() => {
    const data = new Uint8Array(64 * 64 * 4);
    for (let i = 0; i < 4096; i++) {
      const falloff = Math.max(
        0,
        1 - Math.hypot((i % 64) - 32, (i >> 6) - 32) / 32,
      );
      data.set([31, 15, 28, Math.round(156 * falloff * falloff)], i * 4);
    }
    const tex = new T.DataTexture(data, 64, 64);
    tex.magFilter = T.LinearFilter;
    tex.needsUpdate = true;
    return tex;
  }, []);
  useEffect(() => () => map.dispose(), [map]);
  return (
    <>
      {spots.map(([x, z, w, d], i) => (
        <mesh key={i} position={[x, 0.17, z]} rotation={[-Math.PI / 2, 0, 0]}>
          <planeGeometry args={[w * 1.6, d * 1.6]} />
          <meshBasicMaterial transparent depthWrite={false} map={map} />
        </mesh>
      ))}
    </>
  );
}
function Glow({ lights }: { lights: T.Vector3[] }) {
  const mesh = useMemo(() => {
    const geo = new T.BufferGeometry().setFromPoints(lights);
    const mat = new T.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: T.AdditiveBlending,
      uniforms: { size: { value: 20 } },
      vertexShader:
        "uniform float size;void main(){gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);gl_PointSize=size;}",
      fragmentShader:
        "void main(){float d=length(gl_PointCoord-.5)*2.;gl_FragColor=vec4(1.,.49,.09,.58*pow(max(0.,1.-d),3.));}",
    });
    return new T.Points(geo, mat);
  }, [lights]);
  useFrame(
    ({ camera, gl }) =>
      (mesh.material.uniforms.size.value =
        camera.zoom * gl.getPixelRatio() * 0.97),
  );
  useEffect(
    () => () => {
      mesh.geometry.dispose();
      mesh.material.dispose();
    },
    [mesh],
  );
  return <primitive object={mesh} />;
}
function Stage(p: Props) {
  const {
    world: model,
    lights,
    spots,
  } = useMemo(() => build(p.festive, p.quality), [p.festive, p.quality]);
  useEffect(
    () => () => model.children.forEach((o) => (o as T.InstancedMesh).dispose()),
    [model],
  );
  const [over, hover] = useState(-1);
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
    const [x, z] = aim(p);
    goal.current.set(x, p.focus >= 0 ? 1.1 : 1.05, z);
    if (p.focus >= 0 && size.width > 760)
      goal.current.add(
        new T.Vector3(1, 0, 0)
          .applyQuaternion(camera.quaternion)
          .multiplyScalar(p.focus < 6 ? 1.28 : 0.85),
      );
    changing.current = true;
    if (p.focus < 0 && controls.current)
      camera.position.set(13, 26, 30).add(controls.current.target);
  }, [p.focus, p.reset, p.meeting, p.landing, size.width, size.height]);
  useFrame((_, dt) => {
    if (!p.paused)
      dust.current.position.y = (dust.current.position.y - dt * 0.68 + 9) % 9;
    if (changing.current) {
      let target = controls.current.target,
        shift = goal.current.clone().sub(target),
        k = Math.min(dt * 5, 1);
      let zoom = Math.min(
        size.width /
          (p.focus >= 0 ? (p.focus < 6 ? 14 : 9) : p.landing ? 32 : 35),
        size.height / (p.focus >= 0 ? (p.focus < 6 ? 10 : 7) : 25),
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
      <hemisphereLight args={["#dceaff", "#e9b28c", 1.16]} />
      <directionalLight
        position={[-8, 18, 9]}
        intensity={1.86}
        color="#ffdfae"
        castShadow={p.quality > 0}
        shadow-mapSize-width={p.quality === 2 ? 2048 : 1024}
        shadow-mapSize-height={p.quality === 2 ? 2048 : 1024}
        shadow-normalBias={0.022}
        shadow-radius={3}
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
          intensity={42}
          distance={9}
          color="#ffbd73"
        />
      ))}
      <directionalLight
        position={[5, 7, -11]}
        color="#a9cdff"
        intensity={0.77}
      />
      <primitive object={model} />
      {!p.landing &&
        computers.map(([x, z, role]) => (
          <mesh
            key={role}
            position={[x, 1.2, z]}
            onClick={(e) => {
              if (e.delta < 5) {
                e.stopPropagation();
                p.select(role + 6);
              }
            }}
          >
            <boxGeometry args={[2.1, 1.6, 1.2]} />
            <meshBasicMaterial transparent opacity={0} depthWrite={false} />
          </mesh>
        ))}
      <Contacts spots={spots} />
      {p.quality > 0 && <Glow lights={lights} />}
      {coords.map(([x, z], i) => (
        <group key={i} position={[x, 0.1, z]}>
          <mesh
            position={[0, 0.081, 0]}
            onPointerOver={() => hover(i)}
            onPointerOut={() => hover(-1)}
            onClick={(e) => {
              if (e.delta < 5) {
                e.stopPropagation();
                p.select(i);
              }
            }}
          >
            <boxGeometry args={[5.9, 0.01, 5.9]} />
            <meshBasicMaterial
              color="#ffdf85"
              transparent
              opacity={over === i && !p.landing ? 0.105 : 0}
              depthWrite={false}
            />
          </mesh>
          {!p.landing && p.focus < 0 && (
            <Html
              center
              zIndexRange={[4, 1]}
              position={[0, 0.35, i === 4 ? -2.24 : 2.14]}
            >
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
      <Html
        center
        zIndexRange={[2, 1]}
        position={[0, 0.76, 6.44]}
        style={{ pointerEvents: "none" }}
      >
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
  if (!use(assets))
    return (
      <div className="model-error">
        The 3D pack could not load.{" "}
        <button onClick={() => location.reload()}>Retry</button>
      </div>
    );
  if (!supported) return <Software {...p} />;
  return (
    <Boundary p={p}>
      <Canvas
        orthographic
        shadows={p.quality > 0}
        dpr={[1, [1, 1.4, 2][p.quality]]}
        camera={{ position: [13, 26, 30], zoom: 24, near: 0.1, far: 140 }}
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
  const {
    world: model,
    lights,
    spots,
  } = useMemo(() => build(p.festive, p.quality), [p.festive, p.quality]);
  const yaw = useRef(0.412),
    magnify = useRef(1);
  const distances = useRef<number[]>([]);
  const last = useRef<{ x: number; z: number; k: number } | null>(null);
  useEffect(() => {
    yaw.current = 0.412;
    magnify.current = 1;
  }, [p.reset]);
  useEffect(() => {
    const canvas = el.current!,
      ctx = canvas.getContext("2d", { willReadFrequently: true })!;
    const actors: T.Mesh[] = [];
    const people = p.team.map((i) => {
      const [x, z] = destination(p, i);
      const { root, head, limbs } = character(i, p.colors[i]);
      const path = route(i),
        total = lengthOf(path);
      distances.current[i] ??= 0;
      root.position.set(x, floor, z);
      root.rotation.y =
        p.meeting && i < 6
          ? z < -3
            ? 0
            : Math.PI
          : p.active.includes(i)
            ? Math.PI - 0.28
            : 0.37 + Math.sin(i * 2) * 0.42;
      if (p.active.includes(i))
        limbs.forEach(({ arm }) => (arm.rotation.x = -1.23));
      root.updateMatrixWorld(true);
      root.traverse((child) => {
        if (child instanceof T.Mesh) actors.push(child);
      });
      return { x, z, i, root, limbs, head, path, total, walk: 0, work: 0 };
    });
    const targets: { x: number; y: number; id: number }[] = [];
    let frame = 0,
      animate = 0,
      previous = performance.now(),
      dragging = false;
    const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    let projected = 0;
    const badges: { x: number; y: number; id: number }[] = [];

    function paint() {
      cancelAnimationFrame(animate);
      targets.length = 0;
      const ratio = dragging
        ? 0.69
        : Math.min(
            [0.9, 1.25, 1.65][p.quality],
            2000 / canvas.clientWidth,
            1470 / canvas.clientHeight,
          );
      const w = (canvas.width = Math.round(canvas.clientWidth * ratio)),
        h = (canvas.height = Math.round(canvas.clientHeight * ratio));
      if (!w || !h) return;
      const zoom =
        Math.min(
          w / (p.focus >= 0 ? (p.focus < 6 ? 14 : 9) : p.landing ? 32 : 35),
          h / (p.focus >= 0 ? (p.focus < 6 ? 10 : 7) : 25),
        ) * magnify.current;
      projected = zoom;
      const [cx, cz] = aim(p);
      const prev = last.current;
      last.current = { x: cx, z: cz, k: zoom };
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
        26,
        cz + 30 * Math.cos(yaw.current),
      );
      cam.lookAt(cx, p.focus >= 0 ? 1.1 : 1.05, cz);
      cam.updateMatrixWorld();
      const view = new T.Matrix4()
        .makeScale(zoom, -zoom, 1)
        .multiply(cam.matrixWorldInverse);
      view.elements[12] +=
        w * (p.focus >= 0 && canvas.clientWidth > 760 ? 0.411 : 0.5);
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
      const base = new T.Color(),
        tint = new T.Color();
      function raster(objects: T.Object3D[]) {
        for (const child of objects) {
          const obj = child as T.InstancedMesh,
            geo = obj.geometry,
            idx = geo.index?.array,
            pos = geo.attributes.position;
          for (let j = 0; j < (obj.count ?? 1); j++) {
            if (obj.isInstancedMesh) {
              obj.getMatrixAt(j, mat);
              obj.getColorAt(j, color);
            } else {
              mat.copy(obj.matrixWorld);
              color.copy((obj.material as T.MeshBasicMaterial).color);
            }

            const outdoors =
              ["Alpine"].includes(obj.name) ||
              Math.abs(mat.elements[12]) > 9.3 ||
              Math.abs(mat.elements[14]) > 6.44 ||
              mat.elements[13] < -0.2;
            mat.premultiply(view);
            // Reject offscreen instances before projecting their triangles.
            if (!geo.boundingSphere) geo.computeBoundingSphere();
            const bounds = geo.boundingSphere!;
            const radius = bounds.radius * mat.getMaxScaleOnAxis();
            a.copy(bounds.center).applyMatrix4(mat);
            if (
              a.x + radius < 0 ||
              a.y + radius < 0 ||
              a.x - radius > w ||
              a.y - radius > h
            )
              continue;

            base.copy(color);
            color.convertLinearToSRGB();
            const rgb = geo.attributes.color;
            for (let q = 0; q < (idx?.length || pos.count); q += 3) {
              a.fromBufferAttribute(pos, idx?.[q] ?? q).applyMatrix4(mat);
              b.fromBufferAttribute(pos, idx?.[q + 1] ?? q + 1).applyMatrix4(
                mat,
              );
              c.fromBufferAttribute(pos, idx?.[q + 2] ?? q + 2).applyMatrix4(
                mat,
              );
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
              if (rgb)
                color
                  .copy(base)
                  .multiply(tint.fromBufferAttribute(rgb, idx?.[q] ?? q))
                  .convertLinearToSRGB();
              const sun = Math.max(0, normal.dot(light)),
                lit = obj.name === "light";
              const l = lit ? 1.36 : (outdoors ? 0.63 : 0.645) + sun * 0.435;
              const col =
                0xff000000 |
                shade(color.r * (outdoors ? 206 : 265) * l) |
                (shade(color.g * (outdoors ? 234 : 249) * l) << 8) |
                (shade(color.b * (outdoors ? 265 : 235) * l) << 16);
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
                    if (obj.name === "glass") {
                      const b = k * 4;
                      img.data[b] = img.data[b] * 0.73 + 41;
                      img.data[b + 1] = img.data[b + 1] * 0.73 + 58;
                      img.data[b + 2] = img.data[b + 2] * 0.73 + 65;
                      continue;
                    }
                    depth[k] = z;
                    out[k] = col;
                  }
                }
              }
            }
          }
        }
      }
      raster([
        ...model.children.filter((o) => o.name !== "glass"),
        ...model.children.filter((o) => o.name === "glass"),
      ]);
      // Screen-space contact shading
      const r = Math.max(2, Math.floor(zoom * 0.1));
      const offsets = [
        r,
        -r,
        r * w,
        -r * w,
        2 * r,
        -2 * r,
        2 * r * w,
        -2 * r * w,
      ];
      for (let k = w * r; k < out.length - w * r; k++)
        if (out[k]) {
          let occlusion = 0;
          for (const offset of offsets)
            if (depth[k + offset] - depth[k] > 0.38) occlusion++;
          if (occlusion)
            for (let n = 0; n < 3; n++)
              img.data[k * 4 + n] *= 1 - occlusion * 0.042;
        }
      // Ground contact and pools of lamplight, evaluated only on floor pixels.
      const inv = view.clone().invert().elements;
      const masks = new Uint8Array(512 * 384);
      for (const [x, z, dx, dz] of spots) {
        const u = 256 + x * 26,
          v = 192 + z * 26;
        for (let j = Math.floor(v - dz * 21); j < v + dz * 21; j++)
          for (let i = Math.floor(u - dx * 21); i < u + dx * 21; i++) {
            const f = Math.max(
              0,
              1 - Math.hypot((u - i) / dx, (v - j) / dz) / 21,
            );
            masks[j * 512 + i] = Math.min(
              158,
              masks[j * 512 + i] + 174 * f * f,
            );
          }
      }
      for (let j = 0; j < h; j++)
        for (let i = 0; i < w; i++) {
          const k = j * w + i,
            d = depth[k];
          if (!Number.isFinite(d)) continue;
          const y = i * inv[1] + j * inv[5] + d * inv[9] + inv[13];
          if (y < 0.149 || y > 0.171) continue;
          const x = i * inv[0] + j * inv[4] + d * inv[8] + inv[12],
            z = i * inv[2] + j * inv[6] + d * inv[10] + inv[14];
          const f =
            1 -
            (masks[Math.floor(z * 26 + 192) * 512 + Math.floor(x * 26 + 256)] ||
              0) /
              255;
          img.data[k * 4] *= f;
          img.data[k * 4 + 1] *= f;
          img.data[k * 4 + 2] *= f;
        }
      ctx.putImageData(img, 0, 0);
      const point = (x: number, y: number, z: number) =>
        new T.Vector3(x, y, z).applyMatrix4(view);
      if (p.quality > 0) {
        ctx.globalCompositeOperation = "lighter";
        for (const light of lights) {
          const v = light.clone().applyMatrix4(view);
          if (
            v.x < 0 ||
            v.y < 0 ||
            v.x >= w ||
            v.y >= h ||
            depth[Math.floor(v.y) * w + Math.floor(v.x)] > v.z + 0.19
          )
            continue;
          let r = 0.39 * zoom;
          const grad = ctx.createRadialGradient(v.x, v.y, 0, v.x, v.y, r);
          grad.addColorStop(0, "#ffac3980");
          grad.addColorStop(0.29, "#ff8b1f24");
          grad.addColorStop(1, "#ff902000");
          ctx.fillStyle = grad;
          ctx.fillRect(v.x - r, v.y - r, 2 * r, 2 * r);
        }
        ctx.globalCompositeOperation = "source-over";
      }
      if (
        prev &&
        (prev.x !== cx || prev.z !== cz) &&
        !matchMedia("(prefers-reduced-motion: reduce)").matches
      ) {
        const old = point(prev.x, 1, prev.z),
          scale = prev.k / zoom;
        const dx = ((w / 2 - old.x) * scale) / ratio,
          dy = ((h / 2 - old.y) * scale) / ratio;
        canvas.animate(
          [
            {
              transform:
                "translate(" + dx + "px," + dy + "px) scale(" + scale + ")",
            },
            { transform: "none" },
          ],
          { duration: 440, easing: "cubic-bezier(.2,.8,.3,1)" },
        );
      }
      function label(x: number, y: number, z: number, s: string, size: number) {
        const pos = point(x, y, z);
        ctx.textAlign = "center";
        ctx.font = "600 " + size + "px DM Sans,sans-serif";
        let width = ctx.measureText(s).width + 18;
        ctx.fillStyle = "#0c242def";
        ctx.beginPath();
        ctx.roundRect(pos.x - width / 2, pos.y - size, width, size * 1.55, 16);
        ctx.fill();
        ctx.fillStyle = "#ffdf9d";
        ctx.fillText(s, pos.x, pos.y + size * 0.1);
      }
      // Keep the opaque room and its depth buffer for animated foreground passes.
      const still = ctx.getImageData(0, 0, w, h),
        staticDepth = depth.slice();
      function pose(now: number) {
        const dt = Math.min(0.16, (now - previous) * 0.001);
        previous = now;
        targets.length = 0;
        badges.length = 0;
        depth.set(staticDepth);
        img.data.set(still.data);
        let moving = false;
        for (const person of people) {
          const { root, head, limbs, i, path, total } = person;
          const dest = p.meeting ? total : 0,
            old = distances.current[i],
            t = now * 0.001 + i;
          const distance = reduced
            ? dest
            : old +
              Math.sign(dest - old) * Math.min(dt * 2.46, Math.abs(dest - old));
          distances.current[i] = distance;
          const [x, z] = along(path, distance),
            [u, v] = along(path, old);
          person.x = x;
          person.z = z;
          const walking = old !== distance,
            active = p.active.includes(i);
          const facing = walking
            ? Math.atan2(x - u, z - v)
            : p.meeting && i < 6
              ? z < -3
                ? 0
                : Math.PI
              : active
                ? Math.PI - 0.28
                : 0.37 + Math.sin(i * 2) * 0.42;
          const diff = facing - root.rotation.y;
          root.rotation.y +=
            Math.atan2(Math.sin(diff), Math.cos(diff)) *
            (1 - Math.exp(-dt * 11));
          person.walk = T.MathUtils.damp(person.walk, walking ? 1 : 0, 13, dt);
          person.work = T.MathUtils.damp(
            person.work,
            active && !walking ? 1 : 0,
            10,
            dt,
          );
          const stride = person.walk * Math.sin(t * 10),
            work = person.work;
          moving ||=
            walking ||
            person.walk > 0.015 ||
            Math.abs(work - Number(active)) > 0.015;
          root.position.set(x, floor + 0.05 * Math.abs(stride), z);
          head.rotation.y =
            p.paused || reduced ? 0 : 0.156 * Math.sin(t * 1.27);
          head.rotation.x = 0.11 * work;
          for (const { arm, leg, s } of limbs) {
            leg.rotation.x = s * stride * 0.62;
            arm.rotation.x =
              -s * stride * 0.54 -
              work *
                (1.27 +
                  (p.paused || reduced ? 0 : 0.14 * s * Math.sin(t * 12)));
            arm.rotation.z = s * (0.085 + 0.081 * work);
          }
          root.updateMatrixWorld(true);
          const pt = point(x, 0.17, z);
          for (
            let j = Math.max(0, Math.floor(pt.y - zoom * 0.32));
            j < Math.min(h, pt.y + zoom * 0.32);
            j++
          )
            for (
              let k = Math.max(0, Math.floor(pt.x - zoom * 0.52));
              k < Math.min(w, pt.x + zoom * 0.52);
              k++
            ) {
              const idx = j * w + k,
                f =
                  1 -
                  0.45 *
                    Math.max(
                      0,
                      1 -
                        Math.hypot((pt.x - k) * 1.94, (pt.y - j) * 3.11) / zoom,
                    );
              if (Math.abs(depth[idx] - pt.z) < 0.39)
                for (let channel = 0; channel < 3; channel++)
                  img.data[idx * 4 + channel] *= f;
            }
        }
        raster(actors);
        ctx.putImageData(img, 0, 0);
        label(0, 0.74, 6.25, "TinyCorp", Math.max(13, zoom * 0.46));
        if (!p.landing) {
          coords.forEach(([x, z], i) => {
            targets.push({ ...point(x, 0.3, z), id: i });
            if (p.focus < 0) {
              const markerZ = z + (i === 4 ? -2.24 : 2.14);
              badges.push({ ...point(x, 0.37, markerZ), id: i });
              label(x, 0.37, markerZ, rooms[i], ratio * 11.5);
            }
          });
          computers.forEach(([x, z, role]) =>
            targets.unshift({ ...point(x, 1.2, z), id: role + 6 }),
          );
          people.forEach(({ x, z, i }) => {
            targets.unshift({ ...point(x, 1.5, z), id: i + 6 });
            if (p.active.includes(i) || p.focus === i + 6)
              label(x, 2.65, z, "●  " + p.labels[i], ratio * 13);
          });
        }
        if (
          !dragging &&
          !reduced &&
          (moving || (!p.paused && p.quality > 0 && p.active.length > 0))
        ) {
          const interval = moving ? 70 : 115;
          function tick(ms: number) {
            if (ms - previous >= interval) pose(ms);
            else animate = requestAnimationFrame(tick);
          }
          animate = requestAnimationFrame(tick);
        }
      }
      pose(performance.now());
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
      if (
        canvas.hasPointerCapture(e.pointerId) &&
        Math.abs(start - e.clientX) > 4
      ) {
        dragging = true;
        yaw.current = base + (start - e.clientX) * 0.007;
        draw();
      }
    };
    canvas.onpointercancel = () => {
      dragging = false;
      draw();
    };
    canvas.onpointerup = (e) => {
      if (dragging) {
        dragging = false;
        draw();
      }
      if (Math.abs(start - e.clientX) > 5 || p.landing) return;
      const rect = canvas.getBoundingClientRect(),
        x = ((e.clientX - rect.x) * canvas.width) / rect.width,
        y = ((e.clientY - rect.y) * canvas.height) / rect.height;
      const dist = (t: (typeof targets)[number]) =>
        Math.hypot(t.x - x, t.y - y);
      const hit =
        badges.find(
          (t) => dist(t) < (31 * canvas.width) / canvas.clientWidth,
        ) ||
        targets.find((t) => t.id >= 6 && dist(t) < projected * 0.73) ||
        targets
          .filter((t) => t.id < 6)
          .sort((a, b) => dist(a) - dist(b))
          .find((t) => dist(t) < 4.1 * projected);
      if (hit) p.select(hit.id);
    };
    const hint = canvas.nextElementSibling as HTMLElement;
    hint.hidden = true;
    canvas.onmouseleave = () => (hint.hidden = true);
    canvas.onmousemove = (e) => {
      if (p.landing) return;
      const t = targets.find(
        (v) =>
          v.id >= 6 &&
          Math.hypot(
            v.x - (e.offsetX * canvas.width) / canvas.clientWidth,
            v.y - (e.offsetY * canvas.height) / canvas.clientHeight,
          ) <
            projected * 0.73,
      );
      canvas.style.cursor = t ? "pointer" : "grab";
      hint.hidden = !t;
      if (t) {
        hint.textContent = "●  " + p.labels[t.id - 6];
        hint.style.left = e.offsetX + "px";
        hint.style.top = e.offsetY - 49 + "px";
      }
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
      cancelAnimationFrame(animate);
      actors.forEach((m) => (m.material as T.Material).dispose());
      cancelAnimationFrame(frame);
    };
  }, [
    model,
    lights,
    spots,
    p.reset,
    p.quality,
    p.paused,
    p.focus,
    p.landing,
    p.meeting,
    p.team,
    p.colors,
    p.active.join(),
    p.labels.join(),
  ]);
  return (
    <>
      <canvas
        ref={el}
        style={{
          width: "100%",
          height: "100%",
          touchAction: "none",
          cursor: "grab",
        }}
      />
      <span hidden className="hover-name" />
    </>
  );
}
