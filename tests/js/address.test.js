"use strict";
const assert = require("node:assert/strict");
const { test } = require("node:test");
const address = require("../../src/mathfactory/static/address.js");

test("a route names project, area and statement", () => {
  assert.equal(
    address.format("erdos", "workspace", "main"),
    "#/erdos/workspace/main",
  );
  assert.equal(
    address.format("erdos", "workspace", undefined),
    "#/erdos/workspace",
  );
  // Only the workspace has a selected statement.
  assert.equal(address.format("five", "history", "main"), "#/five/history");
});

test("format and parse are inverse, also for reserved characters", () => {
  for (const statement of [
    "main",
    "a/b",
    "ü lemma",
    "100%",
    "#x?y=1",
    "..",
    " ",
  ]) {
    const hash = address.format("my project", "workspace", statement);
    assert.deepEqual(address.parse(hash), {
      project: "my project",
      area: "workspace",
      statement,
    });
  }
});

test("parse fills defaults and rejects what is not a route", () => {
  assert.deepEqual(address.parse("#/erdos"), {
    project: "erdos",
    area: "workspace",
    statement: "",
  });
  assert.deepEqual(address.parse("#/five/agents"), {
    project: "five",
    area: "agents",
    statement: "",
  });
  for (const hash of [
    "",
    "#",
    "#token",
    "#erdos/workspace",
    "/erdos",
    "#/a/b/%E0%A4%A",
  ])
    assert.equal(address.parse(hash), null);
});

test("the laboratory's pages are no areas; their addresses lead to a stage", () => {
  // The pages Attempts, Computations and checks, and Review desk left with
  // the laboratory (ADR 0029). An address kept from then still arrives.
  for (const old of ["agents", "artifacts", "reviews"]) {
    assert.ok(!address.areas.includes(old), old);
    assert.equal(address.area(old), "workspace");
  }
  assert.deepEqual(address.replaced, {
    next: "results",
    agents: "experiment",
    artifacts: "results",
    reviews: "reviews",
  });
});

test("an unknown area is the workspace", () => {
  for (const id of address.areas) assert.equal(address.area(id), id);
  // Discovery was renamed History; old addresses still arrive there.
  assert.equal(address.area("discovery"), "history");
  for (const id of ["workspace", "", "admin", "constructor", undefined])
    assert.equal(address.area(id), "workspace");
});

test("a launch capability is never a route and a route never a capability", () => {
  assert.equal(address.capability("#s3cret-Token_1"), "s3cret-Token_1");
  for (const hash of [
    "",
    "#",
    "#/",
    "#/erdos/work",
    address.format("p", "work"),
  ])
    assert.equal(address.capability(hash), null);
  // Every route the application writes starts with "#/".
  assert.ok(address.format("", "workspace", "").startsWith("#/"));
  assert.equal(address.parse("#s3cret-Token_1"), null);
});

test("the old places the Workbench took over name their stage", () => {
  assert.deepEqual(address.replaced, {
    next: "results",
    agents: "experiment",
    artifacts: "results",
    reviews: "reviews",
  });
  // A prototype's name is not a place.
  assert.ok(!Object.hasOwn(address.replaced, "constructor"));
});
