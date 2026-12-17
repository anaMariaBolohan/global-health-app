// Client-side view layer for /period-averages.
// Sets all dynamic strings via textContent (never innerHTML) to prevent XSS.

const MISSING_CELL = "—";
const numberFormat = new Intl.NumberFormat(undefined, {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

export class PeriodAveragesView {
  constructor(root = document) {
    this.indicatorSelect = root.getElementById("indicator");
    this.subregionSelect = root.getElementById("subregion");
    this.periodYearsSelect = root.getElementById("period-years");
    this.sexSelect = root.getElementById("sex");
    this.firstYearInput = root.getElementById("first-year");
    this.lastYearInput = root.getElementById("last-year");
    this.countrySummary = root.getElementById("country-summary");
    this.countryList = root.getElementById("country-list");
    this.statusEl = root.getElementById("status");
    this.chartCanvas = root.getElementById("averages-chart");
    this.tableEl = root.getElementById("averages-table");
    this.chartInstance = null;
  }

  populateSelect(selectEl, items, selectedValue) {
    selectEl.replaceChildren();
    for (const item of items) {
      const option = document.createElement("option");
      option.value = String(item.value);
      option.textContent = item.label;
      if (String(item.value) === String(selectedValue)) {
        option.selected = true;
      }
      selectEl.append(option);
    }
  }

  populateCountries(countries, selectedIso3s, maxCountries, onToggle) {
    const selectedSet = new Set(selectedIso3s);
    const limitReached = selectedSet.size >= maxCountries;
    this.countryList.replaceChildren();

    for (const country of countries) {
      const li = document.createElement("li");
      const label = document.createElement("label");
      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.value = country.iso3;
      checkbox.checked = selectedSet.has(country.iso3);
      checkbox.disabled = !checkbox.checked && limitReached;
      checkbox.addEventListener("change", () => onToggle(country.iso3, checkbox.checked));

      label.append(checkbox, document.createTextNode(` ${country.name} (${country.iso3})`));
      li.append(label);
      this.countryList.append(li);
    }

    this.updateCountrySummary(selectedSet.size, maxCountries);
  }

  updateCountrySummary(count, maxCountries) {
    this.countrySummary.textContent = `Countries selected: ${count} / ${maxCountries}`;
  }

  showStatus(message, { isError = false } = {}) {
    this.statusEl.textContent = message;
    this.statusEl.classList.toggle("status-error", isError);
  }

  clearResults() {
    this.tableEl.replaceChildren();
    if (this.chartInstance) {
      this.chartInstance.destroy();
      this.chartInstance = null;
    }
  }

  renderTable(tableModel) {
    this.tableEl.replaceChildren();

    const thead = document.createElement("thead");
    const headerRow = document.createElement("tr");
    tableModel.headers.forEach((heading, idx) => {
      const th = document.createElement("th");
      th.textContent = heading;
      if (idx > 0) {
        th.className = "number";
      }
      headerRow.append(th);
    });
    thead.append(headerRow);

    const tbody = document.createElement("tbody");
    if (tableModel.rows.length === 0) {
      const emptyRow = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = Math.max(1, tableModel.headers.length);
      td.textContent = "No observations available for the selected filters.";
      emptyRow.append(td);
      tbody.append(emptyRow);
    } else {
      for (const row of tableModel.rows) {
        const tr = document.createElement("tr");
        const nameCell = document.createElement("td");
        nameCell.textContent = row.countryLabel;
        tr.append(nameCell);

        for (const value of row.cells) {
          const td = document.createElement("td");
          td.className = "number";
          td.textContent = value === null ? MISSING_CELL : numberFormat.format(value);
          tr.append(td);
        }
        tbody.append(tr);
      }
    }

    this.tableEl.append(thead, tbody);
  }

  renderChart(chartModel) {
    if (this.chartInstance) {
      this.chartInstance.destroy();
      this.chartInstance = null;
    }
    if (typeof window.Chart === "undefined" || chartModel.lines.length === 0) {
      return;
    }

    const styles = getComputedStyle(document.documentElement);
    const datasets = chartModel.lines.map((line) => {
      const color = styles.getPropertyValue(`--series-${line.colorSlot}`).trim() || "#3d9b8f";
      return {
        label: line.label,
        data: line.values,
        borderColor: color,
        backgroundColor: color,
        borderWidth: 2.6,
        tension: 0.25,
        spanGaps: false,
        pointRadius: 4.5,
        pointHoverRadius: 6.5,
      };
    });

    this.chartInstance = new window.Chart(this.chartCanvas, {
      type: "line",
      data: {
        labels: chartModel.labels,
        datasets,
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: {
            labels: {
              color: "#d4d7e6",
              usePointStyle: true,
              boxWidth: 8,
              font: { family: "Plus Jakarta Sans, sans-serif", size: 12 },
            },
          },
          tooltip: {
            backgroundColor: "#22222d",
            titleColor: "#f4f5f9",
            bodyColor: "#d4d7e6",
            borderColor: "rgba(255,255,255,0.14)",
            borderWidth: 1,
          },
        },
        scales: {
          x: {
            ticks: { color: "#a4a7b8" },
            grid: { color: "rgba(255, 255, 255, 0.06)" },
          },
          y: {
            ticks: { color: "#a4a7b8" },
            grid: { color: "rgba(255, 255, 255, 0.06)" },
            title: {
              display: true,
              text: chartModel.yTitle,
              color: "#d4d7e6",
              font: { family: "Plus Jakarta Sans, sans-serif", size: 12, weight: "600" },
            },
          },
        },
      },
    });
  }
}
