#!/usr/bin/env node
/**
 * Non-destructive GLB compression pipeline for REE-AuNPoM-Hex showcase.
 *
 * Applies KHR_mesh_quantization + EXT_meshopt_compression via @gltf-transform
 * and meshoptimizer WITHOUT simplify/weld/flatten so POINTS (mode 0), LINES
 * (mode 1), TRIANGLES (mode 4), COLOR_0, KHR_materials_unlit, and
 * KHR_materials_emissive_strength are preserved verbatim.
 *
 * Outputs 19 canonical compressed .glb files under docs/assets/models/ and
 * writes docs/data/models_manifest.json.
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { quantize, meshopt } from '@gltf-transform/functions';
import { MeshoptEncoder } from 'meshoptimizer';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const SHOWCASE_ROOT = path.resolve(__dirname, '..');
const WP_ROOT = path.resolve(SHOWCASE_ROOT, '..', '..');

const OUT_NEARFIELD = path.join(SHOWCASE_ROOT, 'docs', 'assets', 'models', 'nearfield-3d');
const OUT_LANDSCAPES = path.join(SHOWCASE_ROOT, 'docs', 'assets', 'models', 'landscapes-3d');
const MANIFEST_PATH = path.join(SHOWCASE_ROOT, 'docs', 'data', 'models_manifest.json');

const MAX_FILE_MB = 95.0; // Safety margin below GitHub's 100 MB hard limit

const NEARFIELD_BASINS = ['01', '10', '11', '12m', '12p', '13m', '13p', '22', '23', '24', '25'];
const LANDSCAPE_METRICS = ['Abs', 'E4_max', 'EE_V', 'EE_S'];
const LANDSCAPE_FRAMES = ['static', 'comoving'];

function parseGlbHeader(filePath) {
  const buf = fs.readFileSync(filePath);
  const magic = buf.readUInt32LE(0);
  const version = buf.readUInt32LE(4);
  const length = buf.readUInt32LE(8);
  const chunkLen = buf.readUInt32LE(12);
  const chunkType = buf.readUInt32LE(16);
  if (magic !== 0x46546c67 || chunkType !== 0x4e4f534a) {
    throw new Error(`Invalid GLB header in ${filePath}`);
  }
  const json = JSON.parse(buf.subarray(20, 20 + chunkLen).toString('utf8'));
  const modes = new Set();
  const attrs = new Set();
  for (const mesh of json.meshes || []) {
    for (const prim of mesh.primitives || []) {
      modes.add(prim.mode === undefined ? 4 : prim.mode);
      for (const k of Object.keys(prim.attributes || {})) attrs.add(k);
    }
  }
  return {
    version,
    bytes: length,
    modes: [...modes].sort((a, b) => a - b),
    attrs: [...attrs].sort(),
    extensionsUsed: [...(json.extensionsUsed || [])].sort(),
  };
}

function buildJobs() {
  const jobs = [];
  for (const id of NEARFIELD_BASINS) {
    const file = `nearfield-3d-${id}.glb`;
    jobs.push({
      id: `nearfield-3d-${id}`,
      group: 'nearfield',
      basinSlug: id,
      input: path.join(WP_ROOT, 'Deliverables', 'Visualizations', 'nearfield-3d', 'out', file),
      output: path.join(OUT_NEARFIELD, file),
      relWebPath: `assets/models/nearfield-3d/${file}`,
    });
  }
  for (const metric of LANDSCAPE_METRICS) {
    for (const frame of LANDSCAPE_FRAMES) {
      const file = `${metric}_${frame}_iso_points.glb`;
      jobs.push({
        id: `${metric}_${frame}`,
        group: 'landscape',
        metric,
        frame,
        input: path.join(WP_ROOT, 'Deliverables', 'Visualizations', 'metric-landscapes-3d', 'out', file),
        output: path.join(OUT_LANDSCAPES, file),
        relWebPath: `assets/models/landscapes-3d/${file}`,
      });
    }
  }
  return jobs;
}

async function compressOne(io, job, level = 'high') {
  if (!fs.existsSync(job.input)) {
    throw new Error(`Missing input GLB: ${job.input}`);
  }
  const srcHeader = parseGlbHeader(job.input);
  const srcBytes = fs.statSync(job.input).size;

  const doc = await io.read(job.input);

  // Quantize + Meshopt compress WITHOUT simplify/weld/flatten so POINTS/LINES/TRIANGLES stay intact.
  await doc.transform(
    quantize({
      quantizePosition: 14,
      quantizeNormal: 10,
      quantizeTexcoord: 12,
      quantizeColor: 8,
    }),
    meshopt({ encoder: MeshoptEncoder, level }),
  );

  fs.mkdirSync(path.dirname(job.output), { recursive: true });
  await io.write(job.output, doc);

  const dstBytes = fs.statSync(job.output).size;
  const dstHeader = parseGlbHeader(job.output);

  // Integrity verification: primitive modes and core attributes must be preserved
  const srcModesStr = JSON.stringify(srcHeader.modes);
  const dstModesStr = JSON.stringify(dstHeader.modes);
  if (srcModesStr !== dstModesStr) {
    throw new Error(`Mode mismatch on ${job.id}: src=${srcModesStr} vs dst=${dstModesStr}`);
  }
  for (const requiredAttr of ['POSITION', 'COLOR_0']) {
    if (srcHeader.attrs.includes(requiredAttr) && !dstHeader.attrs.includes(requiredAttr)) {
      throw new Error(`Attribute ${requiredAttr} dropped on ${job.id}`);
    }
  }
  if (!dstHeader.extensionsUsed.includes('EXT_meshopt_compression')) {
    throw new Error(`EXT_meshopt_compression missing on ${job.id}`);
  }

  const dstMb = dstBytes / (1024 * 1024);
  const srcMb = srcBytes / (1024 * 1024);
  const savedPct = (1 - dstBytes / srcBytes) * 100;

  return {
    id: job.id,
    group: job.group,
    ...(job.basinSlug ? { basinSlug: job.basinSlug } : {}),
    ...(job.metric ? { metric: job.metric, frame: job.frame } : {}),
    file: job.relWebPath,
    srcBytes,
    dstBytes,
    srcMb: Number(srcMb.toFixed(2)),
    dstMb: Number(dstMb.toFixed(2)),
    savedPct: Number(savedPct.toFixed(1)),
    modes: dstHeader.modes,
    attrs: dstHeader.attrs,
    extensionsUsed: dstHeader.extensionsUsed,
    level,
  };
}

async function main() {
  const args = process.argv.slice(2);
  const levelArgIdx = args.indexOf('--level');
  const level = levelArgIdx !== -1 && args[levelArgIdx + 1] ? args[levelArgIdx + 1] : 'high';

  await MeshoptEncoder.ready;
  const io = new NodeIO()
    .registerExtensions(ALL_EXTENSIONS)
    .registerDependencies({ 'meshopt.encoder': MeshoptEncoder });

  const jobs = buildJobs();
  const results = [];
  let totalSrc = 0;
  let totalDst = 0;
  const oversized = [];

  console.log(`=== Compressing ${jobs.length} canonical GLB models (quantize + meshopt, level=${level}) ===`);
  console.log(
    `${'Model'.padEnd(26)} ${'Modes'.padEnd(10)} ${'In MB'.padStart(8)} ${'Out MB'.padStart(8)} ${'Saved'.padStart(8)}`,
  );
  console.log('-'.repeat(66));

  for (const job of jobs) {
    const res = await compressOne(io, job, level);
    results.push(res);
    totalSrc += res.srcBytes;
    totalDst += res.dstBytes;
    if (res.dstMb > MAX_FILE_MB) oversized.push(res);
    console.log(
      `${res.id.padEnd(26)} ${JSON.stringify(res.modes).padEnd(10)} ${res.srcMb.toFixed(2).padStart(8)} ${res.dstMb.toFixed(2).padStart(8)} ${(res.savedPct.toFixed(1) + '%').padStart(8)}`,
    );
  }

  console.log('-'.repeat(66));
  const totalSrcMb = totalSrc / (1024 * 1024);
  const totalDstMb = totalDst / (1024 * 1024);
  const totalSaved = (1 - totalDst / totalSrc) * 100;
  console.log(
    `${'TOTAL (19 models)'.padEnd(26)} ${''.padEnd(10)} ${totalSrcMb.toFixed(2).padStart(8)} ${totalDstMb.toFixed(2).padStart(8)} ${(totalSaved.toFixed(1) + '%').padStart(8)}`,
  );

  fs.mkdirSync(path.dirname(MANIFEST_PATH), { recursive: true });
  fs.writeFileSync(
    MANIFEST_PATH,
    JSON.stringify(
      {
        generatedAt: new Date().toISOString(),
        compression: { quantization: { position: 14, normal: 10, texcoord: 12, color: 8 }, meshoptLevel: level },
        totalSrcMb: Number(totalSrcMb.toFixed(2)),
        totalDstMb: Number(totalDstMb.toFixed(2)),
        totalSavedPct: Number(totalSaved.toFixed(1)),
        models: results,
      },
      null,
      2,
    ) + '\n',
    'utf8',
  );
  console.log(`Manifest written to: ${MANIFEST_PATH}`);

  if (oversized.length > 0) {
    console.error(`\nERROR: ${oversized.length} model(s) exceed ${MAX_FILE_MB} MB:`);
    for (const m of oversized) console.error(`  - ${m.id}: ${m.dstMb} MB`);
    process.exit(1);
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
