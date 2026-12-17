/* ── 语言：mixed = 中英混合（默认），zh = 中文版 ── */
const LANG = window.P3_LANG === 'zh' ? 'zh' : 'mixed';
const ZH = LANG === 'zh';
function tx(en, zh){ return ZH ? zh : en; }
const TERM_ZH = {
  /* 节点描述 */
  'CPU source node · Geekbench 6 fact carrier':'CPU 来源节点 · Geekbench 6 事实载体',
  'CPU source node · official browser submission':'CPU 来源节点 · 官方浏览器提交',
  'rules.py · GB6 dual guard + POST label check':'rules.py · GB6 双重守卫 + POST 标签检查',
  'tier preference · conflict accounting':'来源层级优先 · 冲突计数',
  'metric-aware pick_scene + normalized index':'按口径选场景 + 归一化指数',
  'guarded narration · numbers rendered twice':'受约束结论 · 数字二次核对',
  'GPU source node · overall only':'GPU 来源节点 · 仅综合口径',
  'GPU source node · overall only (graphics removed)':'GPU 来源节点 · 仅综合口径（图形分已剔除）',
  '3DMark metric split · scene guarded':'3DMark 口径拆分 · 场景守卫',
  'tier preference · no graphics candidates':'来源层级优先 · 无图形分候选',
  'same-scene overall index':'同场景综合指数',
  'overall comparison only':'仅综合口径对比',
  'Desktop CPU · x86 · 120W':'桌面 CPU · x86 · 120W',
  'SoC · 10-core · fanless platform':'SoC · 10 核 · 无风扇平台',
  'GB6 only · cross-platform gate':'仅 GB6 · 跨平台门禁',
  'two platforms, one workload':'双平台，同一负载',
  'cross dimension only, 50/50':'仅跨平台维度，各占 50%',
  'warning pinned above reply':'警告固定在回复顶部',
  /* 节点类型 / 层级标签 */
  'TIER 1':'层级 1', 'TIER 2':'层级 2', 'TIER 3':'层级 3',
  'MIXED':'混合来源', 'CLEAN':'无冲突', 'LOCKED':'已锁定', 'UNIT':'规则单元',
  'OUTPUT':'输出', 'TRIMMED':'已裁剪', 'GATED':'已拦截', 'NO SOURCE':'无来源', 'REJECT':'拒绝',
  /* tierNote / 来源说明 */
  'manual calibration':'人工校准', 'official page':'官方页面', 'regression locked':'回归锁定',
  'two source classes':'两类来源', 'group max = 100':'组内最高 100',
  'deterministic high/low':'高/低确定性', 'overall only':'仅综合口径', '24424 removed':'已剔除 24424',
  'browser mac page':'浏览器 Mac 页面', 'review calibration':'评测校准', 'warning injected':'已注入警告',
  'GB6 only':'仅 GB6', 'warning first':'警告置顶', 'guarded reply':'守卫后回复', 'missing':'缺失',
  'rule guard on':'规则守卫开启', 'rule':'规则', 'manual':'人工', 'browser':'浏览器', 'search':'检索',
  /* 参数值 */
  'tier desc, conf desc':'层级降序、置信度降序', 'tier desc':'层级降序',
  'single .4 / multi .6':'单核 0.4 / 多核 0.6', 'single .5 / multi .5':'单核 0.5 / 多核 0.5',
  'no cross-metric':'不跨口径', 'none':'无', 'null':'null',
  'overall':'综合', 'graphics':'图形', 'cpu':'CPU', 'cpu + soc':'CPU + SoC',
  'overall / graphics / cpu':'综合 / 图形 / CPU', 'prefix excluded':'极速版前缀已排除',
  'rejected 24424':'已拒绝 24424', '31 facts':'31 条事实', '2 facts':'2 条事实',
  'SSE token':'SSE 流式', 'desktop / tablet':'桌面 / 平板', 'not equal experience':'不等于实际体验',
  'desktop':'桌面', 'passive':'被动散热', 'not comparable':'不可比', 'required':'必需', 'disabled':'禁用',
  'pinned':'已置顶', 'true':'是', 'false':'否', 'HIT':'命中', 'MISS':'未命中', 'template':'模板',
  'waiting':'等待', 'RX has no graphics':'RX 没有图形分', '24424 removed':'已剔除 24424',
  'GPU source node · overall only':'GPU 来源节点 · 仅综合口径',
  'CPU-Z · Cinebench · GB5/GB7':'CPU-Z · Cinebench · GB5/GB7'
};
const KVKEY_ZH = {
  product_id:'产品 ID', kind:'品类', node:'制程', cores:'核心 / 线程', tdp:'功耗', vram:'显存', coverage:'覆盖率',
  'GB6 single':'GB6 单核', 'GB6 multi':'GB6 多核', time_spy:'Time Spy', port_royal:'Port Royal',
  fire_strike:'Fire Strike', graphics:'图形分', module:'模块', guards:'守卫', window:'窗口', tests:'测试',
  rejected:'已拒绝', output:'输出', policy:'策略', chosen:'已选', distinct:'去重', conflicts:'冲突',
  dropped:'丢弃', threshold:'阈值', weights:'权重', metric:'口径', fallback:'回退', perf:'性能',
  efficiency:'能效', 'per-watt':'每瓦性能', model:'模型', guard:'守卫', single:'单核', multi:'多核',
  reply:'回复', fields:'字段', metrics:'口径项', scene:'场景', extreme:'极速版', note:'备注', delta:'差值',
  lead:'领先', dimension:'维度', winner:'胜者', warning:'警告', 'other dims':'其他维度', 'kind gate':'品类门禁',
  'other bench':'其他跑分', cooling:'散热', power:'功耗', platform:'平台', facts:'事实数',
  search_calls:'检索次数', fact_fill_ms:'补全耗时', warnings:'警告数', graph:'流程图', llm:'调用 LLM',
  cache:'缓存', latency:'耗时', stats:'统计'
};
function term(s){
  if (!ZH || typeof s !== 'string') return s;
  if (TERM_ZH[s] !== undefined) return TERM_ZH[s];
  return s
    .replace(/^rule · /,'规则 · ').replace(/^manual · /,'人工 · ').replace(/^browser · /,'浏览器 · ')
    .replace(/^search · /,'检索 · ').replace(/^llm · /,'模型抽取 · ');
}
function zhCount(s){
  if (!ZH || !s) return s;
  return String(s)
    .replace(/^(\d+) rows · (\d+) products$/, '$1 行 · $2 个产品')
    .replace(/^(\d+) rows · (\d+) platforms$/, '$1 行 · $2 个平台')
    .replace(/^(\d+) rows · (\d+) dims$/, '$1 行 · $2 个维度');
}
function zhHint(s){
  if (!ZH) return s;
  const m = {
    'click row → evidence':'点击行查看证据',
    'only GB6 single / multi':'仅比较 GB6 单核 / 多核',
    'selection drives inspector':'选中节点联动检查器'
  };
  return m[s] || s;
}
function rowNameZh(s){
  if (!ZH) return s;
  const m = {
    'GB6 · single':'GB6 · 单核', 'GB6 · multi':'GB6 · 多核', 'TDP / VRAM':'功耗 / 显存', 'TDP':'功耗',
    'Time Spy · overall':'Time Spy · 综合', 'Time Spy · graphics':'Time Spy · 图形', 'Time Spy · cpu':'Time Spy · CPU',
    'Fire Strike · overall':'Fire Strike · 综合', 'Port Royal · overall':'Port Royal · 综合',
    'Steel Nomad · overall':'Steel Nomad · 综合'
  };
  return m[s] || s;
}
function kindTxt(k){ return ZH ? ({cpu:'CPU', gpu:'GPU', soc:'手机SoC', cross:'跨平台'}[k] || k || '') : (k || ''); }
function metricTxt(m){ return ZH ? ({overall:'综合', graphics:'图形', cpu:'CPU'}[m] || m || '') : (m || ''); }
function runTxt(l){ return ZH ? ({LIVE:'实时', RUN:'运行', RESCAN:'重扫', CHAT:'对话', CACHE:'缓存', PG:'PG 库'}[l] || l || '实时') : (l || '实时'); }
function fuseNvHtml(chosen, conflicts){
  const col = Number(conflicts || 0) ? 'var(--warn)' : 'var(--ink-1)';
  return ZH
    ? `已选 <b>${esc(chosen ?? '—')}</b> <span style="color:var(--ink-3)">/</span> 冲突 <b style="color:${col}">${esc(conflicts ?? 0)}</b>`
    : `chosen <b>${esc(chosen ?? '—')}</b> <span style="color:var(--ink-3)">/</span> conf <b style="color:${col}">${esc(conflicts ?? 0)}</b>`;
}
function scoreNvHtml(a, b){
  return ZH
    ? `性能 <b>${esc(a)}</b> <span style="color:var(--ink-3)">对</span> <b>${esc(b)}</b>`
    : `perf <b>${esc(a)}</b> <span style="color:var(--ink-3)">vs</span> <b>${esc(b)}</b>`;
}

