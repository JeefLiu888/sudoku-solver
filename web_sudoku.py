from flask import Flask, render_template_string, request
from ortools.sat.python import cp_model


class VariableRef:
    def __init__(self, r, c):
        self.r = r
        self.c = c

    def __repr__(self):
        return f"({self.r},{self.c})"


class CustomSudoku:
    def __init__(self, n=6, block_h=2, block_w=3):
        self.n = n
        self.block_h = block_h
        self.block_w = block_w
        self.model = cp_model.CpModel()
        self.x = [[self.model.NewIntVar(1, n, f"x_{r}_{c}") for c in range(n)] for r in range(n)]
        self._add_basic_sudoku_rules()

    def _add_basic_sudoku_rules(self):
        for r in range(self.n):
            self.model.AddAllDifferent(self.x[r])
        for c in range(self.n):
            self.model.AddAllDifferent([self.x[r][c] for r in range(self.n)])
        for br in range(0, self.n, self.block_h):
            for bc in range(0, self.n, self.block_w):
                block = []
                for r in range(br, br + self.block_h):
                    for c in range(bc, bc + self.block_w):
                        block.append(self.x[r][c])
                self.model.AddAllDifferent(block)

    def add_given(self, r, c, v):
        self.model.Add(self.x[r][c] == v)

    def add_sum(self, target, sources):
        t = self.x[target.r][target.c]
        s = [self.x[p.r][p.c] for p in sources]
        self.model.Add(t == sum(s))

    def add_comparison(self, a, op, b):
        va = self.x[a.r][a.c]
        vb = self.x[b.r][b.c]
        ops = {
            "<": lambda: self.model.Add(va < vb),
            "<=": lambda: self.model.Add(va <= vb),
            ">": lambda: self.model.Add(va > vb),
            ">=": lambda: self.model.Add(va >= vb),
            "!=": lambda: self.model.Add(va != vb),
            "<>": lambda: self.model.Add(va != vb),
            "==": lambda: self.model.Add(va == vb),
        }
        if op not in ops:
            raise ValueError(f"unsupported operator {op}")
        ops[op]()

    def solve(self, max_time=20, workers=8):
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = max_time
        solver.parameters.num_search_workers = workers
        status = solver.Solve(self.model)
        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return [[solver.Value(self.x[r][c]) for c in range(self.n)] for r in range(self.n)]
        return None


def parse_cell(cell_str):
    r, c = cell_str.split(",")
    return VariableRef(int(r.strip()), int(c.strip()))


