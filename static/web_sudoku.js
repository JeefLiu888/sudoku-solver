console.log('sudoku script loaded');

let mode = null; // 'sum' or 'order'
let selected = null;
let sumTarget = null;
let sumSources = [];
let orderCells = [];

function cellKey(r, c) {
  return r + "," + c;
}

function updateDisplay() {
  document.getElementById('current_mode').innerText = mode || '无';
  document.getElementById('selected_cell').innerText = selected ? cellKey(selected.r, selected.c) : '无';
  document.getElementById('sum_target').innerText = sumTarget ? cellKey(sumTarget.r, sumTarget.c) : '无';
  document.getElementById('sum_sources').innerText = '[' + sumSources.map(p => cellKey(p.r, p.c)).join(';') + ']';
  document.getElementById('order_list').innerText = '[' + orderCells.map(p => cellKey(p.r, p.c)).join(';') + ']';
}

function setMode(m) {
  mode = m;
  selected = null;
  if (m !== 'sum') {
    sumTarget = null;
    sumSources = [];
  }
  if (m !== 'order') {
    orderCells = [];
  }
  updateDisplay();
}

function onCellClicked(r, c) {
  selected = { r: r, c: c };
  if (mode === 'sum') {
    if (!sumTarget) {
      sumTarget = selected;
    } else if (sumTarget.r === r && sumTarget.c === c) {
      // no-op
    } else if (!sumSources.some(x => x.r === r && x.c === c)) {
      sumSources.push(selected);
    }
  } else if (mode === 'order') {
    if (!orderCells.some(x => x.r === r && x.c === c)) {
      orderCells.push(selected);
    }
  }
  updateDisplay();
}

function commitRule() {
  const area = document.getElementById('rules_area');
  if (mode === 'sum') {
    if (!sumTarget || sumSources.length < 1) {
      return alert('sum 模式: 先点目标，再点至少一个来源');
    }
    const rule = 'sum ' + cellKey(sumTarget.r, sumTarget.c) + ' = ' + sumSources.map(p => cellKey(p.r, p.c)).join(';');
    area.value += (area.value.trim() ? '\n' : '') + rule;
    sumTarget = null;
    sumSources = [];
    selected = null;
    updateDisplay();
    return;
  }
  if (mode === 'order') {
    if (orderCells.length < 2) {
      return alert('order 模式: 依次点至少两个格子');
    }
    const rule = 'order ' + orderCells.map(p => cellKey(p.r, p.c)).join(';');
    area.value += (area.value.trim() ? '\n' : '') + rule;
    orderCells = [];
    selected = null;
    updateDisplay();
    return;
  }
  alert('请先选择模式 (sum 或 order)');
}

function clearRuleState() {
  mode = null;
  selected = null;
  sumTarget = null;
  sumSources = [];
  orderCells = [];
  updateDisplay();
}

function initGridHandlers() {
  document.querySelectorAll('input[name^="cell_"]').forEach(input => {
    input.style.cursor = 'pointer';
    const nm = input.name;
    const parts = nm.split('_');
    const rr = parseInt(parts[1], 10);
    const cc = parseInt(parts[2], 10);
    input.onclick = () => onCellClicked(rr, cc);
  });
  updateDisplay();
}

window.addEventListener('DOMContentLoaded', initGridHandlers);
