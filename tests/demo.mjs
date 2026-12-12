import { test } from "node:test";
import assert from "node:assert/strict";
import { blank, fixture, ready, entry, costs } from "../src/mission.ts";
test("fundraiser runs in dependency order with parallel design and finance", () => {
  const log = [];
  for (const expected of [[0], [1], [3, 4], [2], [5], []]) {
    const batch = ready(log.map((e) => e.id));
    assert.deepEqual(batch, expected);
    for (const id of batch) log.push(entry(id, fixture(blank, id, log)));
  }
  assert.match(log[4].info, /Christmas for a Cause/);
  assert.match(log[5].info, /Passed/);
  assert.throws(() => fixture({ ...blank, budget: 300 }, 5, log));
  assert.throws(() => fixture(blank, 5, []));
});
test("all integer rupee totals reconcile", () => {
  for (let budget = 1; budget <= 25001; budget += 7)
    assert.equal(
      costs({ ...blank, budget }).reduce((n, c) => n + c.total, 0),
      budget,
    );
});
