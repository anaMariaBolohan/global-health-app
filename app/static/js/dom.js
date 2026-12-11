// Safe DOM construction helpers (textContent-only, zero innerHTML injection).

export function clear(node) {
  while (node.firstChild) {
    node.removeChild(node.firstChild);
  }
}

export function el(tag, text = "", attrs = {}) {
  const node = document.createElement(tag);
  if (text !== "" && text !== null && text !== undefined) {
    node.textContent = String(text);
  }
  for (const [key, value] of Object.entries(attrs)) {
    if (value === undefined || value === null || value === false) {
      continue;
    }
    if (value === true) {
      node.setAttribute(key, "");
    } else if (key === "className") {
      node.className = String(value);
    } else {
      node.setAttribute(key, String(value));
    }
  }
  return node;
}

export function fillSelect(select, options, { selected = "", includeBlank = "" } = {}) {
  clear(select);
  if (includeBlank !== "") {
    select.appendChild(el("option", includeBlank, { value: "" }));
  }
  for (const opt of options) {
    const optionEl = el("option", opt.label, { value: opt.value });
    if (opt.value === selected) {
      optionEl.selected = true;
    }
    select.appendChild(optionEl);
  }
}

export function fillCheckboxes(container, name, items, selectedSet) {
  clear(container);
  for (const item of items) {
    const label = el("label");
    const input = el("input", "", {
      type: "checkbox",
      name,
      value: item.value,
      checked: selectedSet.has(item.value),
    });
    label.appendChild(input);
    label.appendChild(document.createTextNode(item.label));
    container.appendChild(label);
  }
}

export function renderMetricCards(container, cards) {
  clear(container);
  for (const card of cards) {
    const box = el("div", "", { className: "metric-card" });
    box.appendChild(el("span", card.label, { className: "metric-label" }));
    box.appendChild(el("span", card.value, { className: "metric-value" }));
    container.appendChild(box);
  }
}

export function renderTable(table, headers, rows) {
  clear(table);
  if (!headers.length) {
    return;
  }
  const thead = el("thead");
  const headRow = el("tr");
  for (const header of headers) {
    headRow.appendChild(el("th", header));
  }
  thead.appendChild(headRow);
  table.appendChild(thead);

  const tbody = el("tbody");
  for (const row of rows) {
    const tr = el("tr");
    for (const cell of row) {
      if (cell instanceof Node) {
        const td = el("td");
        td.appendChild(cell);
        tr.appendChild(td);
      } else {
        tr.appendChild(el("td", cell ?? "—"));
      }
    }
    tbody.appendChild(tr);
  }
  table.appendChild(tbody);
}
