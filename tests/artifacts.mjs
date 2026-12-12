import { test } from "node:test";
import assert from "node:assert/strict";
import { blank, entry, fixture } from "../src/mission.ts";
import { deliver, website } from "../src/files.ts";
import { unzipSync, strFromU8 } from "fflate";
import * as xlsx from "xlsx";
test("valid zipped DOCX, XLSX, SVG and escaped registration page", async () => {
  const log = [];
  for (const id of [0, 1, 3, 4, 2, 5])
    log.push(entry(id, fixture(blank, id, log)));
  const job = { ...blank, log };
  let blob;
  global.document = {
    createElement() {
      return { click() {} };
    },
  };
  URL.createObjectURL = (b) => {
    blob = b;
    return "blob:dummy";
  };
  const timer = global.setTimeout;
  global.setTimeout = (fn, ms, ...args) =>
    timer(fn, ms === 30000 ? 1 : ms, ...args);
  try {
    await deliver(job, "bundle.zip");
  } finally {
    global.setTimeout = timer;
  }
  const files = unzipSync(new Uint8Array(await blob.arrayBuffer()));
  assert.match(
    strFromU8(unzipSync(files["report.docx"])["word/document.xml"]),
    /Christmas for a Cause/,
  );
  assert.equal(xlsx.read(files["budget.xlsx"]).Sheets.Budget.B8.v, 25000);
  assert.match(strFromU8(files["brand.svg"]), /200 GUESTS/);
  assert.match(strFromU8(files["index.html"]), /Volunteer briefing/);
  assert.doesNotMatch(
    website({ ...job, title: "<script>bad()</script>" }),
    /<script>/,
  );
});