/* ── 数据集：静态首屏（示例值），后端连上后由 /api/scan/legacy、/api/chat 实时覆盖 ── */
const DATA = {
  cpu: {
    id: "LIVE RUN-CPU / 2026-11-17 15:44",
    title: 'RYZEN 7 9800X3D <span class="x">×</span> CORE ULTRA 9 285K',
    kind: "cpu", metric: "overall", scene: "gb6",
    products: ["Ryzen 7 9800X3D", "Core Ultra 9 285K"],
    chips: [["kind","cpu"],["metric","overall"],["scene","gb6"],["TESTS","62 pass",1],["EVAL","14/14",0]],
    warn:false,
    rowCount:"8 rows · 2 products",
    hint:"click row → evidence",
    nodes: {
      amd:{title:"Ryzen 7 9800X3D",desc:"CPU source node · Geekbench 6 fact carrier",id:"amd|ryzen-7-9800x3d",
        kv:[["product_id","amd|ryzen-7-9800x3d"],["kind","cpu"],["node","4 nm"],["cores","8C / 16T"],["tdp","120 W"],["GB6 single","3295"],["GB6 multi","18650"],["coverage","75%"]],
        tier:"t2",tierLabel:"TIER 2",tierNote:"manual calibration",
        url:"notebookcheck.net/AMD-Ryzen-7-9800X3D-makes-Geekbench-debut…",
        quote:"“It scores 3,295 and 18,650 in Geekbench 6.2's single and multi-core tests.”",
        hash:"span 0f4c…9a21 · confidence 0.70"},
      intel:{title:"Core Ultra 9 285K",desc:"CPU source node · official browser submission",id:"intel|core-ultra-9-285k",
        kv:[["product_id","intel|core-ultra-9-285k"],["kind","cpu"],["node","3 nm"],["cores","24C / 24T"],["tdp","125 W"],["GB6 single","2813"],["GB6 multi","25658"],["coverage","100%"]],
        tier:"t1",tierLabel:"TIER 1",tierNote:"official page",
        url:"browser.geekbench.com/processors/intel-core-ultra-9-285k",
        quote:"“CPU Benchmark Scores 2813 Single-Core … 25658 Multi-Core”",
        hash:"hash 5c1d…e8a0 · 2026-11-17"},
      extract:{title:"EXTRACT",desc:"rules.py · GB6 dual guard + POST label check",id:"agent.extract",
        kv:[["module","agent.extract.rules"],["guards","page_is_gb6 / is_gb6"],["window","25 chars"],["tests","62 passed"],["rejected","CPU-Z · Cinebench · GB5/GB7"],["output","31 facts"]],
        tier:"t1",tierLabel:"UNIT",tierNote:"regression locked",
        url:"tests/test_extract_rules.py",quote:"test_geekbench_page_ignores_cpu_z_numbers()",hash:"rule hash 7b2e…c41a"},
      fuse:{title:"FUSE",desc:"tier preference · conflict accounting",id:"agent.fuse",
        kv:[["policy","tier desc, conf desc"],["chosen","8"],["distinct","11"],["conflicts","2"],["dropped","3"],["threshold","0.70"]],
        tier:"t2",tierLabel:"MIXED",tierNote:"two source classes",
        url:"agent/fuse.py",quote:"same field, two candidates → keep higher tier",hash:"weights bench-v1.1"},
      score:{title:"SCORE",desc:"metric-aware pick_scene + normalized index",id:"agent.score",
        kv:[["weights","single .4 / multi .6"],["metric","overall"],["fallback","no cross-metric"],["perf","83.6 vs 94.2"],["efficiency","87.5 vs 98.0"],["per-watt","75.7 vs 100"]],
        tier:"t1",tierLabel:"LOCKED",tierNote:"group max = 100",
        url:"agent/score.py",quote:"pick_scene(scene, metric) 缺口径直接 null",hash:"bench-v1.1"},
      verdict:{title:"VERDICT",desc:"guarded narration · numbers rendered twice",id:"agent.narrate",
        kv:[["model","Qwen4 35B-A3B · 本地"],["guard","rule_select_benchmark"],["single","AMD +17.1%"],["multi","Intel +37.6%"],["perf","Intel +12.7%"],["reply","SSE token"]],
        tier:"t1",tierLabel:"OUTPUT",tierNote:"deterministic high/low",
        url:"P3F /api/chat",quote:"单核 3295 vs 2813；多核 18650 vs 25658",hash:"session p3_final_cpu"}
    },
    head:["PARAMETER","RYZEN 7 9800X3D","CORE ULTRA 9 285K","Δ","SOURCE"],
    rows:[
      ["GB6 · single","3295","分","2813","分","+482","17.1%","AMD","nb-907384","t2"],
      ["GB6 · multi","18650","分","25658","分","−7008","37.6%","INTEL","gb-browser","t1"],
      ["性能指数","83.6","","94.2","","−10.6","12.7%","INTEL","bench-v1.1","t1"],
      ["能效","87.5","","98.0","","−10.5","12.0%","INTEL","node+tdp","t1"],
      ["每瓦性能","75.7","","100.0","","−24.3","24.3%","INTEL","multi / tdp","t1"],
      ["TDP","120","W","125","W","−5","4.0%","AMD","spec","t1"],
      ["制程","4","nm","3","nm","+1","25.0%","INTEL","spec","t1"],
      ["核心 / 线程","8C / 16T","","24C / 24T","","—","—","INTEL","spec","t1"]
    ]
  },
  gpu: {
    id: "LIVE RUN-GPU / 2026-11-17 15:46",
    title: 'RTX 5080 <span class="x">×</span> RX 9070 XT',
    kind: "gpu", metric: "overall", scene: "time_spy",
    products: ["RTX 5080", "RX 9070 XT"],
    chips: [["kind","gpu"],["metric","overall"],["scene","time_spy"],["TRIMMED","1 fact",1],["TESTS","62 pass",0]],
    warn:false,
    rowCount:"8 rows · 2 products",
    hint:"click row → evidence",
    nodes: {
      amd:{title:"RX 9070 XT",desc:"GPU source node · overall only",id:"amd|rx-9070-xt",
        kv:[["product_id","amd|rx-9070-xt"],["kind","gpu"],["node","4 nm"],["vram","16 GB"],["tdp","330 W"],["time_spy","29217"],["port_royal","17816"],["graphics","—"]],
        tier:"t1",tierLabel:"TIER 1",tierNote:"overall only",
        url:"3dmark.com / rx-9070-xt",quote:"Time Spy overall 29217 · Port Royal 17816",hash:"hash 4a19…d2c7"},
      intel:{title:"RTX 5080",desc:"GPU source node · overall only (graphics removed)",id:"nvidia|rtx-5080",
        kv:[["product_id","nvidia|rtx-5080"],["kind","gpu"],["node","4 nm"],["vram","16 GB"],["tdp","360 W"],["time_spy","32642"],["fire_strike","16244"],["graphics","null"]],
        tier:"t0",tierLabel:"TRIMMED",tierNote:"24424 removed",
        url:"techpowerup.com/review/asus-geforce-rtx-5080",quote:"Time Spy 32642 · Fire Strike 16244",hash:"graphics/cpu facts deleted"},
      extract:{title:"EXTRACT",desc:"3DMark metric split · scene guarded",id:"agent.extract.rules",
        kv:[["fields","scene.metric"],["metrics","overall / graphics / cpu"],["scene","time_spy"],["extreme","prefix excluded"],["graphics","rejected 24424"],["tests","62 passed"]],
        tier:"t1",tierLabel:"UNIT",tierNote:"regression locked",
        url:"tests/test_extract_rules.py",quote:"Time Spy Extreme ≠ Time Spy",hash:"rule hash 7b2e…c41a"},
      fuse:{title:"FUSE",desc:"tier preference · no graphics candidates",id:"agent.fuse",
        kv:[["chosen","9"],["graphics","0"],["conflicts","0"],["dropped","7"],["policy","tier desc"],["note","RX has no graphics"]],
        tier:"t2",tierLabel:"MIXED",tierNote:"overall only",
        url:"agent/fuse.py",quote:"missing metric stays missing",hash:"weights bench-v1.1"},
      score:{title:"SCORE",desc:"same-scene overall index",id:"agent.score",
        kv:[["scene","time_spy"],["metric","overall"],["perf","100 vs 89.5"],["per-watt","100 vs 97.6"],["graphics","null"],["fallback","none"]],
        tier:"t1",tierLabel:"LOCKED",tierNote:"group max = 100",
        url:"agent/score.py",quote:"缺 graphics 不回退 overall",hash:"bench-v1.1"},
      verdict:{title:"VERDICT",desc:"overall comparison only",id:"agent.narrate",
        kv:[["delta","+3425"],["lead","11.0%"],["perf","100 vs 89.5"],["graphics","not comparable"],["reply","SSE token"],["model","Qwen4 35B-A3B · 本地"]],
        tier:"t1",tierLabel:"OUTPUT",tierNote:"guarded reply",
        url:"P3F /api/chat",quote:"Time Spy 综合 32642 vs 29217",hash:"session p3_gpu_v1"}
    },
    head:["PARAMETER","RTX 5080","RX 9070 XT","Δ","SOURCE"],
    rows:[
      ["Time Spy · overall","32642","","29217","","+3425","11.0%","5080","3dmark","t1"],
      ["Time Spy · graphics","—","","—","","—","—","NONE","trimmed","t2"],
      ["Fire Strike · overall","16244","","—","","—","—","5080","3dmark","t1"],
      ["Port Royal · overall","—","","17816","","—","—","RX","3dmark","t1"],
      ["Steel Nomad · overall","—","","8026","","—","—","RX","3dmark","t1"],
      ["性能指数","100.0","","89.5","","+10.5","10.5%","5080","bench-v1.1","t1"],
      ["每瓦性能","100.0","","97.6","","+2.4","2.4%","5080","perf / tdp","t1"],
      ["TDP / VRAM","360 W / 16G","","330 W / 16G","","—","—","TIE","spec","t1"]
    ]
  },
  cross: {
    id: "LIVE RUN-XP / 2026-11-17 15:47",
    title: 'RYZEN 7 9800X3D <span class="x">×</span> APPLE M4',
    kind: "cross", metric: "overall", scene: "gb6",
    products: ["Ryzen 7 9800X3D", "Apple M4"],
    warn:true,
    chips: [["kind","cross"],["metric","overall"],["scene","gb6"],["WARNING","pinned",1],["cpu + soc only",0]],
    rowCount:"4 rows · 2 platforms",
    hint:"only GB6 single / multi",
    nodes: {
      amd:{title:"Ryzen 7 9800X3D",desc:"Desktop CPU · x86 · 120W",id:"amd|ryzen-7-9800x3d",
        kv:[["product_id","amd|ryzen-7-9800x3d"],["kind","cpu"],["node","4 nm"],["cores","8C / 16T"],["tdp","120 W"],["GB6 single","3295"],["GB6 multi","18650"],["platform","desktop"]],
        tier:"t2",tierLabel:"TIER 2",tierNote:"review calibration",
        url:"notebookcheck.net/…9800X3D-makes-Geekbench-debut",quote:"“It scores 3,295 and 18,650…”",hash:"span 0f4c…9a21"},
      intel:{title:"Apple M4",desc:"SoC · 10-core · fanless platform",id:"apple|m4",
        kv:[["product_id","apple|m4"],["kind","soc"],["node","3 nm"],["cores","10C"],["tdp","platform"],["GB6 single","3767"],["GB6 multi","15076"],["platform","MacBook Air"]],
        tier:"t1",tierLabel:"TIER 1",tierNote:"browser mac page",
        url:"browser.geekbench.com/macs/macbook-air-13-inch-2025",quote:"GB6 3767 single / 15076 multi",hash:"hash 88af…31d0"},
      extract:{title:"EXTRACT",desc:"GB6 only · cross-platform gate",id:"agent.extract.rules",
        kv:[["fields","gb6.single/multi"],["kind gate","cpu + soc"],["other bench","rejected"],["tests","62 passed"],["window","25 chars"],["output","2 facts"]],
        tier:"t1",tierLabel:"UNIT",tierNote:"regression locked",
        url:"tests/test_extract_rules.py",quote:"cross only allows cpu + soc",hash:"rule hash 7b2e…c41a"},
      fuse:{title:"FUSE",desc:"two platforms, one workload",id:"agent.fuse",
        kv:[["chosen","4"],["conflicts","0"],["platform","desktop / tablet"],["cooling","∞ / passive"],["power","120W / platform"],["note","not equal experience"]],
        tier:"t1",tierLabel:"GATED",tierNote:"warning injected",
        url:"agent/fuse.py",quote:"cross_platform=true → warning[]",hash:"weights bench-v1.1"},
      score:{title:"SCORE",desc:"cross dimension only, 50/50",id:"agent.score",
        kv:[["dimension","cross"],["weights","single .5 / multi .5"],["perf","93.8 vs 90.4"],["winner","9800X3D"],["warning","required"],["other dims","disabled"]],
        tier:"t1",tierLabel:"LOCKED",tierNote:"GB6 only",
        url:"agent/score.py",quote:"跨平台仅 GB6 单核/多核",hash:"bench-v1.1"},
      verdict:{title:"VERDICT",desc:"warning pinned above reply",id:"agent.narrate",
        kv:[["single","M4 +472"],["multi","9800X3D +3574"],["perf","93.8 vs 90.4"],["warning","pinned"],["model","Qwen4 35B-A3B · 本地"],["guard","deterministic high/low"]],
        tier:"t1",tierLabel:"OUTPUT",tierNote:"warning first",
        url:"P3F /api/chat",quote:"单核 M4 3767 > 9800X3D 3295",hash:"session p3_cross_v2"}
    },
    head:["PARAMETER","RYZEN 7 9800X3D","APPLE M4","Δ","SOURCE"],
    rows:[
      ["GB6 · single","3295","分","3767","分","−472","14.3%","M4","nb + mac page","t2"],
      ["GB6 · multi","18650","分","15076","分","+3574","23.7%","9800X3D","nb + mac page","t2"],
      ["跨平台性能指数","93.8","","90.4","","+3.4","3.8%","9800X3D","bench-v1.1","t1"],
      ["可比字段","GB6 single / multi","","仅此两项","","—","—","LIMIT","cross gate","t1"]
    ]
  }
};

/* SOC 标签页初始占位：等待 Agent / 选品器触发一次真实 SoC 对比 */
DATA.soc = {
  id: "SOC · 等待加载",
  title: '手机 SoC <span class="x">×</span> 对比',
  kind: "soc", metric: "overall", scene: "gb6", live: true,
  products: [], warn: false, rows: [],
  empty: {
    title: "SOC 数据集还没有实时对比",
    desc: "在右下角 Agent 输入 <code>手机SOC，8EE6和8E5对比</code>，或点「从库里选产品」选 2–4 颗 SoC 开始（首次会联网检索并严格入库）。"
  },
  rowCount: "0 rows · 0 products",
  hint: "问右下角 Agent（手机SOC，8EE6和8E5对比）或从库里选产品",
  chips: [["kind","soc"],["source","waiting"],["graph","scan_graph"]],
  head: ["PARAMETER","PRODUCT A","PRODUCT B","Δ","SOURCE"],
  nodes: null
};

const NODE_TEMPLATE = JSON.parse(JSON.stringify(DATA.cpu.nodes));
const FIELD_LABELS = {
  "bench.gb6.single":"GB6 单核", "bench.gb6.multi":"GB6 多核",
  "bench.antutu.v11":"安兔兔 v11", "bench.antutu.v10":"安兔兔 v10",
  "bench.3dmark.time_spy.overall":"Time Spy 综合", "bench.3dmark.time_spy.graphics":"Time Spy 图形",
  "bench.3dmark.time_spy.cpu":"Time Spy CPU", "bench.3dmark.steel_nomad.overall":"Steel Nomad 综合",
  "spec.cores":"核心", "spec.threads":"线程", "spec.tdp_w":"功耗", "spec.node_nm":"制程", "spec.vram_gb":"显存"
};
const SCENE_LABELS = {time_spy:"Time Spy", steel_nomad:"Steel Nomad", steel_nomad_light:"Steel Nomad Light",
  speed_way:"Speed Way", port_royal:"Port Royal", wild_life:"Wild Life", solar_bay:"Solar Bay", fire_strike:"Fire Strike"};

function fieldLabel(field){
  if (FIELD_LABELS[field]) return FIELD_LABELS[field];
  const m = String(field).match(/^bench\.3dmark\.([a-z_]+)\.(overall|graphics|cpu)$/);
  if (m) return `${SCENE_LABELS[m[1]] || m[1].replace(/_/g," ")} · ${ZH ? (metricTxt(m[2]) || m[2]) : m[2]}`;
  if (String(field).startsWith("legacy.")) return String(field).slice(7);
  return field;
}

const els = {
  title: document.getElementById('title'),
  runId: document.getElementById('runId'),
  chips: document.getElementById('subchips'),
  warn: document.getElementById('warnbar'),
  thead: document.getElementById('thead'),
  tbody: document.getElementById('tbody'),
  rowCount: document.getElementById('rowCount'),
  matrixHint: document.getElementById('matrixHint'),
  dataPane: document.getElementById('dataPane'),
  empty: document.getElementById('stateEmpty'),
  loading: document.getElementById('stateLoading'),
  error: document.getElementById('stateError'),
  emptyTitle: document.getElementById('emptyTitle'),
  emptyDesc: document.getElementById('emptyDesc'),
  metricBox: document.getElementById('metricBox'),
  graphHint: document.getElementById('graphHint'),
  msgs: document.getElementById('msgs'),
  chat: document.getElementById('chatInput'),
  followups: document.getElementById('followups')
};
const nodeEls = {
  p1: document.querySelector('.node.product.p1'),
  p2: document.querySelector('.node.product.p2'),
  e1: document.querySelector('.node.extract.e1'),
  e2: document.querySelector('.node.extract.e2'),
  fuse: document.querySelector('.node.fuse'),
  score: document.querySelector('.node.score'),
  verdict: document.querySelector('.node.verdict')
};
const ORIG_EVIDENCE_HTML = document.getElementById('ip-evidence').innerHTML;
const ORIG_TRACE_HTML = document.getElementById('ip-trace').innerHTML;

let active = 'cpu';
let metric = 'overall';
let mode = 'data';
let sessionId = (window.crypto && crypto.randomUUID) ? crypto.randomUUID() : ('s-' + Date.now() + '-' + Math.random().toString(16).slice(2));
let sending = false;

