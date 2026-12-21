import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { analyze } from "../src/intelligence.ts";
import { deps, steps, blank } from "../src/mission.ts";

const fixtures = JSON.parse(readFileSync(new URL("./preflight-fixtures.json", import.meta.url), "utf8"));
for (const fixture of fixtures) test("Python / TypeScript parity: " + fixture.name, async () => {
  const {checked_at, ...actual} = await analyze(fixture.brief, fixture.plan);
  assert.ok(checked_at);
  assert.deepEqual(actual, fixture.expected);
});
test("demo evaluates its actual scheduler dependency contract", async () => {
  const plan = {summary:"Demo workflow",tasks:deps.map((needs,role)=>({role,needs,objective:steps[role]}))};
  const brief = {...blank,team:[0,1,2,3,4,5],category:"event",mode:"demo"};
  assert.equal((await analyze(brief,plan,deps)).status,"ready");
  assert.equal((await analyze({...brief,budget:5000},plan,deps)).status,"review");
  assert.equal((await analyze({...brief,team:[0,1,2,3,5]},plan,deps)).status,"blocked");
});