TEMPLATE = """
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>6×6 数独求解器</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }

    body {
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
      background: linear-gradient(135deg, #0f0c29, #302b63, #24243e);
      min-height: 100vh;
      color: #e0e0e0;
      display: flex;
      flex-direction: column;
      align-items: center;
      padding: 20px;
    }

    h1 {
      font-size: 2rem;
      margin: 20px 0 8px;
      background: linear-gradient(90deg, #00d2ff, #928dab);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      text-align: center;
    }

    .subtitle {
      color: #888;
      margin-bottom: 24px;
      font-size: 0.95rem;
      text-align: center;
    }

    .container {
      display: flex;
      flex-wrap: wrap;
      gap: 24px;
      justify-content: center;
      max-width: 1100px;
      width: 100%;
    }

    .card {
      background: rgba(255,255,255,0.06);
      border: 1px solid rgba(255,255,255,0.1);
      border-radius: 16px;
      padding: 24px;
      backdrop-filter: blur(10px);
    }

    .card-grid { flex: 0 0 auto; }
    .card-rules { flex: 1 1 340px; min-width: 300px; }

    /* ===== 数独网格 ===== */
    .sudoku-grid {
      border-collapse: collapse;
      margin: 0 auto;
    }

    .sudoku-grid td {
      width: 56px; height: 56px;
      text-align: center; vertical-align: middle;
      border: 1px solid rgba(255,255,255,0.15);
      position: relative;
      transition: background 0.2s;
    }

    /* 宫格加粗边框 */
    .sudoku-grid td.border-top    { border-top: 2.5px solid rgba(0,210,255,0.6); }
    .sudoku-grid td.border-bottom { border-bottom: 2.5px solid rgba(0,210,255,0.6); }
    .sudoku-grid td.border-left   { border-left: 2.5px solid rgba(0,210,255,0.6); }
    .sudoku-grid td.border-right  { border-right: 2.5px solid rgba(0,210,255,0.6); }

    .sudoku-grid td:hover { background: rgba(0,210,255,0.12); }
    .sudoku-grid td.selected { background: rgba(0,210,255,0.25); box-shadow: inset 0 0 0 2px #00d2ff; }
    .sudoku-grid td.sum-target { background: rgba(255,165,0,0.3); }
    .sudoku-grid td.sum-source { background: rgba(0,255,100,0.2); }
    .sudoku-grid td.order-cell { background: rgba(200,100,255,0.25); }

    .sudoku-grid input {
      width: 100%; height: 100%;
      border: none; background: transparent;
      text-align: center; font-size: 1.3rem;
      color: #fff;
      outline: none;
      cursor: pointer;
    }
    .sudoku-grid input::placeholder { color: rgba(255,255,255,0.2); }
    .sudoku-grid input.given { color: #00d2ff; font-weight: 700; }
    .sudoku-grid input.solved { color: #a0ffb0; font-weight: 500; }

    /* ===== 按钮 ===== */
    .btn {
      display: inline-flex; align-items: center; justify-content: center;
      padding: 10px 20px;
      border: none; border-radius: 8px;
      font-size: 0.9rem; font-weight: 600;
      cursor: pointer; transition: all 0.2s;
      color: #fff;
    }
    .btn:hover { transform: translateY(-1px); box-shadow: 0 4px 15px rgba(0,0,0,0.3); }
    .btn:active { transform: translateY(0); }

    .btn-primary { background: linear-gradient(135deg, #00d2ff, #3a7bd5); }
    .btn-orange  { background: linear-gradient(135deg, #f7971e, #ffd200); color: #333; }
    .btn-purple  { background: linear-gradient(135deg, #a855f7, #6366f1); }
    .btn-red     { background: linear-gradient(135deg, #ef4444, #dc2626); }
    .btn-green   { background: linear-gradient(135deg, #22c55e, #16a34a); }
    .btn-gray    { background: rgba(255,255,255,0.15); }
    .btn-gray:hover { background: rgba(255,255,255,0.25); }

    .btn-sm { padding: 6px 14px; font-size: 0.82rem; }
    .btn-lg { padding: 14px 36px; font-size: 1.1rem; }

    .btn-group { display: flex; flex-wrap: wrap; gap: 8px; margin: 10px 0; }

    /* ===== 规则面板 ===== */
    .section-title {
      font-size: 1rem; font-weight: 700;
      margin: 16px 0 8px;
      color: #ccc;
      border-bottom: 1px solid rgba(255,255,255,0.1);
      padding-bottom: 6px;
    }

    .mode-indicator {
      display: inline-block;
      padding: 4px 12px;
      border-radius: 20px;
      font-size: 0.82rem;
      font-weight: 600;
      margin-right: 8px;
    }
    .mode-sum   { background: rgba(255,165,0,0.3); color: #ffa500; }
    .mode-order { background: rgba(200,100,255,0.3); color: #c864ff; }
    .mode-none  { background: rgba(255,255,255,0.1); color: #888; }

    .status-line {
      font-size: 0.85rem;
      color: #999;
      margin: 4px 0;
      min-height: 1.2em;
    }

    .rules-list {
      list-style: none;
      max-height: 200px;
      overflow-y: auto;
      margin: 8px 0;
    }
    .rules-list li {
      display: flex; justify-content: space-between; align-items: center;
      padding: 6px 10px;
      background: rgba(255,255,255,0.04);
      border-radius: 6px;
      margin-bottom: 4px;
      font-size: 0.85rem;
      font-family: "Fira Code", "Consolas", monospace;
    }
    .rules-list li .del-btn {
      cursor: pointer; color: #ef4444;
      font-size: 1rem; padding: 0 4px;
      opacity: 0.6; transition: opacity 0.2s;
    }
    .rules-list li .del-btn:hover { opacity: 1; }

    .rules-textarea {
      width: 100%;
      min-height: 80px;
      background: rgba(0,0,0,0.3);
      border: 1px solid rgba(255,255,255,0.15);
      border-radius: 8px;
      color: #ddd;
      font-family: "Fira Code", "Consolas", monospace;
      font-size: 0.85rem;
      padding: 10px;
      resize: vertical;
    }
    .rules-textarea:focus { outline: none; border-color: rgba(0,210,255,0.5); }

    /* ===== 消息 ===== */
    .message {
      margin-top: 16px;
      padding: 12px 20px;
      border-radius: 10px;
      font-weight: 600;
      text-align: center;
      max-width: 600px;
    }
    .message.success { background: rgba(34,197,94,0.2); color: #4ade80; border: 1px solid rgba(34,197,94,0.3); }
    .message.error   { background: rgba(239,68,68,0.2); color: #f87171; border: 1px solid rgba(239,68,68,0.3); }

    /* ===== 解题结果 ===== */
    .solution-grid td {
      background: rgba(0,210,255,0.08);
      color: #a0ffb0;
      font-size: 1.3rem;
      font-weight: 600;
    }

    /* ===== 帮助提示 ===== */
    .help-text {
      font-size: 0.8rem;
      color: #777;
      line-height: 1.5;
      margin-top: 8px;
    }
    .help-text code {
      background: rgba(255,255,255,0.1);
      padding: 1px 5px;
      border-radius: 3px;
      font-size: 0.78rem;
    }

    /* ===== 响应式 ===== */
    @media (max-width: 700px) {
      .container { flex-direction: column; align-items: center; }
      .card-rules { min-width: unset; width: 100%; }
      .sudoku-grid td { width: 48px; height: 48px; }
      h1 { font-size: 1.5rem; }
    }

    /* 动画 */
    @keyframes fadeIn {
      from { opacity: 0; transform: translateY(10px); }
      to   { opacity: 1; transform: translateY(0); }
    }
    .card { animation: fadeIn 0.4s ease-out; }
    .card-rules { animation-delay: 0.1s; }

    .footer {
      margin-top: 32px;
      color: #555;
      font-size: 0.8rem;
      text-align: center;
    }
  </style>
</head>
<body>

<h1>🧩 6×6 数独求解器</h1>
<p class="subtitle">支持自定义约束（求和、大小比较、升序排列）· 基于 OR-Tools CP-SAT 求解引擎</p>

<form id="sudokuForm" method="post">
<div class="container">

  <!-- 左侧：数独网格 -->
  <div class="card card-grid">
    <table class="sudoku-grid" id="grid">
      {% for r in range(6) %}
      <tr>
        {% for c in range(6) %}
        <td id="td_{{r}}_{{c}}"
            class="{% if r % 2 == 0 %}border-top{% endif %}{% if r % 2 == 1 %} border-bottom{% endif %}{% if c % 3 == 0 %} border-left{% endif %}{% if c % 3 == 2 %} border-right{% endif %}"
            onclick="onCellClicked({{r}},{{c}})">
          <input name="cell_{{r}}_{{c}}"
                 value="{{grid[r][c]}}"
                 maxlength="1"
                 autocomplete="off"
                 placeholder="·"
                 class="{% if grid[r][c] %}given{% endif %}{% if solution and solution[r][c] and not grid[r][c] %}solved{% endif %}">
        </td>
        {% endfor %}
      </tr>
      {% endfor %}
    </table>

    <div class="btn-group" style="justify-content:center; margin-top:16px;">
      <button type="submit" class="btn btn-primary btn-lg">🚀 求解</button>
      <button type="button" class="btn btn-red" onclick="clearGrid()">🗑 清空</button>
    </div>
  </div>

  <!-- 右侧：约束规则 -->
  <div class="card card-rules">
    <div class="section-title">📐 约束模式</div>
    <div class="btn-group">
      <button type="button" class="btn btn-orange btn-sm" onclick="setMode('sum')">➕ 求和模式</button>
      <button type="button" class="btn btn-purple btn-sm" onclick="setMode('order')">📊 升序模式</button>
      <button type="button" class="btn btn-green btn-sm" onclick="commitRule()">✔ 提交规则</button>
      <button type="button" class="btn btn-gray btn-sm" onclick="clearRuleState()">✖ 取消</button>
    </div>

    <div class="status-line">
      模式: <span id="mode_badge" class="mode-indicator mode-none">未选择</span>
    </div>
    <div class="status-line" id="status_detail">点击上方按钮选择约束模式，然后点击网格中的单元格</div>

    <div class="section-title">📝 已添加的规则</div>
    <ul class="rules-list" id="rulesList"></ul>

    <textarea id="rules_area" name="rules" class="rules-textarea"
              placeholder="也可以手动输入规则...">{{rules_text}}</textarea>

    <div class="help-text">
      <strong>规则格式说明：</strong><br>
      <code>sum 0,0 = 0,1;0,2</code> → 单元格(0,0) = (0,1) + (0,2)<br>
      <code>order 2,0;2,1;2,2</code> → (2,0) &lt; (2,1) &lt; (2,2) 升序
    </div>
  </div>

</div>
</form>

{% if message %}
<div class="message {{ 'success' if solution else 'error' }}">{{message}}</div>
{% endif %}

{% if solution %}
<div class="card" style="margin-top:20px;">
  <div class="section-title" style="margin-top:0;">✅ 求解结果</div>
  <table class="sudoku-grid solution-grid" style="margin:12px auto;">
    {% for r in range(6) %}
    <tr>
      {% for c in range(6) %}
      <td class="{% if r % 2 == 0 %}border-top{% endif %}{% if r % 2 == 1 %} border-bottom{% endif %}{% if c % 3 == 0 %} border-left{% endif %}{% if c % 3 == 2 %} border-right{% endif %}">
        {{solution[r][c]}}
      </td>
      {% endfor %}
    </tr>
    {% endfor %}
  </table>
</div>
{% endif %}

<p class="footer">Powered by Google OR-Tools CP-SAT · Flask</p>

<script>
let mode = null;
let sumTarget = null;
let sumSources = [];
let orderCells = [];

function cellKey(r, c) { return r + "," + c; }

function clearHighlights() {
  document.querySelectorAll('.sudoku-grid td').forEach(td => {
    td.classList.remove('selected', 'sum-target', 'sum-source', 'order-cell');
  });
}

function applyHighlights() {
  clearHighlights();
  if (mode === 'sum') {
    if (sumTarget) document.getElementById('td_' + sumTarget.r + '_' + sumTarget.c).classList.add('sum-target');
    sumSources.forEach(s => document.getElementById('td_' + s.r + '_' + s.c).classList.add('sum-source'));
  } else if (mode === 'order') {
    orderCells.forEach(o => document.getElementById('td_' + o.r + '_' + o.c).classList.add('order-cell'));
  }
}

function updateStatus() {
  const badge = document.getElementById('mode_badge');
  const detail = document.getElementById('status_detail');
  badge.className = 'mode-indicator';

  if (mode === 'sum') {
    badge.classList.add('mode-sum');
    badge.textContent = '➕ 求和';
    if (!sumTarget) {
      detail.textContent = '请点击目标单元格（等式左边）';
    } else {
      detail.textContent = '目标: (' + cellKey(sumTarget.r, sumTarget.c) + ')  来源: [' +
        sumSources.map(p => '(' + cellKey(p.r, p.c) + ')').join(', ') + ']  — 继续点击添加来源';
    }
  } else if (mode === 'order') {
    badge.classList.add('mode-order');
    badge.textContent = '📊 升序';
    detail.textContent = '升序序列: [' + orderCells.map(p => '(' + cellKey(p.r, p.c) + ')').join(' < ') + ']  — 依次点击';
  } else {
    badge.classList.add('mode-none');
    badge.textContent = '未选择';
    detail.textContent = '点击上方按钮选择约束模式，然后点击网格中的单元格';
  }
  applyHighlights();
}

function setMode(m) {
  mode = m;
  sumTarget = null;
  sumSources = [];
  orderCells = [];
  updateStatus();
}

function onCellClicked(r, c) {
  if (!mode) return;
  if (mode === 'sum') {
    if (!sumTarget) {
      sumTarget = {r, c};
    } else if (sumTarget.r === r && sumTarget.c === c) {
      // 取消选择
    } else if (!sumSources.some(x => x.r === r && x.c === c)) {
      sumSources.push({r, c});
    }
  } else if (mode === 'order') {
    if (!orderCells.some(x => x.r === r && x.c === c)) {
      orderCells.push({r, c});
    }
  }
  updateStatus();
}

function commitRule() {
  const area = document.getElementById('rules_area');
  const list = document.getElementById('rulesList');
  let ruleText = '';

  if (mode === 'sum') {
    if (!sumTarget || sumSources.length < 1) {
      return alert('求和模式：先点击目标单元格，再点击至少一个来源单元格');
    }
    ruleText = 'sum ' + cellKey(sumTarget.r, sumTarget.c) + ' = ' + sumSources.map(p => cellKey(p.r, p.c)).join(';');
  } else if (mode === 'order') {
    if (orderCells.length < 2) {
      return alert('升序模式：请依次点击至少两个单元格');
    }
    ruleText = 'order ' + orderCells.map(p => cellKey(p.r, p.c)).join(';');
  } else {
    return alert('请先选择模式');
  }

  area.value += (area.value.trim() ? '\\n' : '') + ruleText;
  addRuleToList(ruleText);
  sumTarget = null;
  sumSources = [];
  orderCells = [];
  updateStatus();
}

function addRuleToList(text) {
  const list = document.getElementById('rulesList');
  const li = document.createElement('li');
  li.innerHTML = '<span>' + text + '</span><span class="del-btn" onclick="removeRule(this)">✕</span>';
  list.appendChild(li);
}

function removeRule(btn) {
  const li = btn.parentElement;
  const text = li.querySelector('span').textContent;
  li.remove();
  // 同步删除 textarea 中对应行
  const area = document.getElementById('rules_area');
  const lines = area.value.split('\\n').filter(l => l.trim() !== text.trim());
  area.value = lines.join('\\n');
}

function clearRuleState() {
  mode = null;
  sumTarget = null;
  sumSources = [];
  orderCells = [];
  updateStatus();
}

function clearGrid() {
  document.querySelectorAll('.sudoku-grid input').forEach(inp => {
    inp.value = '';
    inp.classList.remove('given', 'solved');
  });
  document.getElementById('rules_area').value = '';
  document.getElementById('rulesList').innerHTML = '';
  clearRuleState();
}

// 初始化：把已有规则显示到列表中
window.addEventListener('DOMContentLoaded', function() {
  const area = document.getElementById('rules_area');
  if (area.value.trim()) {
    area.value.trim().split('\\n').forEach(line => {
      if (line.trim()) addRuleToList(line.trim());
    });
  }
  updateStatus();
});
</script>
</body>
</html>
"""