function esc(s){return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function fmtNum(v){
  if (v === null || v === undefined || v === '') return '—';
  const n = Number(v);
  if (!Number.isFinite(n)) return String(v);
  return Math.abs(n) >= 100 ? String(Math.round(n)) : String(Math.round(n * 10) / 10);
}
function pctStr(a, b){
  if (a === null || a === undefined || b === null || b === undefined) return '—';
  const an = Number(a), bn = Number(b);
  if (!Number.isFinite(an) || !Number.isFinite(bn)) return '—';
  const m = Math.max(Math.abs(an), Math.abs(bn));
  if (!m) return '—';
  return (Math.abs(an - bn) / m * 100).toFixed(1) + '%';
}
function hostOf(url){ try { return new URL(String(url)).hostname.replace(/^www\./,''); } catch(e) { return String(url || '—').slice(0, 42); } }
function shortId(pid){ return String(pid || '').replace(/^[a-z]+\|/, ''); }
function kvOf(n){ const o = {}; (n.kv || []).forEach(([k,v]) => { o[k] = v; }); return o; }

/* 多产品对比：选品器一次最多选 4 款；接口与表格/节点图支持最多 8 款（后端上限） */
const PICK_MAX = 4;
const COMPARE_MAX = 8;
function parseNum(v){
  if (v === null || v === undefined) return null;
  const raw = String(v).trim();
  if (!raw || raw === '—' || raw === 'N/A') return null;
  const n = Number(raw);
  return Number.isFinite(n) ? n : null;
}
function deltaPair(a, b){
  if (a === null || a === undefined || b === null || b === undefined) return {delta:'—', pct:'—'};
  const an = Number(a), bn = Number(b);
  if (!Number.isFinite(an) || !Number.isFinite(bn)) return {delta:'—', pct:'—'};
  const d = an - bn;
  return {delta:(d > 0 ? '+' : d < 0 ? '−' : '') + fmtNum(Math.abs(d)), pct:pctStr(an, bn)};
}
function normalizeRow(r){
  if (!Array.isArray(r)) return r;
  return {
    name: r[0],
    cells: [
      {text:r[1], unit:r[2] || '', num:parseNum(r[1])},
      {text:r[3], unit:r[4] || '', num:parseNum(r[3])}
    ],
    winner: null, win: r[7], src: r[8], tier: r[9], delta: r[5], pct: r[6]
  };
}
function productKeys(d){
  d = d || DATA[active];
  if (d.productKeys && d.productKeys.length) return d.productKeys;
  return (d.kind === 'gpu' && !d.live) ? ['intel', 'amd'] : ['amd', 'intel'];
}
function viewProducts(d, view){
  if (view && view.products) return view.products;
  const keys = productKeys(d);
  return [
    Object.assign({}, view.p1 || {}, {key: keys[0]}),
    Object.assign({}, view.p2 || {}, {key: keys[1]})
  ];
}
function shortTitle(name){ return String(name || '').replace(/^(?:AMD|Intel|NVIDIA|Qualcomm|Apple|MediaTek)\s+/i, ''); }
function shortModel(name){
  const s0 = shortTitle(name);
  const s1 = s0.replace(/^(?:Ryzen|Core)\s+(?:Ultra\s+)?\d+\s*/i, '').trim();
  return s1 || s0;
}
function scoreNvMulti(top, name){
  return ZH
    ? `最高 <b>${esc(top)}</b> <span style="color:var(--ink-3)">·</span> ${esc(name)}`
    : `top <b>${esc(top)}</b> <span style="color:var(--ink-3)">·</span> ${esc(name)}`;
}

/* ── 视图状态 ─────────────────────────────────────── */
function setMode(m){
  mode = m;
  const d = DATA[active];
  const showEmpty = (m === 'empty') || (m === 'data' && !!d.empty);
  els.dataPane.style.display = (m === 'data' && !showEmpty) ? 'block' : 'none';
  els.empty.classList.toggle('on', showEmpty);
  els.loading.classList.toggle('on', m === 'loading');
  els.error.classList.toggle('on', m === 'error');
  document.querySelector('.graphwrap').classList.toggle('loading', m === 'loading');
  document.querySelectorAll('[data-metric]').forEach(b => b.disabled = m === 'loading');
}

function renderChips(d){
  els.chips.innerHTML = (d.chips || []).map(([k,v,acc])=>{
    const isAcc = acc === 1 || (k === 'metric' && active === 'gpu' && metric !== 'overall');
    let kk = k, vv = (k === 'metric' ? metric : v);
    if (ZH) {
      const KZ = {kind:'品类', metric:'口径', scene:'场景', cache:'缓存', ms:'耗时', warn:'警告',
        TESTS:'测试', EVAL:'评测', TRIMMED:'已裁剪', WARNING:'警告', source:'来源', graph:'图'};
      kk = KZ[k] || k;
      if (k === 'kind') vv = kindTxt(vv);
      else if (k === 'metric') vv = metricTxt(vv);
      else if (k === 'cache') vv = vv === 'HIT' ? '命中' : vv === 'MISS' ? '未命中' : vv;
      else if (k === 'ms') vv = `${vv}ms`;
      else if (k === 'warn') vv = `${vv} 条`;
      else if (k === 'TESTS') vv = String(vv).replace('pass','项通过');
      else if (k === 'TRIMMED') vv = String(vv).replace('fact','条数据');
      else if (k === 'WARNING') vv = vv === 'pinned' ? '置顶' : vv;
      else if (k === 'source') vv = vv === 'waiting' ? '等待' : vv;
    }
    return `<span class="chip ${isAcc?'acc':''}">${esc(kk)} <b>${esc(vv)}</b></span>`;
  }).join('');
}

function nodeKeys(){
  const keys = productKeys(DATA[active]);
  return {p1: keys[0], p2: keys[1]};
}

function benchOf(n, kind){
  const kv = kvOf(n);
  if (kind === 'gpu') {
    const k = Object.keys(kv).find(x => /time_spy/i.test(x));
    return {s: k ? kv[k] : '—', m: null};
  }
  return {s: kv['GB6 single'] ?? kv['GB6 单核'] ?? '—', m: kv['GB6 multi'] ?? kv['GB6 多核'] ?? '—'};
}

function buildStaticView(d){
  if (d.view) return d.view;
  if (!d.nodes) {
    d.view = {
      p1:{id:'—',title:'—',brief:'—',footL:'',footR:'—'},
      p2:{id:'—',title:'—',brief:'—',footL:'',footR:'—'},
      e1:{title: tx('GB6 single / multi','GB6 单核 / 多核'), nvHtml:'—', footL: tx('window 25 chars','窗口 25 字符'), footR: tx('guard on','守卫开启')},
      e2:{title: tx('GB6 single / multi','GB6 单核 / 多核'), nvHtml:'—', footL: tx('official page','官方页面'), footR: tx('tier 1','T1 来源')},
      fuse:{title: tx('tier preference','来源层级优先'), nvHtml: fuseNvHtml(0, 0), footL: tx('policy tier desc','策略：层级降序'), footR:''},
      score:{title:'bench-v1.1', nvHtml: scoreNvHtml('—','—'), footL:'', footR:''},
      verdict:{title:'等待对比', sub:'手机 SoC（8EE6 / 8E5 / 天玑 9500 / A19 Pro…）', footL:'', footR:''}
    };
    return d.view;
  }
  const keys = productKeys(d);
  const pa = d.nodes[keys[0]], pb = d.nodes[keys[1]];
  const gpu = d.kind === 'gpu';
  const b1 = benchOf(pa, d.kind), b2 = benchOf(pb, d.kind);
  const vF = kvOf(d.nodes.fuse), vS = kvOf(d.nodes.score), vV = kvOf(d.nodes.verdict);
  const sc = String(vS['perf'] || '—').split(' vs ');
  let vTitle, vSub;
  if (d.kind === 'gpu') { vTitle = 'Time Spy ' + (vV.delta || ''); vSub = tx('lead ', '领先 ') + (vV.lead || '—'); }
  else if (d.kind === 'cross') { vTitle = tx('Warning pinned', '警告已置顶'); vSub = '单核 ' + (vV.single || '—'); }
  else { vTitle = '多核 ' + (vV.multi || '—'); vSub = '单核 ' + (vV.single || '—'); }
  const brief = n => (n.kv || []).filter(x => ['node','cores','vram'].includes(x[0])).map(x => x[1]).join(' · ') || n.desc;
  const tierFoot = n => {
    if (!ZH) return (n.tierLabel || '').toLowerCase();
    const m = String(n.tierLabel || '').match(/^TIER (\d+)$/);
    if (m) return `T${m[1]} 来源`;
    return term(n.tierLabel || '—');
  };
  const eTitle = gpu ? tx('Time Spy overall','Time Spy 综合') : tx('GB6 single / multi','GB6 单核 / 多核');
  const eNv = b => gpu ? `<b>${esc(b.s)}</b> <span style="color:var(--ink-3)">${tx('overall','综合')}</span>` : `<b>${esc(b.s)}</b> <span style="color:var(--ink-3)">/</span> <b>${esc(b.m)}</b>`;
  const policyTxt = String(vF.policy || '').slice(0,24);
  d.view = {
    p1:{id:pa.id, title:pa.title, brief:brief(pa), footL:tierFoot(pa), footR: gpu ? ('TS '+b1.s) : ('GB6 '+b1.s+' / '+b1.m)},
    p2:{id:pb.id, title:pb.title, brief:brief(pb), footL:tierFoot(pb), footR: gpu ? ('TS '+b2.s) : ('GB6 '+b2.s+' / '+b2.m)},
    e1:{title: eTitle, nvHtml: eNv(b1),
        footL: gpu ? tx('scene time_spy','场景 time_spy') : tx('window 25 chars','窗口 25 字符'), footR: gpu ? tx('metric guard','口径守卫') : tx('guard on','守卫开启')},
    e2:{title: eTitle, nvHtml: eNv(b2),
        footL: tx('official page','官方页面'), footR: tx('tier 1','T1 来源')},
    fuse:{title: d.nodes.fuse.title === 'FUSE' ? tx('FUSE','融合') : (d.nodes.fuse.title || tx('tier preference','来源层级优先')),
      nvHtml: fuseNvHtml(vF.chosen ?? '—', vF.conflicts ?? 0),
      footL: policyTxt, footR: vF.distinct ? tx('distinct ' + vF.distinct, '去重 ' + vF.distinct) : ''},
    score:{title: d.nodes.score.title || 'bench-v1.1',
      nvHtml: scoreNvHtml(sc[0]||'—', sc[1]||'—'),
      footL: vS.weights || vS.scene || '', footR: vS.fallback || vS.metric || ''},
    verdict:{title:vTitle, sub:vSub, footL:term(d.nodes.verdict.tierNote || ''), footR:''}
  };
  return d.view;
}


/* ── 双产品节点图：按真实节点位置重绘连线 + 悬停高亮动效 ── */
const SVG_NS = 'http://www.w3.org/2000/svg';
let WIRE_EDGES = [], wireSvg = null, wireSpark = null, wireMotion = null, wireHoverEl = null, wireRaf = 0;
const wireReduced = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);

function wirePathD(x1, y1, x2, y2){
  const dx = x2 - x1;
  if (Math.abs(y2 - y1) < 1) return `M${x1},${y1} H${x2}`;
  if (dx < 28) {
    const c = Math.max(10, dx * 0.5);
    return `M${x1},${y1} C${x1 + c},${y1} ${x2 - c},${y2} ${x2},${y2}`;
  }
  const k = x1 + Math.min(Math.max(dx * 0.42, 14), 46);
  const dir = y2 > y1 ? 1 : -1;
  const r = Math.min(7, Math.abs(y2 - y1) / 2, Math.max(1, (k - x1) / 2));
  return `M${x1},${y1} H${k - r} Q${k},${y1} ${k},${y1 + dir * r} V${y2 - dir * r} Q${k},${y2} ${k + r},${y2} H${x2}`;
}

function setWireHover(nodeEl){
  wireHoverEl = nodeEl || null;
  if (!wireSvg || !WIRE_EDGES.length) return;
  wireSvg.classList.toggle('focus', !!nodeEl);
  let sparkD = '';
  WIRE_EDGES.forEach(ed => {
    const baseHot = ed.fromEl === nodeEls.score && ed.toEl === nodeEls.verdict;
    const hot = nodeEl ? (ed.fromEl === nodeEl || ed.toEl === nodeEl) : baseHot;
    ed.path.classList.toggle('hot', hot);
    if (hot && !sparkD) sparkD = ed.d;
  });
  if (wireSpark) wireSpark.style.display = sparkD ? '' : 'none';
  if (wireMotion) {
    wireMotion.setAttribute('path', sparkD || '');
    try { if (sparkD && wireMotion.beginElement) wireMotion.beginElement(); } catch (e) {}
  }
}

function redrawWires(){
  const graph = document.getElementById('graph');
  wireSvg = graph ? graph.querySelector('svg.wires') : null;
  if (!graph || !wireSvg) return;
  WIRE_EDGES = [];
  wireSpark = null; wireMotion = null;
  while (wireSvg.firstChild) wireSvg.removeChild(wireSvg.firstChild);
  if (graph.classList.contains('multi')) return;
  const gr = graph.getBoundingClientRect();
  const w = Math.round(gr.width), h = Math.round(gr.height);
  if (!w || !h) return;
  wireSvg.setAttribute('viewBox', `0 0 ${w} ${h}`);
  wireSvg.setAttribute('preserveAspectRatio', 'none');
  const specs = [
    { fromEl: nodeEls.p1, toEl: nodeEls.e1 },
    { fromEl: nodeEls.p2, toEl: nodeEls.e2 },
    { fromEl: nodeEls.e1, toEl: nodeEls.fuse, toDy: -4 },
    { fromEl: nodeEls.e2, toEl: nodeEls.fuse, toDy: 4 },
    { fromEl: nodeEls.fuse, toEl: nodeEls.score },
    { fromEl: nodeEls.score, toEl: nodeEls.verdict }
  ];
  specs.forEach(sp => {
    if (!sp.fromEl || !sp.toEl) return;
    const fr = sp.fromEl.getBoundingClientRect(), tr = sp.toEl.getBoundingClientRect();
    const x1 = Math.round((fr.right - gr.left) * 10) / 10;
    const y1 = Math.round((fr.top - gr.top + fr.height / 2) * 10) / 10;
    const x2 = Math.round((tr.left - gr.left) * 10) / 10;
    const y2 = Math.round((tr.top - gr.top + tr.height / 2 + (sp.toDy || 0)) * 10) / 10;
    const d = wirePathD(x1, y1, x2, y2);
    const p = document.createElementNS(SVG_NS, 'path');
    p.setAttribute('d', d);
    if (sp.fromEl === nodeEls.score && sp.toEl === nodeEls.verdict) p.classList.add('hot');
    wireSvg.appendChild(p);
    WIRE_EDGES.push({ fromEl: sp.fromEl, toEl: sp.toEl, path: p, d });
  });
  const base = WIRE_EDGES.find(e => e.fromEl === nodeEls.score && e.toEl === nodeEls.verdict) || WIRE_EDGES[0];
  if (base) {
    wireSpark = document.createElementNS(SVG_NS, 'circle');
    wireSpark.setAttribute('r', '2.6');
    wireSpark.setAttribute('class', 'spark');
    if (!wireReduced && base.d) {
      wireMotion = document.createElementNS(SVG_NS, 'animateMotion');
      wireMotion.setAttribute('dur', '2.6s');
      wireMotion.setAttribute('repeatCount', 'indefinite');
      wireMotion.setAttribute('path', base.d);
      wireSpark.appendChild(wireMotion);
    }
    wireSvg.appendChild(wireSpark);
  }
  setWireHover(wireHoverEl && !graph.classList.contains('multi') ? wireHoverEl : null);
}

function scheduleWires(){
  if (wireRaf) return;
  wireRaf = requestAnimationFrame(() => { wireRaf = 0; redrawWires(); });
}
if (window.ResizeObserver) {
  try { new ResizeObserver(scheduleWires).observe(document.getElementById('graph')); } catch (e) {}
}
window.addEventListener('resize', scheduleWires);

function ensureMultiGraph(products){
  const graph = document.getElementById('graph');
  let lane = graph.querySelector('.pl');
  if (!lane) {
    lane = document.createElement('div');
    lane.className = 'pl';
    graph.insertBefore(lane, nodeEls.p1);
    lane.appendChild(nodeEls.p1);
    lane.appendChild(nodeEls.p2);
  }
  nodeEls.p1.dataset.idx = '0';
  nodeEls.p2.dataset.idx = '1';
  graph.querySelectorAll('.node.product.extra').forEach(el => el.remove());
  const multi = products.length > 2;
  graph.classList.toggle('multi', multi);
  if (multi) {
    for (let i = 2; i < products.length; i++) {
      const el = document.createElement('div');
      el.className = 'node product extra';
      el.dataset.idx = String(i);
      el.tabIndex = 0;
      el.innerHTML = `<span class="port in"></span><span class="port out"></span>
        <div class="nh"><span class="tag">${tx('SRC','源')}</span> <span class="sid"></span></div>
        <div class="nt"></div><div class="nv"></div>
        <div class="nf"><span></span><span></span></div>`;
      lane.appendChild(el);
    }
  }
  const pEls = [nodeEls.p1, nodeEls.p2, ...lane.querySelectorAll('.node.product.extra')];
  products.forEach((v, i) => {
    const el = pEls[i];
    if (!el) return;
    el.dataset.node = v.key || '';
    el.querySelector('.nh').innerHTML = `<span class="tag">${tx('SRC','源')}</span> <span class="sid">${esc(shortId(v.id))}</span>`;
    el.querySelector('.nt').textContent = v.title || '—';
    const nv = el.querySelector('.nv');
    nv.textContent = v.brief || '—';
    nv.title = v.brief || '';
    const nf = el.querySelectorAll('.nf span');
    nf[0].textContent = v.footL || '';
    nf[1].textContent = v.footR || '—';
  });
  const nc = document.getElementById('nodeCount');
  const ec = document.getElementById('edgeCount');
  const nNodes = multi ? products.length + 4 : 7;
  const nEdges = multi ? products.length + 3 : 8;
  if (nc) nc.textContent = ZH ? `${nNodes} 个节点` : `${nNodes} nodes`;
  if (ec) ec.textContent = ZH ? `${nEdges} 条边` : `${nEdges} edges`;
}

