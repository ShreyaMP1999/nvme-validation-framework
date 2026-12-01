(() => {
  const { byId, element } = dashboard;
  const { defaultRequirements, outcomes, readReport } = reportModel;
  const demoCases = [
    ["identify_controller", "identify_namespace", "reject_invalid_namespace", "read_features"],
    ["readback[first]", "readback[middle]", "readback[last]", "compare_mismatch", "flush"],
    ["smart_fields", "firmware_slots", "error_log"],
    ["extended_smart_structure", "read_counter"],
    ["controller_ready_after_reset"],
    ["verify_flushed_checkpoint"],
    ["controller_identity", "inspect_link"],
  ];

  function demoRun(id, name, created, statuses) {
    const tests = defaultRequirements.slice(0, statuses.length).flatMap((requirement, suite) =>
      demoCases[suite].map((name, index) => {
        const outcome = statuses[suite][index] || "passed";
        return {
          nodeid: requirement.test_file + "::test_" + name,
          outcome,
          call: { duration: (suite + index + 1) * 0.073, longrepr: outcome === "failed" ?
            "Example failure: observed read counter did not advance after a read." : "" },
        };
      })
    );
    return readReport({ created: Date.parse(created) / 1000, tests }, {
      id, name, demo: true, filename: id + ".json",
    });
  }

  const runs = [
    demoRun("demo-overview", "Example validation run", "2026-06-04T18:20Z", [
      [], [], [], ["passed", "failed"], ["skipped"], ["skipped"], [],
    ]),
    demoRun("demo-baseline", "Example baseline", "2026-06-03T17:40Z", [
      [], [], [], ["skipped", "skipped"], ["skipped"], ["skipped"], [],
    ]),
    demoRun("demo-admin-io", "Example admin and I/O run", "2026-06-02T15:00Z", [[], []]),
  ];

  const routes = {
    overview: ["Overview", "Validation overview", "Review execution results and requirement coverage for NVMe validation."],
    runs: ["Test runs", "Test runs", "Browse saved reports and investigate individual test outcomes."],
    requirements: ["Requirements", "Requirements", "Review test execution against the framework’s traceability matrix."],
  };
  const knownArtifacts = {
    "controller.json": "NVMe controller",
    "smart.json": "SMART health",
    "pcie.json": "Virtual PCIe",
    "recovery.json": "Reset recovery",
  };
  const select = byId("active-run");
  const search = byId("test-search");
  const filter = byId("test-outcome");
  const filePicker = byId("report-files");
  const folderPicker = byId("report-folder");
  let active = runs[0];
  let nextId = 1;
  let downloadUrl;

  function selectRun(run) {
    const changesReport = active !== run;
    active = run;
    if (changesReport) {
      search.value = "";
      filter.value = "";
      if (location.hash.startsWith("#runs?")) history.replaceState(null, "", "#runs");
    }
    render();
  }

  function render() {
    const options = runs.map(run => {
      const option = element("option", "", run.name);
      option.value = run.id;
      return option;
    });
    select.replaceChildren(...options);
    select.value = active.id;

    const icon = element("span", "notice-icon", "i");
    icon.setAttribute("aria-hidden", "true");
    const notice = element("div");
    notice.append(element("strong", "", active.demo ? "Demo data" : "Imported report"),
      active.demo ? " · Import a results.json or summary.json to review a real run." :
        " · " + active.filename + " is open in this browser.");
    byId("source-notice").replaceChildren(icon, notice);

    dashboard.summary(active);
    dashboard.history(byId("recent-runs"), runs.slice(0, 3), active, run => {
      selectRun(run);
      location.hash = "runs";
    });
    dashboard.history(byId("run-history"), runs, active, selectRun);
    dashboard.tests(active);
    dashboard.coverage(active);
    dashboard.artifacts(active);

    if (downloadUrl) URL.revokeObjectURL(downloadUrl);
    downloadUrl = URL.createObjectURL(new Blob([JSON.stringify(active.raw, null, 2)], { type: "application/json" }));
    byId("download").href = downloadUrl;
    byId("download").download = active.filename;
  }

  function route(focusTitle = false) {
    const [path, query] = location.hash.slice(1).split("?");
    const view = Object.hasOwn(routes, path) ? path : "overview";
    const [breadcrumb, heading, description] = routes[view];
    for (const id of Object.keys(routes)) byId(id).hidden = id !== view;
    for (const link of document.querySelectorAll(".navigation a")) {
      if (link.hash === "#" + view) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    }
    byId("breadcrumb").textContent = breadcrumb;
    byId("page-title").textContent = heading;
    byId("page-description").textContent = description;

    const suite = new URLSearchParams(query).get("module");
    if (view === "runs" && suite) {
      search.value = suite;
      filter.value = "";
      dashboard.tests(active);
    }
    if (focusTitle) {
      window.scrollTo(0, 0);
      byId("page-title").focus({ preventScroll: true });
    }
  }

  function reportGroups(files, folder) {
    if (!folder) return files.map(file => ({ name: file.name, candidates: [file], artifacts: [] }));
    const paths = files.map(file => [file.webkitRelativePath, file]);
    const groups = new Map();
    for (const [path, file] of paths) {
      if (!["summary.json", "results.json"].includes(file.name)) continue;
      const directory = path.slice(0, path.lastIndexOf("/"));
      if (!groups.has(directory)) groups.set(directory, []);
      groups.get(directory).push(file);
    }
    return [...groups].map(([directory, candidates]) => ({
      name: directory.split("/").at(-1) || "Imported run",
      candidates: candidates.sort((a, b) => b.name.localeCompare(a.name)),
      artifacts: paths.flatMap(([path, file]) => {
        if (!path.startsWith(directory + "/")) return [];
        const relative = path.slice(directory.length + 1);
        if (Object.hasOwn(knownArtifacts, relative)) return [{ file, label: knownArtifacts[relative] }];
        return relative.startsWith("evidence/") && relative.endsWith(".json") ?
          [{ file, label: relative }] : [];
      }),
    }));
  }

  async function importReports(files, folder) {
    const feedback = byId("feedback");
    feedback.hidden = false;
    feedback.dataset.error = "false";
    feedback.textContent = "Reading selected reports…";
    const added = [];
    const rejected = [];
    for (const group of reportGroups(files, folder)) {
      let result;
      let lastError;
      for (const file of group.candidates) {
        try {
          const raw = JSON.parse(await file.text());
          let name = group.name;
          if (!folder && raw?.created && Number.isFinite(raw.created)) {
            const recorded = new Date(raw.created * 1000);
            if (Number.isFinite(recorded.getTime())) name += " · " + recorded.toLocaleString();
          }
          result = readReport(raw, {
            id: String(nextId++), name, filename: file.name, artifacts: group.artifacts,
          });
          break;
        } catch (error) {
          lastError = error;
        }
      }
      if (result) added.push(result);
      else rejected.push(group.name + " — " + lastError.message);
    }
    if (added.length) {
      added.sort((a, b) => (b.created?.getTime() ?? 0) - (a.created?.getTime() ?? 0));
      runs.unshift(...added);
      selectRun(added[0]);
    }
    feedback.dataset.error = String(!added.length || !!rejected.length);
    const imported = added.length ? "Imported " + added.length + (added.length === 1 ? " report." : " reports.") : "";
    feedback.textContent = [imported, ...rejected].join(" ") || "No results.json or summary.json files were found.";
  }

  for (const [key, label] of Object.entries(outcomes)) {
    const option = element("option", "", label);
    option.value = key;
    filter.append(option);
  }

  select.addEventListener("change", () => selectRun(runs.find(run => run.id === select.value)));
  search.addEventListener("input", () => dashboard.tests(active));
  filter.addEventListener("change", () => dashboard.tests(active));
  window.addEventListener("hashchange", () => route(true));
  byId("import-reports").addEventListener("click", () => filePicker.click());
  if ("webkitdirectory" in folderPicker) {
    byId("import-folder").hidden = false;
    byId("import-folder").addEventListener("click", () => folderPicker.click());
  }
  for (const input of [filePicker, folderPicker]) {
    input.addEventListener("change", () => {
      const files = Array.from(input.files);
      input.value = "";
      if (files.length) void importReports(files, input === folderPicker);
    });
  }

  render();
  route();
})();
