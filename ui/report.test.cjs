const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { test } = require("node:test");
const { defaultRequirements, readReport } = require("./report.js");

const options = { id: "sample", name: "Sample", filename: "results.json" };
const file = "tests/test_admin_commands.py";

test("normalizes pytest phase timing and treats fixture failures as errors", () => {
  const run = readReport({ tests: [
    { nodeid: file + "::test_identity", outcome: "passed",
      setup: { duration: 1 }, call: { duration: 2 },
      teardown: { duration: 3, outcome: "failed", longrepr: "Fixture cleanup failed" } },
    { nodeid: file + "::test_namespace", outcome: "skipped" },
    { nodeid: file + "::test_features", outcome: "passed" },
  ] }, options);

  assert.equal(run.tests[0].duration, 6);
  assert.equal(run.tests[0].details, "Fixture cleanup failed");
  assert.equal(run.counts.error, 1);
  assert.equal(run.counts.passed, 1);
  assert.equal(run.passRate, 1 / 3);
  assert.equal(run.requirements[0].collected, 3);
  assert.equal(run.requirements[0].executed, 2);
  assert.equal(run.requirements[0].counts.passed, 1);
  assert.equal(run.requirements[1].executed, 0);
});

test("uses supplied summary requirements and keeps unrecognized outcomes visible", () => {
  const run = readReport({
    tests: [{ test: file + "::test_identity", status: "xfailed", duration: 0.23, details: "Expected failure" }],
    requirements: [{ requirement_id: "CUSTOM", test_file: file, collected: 17, executed: 17 }],
  }, options);

  assert.equal(run.tests[0].duration, 0.23);
  assert.equal(run.counts.other, 1);
  assert.equal(run.requirements[0].requirement_id, "CUSTOM");
  assert.equal(run.requirements[0].collected, 1);
});

test("accepts empty runs and rejects unrelated or malformed JSON", () => {
  assert.equal(readReport({ tests: [] }, options).passRate, null);
  assert.throws(() => readReport({ data: [] }, options), /expected a pytest/i);
  assert.throws(() => readReport({ tests: [{ duration: 1 }] }, options), /node ID/i);
});

test("standalone requirement mappings match the framework matrix", () => {
  const [header, ...rows] = readFileSync(join(__dirname, "../requirements/traceability.csv"), "utf8").trim().split(/\r?\n/);
  const keys = header.split(",");
  const canonical = rows.map(line => Object.fromEntries(line.split(",").map((value, index) => [keys[index], value])));
  for (const key of ["requirement_id", "test_file", "expected_result"]) {
    assert.deepEqual(defaultRequirements.map(row => row[key]), canonical.map(row => row[key]));
  }
});