function paintNodes(d){
  const view = d.view || buildStaticView(d);
  const products = viewProducts(d, view);
  const multi = products.length > 2;
  ensureMultiGraph(products);
  const paintFx = (el, v) => {
    el.querySelector('.nt').textContent = v.title || tx('EXTRACT','抽取');
    el.querySelector('.nv').innerHTML = v.nvHtml || '—';
    el.querySelector('.nv').title = el.querySelector('.nv').textContent;
    const nf = el.querySelectorAll('.nf span');
    nf[0].textContent = v.footL || '';
    nf[1].textContent = v.footR || '';
  };
  if (multi) {
    paintFx(nodeEls.e1, view.extract || view.e1 || {});
  } else {
    paintFx(nodeEls.e1, view.e1 || {});
    paintFx(nodeEls.e2, view.e2 || {});
  }
  nodeEls.fuse.querySelector('.nt').textContent = view.fuse.title;
  nodeEls.fuse.querySelector('.nv').innerHTML = view.fuse.nvHtml;
  nodeEls.fuse.querySelector('.nv').title = nodeEls.fuse.querySelector('.nv').textContent;
  let nf = nodeEls.fuse.querySelectorAll('.nf span'); nf[0].textContent = view.fuse.footL; nf[1].textContent = view.fuse.footR;
  nodeEls.score.querySelector('.nt').textContent = view.score.title;
  nodeEls.score.querySelector('.nv').innerHTML = view.score.nvHtml;
  nodeEls.score.querySelector('.nv').title = nodeEls.score.querySelector('.nv').textContent;
  nf = nodeEls.score.querySelectorAll('.nf span'); nf[0].textContent = view.score.footL; nf[1].textContent = view.score.footR;
  nodeEls.verdict.querySelector('.nt').textContent = view.verdict.title;
  nodeEls.verdict.querySelector('.nv').textContent = view.verdict.sub || '';
  nodeEls.verdict.querySelector('.nv').title = view.verdict.sub || '';
  nf = nodeEls.verdict.querySelectorAll('.nf span'); nf[0].textContent = view.verdict.footL || ''; nf[1].textContent = view.verdict.footR || '';
  document.querySelectorAll('#graph .node').forEach(el => {
    el.querySelectorAll('.nt,.nv,.nf span').forEach(x => { x.title = x.textContent; });
  });
}

function updateWarnbar(d){
  const b = els.warn.querySelector('b'), s = els.warn.querySelector('span');
  if (!d.warn) return;
  const ws = d.warnings || [];
  if (ws.length) {
    b.textContent = d.kind === 'cross' ? '跨平台对比 · 警告' : '数据警告';
    s.textContent = ' ' + ws.join('；');
  } else {
    b.textContent = '跨平台对比';
    s.textContent = ' 仅使用 Geekbench 6 单核/多核（同一 workload）。散热、功耗墙与调度差异很大，结果仅供参考，不等于实际体验。';
  }
}

function render(){
  const d = DATA[active];
  const nProd = (d.products || []).length;
  const multiTable = nProd > 2;
  els.title.innerHTML = d.title;
  els.title.classList.toggle('multi', multiTable);
  els.runId.textContent = ZH ? String(d.id || '').replace(/^LIVE RUN-/, '实时运行-') : d.id;
  els.warn.classList.toggle('on', !!d.warn);
  updateWarnbar(d);
  els.rowCount.textContent = zhCount(d.rowCount || `${d.rows.length} rows · ${d.products.length} products`);
  els.matrixHint.textContent = zhHint(d.hint || 'click row → evidence');
  els.metricBox.style.display = d.kind === 'gpu' ? 'flex' : 'none';
  renderChips(d);
  const headTxt = h => ZH ? ({'PARAMETER':'参数','SOURCE':'来源','PRODUCT A':'产品 A','PRODUCT B':'产品 B','BEST':'最佳','Δ':'差值'}[h] || h) : h;
  const table = document.getElementById('matrixTable');
  table.classList.toggle('multi', multiTable);
  table.style.minWidth = (multiTable && nProd > 4) ? Math.max(820, 480 + nProd * 120) + 'px' : '';
  const thCls = (h, i) => !multiTable ? '' : (i === 0 ? ' class="col-name"' : (h === 'BEST' ? ' class="col-win"' : (h === 'SOURCE' ? ' class="col-src"' : ' class="col-prod"')));
  els.thead.innerHTML = `<tr>${(d.head || []).map((h, i) => {
    const label = (multiTable && i >= 1 && i <= nProd) ? shortTitle(h) : headTxt(h);
    return `<th${thCls(h, i)}${i > 0 && i <= nProd ? ` title="${esc(h)}"` : ''}>${esc(label)}</th>`;
  }).join('')}</tr>`;
  els.tbody.innerHTML = d.rows.map((rawRow, i) => {
    const r = normalizeRow(rawRow);
    const nm = rowNameZh(r.name);
    const cells = r.cells || [];
    const cols = [`<td${multiTable ? ' class="col-name"' : ''} title="${esc(nm)}">${esc(nm)}</td>`];
    cells.forEach((c, idx) => {
      const best = multiTable && r.winner === idx && c.num !== null && c.num !== undefined;
      cols.push(`<td class="n${best ? ' best' : ''}">${esc(c.text)}${c.unit ? `<span class="unit">${esc(c.unit)}</span>` : ''}</td>`);
    });
    if (multiTable) {
      const winTxt = (r.winner !== null && r.winner !== undefined && r.winner >= 0 && d.products[r.winner])
        ? d.products[r.winner] : ((r.win && r.win !== '—') ? r.win : '—');
      cols.push(`<td class="win col-win" title="${esc(winTxt)}">${esc(winTxt !== '—' ? shortModel(winTxt) : '—')}</td>`);
    } else {
      let delta = r.delta, pct = r.pct;
      if (delta === undefined || pct === undefined) {
        const dp = deltaPair(cells[0] && cells[0].num, cells[1] && cells[1].num);
        delta = dp.delta; pct = dp.pct;
      }
      const cls = String(delta).startsWith('−') || String(delta).startsWith('-') ? 'down' : (String(delta).startsWith('+') ? 'up' : '');
      cols.push(`<td class="delta ${cls}">${esc(delta)}${pct !== '—' ? ` <span style="color:var(--ink-3)">${esc(pct)}</span>` : ''}</td>`);
    }
    cols.push(`<td class="src${multiTable ? ' col-src' : ''}" title="${esc(r.src || '—')}"><span class="${esc(r.tier || 't0')}">${r.tier === 't1' ? '●' : r.tier === 't2' ? '◐' : '○'}</span> ${esc(r.src || '—')}</td>`);
    return `<tr data-row="${i}" tabindex="0">${cols.join('')}</tr>`;
  }).join('');
  els.tbody.querySelectorAll('tr').forEach(tr => {
    tr.addEventListener('click', () => {
      els.tbody.querySelectorAll('tr').forEach(x => x.classList.remove('on'));
      tr.classList.add('on');
      const keys = productKeys(d);
      const r = normalizeRow(d.rows[Number(tr.dataset.row)]);
      let idx = 0;
      if (!multiTable) idx = Number(tr.dataset.row) === 0 ? 0 : 1;
      else if (r && r.winner !== null && r.winner !== undefined && r.winner >= 0) idx = r.winner;
      selectNode(keys[idx] || keys[0], false);
      els.matrixHint.textContent = tx(`row ${tr.dataset.row} → evidence chain`, `第 ${tr.dataset.row} 行 → 证据链`);
    });
  });
  paintNodes(d);
  scheduleWires();
  const keys = productKeys(d);
  selectNode(keys[0], true);
  if (d.empty) {
    els.emptyTitle.textContent = d.empty.title;
    els.emptyDesc.innerHTML = d.empty.desc;
    const sw = els.empty.querySelector('[data-metric]');
    if (sw) sw.style.display = d.kind === 'gpu' ? '' : 'none';
    setMode('empty');
  } else {
    setMode(mode === 'loading' || mode === 'error' ? mode : 'data');
  }
  const nodeInote = document.querySelector('#ip-node .inote');
  if (d.live && d.raw) {
    renderEvidencePane(d);
    renderTracePane(d);
    if (nodeInote) nodeInote.style.display = 'none';
    window.__lastPaneLive = true;
  } else if (window.__lastPaneLive) {
    document.getElementById('ip-evidence').innerHTML = ORIG_EVIDENCE_HTML;
    document.getElementById('ip-trace').innerHTML = ORIG_TRACE_HTML;
    if (nodeInote) nodeInote.style.display = '';
    window.__lastPaneLive = false;
  }
}

function selectNode(key, silent){
  const d = DATA[active];
  const n = d.nodes && d.nodes[key];
  if (!n) return;
  document.querySelectorAll('.node').forEach(x => x.classList.toggle('sel', x.dataset.node === key));
  const coreTitle = {extract: tx('EXTRACT','抽取'), fuse: tx('FUSE','融合'), verdict: tx('VERDICT','结论')}[key];
  document.getElementById('selId').textContent = n.id || '—';
  document.getElementById('insTitle').textContent = coreTitle || n.title || '—';
  document.getElementById('insDesc').textContent = term(n.desc || '');
  document.getElementById('insKv').innerHTML = (n.kv || []).map(([k,v]) => {
    const kk = ZH ? (KVKEY_ZH[k] || k) : k;
    let vv = term(v);
    if (ZH) vv = String(vv).replace(/ vs /g, ' 对 ');
    return `<dt>${esc(kk)}</dt><dd class="${/^\d/.test(String(vv))?'num':''}">${esc(vv)}</dd>`;
  }).join('');
  const ev = document.querySelector('#ip-node .ev');
  ev.querySelector('.tier').className = 'tier ' + (n.tier || 't0');
  const tlRaw = n.tierLabel || '—';
  ev.querySelector('.tier').textContent = term(ZH ? String(tlRaw).replace(/^TIER (\d+)/, '层级 $1') : tlRaw);
  ev.querySelector('.top span:last-child').textContent = term(n.tierNote || '');
  ev.querySelector('.url').textContent = n.url || '—';
  ev.querySelector('blockquote').textContent = n.quote || '';
  const hashRaw = n.hash || '';
  ev.querySelector('.hash').textContent = ZH ? String(hashRaw)
    .replace(/^conf /,'置信 ').replace(/^hash /,'哈希 ').replace(/^span /,'片段 ')
    .replace(/^weights /,'权重 ').replace(/^conflicts /,'冲突 ')
    .replace(/ · confidence /,' · 置信度 ').replace(/ · facts /,' · 事实 ') : hashRaw;
  const qbox = document.getElementById('insQuality');
  if (qbox) {
    if (n.qualityHtml) { qbox.innerHTML = n.qualityHtml; qbox.hidden = false; }
    else { qbox.innerHTML = ''; qbox.hidden = true; }
  }
  if (!silent) {
    document.querySelectorAll('.itabs button').forEach(b => b.classList.toggle('on', b.dataset.ipane === 'node'));
    document.querySelectorAll('.ipane').forEach(p => p.classList.toggle('on', p.id === 'ip-node'));
  }
  const conflicts = d.conflicts ? d.conflicts.length : Number(kvOf(d.nodes.fuse || {}).conflicts || 0);
  els.graphHint.textContent = key === 'extract' ? tx('guards: 25-char window','守卫：25 字符窗口')
    : key === 'fuse' ? tx(`${conflicts} conflicts carried`, `带入 ${conflicts} 条冲突`)
    : key === 'score' ? tx('metric-aware, no fallback','按口径区分，不跨口径回退')
    : key === 'verdict' ? tx('guarded reply · Qwen4','守卫后回复 · Qwen4')
    : tx('selection drives inspector','选中节点联动检查器');
}

/* ── 实时结果渲染 ─────────────────────────────────── */
function setActiveTab(kind){
  if (!DATA[kind]) kind = 'cpu';
  active = kind;
  document.querySelectorAll('.tab').forEach(t => t.classList.toggle('on', t.dataset.tab === kind));
  document.querySelectorAll('.sets .set[data-set]').forEach(s => s.classList.toggle('on', s.dataset.set === kind));
  if (kind !== 'gpu') {
    metric = 'overall';
    document.querySelectorAll('[data-metric]').forEach(b => b.classList.toggle('on', b.dataset.metric === 'overall'));
  }
}

