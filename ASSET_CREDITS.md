# TinyCorp winter workshop

The compressed GLB at public/models/winter.glb.gz contains 32 original mesh assemblies made for this project. The program in art/workshop.mjs constructs the assets from custom profiles, paths, vertex colours, and mesh operations. No third-party character, furniture, texture, music, or game files are included. The generated meshes may be reused and modified in TinyCorp and other projects.

Run `node art/workshop.mjs` after `npm ci` to regenerate the pack. Decompress with gzip to inspect the GLB in Blender. The program uses Three.js and its GLTFExporter, RoundedBoxGeometry and BufferGeometryUtils modules under the MIT license. See licenses/three.txt.

The runtime assembles the kit in src/lodge.ts and animates rigid articulated parts at their local pivots. Both renderers use the same compressed file and waypoint definitions. Architecture, room lighting, rugs, and additional seasonal trim are authored in the scene.

DM Sans and Fraunces are bundled via Fontsource under the SIL Open Font License. See the included license files in licenses/. Lucide React provides the interface icons under its ISC and MIT terms.
