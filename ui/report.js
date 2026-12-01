const reportModel = (() => {
  const outcomes = {
    passed: "Passed",
    failed: "Failed",
    skipped: "Skipped",
    error: "Errors",
    other: "Other",
  };

  // Keep in sync with requirements/traceability.csv for standalone raw-report imports.
  const defaultRequirements = [
    ["ADM-001", "tests/test_admin_commands.py", "Admin commands", "Identity and capacity match approved profile; invalid namespace rejected"],
    ["IO-001", "tests/test_io_commands.py", "I/O commands", "Readback matches at first middle and last LBA; compare rejects mismatch"],
    ["LOG-001", "tests/test_smart_logs.py", "SMART & health logs", "Typed fields and configured thresholds; unsupported logs skipped"],
    ["OCP-001", "tests/test_ocp_logs.py", "OCP log pages", "512 bytes; version and GUID match; read counter advances"],
    ["RST-001", "tests/test_controller_reset.py", "Controller reset", "Controller ready within timeout; identify and health accessible"],
    ["REC-001", "tests/test_recovery.py", "Recovery", "Flushed checkpoint matches after QEMU process restart"],
    ["PCI-001", "tests/test_pcie.py", "PCIe inspection", "Approved PCI IDs and NVMe class; lspci evidence saved"],
  ].map(([requirement_id, test_file, description, expected_result]) => ({
    requirement_id, test_file, description, expected_result,
  }));

  const phases = ["setup", "call", "teardown"];

  function seconds(value) {
    return typeof value === "number" && Number.isFinite(value) && value >= 0 ? value : 0;
  }

  function normalizeTest(test) {
    const name = test?.nodeid ?? test?.test;
    const normalized = typeof test?.nodeid !== "string";
    if (typeof name !== "string" || !name.trim()) {
      throw new Error("Every test must have a pytest node ID.");
    }
    const reported = normalized ? test.status : test.outcome;
    const fixtureFailed = ["setup", "teardown"].some(phase => test[phase]?.outcome === "failed");
    const status = fixtureFailed ? "error" : (typeof reported === "string" && reported) || "error";
    const duration = normalized ? seconds(test.duration) :
      phases.reduce((total, phase) => total + seconds(test[phase]?.duration), 0);
    const details = normalized ? test.details :
      phases.map(phase => test[phase]?.longrepr).filter(Boolean).join("\n");
    const [file, ...node] = name.split("::");
    return { name, status, duration, details: String(details ?? "").trim(), file, caseName: node.join("::") || file };
  }

  function outcomeKey(status) {
    return Object.hasOwn(outcomes, status) ? status : "other";
  }

  function countOutcomes(tests) {
    const counts = { passed: 0, failed: 0, skipped: 0, error: 0, other: 0 };
    for (const test of tests) counts[outcomeKey(test.status)]++;
    return counts;
  }

  function moduleName(file) {
    const requirement = defaultRequirements.find(item => item.test_file === file);
    return requirement?.description ?? file.split("/").at(-1).replace(/^test_/, "").replace(/\.py$/, "").replaceAll("_", " ");
  }

  function readReport(raw, { id, name, filename, demo = false, artifacts = [] }) {
    if (!Array.isArray(raw?.tests)) throw new Error("Expected a pytest results.json or framework summary.json with a tests array.");
    const tests = raw.tests.map(normalizeTest);
    const counts = countOutcomes(tests);
    const matrix = Array.isArray(raw.requirements) ? raw.requirements : defaultRequirements;
    const requirements = matrix.map(row => {
      if (typeof row?.requirement_id !== "string" || typeof row.test_file !== "string") {
        throw new Error("A requirement is missing its ID or test file.");
      }
      const matches = tests.filter(test => test.file === row.test_file);
      return {
        ...row,
        counts: countOutcomes(matches),
        collected: matches.length,
        executed: matches.filter(test => test.status !== "skipped").length,
      };
    });
    const grouped = new Map();
    for (const test of tests) {
      if (!grouped.has(test.file)) grouped.set(test.file, []);
      grouped.get(test.file).push(test);
    }
    const files = [...defaultRequirements.map(item => item.test_file), ...grouped.keys()];
    const suites = [...new Set(files)].filter(file => grouped.has(file)).map(file => {
      const cases = grouped.get(file);
      return { file, name: moduleName(file), total: cases.length, counts: countOutcomes(cases) };
    });
    const created = Number.isFinite(raw.created) ? new Date(raw.created * 1000) : null;
    return {
      id, name, filename, demo, artifacts, raw, tests, counts, requirements, suites,
      created: created && Number.isFinite(created.getTime()) ? created : null,
      passRate: tests.length ? counts.passed / tests.length : null,
    };
  }

  return { defaultRequirements, outcomes, outcomeKey, readReport };
})();
if (typeof module !== "undefined") module.exports = reportModel;