function applyLegacy(result, raw, label, opts){
  if (!result || !(result.product_names || []).length) return;
  const names = result.product_names.slice(0, COMPARE_MAX);
  if (names.length < 2) return;
  const kind = (raw && raw.kind) || result.kind || active;
  const tabKind = ['cpu','gpu','soc','cross'].includes(kind) ? kind : 'cpu';
  setActiveTab(tabKind);
  if (opts && opts.metric) {
    metric = opts.metric;
  } else if (tabKind === 'gpu') {
    const rawMetric = raw && raw.scores && raw.scores.metric;
    metric = ['overall','graphics','cpu'].includes(rawMetric) ? rawMetric : 'overall';
  } else {
    metric = 'overall';
  }
  document.querySelectorAll('[data-metric]').forEach(b => b.classList.toggle('on', b.dataset.metric === metric));
  const d = DATA[active];
  d.live = true; d.raw = raw || null;
  d.conflicts = (raw && raw.conflicts) || [];
  d.warnings = (raw && raw.warnings) || result.warnings || [];
  d.quality = (raw && raw.quality) || null;
  d.products = names; d.kind = tabKind;
  d.scene = (raw && raw.scene) || result.scene || '';
  d.metric = metric;
  d.title = names.map(esc).join(' <span class="x">×</span> ');
  const multi = names.length > 2;
  d.head = ['PARAMETER', ...names, ...(multi ? ['BEST'] : ['Δ']), 'SOURCE'];
  d.view = null; d.empty = null;
  d.warn = d.warnings.length > 0;
  d.hint = 'click row → evidence';
  const trace = (raw && raw.trace) || {};
  d.trace = trace; d.label = label || 'LIVE';
  const now = new Date();
  d.id = ZH
    ? `${runTxt(label || 'LIVE')} · ${kindTxt(tabKind)} 对比 / ${now.toLocaleDateString()} ${now.toLocaleTimeString()}`
    : `${label || 'LIVE'} RUN-${tabKind.toUpperCase()} / ${now.toLocaleDateString()} ${now.toLocaleTimeString()}`;
  d.chips = [['kind', tabKind], ['metric', metric], ['scene', d.scene || '—'],
             ['cache', trace.cache_hit ? 'HIT' : 'MISS', trace.cache_hit ? 1 : 0],
             ['ms', String(Math.round(trace.latency_ms || 0))],
             ['product', String(names.length), 0],
             ...(d.warnings.length ? [['warn', String(d.warnings.length), 1]] : [])];

  const rawProducts = (raw && raw.products) || [];
  const factsOf = idx => (rawProducts[idx] || {}).facts || {};
  const cell = (idx, field) => {
    const f = factsOf(idx)[field];
    if (!f || f.value === null || f.value === undefined) return null;
    const num = Number(f.value);
    return {num: Number.isFinite(num) ? num : null, unit: f.unit || '', raw: f};
  };
  const rawDims = (raw && raw.scores && raw.scores.dimensions) || [];
  const rows = [];
  const pushRow = (labelText, cells, lower, overrides) => {
    let winIdx = -1;
    cells.forEach((c, i) => {
      if (!c || c.num === null || c.num === undefined) return;
      if (winIdx < 0) { winIdx = i; return; }
      const best = cells[winIdx].num;
      if (lower ? c.num < best : c.num > best) winIdx = i;
    });
    let src = '—', tierN = 9;
    const rawFacts = cells.map(c => c && c.raw).filter(Boolean);
    const withUrl = rawFacts.find(f => f.source_url);
    if (withUrl) src = hostOf(withUrl.source_url);
    rawFacts.forEach(f => {
      if (f.tier !== undefined && f.tier !== null) tierN = Math.min(tierN, Number(f.tier));
    });
    if (overrides && overrides.src) src = overrides.src;
    if (overrides && overrides.tier !== undefined) tierN = overrides.tier;
    rows.push({
      name: labelText,
      cells: cells.map(c => c ? {text: fmtNum(c.num), unit: c.unit || '', num: c.num} : {text:'未查到', unit:'', num:null}),
      winner: winIdx >= 0 ? winIdx : null,
      win: winIdx >= 0 ? names[winIdx] : '—',
      src: src || '—',
      tier: 't' + (tierN <= 3 ? tierN : 3)
    });
  };
  const pushFactRow = (labelText, field, lower) => {
    const cells = names.map((_, i) => cell(i, field));
    if (!cells.some(Boolean)) return;
    pushRow(labelText, cells, !!lower);
  };
  pushFactRow(tx('GB6 · single','GB6 · 单核'), 'bench.gb6.single');
  pushFactRow(tx('GB6 · multi','GB6 · 多核'), 'bench.gb6.multi');
  if (tabKind === 'soc') {
    pushFactRow('安兔兔 v11', 'bench.antutu.v11');
    pushFactRow('安兔兔 v10', 'bench.antutu.v10');
  }
  const benchKeys = new Set();
  names.forEach((_, i) => Object.keys(factsOf(i)).forEach(k => {
    if (k.startsWith('bench.3dmark.')) benchKeys.add(k);
  }));
  Array.from(benchKeys).sort().forEach(f => pushFactRow(fieldLabel(f), f));
  if (tabKind === 'gpu') {
    pushFactRow('显存', 'spec.vram_gb');
    pushFactRow('功耗 / TGP', 'spec.tdp_w', true);
    pushFactRow('制程', 'spec.node_nm', true);
  } else {
    const ctCells = names.map((_, i) => {
      const c = cell(i, 'spec.cores'), t = cell(i, 'spec.threads');
      if (!c && !t) return null;
      const display = c ? (t ? `${fmtNum(c.num)}C / ${fmtNum(t.num)}T` : `${fmtNum(c.num)} 核`) : `${fmtNum(t.num)} 线程`;
      return {num: c ? c.num : null, display};
    });
    if (ctCells.some(Boolean)) {
      let winIdx = -1;
      ctCells.forEach((c, i) => {
        if (!c || c.num === null) return;
        if (winIdx < 0 || c.num > ctCells[winIdx].num) winIdx = i;
      });
      rows.push({
        name: '核心 / 线程',
        cells: ctCells.map(c => c ? {text: c.display, unit:'', num: c.num} : {text:'未查到', unit:'', num:null}),
        winner: winIdx >= 0 ? winIdx : null,
        win: winIdx >= 0 ? names[winIdx] : '—',
        src: 'P3F PG', tier: 't1'
      });
    }
    pushFactRow('功耗', 'spec.tdp_w', true);
    pushFactRow('制程', 'spec.node_nm', true);
  }
  if (rawDims.length) {
    rawDims.forEach(dim => {
      const vals = names.map((_, i) => {
        const pid = (rawProducts[i] || {}).id;
        const v = dim.values ? dim.values[pid] : undefined;
        if (v === null || v === undefined) return null;
        const num = Number(v);
        return Number.isFinite(num) ? num : null;
      });
      if (!vals.some(v => v !== null)) return;
      let winIdx = -1;
      vals.forEach((v, i) => { if (v === null) return; if (winIdx < 0 || v > vals[winIdx]) winIdx = i; });
      const byWinner = names.findIndex((_, i) => (rawProducts[i] || {}).id === dim.winner);
      if (byWinner >= 0) winIdx = byWinner;
      rows.push({
        name: dim.dimension || '指数',
        cells: vals.map(v => v !== null ? {text: v.toFixed(1), unit:'', num: v} : {text:'—', unit:'', num:null}),
        winner: winIdx >= 0 ? winIdx : null,
        win: winIdx >= 0 ? names[winIdx] : '—',
        src: 'bench-v1.1', tier: 't1'
      });
    });
  } else {
    const letters = 'abcdefgh';
    (result.scores || []).forEach(s => {
      const nums = names.map((_, i) => {
        const v = s[letters[i]];
        if (v === null || v === undefined) return null;
        const num = Number(v);
        return Number.isFinite(num) ? num : null;
      });
      if (!nums.some(v => v !== null)) return;
      let winIdx = nums.findIndex(v => v !== null);
      nums.forEach((v, i) => { if (v !== null && winIdx >= 0 && v > nums[winIdx]) winIdx = i; });
      const byWinner = names.findIndex((_, i) => letters[i] === s.winner);
      if (byWinner >= 0) winIdx = byWinner;
      rows.push({
        name: s.dimension || '指数',
        cells: nums.map(v => v !== null ? {text: v.toFixed(1), unit:'', num: v} : {text:'—', unit:'', num:null}),
        winner: winIdx >= 0 ? winIdx : null,
        win: winIdx >= 0 ? names[winIdx] : '—',
        src: 'bench-v1.1', tier: 't1'
      });
    });
  }
  d.rows = rows;
  d.rowCount = `${rows.length} rows · ${names.length} products`;
  if (!rows.length) {
    const notes = (raw && raw.notes) || [];
    const scopeTxt = names.length > 2 ? '这些产品' : '这两个产品';
    d.empty = {
      title: ZH ? `${metricTxt(metric)}口径没有覆盖${scopeTxt}` : `${String(metric).toUpperCase()} 口径没有覆盖${scopeTxt}`,
      desc: (notes[0] ? esc(notes[0]) : '当前口径没有可用分数；按「宁缺勿错」返回 null，不拿其他口径冒充。') +
            (ZH ? ' <br>可以切回 <code>综合</code> 或换产品重新对比。' : ' <br>可以切回 <code>overall</code> 或换产品重新对比。')
    };
  }

  // —— 节点 / 检查器数据：每个产品一个节点，键名 prod0..prodN-1 ——
  const template = JSON.parse(JSON.stringify(NODE_TEMPLATE));
  const productKeysArr = names.map((_, i) => 'prod' + i);
  const nodes = {
    extract: JSON.parse(JSON.stringify(template.extract)),
    fuse: JSON.parse(JSON.stringify(template.fuse)),
    score: JSON.parse(JSON.stringify(template.score)),
    verdict: JSON.parse(JSON.stringify(template.verdict))
  };
  const productKv = idx => {
    const facts = factsOf(idx);
    const rp = rawProducts[idx] || {};
    const kv = [['product_id', rp.id || '—'], ['kind', tabKind]];
    const order = tabKind === 'gpu'
      ? ['spec.vram_gb','spec.tdp_w','spec.node_nm']
      : ['bench.gb6.single','bench.gb6.multi','bench.antutu.v11','bench.antutu.v10','spec.cores','spec.threads','spec.tdp_w','spec.node_nm'];
    const seen = new Set();
    order.forEach(f => {
      const v = facts[f];
      if (v && v.value !== null && v.value !== undefined) {
        kv.push([fieldLabel(f), fmtNum(v.value) + (v.unit ? ' ' + v.unit : '')]);
        seen.add(f);
      }
    });
    Object.keys(facts).forEach(f => {
      if (seen.has(f)) return;
      const v = facts[f];
      if (v && v.value !== null && v.value !== undefined && kv.length < 12) {
        kv.push([fieldLabel(f), fmtNum(v.value) + (v.unit ? ' ' + v.unit : '')]);
      }
    });
    const cov = rp.coverage;
    if (cov !== undefined && cov !== null) kv.push(['coverage', Math.round(cov * 100) + '%']);
    return kv;
  };
  const nodeSource = idx => {
    const facts = factsOf(idx);
    const withSrc = Object.entries(facts)
      .filter(([,f]) => f && f.source_url)
      .sort((x, y) => ((x[1].tier || 9) - (y[1].tier || 9)) || ((y[1].confidence || 0) - (x[1].confidence || 0)));
    if (!withSrc.length) {
      return {tierNum:0, tier:'t0', tierLabel: tx('NO SOURCE','无来源'), tierNote: tx('missing','缺失'), url:'—', quote:'该产品暂无可追溯来源', hash:'—'};
    }
    const [field, f] = withSrc[0];
    const t = Number(f.tier || 3);
    return {
      tierNum: t,
      tier: t <= 1 ? 't1' : t === 2 ? 't2' : 't0',
      tierLabel: tx(`TIER ${t}`, `层级 ${t}`),
      tierNote: `${f.method || 'rule'}${f.extractor ? ' · ' + f.extractor : ''}`,
      url: String(f.source_url || '—'),
      quote: (f.span ? `“${f.span}”` : `${fieldLabel(field)} ${fmtNum(f.value)} ${f.unit || ''}`).slice(0, 180),
      hash: `conf ${Number(f.confidence || 0).toFixed(2)} · ${hostOf(f.source_url)}`
    };
  };
  const quality = raw.quality || null;
  const qsum = (quality && quality.summary) || {};
  const productNodes = [];
  names.forEach((name, idx) => {
    const p = JSON.parse(JSON.stringify(NODE_TEMPLATE.amd));
    const src = nodeSource(idx), facts = factsOf(idx);
    p.title = name;
    p.desc = tx(`${tabKind.toUpperCase()} product node · P3F PG 严格信源`, `${kindTxt(tabKind)} 产品节点 · P3F PG 严格信源`);
    p.id = (rawProducts[idx] || {}).id || (result.product_ids || [])[idx] || '—';
    p.kv = productKv(idx);
    Object.assign(p, src);
    const parts = [];
    if (facts['spec.cores'] && facts['spec.threads']) {
      parts.push(`${fmtNum(facts['spec.cores'].value)}C / ${fmtNum(facts['spec.threads'].value)}T`);
    }
    ['spec.vram_gb','spec.node_nm','spec.tdp_w'].forEach(f => {
      const v = facts[f];
      if (v && v.value !== null && v.value !== undefined) {
        parts.push(fmtNum(v.value) + (f === 'spec.node_nm' ? ' nm' : f === 'spec.tdp_w' ? ' W' : ' GB'));
      }
    });
    p.brief = parts.join(' · ') || '—';
    const gs = facts['bench.gb6.single'], gm = facts['bench.gb6.multi'];
    const tierTxt = p.tierNum ? `T${p.tierNum} 来源` : '无来源';
    const footTier = ZH ? tierTxt : (() => { const t0 = String(p.tierLabel || '').replace('TIER ', '').replace('NO SOURCE', '—'); return `tier ${t0}`; })();
    if (tabKind === 'gpu') {
      const key = Object.keys(facts).find(k => k.startsWith('bench.3dmark.' + (d.scene || 'time_spy')));
      p.footR = key ? `${(SCENE_LABELS[d.scene] || d.scene || 'Time Spy').split(' ')[0]} ${fmtNum(facts[key].value)}` : '—';
      p.footL = footTier;
    } else {
      p.footR = (gs || gm) ? `GB6 ${gs ? fmtNum(gs.value) : '—'} / ${gm ? fmtNum(gm.value) : '—'}` : '—';
      p.footL = footTier;
    }
    const pq = quality && quality.products && quality.products[p.id];
    if (pq) {
      const fr = pq.freshness || {};
      const qConfs = Object.values(pq.fields || {}).map(x => Number(x.confidence)).filter(Number.isFinite);
      const qAvg = qConfs.length ? (qConfs.reduce((a, b) => a + b, 0) / qConfs.length).toFixed(2) : '—';
      const qFlags = (pq.flags || []).join(', ');
      const qAnoms = (pq.anomalies || []).length;
      p.qualityHtml = '<div><b>' + tx('Quality','质量') + '</b> · ' + tx('conf','置信') + ' ' + qAvg + ' · ' + tx('verified','严格') + ' ' + (pq.verified_facts || 0) + '/' + (pq.chosen_facts || 0) + '</div>'
        + '<div>' + tx('Freshness','新鲜度') + ': ' + tx('fresh','新鲜') + ' ' + (fr.fresh || 0) + ' · ' + tx('aging','临期') + ' ' + (fr.aging || 0) + ' · ' + tx('stale','过期') + ' ' + (fr.stale || 0) + '</div>'
        + '<div class="' + ((qFlags || qAnoms) ? 'qbad' : 'qok') + '">' + tx('Flags','监测') + ': ' + (qFlags ? esc(qFlags) : (qAnoms ? tx(qAnoms + ' anomalies', qAnoms + ' 项异常') : tx('clean','无异常'))) + '</div>';
    }
    nodes[productKeysArr[idx]] = p;
    productNodes.push(p);
  });
  d.productKeys = productKeysArr;
  d.nodes = nodes;

  const totalFacts = rawProducts.reduce((s, p) => s + Object.keys(p.facts || {}).length, 0);
  const conflictsN = d.conflicts.length;
  d.nodes.extract = {
    title: tx('EXTRACT','抽取'), desc: tx('rules.py · GB6 / GB7 / Antutu guard', 'rules.py · GB6 / GB7 / 安兔兔守卫'), id:'agent.extract.rules',
    kv:[['module','agent.extract.rules'], ['guards', tx('GB5/GB7 · Antutu v12 dropped','GB5/GB7 · 安兔兔 v12 已丢弃')], ['facts', String(totalFacts)],
        ['search_calls', String(trace.search_calls ?? 0)], ['fact_fill_ms', String((trace.stage_ms || {}).fact_fill ?? '—')],
        ['output', tx(`${d.rows.length} rows`, `${d.rows.length} 行`)]],
    tier:'t1', tierLabel: tx('UNIT','规则单元'), tierNote: tx('rule guard on','规则守卫开启'), url:'agent/extract/rules.py',
    quote:'规则优先 + 区间校验；GB5/GB7、Antutu v12 直接丢弃，宁缺勿错', hash:`weights ${trace.weights_version || 'bench-v1.1'}`
  };
  d.nodes.fuse = {
    title: tx('FUSE','融合'), desc: tx('tier preference · conflict accounting','来源层级优先 · 冲突计数'), id:'agent.fuse',
    kv:[['chosen', String(totalFacts)], ['conflicts', String(conflictsN)], ['policy', tx('tier desc, conf desc','层级降序、置信度降序')],
        ['warnings', String(d.warnings.length)], ['graph','scan_graph']],
    tier: conflictsN ? 't2' : 't1', tierLabel: conflictsN ? tx('MIXED','混合来源') : tx('CLEAN','无冲突'), tierNote:'fuse 结果落 PG',
    url:'agent/graphs/scan_graph.py',
    quote: conflictsN ? '同字段多候选 → 取高 tier 并保留冲突计数' : '无来源冲突，候选全部可追溯',
    hash:`conflicts ${conflictsN} · facts ${totalFacts}`
  };
  if (quality) {
    const qv = quality.version || 'quality-v1';
    d.nodes.extract.qualityHtml = '<div><b>' + tx('Quality checks','质量规则') + '</b> ' + esc(qv) + '</div><div>' + tx('freshness · confidence · conflict · sanity','新鲜度 · 置信度 · 冲突 · 常理') + '</div>';
    const qFresh = qsum.freshness || {};
    d.nodes.fuse.qualityHtml = '<div><b>' + tx('Quality monitor','质量监测') + '</b> ' + esc(qv) + '</div>'
      + '<div>' + tx('verified','严格') + ' ' + (qsum.verified_facts || 0) + '/' + (qsum.chosen_facts || 0) + ' · ' + tx('low conf','低置信') + ' ' + (qsum.low_confidence || 0) + '</div>'
      + '<div>' + tx('Freshness','新鲜度') + ': ' + tx('fresh','新鲜') + ' ' + (qFresh.fresh || 0) + ' · ' + tx('aging','临期') + ' ' + (qFresh.aging || 0) + ' · ' + tx('stale','过期') + ' ' + (qFresh.stale || 0) + '</div>'
      + '<div class="' + ((qsum.anomalies || qsum.high_conflicts) ? 'qbad' : 'qok') + '">' + tx('conflicts','冲突') + ' ' + (qsum.conflicts || 0) + ' (' + tx('high','高') + ' ' + (qsum.high_conflicts || 0) + ') · ' + tx('anomalies','异常') + ' ' + (qsum.anomalies || 0) + '</div>';
  }
  const dims = result.scores || [];
  const dimKv = rawDims.slice(0, 6).map(dim => {
    const vals = dim.values || {};
    const parts = names.map((_, i) => fmtNum(vals[(rawProducts[i] || {}).id]));
    return [dim.dimension, names.length > 2 ? parts.join(' / ') : parts.slice(0, 2).join(' vs ')];
  });
  d.nodes.score = {
    title: trace.weights_version || 'bench-v1.1', desc: tx('metric-aware pick_scene + normalized index','按口径选场景 + 归一化指数'), id:'agent.score',
    kv: [['scene', d.scene || '—'], ['metric', metric], ...dimKv, ['weights', trace.weights_version || 'bench-v1.1']],
    tier:'t1', tierLabel: tx('LOCKED','已锁定'), tierNote: tx('group max = 100','组内最高 100'), url:'agent/score.py',
    quote: (((raw && raw.scores && raw.scores.notes) || [])[0] || '口径不符直接 null，不回退其他口径').slice(0, 160),
    hash:`weights ${trace.weights_version || 'bench-v1.1'}`
  };
  const vtext = String((result.verdict && result.verdict.text) || '').replace(/<br\s*\/?>/gi, '\n').replace(/<[^>]+>/g, '').trim();
  d.nodes.verdict = {
    title: tx('VERDICT','结论'), desc: tx('guarded narration','受约束结论'), id:'agent.narrate',
    kv:[['model', trace.llm_model || (trace.llm ? 'Qwen4 35B-A3B' : 'template')], ['llm', trace.llm ? 'true' : 'false'],
        ['cache', trace.cache_hit ? 'HIT' : 'MISS'], ['latency', `${Math.round(trace.latency_ms || 0)} ms`],
        ['search_calls', String(trace.search_calls || 0)], ['graph', trace.graph || 'scan_graph']],
    tier:'t1', tierLabel: tx('OUTPUT','输出'), tierNote: tx('guarded reply','守卫后回复'), url:'API 12703 /api/chat',
    quote: vtext.slice(0, 200) || '—', hash: trace.trace_id || '—'
  };

  const f0 = factsOf(0), f1 = factsOf(1);
  const benchHtml = facts => {
    if (tabKind === 'gpu') {
      const key = Object.keys(facts).find(k => k.startsWith('bench.3dmark.' + (d.scene || 'time_spy')));
      const v = key ? facts[key] : null;
      return v ? `<b>${esc(fmtNum(v.value))}</b> <span style="color:var(--ink-3)">${esc(fieldLabel(key).split(' · ')[1] || tx('overall','综合'))}</span>` : '—';
    }
    const gs = facts['bench.gb6.single'], gm = facts['bench.gb6.multi'];
    if (!gs && !gm) return '—';
    return `<b>${esc(gs ? fmtNum(gs.value) : '—')}</b> <span style="color:var(--ink-3)">/</span> <b>${esc(gm ? fmtNum(gm.value) : '—')}</b>`;
  };
  const firstDim = rawDims[0];
  let firstVals = null, firstWinIdx = -1;
  let vTitle = tx('对比完成','对比完成'), vSub = names.join(tx(' vs ',' 对 '));
  if (firstDim && firstDim.values) {
    firstVals = names.map((_, i) => {
      const pid = (rawProducts[i] || {}).id;
      const v = firstDim.values[pid];
      if (v === null || v === undefined) return null;
      const num = Number(v);
      return Number.isFinite(num) ? num : null;
    });
    firstVals.forEach((v, i) => {
      if (v === null) return;
      if (firstWinIdx < 0 || v > firstVals[firstWinIdx]) firstWinIdx = i;
    });
    const byWinner = names.findIndex((_, i) => (rawProducts[i] || {}).id === firstDim.winner);
    if (byWinner >= 0) firstWinIdx = byWinner;
    if (firstWinIdx >= 0) {
      vTitle = `${firstDim.dimension}：${names.length > 2 ? shortModel(names[firstWinIdx]) : names[firstWinIdx]}`;
      vSub = names.length > 2
        ? firstVals.map(v => v === null ? '—' : fmtNum(v)).join(' · ')
        : `${fmtNum(firstVals[0])} ${tx('vs','对')} ${fmtNum(firstVals[1])}`;
    }
  } else if (dims.length && dims[0].a !== null && dims[0].a !== undefined && dims[0].b !== null && dims[0].b !== undefined) {
    const win = Number(dims[0].a) >= Number(dims[0].b) ? names[0] : names[1];
    vTitle = `${dims[0].dimension}：${win}`;
    vSub = `${fmtNum(dims[0].a)} ${tx('vs','对')} ${fmtNum(dims[0].b)}`;
  }
  let scoreNv;
  if (firstDim && firstVals && firstWinIdx >= 0) {
    scoreNv = names.length > 2
      ? scoreNvMulti(fmtNum(firstVals[firstWinIdx]), shortModel(names[firstWinIdx]))
      : scoreNvHtml(fmtNum(firstVals[0]), fmtNum(firstVals[1]));
  } else if (dims[0] && dims[0].a !== null && dims[0].a !== undefined) {
    scoreNv = scoreNvHtml(fmtNum(dims[0].a), fmtNum(dims[0].b));
  } else {
    scoreNv = tx('no comparable dim','无可比维度');
  }
  const sceneTxt = SCENE_LABELS[d.scene] || d.scene || 'Time Spy';
  const tierNums = productNodes.map(x => x.tierNum).filter(n => Number.isFinite(n) && n > 0);
  const minTier = tierNums.length ? Math.min(...tierNums) : '—';
  const eTitle = tabKind === 'gpu' ? `${sceneTxt} · ${tx('metric','口径')}` : tx('GB6 single / multi','GB6 单核 / 多核');
  const extractFootL = tabKind === 'gpu' ? tx(`scene ${d.scene || '—'}`, `场景 ${d.scene || '—'}`) : tx('window 25 chars','窗口 25 字符');
  const extractFootR = tabKind === 'gpu' ? tx(`${metric} · guard on`, `${metricTxt(metric)} · 守卫开启`) : tx('guard on','守卫开启');
  const extractView = multi ? {
    title: eTitle,
    nvHtml: `<b>${names.length}</b> <span style="color:var(--ink-3)">${tx('products','款产品')}</span> · <b>${totalFacts}</b> <span style="color:var(--ink-3)">${tx('facts','条事实')}</span>`,
    footL: extractFootL, footR: extractFootR
  } : null;
  const productViews = names.map((name, idx) => {
    const p = productNodes[idx];
    return {key: productKeysArr[idx], id:p.id, title:name, brief:p.brief, footL:p.footL, footR:p.footR};
  });
  d.view = {
    products: productViews,
    extract: extractView,
    e1: extractView || {title: eTitle, nvHtml: benchHtml(f0), footL: extractFootL, footR: extractFootR},
    e2: {title: eTitle,
        nvHtml: benchHtml(f1), footL: tx('official page','官方页面'),
        footR: minTier === '—' ? '—' : tx(`tier ${minTier}`, `T${minTier} 来源`)},
    fuse: {title: tx('tier preference','来源层级优先'),
      nvHtml: fuseNvHtml(totalFacts, conflictsN),
      footL: tx(`search ${trace.search_calls ?? 0}`, `检索 ${trace.search_calls ?? 0}`), footR: trace.graph || 'scan_graph'},
    score: {title: trace.weights_version || 'bench-v1.1',
      nvHtml: scoreNv,
      footL: dims[0] && dims[0].note ? String(dims[0].note).slice(0, 26) : tx(`${dims.length} dims`, `${dims.length} 个维度`),
      footR: tx(`metric ${metric}`, `口径 ${metricTxt(metric)}`)},
    verdict: {title: vTitle, sub: vSub,
      footL: trace.llm ? tx('Qwen4 · guarded reply','Qwen4 · 守卫后回复') : tx('template reply','模板回复'),
      footR: trace.cache_hit ? tx('cache','缓存') : `${Math.round(trace.latency_ms || 0)}ms`}
  };

  mode = 'data';
  render();
  updateRail(d);
  updateFooter(d, label);
  updateConflicts(d);
}