app = Flask(__name__)


@app.route("/", methods=["GET", "POST"])
def index():
    solution = None
    message = ""
    rules_text = ""
    grid = [["" for _ in range(6)] for __ in range(6)]

    if request.method == "POST":
        for r in range(6):
            for c in range(6):
                v = request.form.get(f"cell_{r}_{c}", "").strip()
                grid[r][c] = v
        rules_text = request.form.get("rules", "")

        game = CustomSudoku(6, 2, 3)
        try:
            for r in range(6):
                for c in range(6):
                    v = grid[r][c]
                    if v:
                        iv = int(v)
                        if not (1 <= iv <= 6):
                            raise ValueError("数字必须为 1 到 6")
                        game.add_given(r, c, iv)

            if rules_text.strip():
                for line in rules_text.strip().splitlines():
                    token = line.strip()
                    if not token:
                        continue
                    parts = token.split()
                    if parts[0] == "sum":
                        left = parts[1]
                        if parts[2] != "=":
                            raise ValueError("sum 语法错误")
                        right = parts[3]
                        target = parse_cell(left)
                        sources = [parse_cell(x) for x in right.split(";") if x]
                        game.add_sum(target, sources)
                    elif parts[0] == "order":
                        points = [parse_cell(x) for x in parts[1].split(";") if x]
                        for i in range(len(points) - 1):
                            game.add_comparison(points[i], "<", points[i + 1])
                    elif parts[0] == "cmp":
                        a = parse_cell(parts[1])
                        op = parts[2]
                        b = parse_cell(parts[3])
                        game.add_comparison(a, op, b)
                    else:
                        raise ValueError(f"未知规则 {parts[0]}")

            solution = game.solve(max_time=30, workers=8)
            if solution is None:
                message = "无解 — 请检查约束或给定数字是否存在矛盾"
            else:
                message = "求解成功！"
        except Exception as ex:
            message = f"错误: {ex}"

    return render_template_string(TEMPLATE, grid=grid, rules_text=rules_text,
                                  solution=solution, message=message)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
