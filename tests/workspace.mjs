import test from "node:test";
import assert from "node:assert/strict";
import {blank,entry,replay,hiring,demoReady,designChoice,demoImpact} from "../src/mission.ts";
test("replay scrubs across revision boundaries without altering the record",()=>{
 const log=[entry(3,"brand v1"),{...entry(-1,"revision"),kind:"revision",invalidated:[3]}, {...entry(-1,"working"),role:3,action:"ack"},entry(3,"brand v2")];
 const original=JSON.stringify(log);
 assert.deepEqual(replay(log,1).done,[3]);assert.deepEqual(replay(log,2).done,[]);
 assert.deepEqual(replay(log,3).active,[3]);assert.equal(replay(log).rows[0].info,"brand v2");
 assert.equal(JSON.stringify(log),original);
});
test("demo scheduling holds only design and exposes the financial capability gap",()=>{
 const job={...blank,log:[entry(0,"schedule"),entry(1,"research")],decision:designChoice};
 assert.deepEqual(demoReady(job),[4]);assert.deepEqual(demoReady({...job,decision:null}),[3,4]);
 assert.deepEqual(demoImpact(job,200,25500),[4,5]);
 assert.equal(hiring([0,1,2,3,5],job)[0].role,4);
});