function renderEvidencePane(d){
  const raw = d.raw;
  if (!raw) return;
  const pane = document.getElementById('ip-evidence');
  const facts = [];
  (raw.products || []).forEach(p => Object.entries(p.facts || {}).forEach(([field, f]) => {
    if (!f || !f.source_url) return;
    facts.push({product: p.display_name, field, value: f.value, unit: f.unit || '', url: f.source_url,
      tier: f.tier || 3, conf: f.confidence, span: f.span || '', method: f.method || '', extractor: f.extractor || '',
      fresh: f.freshness || '', age: f.age_days, flags: f.flags || [], conflict: f.conflict || null, verified: f.verified});
  }));
  facts.sort((a, b) => (a.tier - b.tier) || ((b.conf || 0) - (a.conf || 0)));
  const item = f => `<div class="ev" style="margin-bottom:8px">
      <div class="top"><span class="tier ${f.tier <= 1 ? 't1' : f.tier === 2 ? 't2' : 't0'}">${tx(`TIER ${f.tier}`, `层级 ${f.tier}`)}</span>
      <span class="mono" style="font-size:9px;color:var(--ink-3)">${esc(f.product)} · ${esc(fieldLabel(f.field))}</span></div>
      <div class="url">${esc(f.url)}</div>
      <blockquote>${esc(f.span || (fmtNum(f.value) + (f.unit ? ' ' + f.unit : '')))}</blockquote>
      <div class="hash">${tx('conf ','置信 ')}${Number(f.conf || 0).toFixed(2)}${f.fresh ? ' · ' + esc(({fresh: tx('fresh','新鲜'), aging: tx('aging','临期'), stale: tx('stale','过期'), unknown: tx('unknown','未知')}[f.fresh] || f.fresh)) + (f.age !== null && f.age !== undefined ? ' ' + esc(f.age) + 'd' : '') : ''}${f.conflict ? ' · ' + esc(tx('conflict','冲突')) + ' ' + esc(typeof f.conflict === 'string' ? f.conflict : (f.conflict.severity || 'low')) : ''} · ${esc(ZH ? ({llm:'模型', rule:'规则', search:'检索', manual:'人工', browser:'浏览器'}[f.method] || f.method || '规则') : (f.method || 'rule'))}${f.extractor ? ' · ' + esc(f.extractor) : ''}${f.flags && f.flags.length ? ' · <span style="color:var(--warn)">' + esc(f.flags.join(', ')) + '</span>' : ''}</div>
    </div>`;
  pane.innerHTML = `
    <div class="iblock"><div class="k">${tx('Evidence chain','证据链')}</div>
      <div class="desc" style="margin-bottom:8px">共 ${facts.length} 条带来源事实；原文快照按 content_hash 存 PG evidence 表，电商严格信源只读抽取走 <code>/api/catalog</code>。</div>
      ${facts.length ? facts.slice(0, 8).map(item).join('') : '<div class="ev"><div class="url">本次结果没有带 source_url 的事实（多为人工校正或未检索到）。</div></div>'}
    </div>
    <div class="inote">${tx('tier：1 官方 / 2 专业库 / 3 聚合媒体 / 4 社区。verified = is_chosen 且 tier≤2 且 conf≥0.7 且带 source_url 与 evidence_span。', '层级：1 官方 / 2 专业库 / 3 聚合媒体 / 4 社区。verified（严格信源）= is_chosen 且 tier≤2 且 conf≥0.7 且带 source_url 与 evidence_span。')}</div>`;
}

