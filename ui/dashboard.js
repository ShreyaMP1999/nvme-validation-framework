const dashboard = (() => {
  const byId = id => document.getElementById(id);
  const { outcomes, outcomeKey } = reportModel;
  const keys = Object.keys(outcomes);
  const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });
  const rate = run => run.passRate === null ? "—" : (run.passRate * 100).toFixed(1) + "%";

  function element(tag, className = "", text = "") {
    const node = document.createElement(tag);
    if (className) node.className = className;
    node.textContent = text;
    return node;
  }

  function tone(node, status) {
    node.style.setProperty("--tone", "var(--" + status + ")");
    return node;
  }

  function button(label, onClick) {
    const node = element("button", "text-button", label);
    node.type = "button";
    node.addEventListener("click", onClick);
    return node;
  }

  function table(container, label, columns, rows, emptyText) {
    if (!rows.length) {
      container.replaceChildren(element("p", "empty", emptyText));
      return;
    }
    const grid = element("table");
    grid.setAttribute("aria-label", label);
    const header = grid.createTHead().insertRow();
    for (const column of columns) {
      const cell = element("th", "", column);
      cell.scope = "col";
      header.append(cell);
    }
    const body = grid.createTBody();
    for (const values of rows) {
      const row = body.insertRow();
      for (const value of values) row.insertCell().append(value);
    }
    container.replaceChildren(grid);
  }

  function cellTitle(title, subtitle) {
    const cell = element("div");
    cell.append(element("span", "primary-cell", title), element("span", "secondary-cell", subtitle));
    return cell;
  }

  function showDetail(title, subtitle, details) {
    byId("detail-title").textContent = title;
    byId("detail-subtitle").textContent = subtitle;
    byId("detail-body").textContent = details;
    byId("detail-dialog").showModal();
  }

  function summary(run) {
    const total = run.tests.length;
    const { passed, failed, skipped, error } = run.counts;
    const cards = [
      ["Total tests", total, "Recorded test cases", "▦", "other"],
      ["Passed", passed, "Successful outcomes", "✓", "passed"],
      ["Failed", failed, "Test assertions or calls", "×", "failed"],
      ["Skipped", skipped, "Not exercised", "−", "skipped"],
      ["Errors", error, "Setup or teardown included", "!", "error"],
    ];
    byId("metrics").replaceChildren(...cards.map(([label, value, hint, symbol, status]) => {
      const card = tone(element("div", "metric"), status);
      const heading = element("p", "metric-label");
      const icon = element("span", "", symbol);
      icon.setAttribute("aria-hidden", "true");
      heading.append(icon, label);
      card.append(heading, element("strong", "", value), element("small", "", hint));
      return card;
    }));

    let cursor = 0;
    const segments = keys.filter(key => run.counts[key]).map(key => {
      const start = cursor;
      cursor += run.counts[key] / total * 100;
      return "var(--" + key + ") " + start + "% " + cursor + "%";
    });
    const donut = element("div", "donut");
    donut.style.setProperty("--segments", segments.join(", ") || "var(--line) 0% 100%");
    const center = element("div", "donut-label");
    center.append(element("strong", "", rate(run)), "Pass rate");
    donut.append(center);
    donut.title = "Pass rate uses all recorded test cases, including skips.";
    const legend = element("dl", "legend");
    for (const key of keys.filter(key => key !== "other" || run.counts.other)) {
      const row = element("div");
      const label = element("dt");
      label.append(tone(element("span", "dot"), key), outcomes[key]);
      row.append(label, element("dd", "", run.counts[key]));
      legend.append(row);
    }
    byId("outcomes").replaceChildren(donut, legend);

    byId("suites").replaceChildren(...(run.suites.length ? run.suites.map(suite => {
      const row = element("div", "suite-row");
      const link = element("a", "", suite.name);
      link.href = "#runs?module=" + encodeURIComponent(suite.file);
      const track = element("span", "suite-track");
      const description = keys.filter(key => suite.counts[key]).map(key => outcomes[key] + " " + suite.counts[key]).join(", ");
      track.title = description;
      track.setAttribute("role", "img");
      track.setAttribute("aria-label", description);
      for (const key of keys.filter(key => suite.counts[key])) {
        const segment = tone(element("span"), key);
        segment.style.width = suite.counts[key] / suite.total * 100 + "%";
        track.append(segment);
      }
      row.append(link, track, element("strong", "", suite.total));
      return row;
    }) : [element("p", "empty", "This report has no collected test cases.")]));
  }

  function history(container, runs, active, onSelect) {
    table(container, "Validation run history", ["Report", "Recorded at", "Tests", "Pass rate", "Source"], runs.map(run => {
      const name = button(run.name, () => onSelect(run));
      if (run.id === active.id) name.setAttribute("aria-current", "true");
      return [
        name,
        element("span", "number", run.created ? dateFormat.format(run.created) : "Unavailable"),
        element("span", "number", run.tests.length),
        element("span", "number", rate(run)),
        element("span", "status", run.demo ? "Demo" : "Imported"),
      ];
    }), "There are no reports.");
  }

  function tests(run) {
    const query = byId("test-search").value.trim().toLowerCase();
    const filter = byId("test-outcome").value;
    const matches = run.tests.filter(test =>
      (!filter || outcomeKey(test.status) === filter) &&
      (!query || (test.name + " " + test.file).toLowerCase().includes(query))
    );
    byId("test-count").textContent = "Showing " + matches.length + " of " + run.tests.length + " tests";
    table(byId("test-results"), "Test results", ["Test case", "Outcome", "Duration", "Details"], matches.map(test => [
      cellTitle(test.caseName, test.file),
      element("span", "status " + outcomeKey(test.status), test.status === "error" ? "Error" :
        (test.status[0].toUpperCase() + test.status.slice(1))),
      element("span", "number", test.duration.toFixed(3) + " s"),
      button("View", () => showDetail(test.caseName, test.file, test.details || "No details were recorded for this test.")),
    ]), "No tests match the current filters.");
  }

  function coverage(run) {
    table(byId("requirement-results"), "Requirement execution coverage",
      ["Requirement", "Expected behavior", "Collected", "Executed", "Passed", "Coverage"],
      run.requirements.map(row => [
        cellTitle(row.requirement_id, row.description || row.test_file),
        element("span", "", row.expected_result || "—"),
        element("span", "number", row.collected),
        element("span", "number", row.executed),
        element("span", "number", row.counts.passed),
        element("span", "status" + (row.executed ? " passed" : ""), row.executed ? "Executed" : "Not executed"),
      ]), "This report has no requirement mappings.");
  }

  function artifacts(run) {
    byId("artifacts-panel").hidden = !run.artifacts.length;
    byId("artifacts").replaceChildren(...run.artifacts.map(artifact =>
      button(artifact.label, async () => {
        let text;
        try {
          text = await artifact.file.text();
        } catch (error) {
          text = "Could not read this file. " + error.message;
        }
        showDetail(artifact.label, run.name, text);
      })
    ));
  }

  return { byId, element, summary, history, tests, coverage, artifacts };
})();