function renderTracePane(d){
  const raw = d.raw;
  if (!raw) return;
  const t = raw.trace || {};
  const ms = t.stage_ms || {};
  const stageLines = Object.entries(ms).map(([k, v]) => `${k.padEnd(10)} ${String(v).padStart(7)} ms`).join('\n');
  const ff = t.fact_fill || {};
  const pane = document.getElementById('ip-trace');
  const q = raw.quality || null;
  const qs = (q && q.summary) || null;
  const qf = (qs && qs.freshness) || {};
  const qBlock = qs ? `<div class="iblock qmon"><div class="k">${tx('Quality monitor','质量监测')} · ${esc(q.version || 'quality-v1')}</div>
    <div class="qgrid">
      <div class="qcell"><span class="ql">${tx('Strict sources','严格信源')}</span><b>${qs.verified_facts ?? 0} / ${qs.chosen_facts ?? 0}</b></div>
      <div class="qcell"><span class="ql">${tx('Low confidence','低置信')}</span><b>${qs.low_confidence ?? 0}</b></div>
      <div class="qcell wide"><span class="ql">${tx('Freshness','新鲜度')}</span><b>${tx('fresh','新鲜')} ${qf.fresh ?? 0} · ${tx('aging','临期')} ${qf.aging ?? 0} · ${tx('stale','过期')} ${qf.stale ?? 0} · ${tx('unknown','未知')} ${qf.unknown ?? 0}</b></div>
      <div class="qcell"><span class="ql">${tx('Conflicts','冲突')}</span><b>${qs.conflicts ?? 0} <em>(${tx('high','高')} ${qs.high_conflicts ?? 0})</em></b></div>
      <div class="qcell"><span class="ql">${tx('Anomalies','异常')}</span><b class="${(qs.anomalies || 0) ? 'qbad' : 'qok'}">${qs.anomalies ?? 0}</b></div>
    </div>${(q.anomalies || []).length ? `<div class="qanoms">${(q.anomalies || []).slice(0, 4).map(a => '<span>' + esc(a.code + ' ' + (a.field || '')) + '</span>').join('')}</div>` : ''}</div>` : '';
  const hitTxt = t.cache_hit ? tx('HIT','命中') : tx('MISS','未命中');
  const served = t.cache_hit
    ? tx('served from ' + esc(t.cache_source || 'cache'), '来自 ' + esc(t.cache_source || 'cache'))
    : tx('written on persist', '落库时写入');
  pane.innerHTML = `
    <div class="iblock"><div class="k">${tx('LangGraph run','LangGraph 运行')}</div>
      <div class="trace">${tx('graph','图')}   scan_graph
${tx('nodes','节点')}   resolve → cache → fact_fill → scan → persist
${tx('cache','缓存')}   <span class="${t.cache_hit ? 'ok' : 'warn'}">${hitTxt}</span> · ${esc(t.cache_source || 'pipeline')}
${tx('latency','耗时')} ${Math.round(t.latency_ms || 0)} ms
${tx('trace','追踪')}   ${esc(t.trace_id || '—')}

${stageLines || '（缓存命中，未执行下游节点）'}</div></div>
    <div class="iblock"><div class="k">${tx('Fact fill / search','事实补全 / 检索')}</div>
      <div class="trace">fact_fill  ${ff.search_calls ?? 0} ${tx('calls','次调用')} · ${Math.round(ff.latency_ms || 0)} ms
${tx('scan','扫描')}       ${Math.max(0, (t.search_calls || 0) - (ff.search_calls || 0))} ${tx('calls','次调用')}
${tx('total','合计')}      ${t.search_calls ?? 0} ${tx('search calls','次检索')}
${tx('llm','模型')}        <span class="ok">${esc(t.llm_model || (t.llm ? 'Qwen4 35B-A3B' : 'template'))}</span>
${tx('schema','结构')}     ${esc(t.schema_version || '2.1')} · ${esc(t.weights_version || 'bench-v1.1')}
${tx('at','时间')}         ${esc(String(t.at || '').slice(0, 19).replace('T', ' '))}</div></div>
    ${qBlock}
    <div class="iblock"><div class="k">${tx('Redis cache','Redis 缓存')}</div>
      <div class="trace">${tx('layer','层级')}  Redis L2 → PG comparisons
ttl    86400s · <span class="${t.cache_hit ? 'ok' : ''}">${served}</span></div></div>
    <div class="inote">MCP 四工具：compare_products / get_product_facts / search_products / benchmark_ranking；电商只读严格信源：/api/catalog/products、/api/catalog/extract。</div>`;
}

function updateRail(d){
  const raw = d.raw || {};
  const t = raw.trace || {};
  const st = k => document.querySelector(`.stage[data-stage="${k}"]`);
  const set = (k, meta, cnt, warn) => {
    const el = st(k); if (!el) return;
    const m = el.querySelector('.meta'); if (m) m.textContent = meta;
    const c = el.querySelector('.cnt'); if (c) c.textContent = String(cnt);
    el.classList.toggle('warn', !!warn);
    el.classList.remove('idle');
  };
  const totalFacts = (raw.products || []).reduce((s, p) => s + Object.keys(p.facts || {}).length, 0);
  const qCount = Object.values(t.queries || {}).reduce((s, q) => s + (Array.isArray(q) ? q.length : 0), 0) || (t.search_calls || 0);
  set('ingest', tx(`DeepSeek · ${qCount} queries`, `DeepSeek · ${qCount} 条查询`), t.search_calls ?? 0, false);
  const qSum = ((raw.quality || {}).summary) || {};
  set('extract', tx('rules.py · sanity guard','rules.py · 常理守卫'), totalFacts, false);
  set('fuse', tx(`conf ${(raw.conflicts || []).length} · anom ${qSum.anomalies || 0}`, `冲突 ${(raw.conflicts || []).length} · 异常 ${qSum.anomalies || 0}`), (raw.conflicts || []).length + (qSum.anomalies || 0), ((raw.conflicts || []).length + (qSum.anomalies || 0)) > 0);
  set('score', t.weights_version || 'bench-v1.1', ((raw.scores && raw.scores.dimensions) || []).length, false);
  const llmName = String(t.llm_model || (t.llm ? 'Qwen4 35B-A3B' : 'template')).replace('qwen4-35b-a3b-compact', 'Qwen4 35B-A3B').replace('Qwen4 35B-A3B', 'Qwen4 35B');
  set('verdict', `${llmName}${t.llm ? ' · 本地' : ''}`, 1, false);
  document.querySelectorAll('.sets .set[data-set]').forEach(s => {
    const k = s.dataset.set, n = s.querySelector('.n');
    if (n && DATA[k] && DATA[k].products) n.textContent = String(DATA[k].products.length).padStart(2, '0');
  });
  document.querySelectorAll('.tab').forEach(t => {
    const k = t.dataset.tab, c = t.querySelector('.c');
    if (c && DATA[k] && DATA[k].products) c.textContent = String(DATA[k].products.length).padStart(2, '0');
  });
}

function updateFooter(d, label){
  const t = (d.raw && d.raw.trace) || {};
  document.getElementById('footRun').textContent = runTxt(label || 'LIVE');
  document.getElementById('footElapsed').textContent = (Number(t.latency_ms || 0) / 1000).toFixed(2) + 's';
  document.getElementById('footCache').textContent = t.cache_hit
    ? tx(`HIT(${String(t.cache_source || 'cache').toUpperCase()})`, `命中(${String(t.cache_source || 'cache').toUpperCase()})`)
    : tx('MISS','未命中');
  document.getElementById('footSchema').textContent = t.schema_version || '2.1';
  document.getElementById('footWeights').textContent = t.weights_version || 'bench-v1.1';
}

function updateConflicts(d){
  const btn = document.getElementById('conflictBtn');
  const n = (d.conflicts || []).length;
  btn.innerHTML = `来源冲突 <span class="mono" style="color:${n ? 'var(--warn)' : 'var(--ink-3)'}">${n}</span>`;
  const modal = document.getElementById('modal');
  const rows = (d.conflicts || []).slice(0, 10).map(c => {
    const nm = ((d.raw && d.raw.products) || []).find(p => p.id === c.product_id);
    const cand = (c.candidates || []).map(x =>
      `${fmtNum(x.value)}${x.unit || ''} [T${x.tier ?? '?'}${x.source_url ? ' · ' + hostOf(x.source_url) : ''}]`).join('  /  ');
    const sevTxt = ({high: tx('HIGH','高'), medium: tx('MED','中'), low: tx('LOW','低')}[c.severity] || tx('LOW','低'));
    const spreadTxt = c.spread_pct !== undefined && c.spread_pct !== null ? ' · ' + Math.round(Number(c.spread_pct) * 100) + '%' : '';
    return `<div class="row"><span>${esc(nm ? nm.display_name : c.product_id)} · ${esc(fieldLabel(c.field))} · ${esc(sevTxt)}${spreadTxt}</span><b>${tx('chosen','已选')} ${esc(fmtNum(c.chosen))} · ${esc(cand.slice(0, 140))}</b></div>`;
  }).join('') || '<div class="row"><span>当前结果</span><b>无来源冲突</b></div>';
  modal.innerHTML = `<h3>${tx(`SOURCE CONFLICTS / ${n}`, `来源冲突 / ${n}`)}</h3>${rows}
    <p style="color:var(--ink-3);font-size:10.5px;margin-top:10px;line-height:1.6">${tx('同一字段多条候选时 fuse 取 tier 更高、置信度更高的一条，其余候选保留在 product_facts 可回溯。', '同一字段多条候选时，融合步骤取层级更高、置信度更高的一条，其余候选保留在 product_facts 可回溯。')}</p>
    <div class="acts"><button class="btn" data-close>关闭</button><button class="btn primary" data-close>知道了</button></div>`;
  modal.querySelectorAll('[data-close]').forEach(b => { b.onclick = closeModal; });
}

/* ── 交互 ─────────────────────────────────────────── */

{
  const gEl = document.getElementById('graph');
  gEl.addEventListener('mouseover', e => {
    if (gEl.classList.contains('multi')) return;
    const n = e.target.closest('.node');
    if (!n) { if (wireHoverEl) setWireHover(null); return; }
    if (n !== wireHoverEl) setWireHover(n);
  });
  gEl.addEventListener('mouseleave', () => { if (wireHoverEl) setWireHover(null); });
}

document.getElementById('graph').addEventListener('click', e => {
  const n = e.target.closest('.node');
  if (n && n.dataset.node) selectNode(n.dataset.node, false);
});
document.getElementById('graph').addEventListener('keydown', e => {
  if (e.key !== 'Enter') return;
  const n = e.target.closest('.node');
  if (n && n.dataset.node) selectNode(n.dataset.node, false);
});
document.querySelectorAll('.tab').forEach(t => t.addEventListener('click', () => {
  const k = t.dataset.tab;
  if (!DATA[k]) return;
  setActiveTab(k);
  mode = 'data';
  render();
}));

document.querySelectorAll('[data-metric]').forEach(b => b.addEventListener('click', async () => {
  metric = b.dataset.metric;
  document.querySelectorAll('[data-metric]').forEach(x => x.classList.toggle('on', x.dataset.metric === metric));
  if (active !== 'gpu') {
    metric = 'overall';
    document.querySelectorAll('[data-metric]').forEach(x => x.classList.toggle('on', x.dataset.metric === 'overall'));
    return;
  }
  await runLive(false, {metric});
}));

document.querySelectorAll('.stage').forEach(s => {
  s.addEventListener('click', () => {
    document.querySelectorAll('.stage').forEach(x => x.classList.remove('on'));
    s.classList.add('on');
    selectNode(s.dataset.stage, false);
  });
  s.addEventListener('keydown', e => { if (e.key === 'Enter') s.click(); });
});
document.querySelectorAll('.sets .set[data-set]').forEach(s => {
  s.addEventListener('click', () => {
    const t = document.querySelector(`.tab[data-tab="${s.dataset.set}"]`);
    if (t) t.click();
  });
  s.addEventListener('keydown', e => { if (e.key === 'Enter') s.click(); });
});

document.querySelectorAll('.itabs button').forEach(b => b.addEventListener('click', () => {
  document.querySelectorAll('.itabs button').forEach(x => x.classList.remove('on'));
  b.classList.add('on');
  document.querySelectorAll('.ipane').forEach(p => p.classList.toggle('on', p.id === 'ip-' + b.dataset.ipane));
}));

/* ── 实时扫描 ─────────────────────────────────────── */
async function runLive(refresh, opts){
  opts = opts || {};
  const btn = document.getElementById(refresh ? 'rescanBtn' : 'runBtn');
  const d0 = DATA[active];
  const payload = {products: (opts.products || d0.products || []).slice(0, COMPARE_MAX), refresh: !!refresh};
  if (opts.kind) payload.kind = opts.kind;
  if (opts.scene) payload.scene = opts.scene;
  if (opts.metric) payload.metric = opts.metric;
  else if (active === 'gpu' && metric !== 'overall') payload.metric = metric;
  if (payload.products.length < 2) {
    pushMsg('agentmsg', tx('AGENT · HINT','助手 · 提示'), '先选 2–4 个产品（点「从库里选产品」或直接在对话框里说型号）。');
    return;
  }
  setMode('loading');
  btn.disabled = true;
  try {
    const res = await fetch('/api/scan/legacy', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || ('HTTP ' + res.status));
    applyLegacy(data.result, data.raw, refresh ? 'RESCAN' : 'RUN', {metric: payload.metric});
    const tr = (data.raw && data.raw.trace) || {};
    pushMsg('agentmsg', tx('AGENT · LIVE','助手 · 实时'),
      `${(data.result.product_names || []).join(tx(' vs ',' 对 '))} · ${(data.result.specs || []).length} ${tx('specs','项参数')} · ` +
      `${tr.cache_hit ? '缓存命中(' + (tr.cache_source || 'cache') + ')' : '已扫描并入库'} · ${Math.round(tr.latency_ms || 0)}ms。`);
    pick.loaded = false;
  } catch(e) {
    pushMsg('agentmsg', tx('AGENT · ERROR','助手 · 出错'), e.message || String(e));
    const b = els.error.querySelector('b'), p = els.error.querySelector('p');
    if (b) b.textContent = '扫描失败';
    if (p) p.innerHTML = `<code>${esc(e.message || String(e))}</code>`;
    setMode('error');
  } finally {
    btn.disabled = false;
  }
}

document.getElementById('runBtn').addEventListener('click', () => runLive(false));
document.getElementById('rescanBtn').addEventListener('click', () => runLive(true));
document.getElementById('retryBtn').addEventListener('click', () => { setMode('data'); runLive(false); });
document.getElementById('inspectBtn').addEventListener('click', () => {
  document.querySelectorAll('.itabs button').forEach(x => x.classList.toggle('on', x.dataset.ipane === 'evidence'));
  document.querySelectorAll('.ipane').forEach(p => p.classList.toggle('on', p.id === 'ip-evidence'));
});
document.getElementById('exportBtn').addEventListener('click', () => {
  const d = DATA[active];
  const out = d.raw ? {kind: d.kind, products: d.products, raw: d.raw} : {kind: d.kind, products: d.products, rows: d.rows};
  const blob = new Blob([JSON.stringify(out, null, 2)], {type: 'application/json'});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `p3-${d.kind}-${Date.now()}.json`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  pushMsg('agentmsg', tx('AGENT · EXPORT','助手 · 导出'), '已导出 JSON（含 products / scores / trace / conflicts）。');
});
document.getElementById('conflictBtn').addEventListener('click', () => {
  document.getElementById('scrim').classList.add('on');
  document.getElementById('modal').classList.add('on');
});
document.getElementById('scrim').onclick = closeModal;
document.querySelectorAll('[data-close]').forEach(b => { b.onclick = closeModal; });
function closeModal(){
  document.getElementById('scrim').classList.remove('on');
  document.getElementById('modal').classList.remove('on');
}
document.getElementById('mcpLink').addEventListener('click', e => {
  e.preventDefault();
  pushMsg('agentmsg', tx('AGENT · MCP','助手 · MCP'), 'http://127.0.0.1:12415/mcp · tools: compare_products, get_product_facts, search_products, benchmark_ranking。\n电商只读严格信源：/api/catalog/products · /api/catalog/extract');
});

/* ── 从库里选产品 ─────────────────────────────────── */
const pick = {items: [], selected: new Set(), loaded: false, loading: false};
function openPicker(){
  document.getElementById('pickScrim').classList.add('on');
  document.getElementById('pickModal').classList.add('on');
  loadPicker();
  setTimeout(() => { try { document.getElementById('pickQuery').focus(); } catch(e) {} }, 30);
}
function closePicker(){
  document.getElementById('pickScrim').classList.remove('on');
  document.getElementById('pickModal').classList.remove('on');
}
let pickSeq = 0;
function pickName(id){ return (pick.items.find(p => p.id === id) || {}).name || id; }
function pickKind(id){ return (pick.items.find(p => p.id === id) || {}).kind || ''; }
async function loadPicker(){
  if (pick.loaded || pick.loading) { renderPicker(); return; }
  pick.loading = true;
  const list = document.getElementById('pickList');
  list.innerHTML = '<div class="pick-empty">正在读取 P3 PG 产品目录…</div>';
  try {
    let items = [];
    try {
      const res = await fetch('/api/catalog/products?limit=200');
      if (res.ok) {
        const data = await res.json();
        items = (data.products || []).map(p => ({id: p.id, name: p.display_name, kind: p.kind, vendor: p.vendor,
          variant_label: p.variant_label, verified: p.verified_facts, chosen: p.chosen_facts}));
      }
    } catch(e) {}
    if (!items.length) {
      const res2 = await fetch('/api/products?limit=200');
      const d2 = await res2.json();
      items = (d2 || []).map(p => ({id: p.id, name: p.display_name, kind: p.kind, vendor: p.vendor,
        variant_label: p.variant_label, verified: null, chosen: null}));
    }
    pick.items = items;
    pick.loaded = true;
  } catch(e) {
    list.innerHTML = `<div class="pick-empty">读取失败：${esc(e.message || e)}</div>`;
    pick.loading = false;
    return;
  }
  pick.loading = false;
  renderPicker();
}
function pickTargetKind(){
  const ids = Array.from(pick.selected);
  if (ids.length < 2) return null;
  const kinds = ids.map(pickKind).filter(Boolean);
  if (!kinds.length) return null;
  if (new Set(kinds).size === 1) return ['cpu','gpu','soc'].includes(kinds[0]) ? kinds[0] : null;
  if (kinds.includes('gpu')) return 'invalid';
  return 'cross';
}
function updatePickCount(){
  const n = pick.selected.size;
  const count = document.getElementById('pickCount');
  const target = pickTargetKind();
  if (count) {
    const label = {cpu:'CPU', gpu:'GPU', soc:'手机 SoC', cross:'跨平台'}[target];
    count.textContent = n < 2 ? `已选 ${n} / ${PICK_MAX}`
      : target === 'invalid' ? `已选 ${n} / ${PICK_MAX} · GPU 不能与其他品类混选`
      : `已选 ${n} / ${PICK_MAX} · 将切到「${label}」`;
  }
  const btn = document.getElementById('pickRun');
  if (btn) btn.disabled = n < 2 || n > PICK_MAX || !target || target === 'invalid';
}
function renderPicker(){
  const q = (document.getElementById('pickQuery').value || '').trim().toLowerCase();
  const kind = document.getElementById('pickKind').value;
  const list = document.getElementById('pickList');
  const items = pick.items.filter(p => (!kind || p.kind === kind) &&
    (!q || p.name.toLowerCase().includes(q) || p.id.toLowerCase().includes(q)));
  if (!items.length) {
    list.innerHTML = '<div class="pick-empty">没有匹配的产品。可以在右下角 Agent 里直接问新型号，P3 会自动检索并严格入库。</div>';
    updatePickCount();
    return;
  }
  list.innerHTML = items.map(p => {
    const on = pick.selected.has(p.id);
    const dis = !on && pick.selected.size >= PICK_MAX;
    const badge = p.verified === null ? '' :
      `<span class="chip ${p.verified ? 'acc' : ''}" style="height:18px;font-size:9px">严格信源 ${p.verified}/${p.chosen ?? 0}</span>`;
    return `<label class="pick-row ${on ? 'on' : ''}" style="${dis ? 'opacity:.45;cursor:not-allowed' : ''}">
      <input type="checkbox" data-pick="${esc(p.id)}" ${on ? 'checked' : ''} ${dis ? 'disabled' : ''}>
      <span class="chip" style="height:18px;font-size:9px">${esc(String(p.kind || '').toUpperCase())}</span>
      <span class="pname">${esc(p.name)}</span>
      ${badge}
      <span class="pid">${esc(p.id)}</span>
    </label>`;
  }).join('');
  list.querySelectorAll('input[data-pick]').forEach(cb => cb.addEventListener('change', () => {
    if (cb.checked) {
      if (pick.selected.size >= PICK_MAX) { cb.checked = false; return; }
      pick.selected.add(cb.dataset.pick);
    } else {
      pick.selected.delete(cb.dataset.pick);
    }
    renderPicker();
  }));
  updatePickCount();
}
document.getElementById('pickBtn').addEventListener('click', openPicker);
document.getElementById('pickScrim').addEventListener('click', closePicker);
document.getElementById('pickCancel').addEventListener('click', closePicker);
document.getElementById('pickQuery').addEventListener('input', renderPicker);
document.getElementById('pickKind').addEventListener('change', renderPicker);
document.getElementById('pickRun').addEventListener('click', async () => {
  const ids = Array.from(pick.selected);
  if (ids.length < 2 || ids.length > PICK_MAX) return;
  const target = pickTargetKind();
  if (!target || target === 'invalid') return;
  const names = ids.map(pickName);
  closePicker();
  // 选完产品立刻切到对应品类页（不等后端返回，加载骨架也显示在该品类下）
  if (target) { setActiveTab(target); mode = 'data'; render(); }
  await runLive(false, {products: names, kind: target && target !== 'cross' ? target : undefined});
});

/* ── Agent 对话（LangGraph：understand → memory → compare/single/web_search/evidence → respond）── */
let networkMcp = true;
try {
  const savedNet = localStorage.getItem('p3_network_mcp');
  if (savedNet === '0' || savedNet === '1') networkMcp = savedNet === '1';
} catch(e) {}
const netSwitch = document.getElementById('netSwitch');
const netState = document.getElementById('netState');
function renderNetUI(){
  if (!netSwitch || !netState) return;
  netSwitch.setAttribute('aria-checked', networkMcp ? 'true' : 'false');
  netState.textContent = networkMcp
    ? tx('ON · memory → web fallback', '开启 · 先模型，不足再联网')
    : tx('OFF · model memory only', '关闭 · 仅模型知识，不联网');
  const bar = document.getElementById('netBar');
  if (bar) bar.title = networkMcp
    ? '联网 MCP 开启：先凭模型自有知识回答；没把握再联网核查；说「严格搜索 / 网上搜索」会跳过模型记忆直接联网。'
    : '联网 MCP 关闭：只使用模型自有知识回答，不发起网络检索。';
}
if (netSwitch) netSwitch.addEventListener('click', () => {
  networkMcp = !networkMcp;
  try { localStorage.setItem('p3_network_mcp', networkMcp ? '1' : '0'); } catch(e) {}
  renderNetUI();
  pushMsg('agentmsg', tx('AGENT · NET MCP', '助手 · 联网 MCP'),
    networkMcp
      ? '联网 MCP 已开启：默认先凭模型自有知识回答，没把握再联网；明确说「严格搜索 / 网上搜索 / 联网查询」会跳过模型记忆直接联网。'
      : '联网 MCP 已关闭：只凭模型自有知识回答，不发起网络检索。');
});
renderNetUI();
const agentDock = document.querySelector('.agent');
document.getElementById('agentToggle').addEventListener('click', e => {
  e.stopPropagation();
  agentDock.classList.toggle('collapsed');
  e.currentTarget.textContent = agentDock.classList.contains('collapsed') ? '+' : '−';
});
document.getElementById('agentReset').addEventListener('click', e => {
  e.stopPropagation();
  sessionId = (window.crypto && crypto.randomUUID) ? crypto.randomUUID() : ('s-' + Date.now() + '-' + Math.random().toString(16).slice(2));
  els.msgs.innerHTML = '';
  els.followups.innerHTML = '';
  pushMsg('agentmsg', tx('AGENT · NEW SESSION','助手 · 新会话'), '新会话已开始（session ' + sessionId.slice(0, 8) + '）。可以直接说：手机SOC，8EE6和8E5对比');
});

function pushMsg(kind, who, text){
  const div = document.createElement('div');
  div.className = 'msg ' + kind;
  const whoEl = document.createElement('span');
  whoEl.className = 'who';
  whoEl.textContent = who;
  div.appendChild(whoEl);
  div.appendChild(document.createTextNode(text));
  els.msgs.appendChild(div);
  els.msgs.scrollTop = els.msgs.scrollHeight;
  return div;
}
function renderFollowups(list){
  els.followups.innerHTML = '';
  (list || []).slice(0, 4).forEach(q => {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = q;
    b.addEventListener('click', () => send(q));
    els.followups.appendChild(b);
  });
}
async function send(prefill){
  if (sending) return;
  const text = (typeof prefill === 'string' ? prefill : els.chat.value).trim();
  if (!text) return;
  sending = true;
  els.chat.value = '';
  els.followups.innerHTML = '';
  pushMsg('me', tx('YOU','你'), text);
  const think = pushMsg('agentmsg', tx('AGENT · THINKING','助手 · 思考中'),
    networkMcp
      ? '正在走 LangGraph：understand → memory（模型自有知识）→ 不足再联网…'
      : '联网 MCP 已关闭：understand → memory（仅模型自有知识）…');
  const sendBtn = document.getElementById('sendBtn');
  sendBtn.disabled = true;
  try {
    const res = await fetch('/api/chat', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({message: text, session_id: sessionId, network_mcp: networkMcp})
    });
    let data = null;
    try { data = await res.json(); } catch(e) {}
    if (!res.ok) throw new Error((data && data.detail) || ('HTTP ' + res.status));
    const reply = data.reply || data.error ||
      (data.result && data.result.verdict && String(data.result.verdict.text).replace(/<[^>]+>/g, '')) || '（无回复）';
    const nodes = data.graph && data.graph.nodes ? data.graph.nodes.join(' → ') : '';
    const modeZh = {compare:'对比', single:'单品', evidence:'来源', help:'帮助', chat:'对话', memory:'模型记忆', web:'联网搜索', web_disabled:'联网已关闭'}[data.mode] || '对话';
    let whoLabel = '';
    if (!data.success && data.error === 'web_disabled') whoLabel = tx('AGENT · WEB OFF', '助手 · 联网已关闭');
    else if (!data.success) whoLabel = tx('AGENT · ERROR', '助手 · 出错');
    else if (data.path === 'memory') whoLabel = tx('AGENT · MEMORY', '助手 · 模型记忆');
    else if (data.path === 'strict_web' || data.path === 'web_direct') whoLabel = tx('AGENT · STRICT WEB', '助手 · 严格联网');
    else if (data.path === 'web_fallback' && data.web_used) whoLabel = tx('AGENT · WEB', '助手 · 联网搜索');
    else if (data.path === 'web_fallback') whoLabel = tx('AGENT · LIB', '助手 · 库内兜底');
    else if (data.mode === 'web') whoLabel = tx('AGENT · WEB', '助手 · 联网搜索');
    else whoLabel = tx(`AGENT · ${String(data.mode || 'chat').toUpperCase()}${data.from_cache ? ' · CACHE' : ''}`,
                       `助手 · ${modeZh}${data.from_cache ? ' · 缓存' : ''}`);
    think.querySelector('.who').textContent = whoLabel;
    think.lastChild.nodeValue = reply + (nodes ? `\n⟨${nodes} · ${Math.round(data.graph.latency_ms || 0)}ms⟩` : '');
    if (data.success && data.result) {
      applyLegacy(data.result, data.raw, data.from_cache ? 'CACHE' : 'CHAT');
      pick.loaded = false;
    }
    renderFollowups(data.followups || []);
  } catch(e) {
    think.querySelector('.who').textContent = tx('AGENT · ERROR','助手 · 出错');
    think.lastChild.nodeValue = `请求失败：${e.message || e}\n检查 p3v2-backend / Redis 是否在运行后重试。`;
    renderFollowups([]);
  } finally {
    sending = false;
    sendBtn.disabled = false;
    els.msgs.scrollTop = els.msgs.scrollHeight;
  }
}
document.getElementById('sendBtn').addEventListener('click', () => send());
els.chat.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); send(); } });

/* ── 启动：健康状态 + 首屏 CPU 实时数据 ─────────────── */
async function loadHealth(){
  try {
    const t0 = performance.now();
    const res = await fetch('/api/health');
    const data = await res.json();
    const ms = Math.round(performance.now() - t0);
    const redisTxt = ZH ? (data.redis === 'ok' ? '正常' : data.redis === 'down' ? '离线' : esc(data.redis || '离线')) : esc(data.redis || 'down');
    const conn = document.getElementById('connMcp');
    if (conn) conn.innerHTML = `<span class="led${data.status === 'ok' ? '' : ' amber'}"></span>MCP 12415 <span style="opacity:.5">|</span> API ${ms}ms · Redis ${redisTxt}`;
    const cacheConn = document.getElementById('connCache');
    if (cacheConn) cacheConn.innerHTML = `<span class="led${data.redis === 'ok' ? '' : ' amber'}"></span>Redis ${data.redis === 'ok' ? tx('L2 ON','L2 已启用') : tx('L2 OFF','L2 未启用')}`;
    let model = data.llm_model || '';
    if (model === 'qwen4-35b-a3b-compact') model = 'Qwen4 35B-A3B';
    const modelEl = document.getElementById('agentModel');
    if (modelEl && model) modelEl.textContent = model;
    const vm = document.querySelector('.stage[data-stage="verdict"] .meta');
    if (vm && model) vm.textContent = `${model} · 本地`;
    document.querySelectorAll('.foot [data-health]').forEach(() => {});
  } catch(e) {/* health 不可用不阻塞主流程 */}
}

function sizeBadge(){
  const el = document.getElementById('footViewport');
  if (el) el.textContent = `${window.innerWidth}×${window.innerHeight}`;
}
window.addEventListener('resize', sizeBadge);

/* 截图清单：只枚举真实状态 */
window.__UI_CAPTURE__ = {
  reset: async () => {
    closeModal(); closePicker();
    document.querySelector('.tab[data-tab="cpu"]').click();
    mode = 'data';
  },
  states: [
    {id:'data', label:'CPU 有数据'},
    {id:'gpu', label:'GPU overall', go: async () => document.querySelector('.tab[data-tab="gpu"]').click()},
    {id:'soc', label:'SoC 标签页', go: async () => document.querySelector('.tab[data-tab="soc"]').click()},
    {id:'cross', label:'跨平台警告', go: async () => document.querySelector('.tab[data-tab="cross"]').click()},
    {id:'loading', label:'RUN 加载', go: async () => setMode('loading')},
    {id:'error', label:'扫描异常', go: async () => setMode('error')},
    {id:'picker', label:'从库里选产品', go: async () => openPicker()},
    {id:'nodes', label:'节点选中', go: async () => { selectNode('fuse', false); document.querySelector('[data-ipane="trace"]').click(); }}
  ]
};

render();
sizeBadge();
loadHealth();
pushMsg('agentmsg', tx('AGENT · READY','助手 · 就绪'), '可以直接说：对比 9800X3D 和 285K / 手机SOC，8EE6和8E5对比 / 严格搜索 对比 9800X3D 和 285K。\n默认先凭模型自有知识回答，没把握再联网；右下角开关可关闭「联网 MCP」。\n也可以点标题栏「从库里选产品」，从 P3 PG 严格信源里多选（一次 2–4 款）后开始对比。');
(async () => {
  try {
    const res = await fetch('/api/scan/legacy', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({products: DATA.cpu.products.slice(0, 2), refresh: false})
    });
    const data = await res.json();
    if (res.ok && data.result) applyLegacy(data.result, data.raw, 'PG');
  } catch(e) {/* keep visual shell if backend is cold */}
})();
