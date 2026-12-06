"""
Applicant Ranker - merge sort visualiser (single file, Gradio).
Run:   pip install gradio   then   python scholarship_shortlist.py
Test:  python scholarship_shortlist.py --test        (checks the merge sort against sorted(), tests only)

Flow:  Gradio form -> validate input -> run OUR merge sort, recording every step as a "frame" ->
       embed the frames in a self-contained HTML player (sliding boxes, hover tooltip, sound, game mode).
Data structure: a list of dicts {"name", "gpa", "hours", "essay", "score"}.
No sorted()/list.sort() is used anywhere in the algorithm.
"""
import csv, html, io, json, os, sys

# ------------------------------------------------------------------ 1. SCORE
# final = 40% GPA + 25% volunteering + 35% essay, each first scaled to 0-100.
W_GPA, W_VOL, W_ESSAY = 0.40, 0.25, 0.35
VOL_CAP = 200          # hours beyond 200 earn no extra credit (stops outliers dominating)

def score_breakdown(gpa, hours, essay):
    """Return [(label, points 0-100, weight)] - used for the score and for the hover tooltip."""
    gpa_pts = gpa / 4.0 * 100                       # GPA 0-4    -> 0-100
    vol_pts = min(hours, VOL_CAP) / VOL_CAP * 100   # hours      -> 0-100 (capped)
    essay_pts = essay / 10.0 * 100                  # essay 0-10 -> 0-100
    capped = " (capped)" if hours > VOL_CAP else ""
    return [(f"GPA {gpa:g}", gpa_pts, W_GPA),
            (f"Volunteer {hours:g} h{capped}", vol_pts, W_VOL),
            (f"Essay {essay:g}", essay_pts, W_ESSAY)]

def final_score(gpa, hours, essay):
    """Weighted sum of the three 0-100 point values."""
    return round(sum(pts * w for _, pts, w in score_breakdown(gpa, hours, essay)), 2)

# --------------------------------------------------- 2. INPUT VALIDATION
def check_applicant(name, gpa, hours, essay):
    """Validate ONE applicant. Returns (applicant_dict, None) or (None, error_message)."""
    name = name.strip()
    if not name:
        return None, "name is empty."
    if not 0 <= gpa <= 4:                         # comparisons are False for NaN, so NaN is rejected too
        return None, "GPA must be between 0 and 4."
    if not 0 <= hours <= 100000:
        return None, "volunteer hours must be 0 or more."
    if not 0 <= essay <= 10:
        return None, "essay score must be between 0 and 10."
    return {"name": name, "gpa": gpa, "hours": hours, "essay": essay,
            "score": final_score(gpa, hours, essay)}, None

def parse_applicants(text):
    """Turn the text box into (list_of_applicants, list_of_error_messages)."""
    applicants, errors = [], []
    for line_no, line in enumerate(text.splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue                                   # skip blanks / comments
        parts = [p.strip() for p in line.split(",")]
        if len(parts) != 4:
            errors.append(f"Line {line_no}: expected 4 values (name, GPA, hours, essay).")
            continue
        try:
            gpa, hours, essay = float(parts[1]), float(parts[2]), float(parts[3])
        except ValueError:
            errors.append(f"Line {line_no}: GPA, hours and essay must be numbers.")
            continue
        applicant, err = check_applicant(parts[0], gpa, hours, essay)
        if err:
            errors.append(f"Line {line_no}: {err}")
        else:
            applicants.append(applicant)
    if not applicants and not errors:
        errors.append("Please enter at least one applicant.")
    return applicants, errors

def collect_applicants(count, names, gpas, hours, essays):
    """Read the first `count` form rows. Blank rows are skipped; half-filled rows are reported."""
    applicants, errors = [], []
    for i in range(count):
        name = (names[i] or "").strip()
        numbers = (gpas[i], hours[i], essays[i])
        if not name and all(v is None for v in numbers):
            continue                                              # completely empty row: ignore it
        if any(v is None for v in numbers):
            errors.append(f"Row {i + 1}: fill in GPA, volunteer hours and essay score.")
            continue
        applicant, err = check_applicant(name, *[float(v) for v in numbers])
        if err:
            errors.append(f"Row {i + 1}: {err}")
        else:
            applicants.append(applicant)
    if not applicants and not errors:
        errors.append("Please enter at least one applicant.")
    return applicants, errors

TABLE_HEADERS = ["Name", "GPA (0-4)", "Volunteer hours", "Essay (0-10)"]
MIN_ROWS = 2                                       # the table may never shrink below this

def table_shape_ok(rows):
    """True when the table still has all four columns and at least MIN_ROWS rows."""
    return len(rows) >= MIN_ROWS and all(len(r) == len(TABLE_HEADERS) for r in rows)

def as_rows(table):
    """Gradio may give a list of lists or a pandas DataFrame; always return a list of lists."""
    return table.values.tolist() if hasattr(table, "values") else [list(r) for r in table]

def to_number(cell):
    """Spreadsheet cell -> float, or None when blank. Raises ValueError for text that is not a number."""
    if cell is None:
        return None
    if isinstance(cell, str):
        cell = cell.strip()
        if not cell:
            return None
    value = float(cell)
    return None if value != value else value          # pandas stores blank cells as NaN

def table_to_applicants(table):
    """Read the spreadsheet: one row per applicant (name, GPA, hours, essay). Returns (applicants, errors)."""
    names, columns, errors = [], ([], [], []), []
    for i, row in enumerate(as_rows(table)):
        row = (list(row) + [None] * 4)[:4]
        name = "" if row[0] is None or row[0] != row[0] else str(row[0])
        values, bad = [], False
        for cell, label in zip(row[1:], ("GPA", "volunteer hours", "essay score")):
            try:
                values.append(to_number(cell))
            except ValueError:
                errors.append(f"Row {i + 1}: {label} must be a number.")
                bad = True
        if bad:                                         # already reported: treat the row as blank
            name, values = "", [None, None, None]
        names.append(name)
        for column, value in zip(columns, values):
            column.append(value)
    applicants, more = collect_applicants(len(names), names, *columns)
    if errors and not applicants and more == ["Please enter at least one applicant."]:
        more = []
    return applicants, errors + more

def number_or_text(cell):
    """A pasted cell: blank -> None, a number -> float, anything else stays text (reported later)."""
    cell = cell.strip()
    if not cell:
        return None
    try:
        return float(cell)
    except ValueError:
        return cell

def row_is_blank(row):
    """True for a row with nothing in it (None, empty text or NaN everywhere)."""
    row = (list(row) + [None] * 4)[:4]
    return all(c is None or c != c or str(c).strip() == "" for c in row)

def parse_pasted(text):
    """Text copied from Excel / Google Sheets (tab-separated; comma-separated also works) -> table rows.
    A header line copied along with the data (text where the numbers should be) is skipped."""
    if not text.strip():
        return []
    delimiter = "\t" if "\t" in text else ","
    rows = [r for r in csv.reader(io.StringIO(text.strip("\r\n")), delimiter=delimiter)
            if any(c.strip() for c in r)]
    rows = [(r + [""] * 4)[:4] for r in rows]                     # exactly four columns per row
    if rows:
        numbers = [number_or_text(c) for c in rows[0][1:]]
        if any(isinstance(v, str) for v in numbers) and not any(isinstance(v, float) for v in numbers):
            rows = rows[1:]                                       # first line is a header: skip it
    return [[r[0].strip()] + [number_or_text(c) for c in r[1:]] for r in rows]

def parse_top_n(text, count):
    """Return (n, error). N must be a whole number >= 1; N > count is clamped."""
    try:
        n = int(text)
    except ValueError:
        return None, "Number of winners must be a whole number, e.g. 5."
    if n < 1:
        return None, "Number of winners must be at least 1."
    return min(n, count), None

# -------------------------------------------------------- 3. MERGE SORT
def make_event(kind, arr, lo, hi, cmp, placed, msg):
    """One animation frame: a snapshot of the list plus what to highlight."""
    return {"kind": kind, "arr": list(arr), "lo": lo, "hi": hi,
            "cmp": cmp, "placed": placed, "msg": msg}

def merge_sort_steps(a, lo, hi, counts):
    """DIVIDE: sort a[lo:hi] (hi exclusive) in place, highest score first."""
    if hi - lo <= 1:                      # base case: 0 or 1 item is already sorted
        return
    mid = (lo + hi) // 2
    yield make_event("split", a, lo, hi, (), 0,
                     f"SPLIT positions {lo+1}-{hi} into left {lo+1}-{mid} and right {mid+1}-{hi}.")
    yield from merge_sort_steps(a, lo, mid, counts)   # sort left half
    yield from merge_sort_steps(a, mid, hi, counts)   # sort right half
    yield from merge_steps(a, lo, mid, hi, counts)    # COMBINE the two sorted halves

def merge_steps(a, lo, mid, hi, counts):
    """Merge sorted a[lo:mid] and sorted a[mid:hi] into one sorted run."""
    left, right = a[lo:mid], a[mid:hi]    # copies, so we can overwrite a safely
    out = []                              # the merged result, built front to back
    i = j = 0
    while i < len(left) and j < len(right):
        # View = merged part + unused left items + unused right items. It always
        # holds every applicant exactly once, so the bars never "lose" anyone.
        view = a[:lo] + out + left[i:] + right[j:] + a[hi:]
        pos_l = lo + len(out)                    # where left[i] sits in the view
        pos_r = pos_l + (len(left) - i)          # where right[j] sits in the view
        counts["compares"] += 1
        yield make_event("compare", view, lo, hi, (pos_l, pos_r), len(out),
                         f"COMPARE {left[i]['name']} ({left[i]['score']}) with "
                         f"{right[j]['name']} ({right[j]['score']}): higher score goes first.")
        # '>=' (not '>') takes the LEFT item on ties, which keeps the sort stable.
        if left[i]["score"] >= right[j]["score"]:
            winner = left[i]; i += 1
        else:
            winner = right[j]; j += 1
        out.append(winner)
        view = a[:lo] + out + left[i:] + right[j:] + a[hi:]
        yield make_event("place", view, lo, hi, (), len(out),
                         f"PLACE {winner['name']} into the merged run (position {lo+len(out)}).")
    out.extend(left[i:])                  # one side ran out: the rest is already in order
    out.extend(right[j:])
    a[lo:hi] = out                        # write the merged run back
    yield make_event("merged", a, lo, hi, (), hi - lo,
                     f"MERGED positions {lo+1}-{hi}: they are now in order (high to low).")

def sort_with_steps(a, counts):
    """Run the whole sort, then emit a final 'done' frame."""
    yield from merge_sort_steps(a, 0, len(a), counts)
    yield make_event("done", a, 0, len(a), (), len(a), "DONE - list sorted, Number of winners highlighted in gold.")

def merge_sort(items):
    """Non-visual helper: sorts a copy and returns it (used by the tests)."""
    a = list(items)
    for _ in sort_with_steps(a, {"compares": 0}):
        pass
    return a

def is_sorted_desc(items):
    """Post-condition check: no applicant has a lower score than the next one."""
    for k in range(len(items) - 1):
        if items[k]["score"] < items[k + 1]["score"]:
            return False
    return True

SAMPLE = """# name, GPA, volunteer hours, essay score
Amara, 3.9, 120, 8.5
Ben, 3.2, 200, 7
Chloe, 3.7, 40, 9.5
Dev, 2.9, 90, 6
Elena, 4.0, 150, 9
Farid, 3.5, 60, 7.5
Grace, 3.8, 180, 8
Hiro, 3.0, 20, 9
Isla, 3.6, 110, 8.2
Jamal, 3.3, 75, 6.5"""

# ------------------------------------------------------- 4. FRAMES, PLAYER & UI
def build_payload(apps, top_n):
    """Run merge sort and record each step as a frame the browser can replay."""
    ids = {id(a): i for i, a in enumerate(apps)}          # stable id per applicant (input order)
    data, counts = list(apps), {"compares": 0}            # `data` is sorted in place by the generator
    frames, move = [], {"mv": None}   # move: the pending 'jump' arrow for the current comparison

    def add(ev):
        view, kind, msg = ev["arr"], ev["kind"], ev["msg"]
        if kind == "compare":                             # who wins? (left wins ties: that keeps the sort stable)
            pl, pr = ev["cmp"]
            left, right = view[pl], view[pr]
            if right["score"] > left["score"]:            # the right applicant must jump to the next free slot
                move["mv"] = {"f": pr, "t": pl}
                msg += f" {right['name']} is higher, so it jumps to position {pl + 1} (follow the red arrow)."
            else:
                move["mv"] = None
                msg += f" {left['name']} is already in the next free slot (position {pl + 1}), so nothing moves."
        elif kind != "place":
            move["mv"] = None                             # the arrow lasts for the compare + place frames
        frame = {"kind": kind, "msg": msg, "n": counts["compares"], "lo": ev["lo"], "hi": ev["hi"],
                 "pl": ev["placed"], "cmp": list(ev["cmp"]), "mv": move["mv"],
                 "ids": [ids[id(view[j])] for j in ev["cmp"]]}         # the two compared applicants
        # Only the part of the row that can have changed is sent; the browser patches its own copy.
        # (It also works out the groups and colours itself, so the data stays small for long lists.)
        if kind == "start":
            frame["o"] = [ids[id(a)] for a in view]
        elif kind != "split":
            frame["o"] = [ids[id(a)] for a in view[ev["lo"]:ev["hi"]]]
        frames.append(frame)

    add(make_event("start", data, 0, 0, (), 0, "Unsorted list. Press Play or Step."))
    for ev in sort_with_steps(data, counts):
        add(ev)
    if not is_sorted_desc(data):                          # post-condition check
        raise ValueError("Sort check failed - result is not ordered.")
    apps_json = []
    for a in apps:
        rows = [f"{lbl}: {pts:.1f} pts x {w:.0%} = {pts * w:.2f}"
                for lbl, pts, w in score_breakdown(a["gpa"], a["hours"], a["essay"])]
        apps_json.append({**a, "tip": [a["name"]] + rows + [f"Final score: {a['score']}"]})
    top = [[r, a["name"], a["gpa"], a["hours"], a["essay"], a["score"]]
           for r, a in enumerate(data[:top_n], start=1)]
    return {"apps": apps_json, "frames": frames, "top": top, "topn": top_n}

PLAYER = r"""<!doctype html><meta charset="utf-8"><style>
body{font-family:Arial,sans-serif;margin:8px;color:#000;background:#fff;text-align:center}
.bar{margin:6px 0}
button{font:600 14px Arial,sans-serif;padding:9px 16px;margin:3px;border:1px solid #cbd5e1;border-radius:999px;
 background:#fff;color:#1e293b;cursor:pointer;box-shadow:0 1px 2px rgba(0,0,0,.12);
 transition:transform .12s,box-shadow .12s,background .12s,filter .12s}
button:hover{transform:translateY(-2px);box-shadow:0 4px 10px rgba(0,0,0,.18);background:#f1f5f9}
button:active{transform:translateY(0);box-shadow:0 1px 2px rgba(0,0,0,.2)}
button:focus-visible{outline:3px solid #93c5fd;outline-offset:2px}
button:disabled{opacity:.45;cursor:not-allowed;transform:none;box-shadow:none}
#play{background:linear-gradient(135deg,#2563eb,#4f46e5);border-color:#2563eb;color:#fff;min-width:112px}
#play:hover{background:linear-gradient(135deg,#1d4ed8,#4338ca)}
#skip{background:#fef3c7;border-color:#f59e0b}#skip:hover{background:#fde68a}
#what{background:#eef2ff;border-color:#c7d2fe}#what:hover{background:#e0e7ff}
#bL,#bR{font-size:16px;padding:12px 26px;color:#fff;border:0;background:linear-gradient(135deg,#047857,#10b981)}
#bR{background:linear-gradient(135deg,#b45309,#f59e0b)}
#bL:hover,#bR:hover{filter:brightness(1.1)}
.panel{max-width:820px;margin:8px auto;padding:8px 14px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:14px}
.panel label{margin:0 8px;cursor:pointer;color:#000}.panel input[type=range]{accent-color:#4f46e5;vertical-align:middle}
#score{font-weight:bold;color:#000}
#stage{position:relative;margin:0 auto;width:860px;height:430px;border:1px solid #cbd5e1;background:#fff}
.box{position:absolute;height:50px;box-sizing:border-box;border:2px solid #64748b;border-radius:6px;
 text-align:center;color:#000;font-size:12px;display:flex;flex-direction:column;justify-content:center;
 overflow:hidden;transition:left var(--dur) ease-in-out,top var(--dur) ease-in-out,background .2s}
.box b,.box span{color:#000}
.br{position:absolute;height:2px;background:#94a3b8;animation:f .5s}@keyframes f{from{opacity:0}}
#tip{position:absolute;display:none;text-align:left;width:300px;box-sizing:border-box;background:#fffbe6;border:1px solid #334155;
 padding:5px 8px;font-size:12px;line-height:16px;color:#000;pointer-events:none;z-index:9}
.sw{display:inline-block;width:14px;height:14px;border:1px solid #64748b;vertical-align:middle;margin:0 3px 0 10px}
#msg{font-weight:bold;margin:6px 0;min-height:36px}
table{border-collapse:collapse;margin:0 auto}th,td{border:1px solid #94a3b8;padding:3px 12px;color:#000}
.hide{display:none !important}
#mode{padding:50px 10px}
.card{display:inline-block;width:300px;margin:12px;padding:22px;border:2px solid #334155;border-radius:12px;
 background:#f8fafc;color:#000;cursor:pointer;vertical-align:top}
.card:hover{background:#e0f2fe}.card h3{margin:0 0 8px}
#wrap{overflow-x:auto;max-width:100%}
#arr{position:absolute;left:0;top:0;width:860px;height:430px;pointer-events:none;z-index:5}
#lesson{margin:4px auto;max-width:760px;padding:6px 10px;background:#f1f5f9;border-radius:6px;color:#000}
#code{display:inline-block;text-align:left;font:12px/18px monospace;white-space:pre;margin:8px 0;padding:6px 10px;
 border:1px solid #cbd5e1;border-radius:6px;color:#000}
#code span{display:block;padding:0 4px}#code span.on{background:#fde68a}
#modal{position:fixed;inset:0;background:rgba(0,0,0,.55);z-index:50;display:flex;align-items:center;justify-content:center}
#mbox{background:#fff;color:#000;max-width:700px;max-height:90%;overflow:auto;padding:14px 26px;border-radius:12px;text-align:left}
#mbox h2,#mbox h3{margin:10px 0 4px}#mbox p,#mbox li{line-height:1.45}#mclose{float:right}
</style>
<div class="bar"><button id="what">&#10067; What's merge sort?</button></div>
<div id="mode"><h2>Choose how to explore the merge sort</h2>
<div class="card" id="mWatch"><h3>Watch</h3>Play, step or skip through the sort and read each step.</div>
<div class="card" id="mGame"><h3>Game</h3>The sort pauses at every comparison. Decide who has the higher score and earn points.</div></div>
<div id="main" class="hide">
<div id="wrap"><div id="stage"><div id="tip"></div><svg id="arr"></svg></div></div>
<div class="bar" id="legend"></div><div id="msg"></div><div id="lesson"></div><div id="stat"></div>
<div class="panel">
<div class="bar"><button id="play">&#9654; Play</button><button id="back" title="Left arrow key">&#9198; Back</button><button id="step" title="Right arrow key">&#9197; Step</button><button id="skip">&#9193; Skip to result</button>
<button id="reset">&#8634; Reset</button><button id="chg">&#8644; Change mode</button></div>
<div class="bar"><label>Speed <input type="range" id="speed" min="1" max="10" value="6"></label>
<label><input type="checkbox" id="snd" checked>Sound</label></div>
<div class="bar hide" id="ans"><button id="bL">Left wins</button><button id="bR">Right wins</button></div>
<div class="bar hide" id="score"></div></div>
<div id="code"></div><div id="res"></div></div>
<div id="modal" class="hide"><div id="mbox"><button id="mclose">Close</button>
<h2>What is merge sort?</h2>
<p>Merge sort puts a list in order using <b>divide and conquer</b>: break a big problem into tiny ones, solve those, then combine the answers.</p>
<h3>Three steps</h3>
<ol><li><b>Divide</b> - split the list in half, again and again, until every group holds one applicant. A group of one is already sorted.</li>
<li><b>Conquer</b> - sort each half (by repeating the same idea on it).</li>
<li><b>Merge</b> - join two sorted groups into one sorted group.</li></ol>
<h3>How merging works</h3>
<p>Look only at the <b>front</b> applicant of each group (the two yellow boxes). The higher score goes next into the merged group.
If it is the right-hand applicant, it jumps left to the next free slot - that is the <b>red arrow</b>. Repeat until one group is empty, then copy the rest.</p>
<p><i>Example:</i> left group 90, 70 and right group 85, 60. Compare 90 vs 85 &rarr; take 90. Compare 70 vs 85 &rarr; take 85.
Compare 70 vs 60 &rarr; take 70. The left group is empty, so copy 60. Result: 90, 85, 70, 60.</p>
<h3>Why it is fast</h3>
<p>Halving a list of n applicants gives about log<sub>2</sub>(n) levels, and each level merges about n applicants in total, so the work is about n &times; log<sub>2</sub>(n).
Simple methods that compare every pair need about n &times; n. For 1,000 applicants that is roughly 10,000 steps instead of 1,000,000.</p>
<h3>Why it suits ranking applicants</h3>
<p>It does not need the list pre-sorted, it takes about the same time on any input, and it is <b>stable</b>: applicants with equal scores keep their original order, so ties are treated consistently.</p>
</div></div>
<script>
const D=__DATA__,A=D.apps,F=D.frames,N=A.length,GAP=12,TOP=100,RH=64;
const COL={gray:'#e2e8f0',blue:'#93c5fd',yellow:'#facc15',green:'#4ade80',gold:'#f59e0b',pale:'#bbf7d0',arrow:'#dc2626'};
const LEG=[['gray','Group waiting'],['blue','Group being split / merged'],['yellow','Being compared'],
 ['green','Placed in merged group'],['pale','Sorted group'],['arrow','Red arrow = where a box jumps to'],['gold','Number of winners (final)']];
const $=id=>document.getElementById(id), stage=$('stage'), tip=$('tip');
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
$('legend').innerHTML=LEG.map(([c,t])=>`<span class="sw" style="background:${COL[c]}"></span>${t}`).join('');
const W=Math.max(56,Math.min(90,(840-(N-1)*GAP)/N));        // box width: shrinks for long lists, never below 56px
const SW=Math.max(860,20+N*W+(N-1)*GAP),SH=TOP+(Math.ceil(Math.log2(Math.max(N,2)))+1)*RH+10;   // stage grows with N
stage.style.width=SW+'px';stage.style.height=SH+'px';$('arr').style.width=SW+'px';$('arr').style.height=SH+'px';
let k=0,timer=null,awaiting=null,resume=false,hid=new Set(),skipping=false,hov=null,looping=false,Q='',AC=null,GAME=false;
let G={pts:0,streak:0,best:0,right:0,asked:0};
const els=A.map((a,i)=>{const e=document.createElement('div');e.className='box';e.style.width=(W-4)+'px';
 const b=document.createElement('b');b.textContent=a.name.slice(0,8);e.append(b,document.createElement('span'));
 e.onmouseenter=()=>hover(i);e.onmouseleave=()=>{hov=null};stage.appendChild(e);return e;});

// ---- the browser rebuilds each frame's row order and groups from the small patches Python sent
function layout(segs,f){                                        // groups are [lo,hi,depth,is_sorted]; they always tile 0..N
 const lo=f.lo,hi=f.hi,mid=(lo+hi)>>1;
 if(f.kind==='split'){const k=segs.findIndex(s=>s[0]===lo),d=segs[k][2]+1;           // one group becomes two, one level lower
  segs.splice(k,1,[lo,mid,d,mid-lo===1],[mid,hi,d,hi-mid===1]);return;}
 if(f.kind==='compare'||f.kind==='place'||f.kind==='merged'){const k=segs.findIndex(s=>s[0]===lo);
  if(segs[k][1]===mid)segs.splice(k,2,[lo,hi,segs[k][2]-1,false]);                   // first frame of a merge: join the halves
  if(f.kind==='merged')segs[k][3]=true;}}
const ST=[];(()=>{let order=[],segs=[];
 F.forEach(f=>{
  if(f.kind==='start'){order=f.o.slice();segs=[[0,N,0,N<=1]];}
  else{if(f.o)for(let j=0;j<f.o.length;j++)order[f.lo+j]=f.o[j];layout(segs,f);}
  ST.push({o:order.slice(),s:segs.map(s=>s.slice())});});})();
function colourOf(f,x,[slo,shi,,srt]){                          // colour of the box at position x
 if(f.kind==='done')return x<D.topn?'gold':'green';
 if(f.cmp.includes(x))return 'yellow';
 if(slo===f.lo&&shi===f.hi&&f.kind!=='split')return x<slo+f.pl?'green':'blue';
 if(f.kind==='split'&&!srt&&f.lo<=slo&&shi<=f.hi)return 'blue';
 return srt?'pale':'gray';}

// ---- sound: short sine tones from the Web Audio API (starts after your first click)
const S={split:[330],compare:[520],place:[780],merged:[523,659,784],done:[523,659,784,1047],right:[660,880],wrong:[180,140]};
function play(n){if(!$('snd').checked||skipping||!S[n])return;AC=AC||new (window.AudioContext||window.webkitAudioContext)();
 AC.resume();let t=AC.currentTime;for(const fq of S[n]){const o=AC.createOscillator(),g=AC.createGain();o.frequency.value=fq;
 g.gain.setValueAtTime(.15,t);g.gain.exponentialRampToValueAtTime(.001,t+.09);o.connect(g);g.connect(AC.destination);o.start(t);o.stop(t+.1);t+=.09;}}

// ---- teaching aids: a caption and highlighted pseudocode for each kind of step
const LESSON={start:'Merge sort is divide and conquer: split the row until every group has one applicant, then merge the groups back together in order.',
 split:'DIVIDE: a group with more than one applicant is cut in half. A group of one is already sorted, so we stop splitting there.',
 compare:'MERGE: both groups are already sorted, so only their front applicants need comparing. The higher score belongs next in the merged group.',
 place:'The winner is copied into the next free slot of the merged group. Then the next two front applicants are compared.',
 merged:'Two sorted groups became one sorted group. Each level of merging touches every applicant once, and there are about log n levels, so the total work is about n log n.',
 done:'Every group has merged into one sorted row. Hover over any box to see how its score was built.'};
const CODE=['merge_sort(list):','  if list has 1 applicant: return it   # already sorted','  split the list into a left and right half',
 '  merge_sort(left half)','  merge_sort(right half)','  merge: compare the front applicant of each half','    take the higher score first',
 '  when one half is empty, copy the rest'];
const LINE={split:2,compare:5,place:6,merged:7};
$('code').innerHTML=CODE.map(l=>`<span>${esc(l)}</span>`).join('');
function drawArrow(f){                                          // red arrow: from the box that must jump to its new slot
 const svg=$('arr');svg.innerHTML='<defs><marker id="ah" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#dc2626"/></marker></defs>';
 if(!f.mv||(f.kind==='compare'&&awaiting))return;               // game mode: don't reveal the winner before the answer
 const m=f.mv,S=ST[k].s,g=S.findIndex(s=>s[0]<=m.f&&m.f<s[1]),cx=i=>10+i*W+g*GAP+(W-4)/2,y=TOP+S[g][2]*RH,x1=cx(m.f),x2=cx(m.t);
 svg.insertAdjacentHTML('beforeend',`<path d="M${x1},${y-2} C${x1},${y-48} ${x2},${y-48} ${x2},${y-6}" fill="none" stroke="#dc2626" stroke-width="3" marker-end="url(#ah)"/>`+
  `<text x="${(x1+x2)/2}" y="${y-42}" text-anchor="middle" font-size="12" font-weight="bold" fill="#000">moves to slot ${m.t+1}</text>`);}
// ---- drawing one frame: boxes get new left/top, CSS transitions make them slide
function show(f,instant){
 stage.style.setProperty('--dur',instant?'0ms':Math.min(450,(1100-$('speed').value*100)*.6)+'ms');
 const st=ST[k];                                                // row order + groups for this frame
 st.s.forEach((seg,g)=>{const [slo,shi,d]=seg;
  for(let x=slo;x<shi;x++){const i=st.o[x],e=els[i];
   e.style.left=(10+x*W+g*GAP)+'px';e.style.top=(TOP+d*RH)+'px';
   e.style.background=COL[colourOf(f,x,seg)];e.style.borderColor=f.cmp.includes(x)?'#000':'#64748b';
   e.lastChild.textContent=hid.has(i)?'?':A[i].score.toFixed(1);}});
 stage.querySelectorAll('.br').forEach(x=>x.remove());
 st.s.forEach(([lo,hi,d],g)=>{const x=document.createElement('div');x.className='br';
  x.style.cssText=`left:${10+lo*W+g*GAP}px;top:${TOP+d*RH+56}px;width:${(hi-lo)*W-4}px`;stage.appendChild(x);});
 $('msg').textContent=awaiting?Q:f.msg;
 $('stat').textContent=`Step ${k} of ${F.length-1}  |  Comparisons: ${f.n}`;
 $('lesson').textContent=awaiting?'Your turn: work out both final scores (see the formula above) and pick the higher one.':LESSON[f.kind]||'';
 document.querySelectorAll('#code span').forEach((x,i)=>x.classList.toggle('on',!awaiting&&i===LINE[f.kind]));
 drawArrow(f);
 $('back').disabled=k<=0;                                         // nothing before the first frame
 if(f.kind==='done')finish();else $('res').innerHTML='';
}
function finish(){
 $('res').innerHTML='<table><tr>'+['Rank','Name','GPA','Hours','Essay','Final score'].map(h=>`<th>${h}</th>`).join('')+'</tr>'+
  D.top.map(r=>'<tr>'+r.map(c=>`<td>${esc(c)}</td>`).join('')+'</tr>').join('')+'</table>';
 if(G.asked){const acc=Math.floor(G.right*100/G.asked);
  $('msg').textContent+=` | Game over: ${acc>=90?'GOLD - Merge Master':acc>=70?'SILVER - Sorting Apprentice':'BRONZE - Keep practising'}`+
   ` | ${G.pts} pts, ${G.right}/${G.asked} correct, best streak ${G.best}`;}
}
function updScore(){$('score').textContent=`Game: ${G.pts} pts | streak ${G.streak} | best ${G.best}`;}

// ---- hover tooltip (black text), follows the box while it slides
function hover(i){hov=i;tip.innerHTML=A[i].tip.map((t,j,a)=>j==0||j==a.length-1?`<b>${esc(t)}</b>`:esc(t)).join('<br>');
 if(!looping){looping=true;place();}}
function place(){
 if(hov===null){tip.style.display='none';looping=false;return;}
 if(hid.has(hov)){tip.style.display='none';}                  // game mode: don't leak hidden scores
 else{tip.style.display='block';const s=stage.getBoundingClientRect(),r=els[hov].getBoundingClientRect();
  tip.style.left=Math.min(Math.max(4,r.left-s.left+r.width/2-150),SW-304)+'px';
  tip.style.top=Math.max(2,r.top-s.top-tip.offsetHeight-6)+'px';}
 requestAnimationFrame(place);}

// ---- stepping, game mode and playback
function next(){
 if(awaiting||k>=F.length-1)return false;
 const f=F[++k];
 if(f.kind==='compare'&&GAME&&!skipping){           // pause and ask the player
  awaiting=f;hid=new Set(f.ids);resume=!!timer;stop();
  const [l,r]=f.ids.map(i=>A[i]),fm=a=>`${a.name} (GPA ${a.gpa}, ${a.hours} h, essay ${a.essay})`;
  Q=`YOUR TURN - who has the higher final score? ${fm(l)} vs ${fm(r)}. Score = 40% GPA + 25% hours (cap 200) + 35% essay. A tie goes to the left.`;
  $('bL').textContent='\u25c0 '+l.name+' wins';$('bR').textContent=r.name+' wins \u25b6';ui();}
 show(f);play(f.kind);
 return !awaiting&&k<F.length-1;}
function answer(left){
 const [l,r]=awaiting.ids.map(i=>A[i]),ok=(l.score>=r.score)===left;   // ties go left (stable sort)
 G.asked++;
 if(ok){G.right++;G.streak++;G.best=Math.max(G.best,G.streak);G.pts+=10+2*Math.min(G.streak,5);}
 else{G.streak=0;G.pts=Math.max(0,G.pts-5);}
 awaiting=null;hid=new Set();ui();
 next();                                                        // reveals the PLACE step
 $('msg').textContent=(ok?'Correct! ':'Not quite. ')+`${l.name} = ${l.score}, ${r.name} = ${r.score}`;
 updScore();play(ok?'right':'wrong');if(resume)startTimer();}
function back(){                                                // step backwards: replay the previous frame
 if(k<=0||awaiting)return;stop();k--;show(F[k]);}
function startTimer(){stop();timer=setInterval(()=>{if(!next())stop();},1100-$('speed').value*100);$('play').textContent='\u23f8 Pause';}
function stop(){clearInterval(timer);timer=null;$('play').textContent='\u25b6 Play';}
function reset(){stop();k=0;awaiting=null;hid=new Set();G={pts:0,streak:0,best:0,right:0,asked:0};updScore();
 $('res').innerHTML='';ui();show(F[0],true);}
$('play').onclick=()=>{if(awaiting)return;if(timer)stop();else{if(k>=F.length-1)reset();startTimer();}};
$('step').onclick=()=>{if(k>=F.length-1)reset();next();};
$('skip').onclick=()=>{stop();if(k>=F.length-1)reset();skipping=true;while(!awaiting&&k<F.length-1)next();skipping=false;};
$('reset').onclick=reset;$('back').onclick=back;$('bL').onclick=()=>answer(true);$('bR').onclick=()=>answer(false);
$('speed').onchange=()=>{if(timer)startTimer();};
// ---- mode screen, and hiding buttons that cannot be used right now
function ui(){const q=!!awaiting;
 $('ans').classList.toggle('hide',!q);                          // answer buttons: only while a question is open
 $('score').classList.toggle('hide',!GAME);                     // score line: game mode only
 $('play').classList.toggle('hide',q);$('step').classList.toggle('hide',q);   // nothing to play while waiting
 $('skip').classList.toggle('hide',q||GAME);
 $('back').classList.toggle('hide',q||GAME);}   // going back would undo answered questions                   // skipping would bypass the game
function choose(g){GAME=g;$('mode').classList.add('hide');$('main').classList.remove('hide');reset();}
$('mWatch').onclick=()=>choose(false);$('mGame').onclick=()=>choose(true);
$('chg').onclick=()=>{stop();$('main').classList.add('hide');$('mode').classList.remove('hide');};
// ---- "What's merge sort?" popup
const closeModal=()=>$('modal').classList.add('hide');
$('what').onclick=()=>$('modal').classList.remove('hide');
$('mclose').onclick=closeModal;$('modal').onclick=e=>{if(e.target.id==='modal')closeModal();};
document.onkeydown=e=>{                                         // keyboard: Esc closes popup, arrows step back/forward
 if(e.key==='Escape')closeModal();
 const usable=b=>b.offsetParent!==null&&!b.disabled&&$('modal').classList.contains('hide');
 if(e.key==='ArrowLeft'&&usable($('back')))$('back').click();
 if(e.key==='ArrowRight'&&usable($('step')))$('step').click();};
reset();
</script>"""

def player_html(payload):
    """Wrap the player in an iframe (srcdoc) so its script runs inside Gradio's page."""
    data = json.dumps(payload).replace("</", "<\\/")      # keep user text from closing the <script>
    doc = PLAYER.replace("__DATA__", data)
    n = len(payload["apps"])
    stage_h = 110 + 64 * ((max(n, 2) - 1).bit_length() + 1)     # same size the player gives its stage
    return (f'<iframe srcdoc="{html.escape(doc, quote=True)}" '
            f'style="width:100%;height:{stage_h + 380}px;border:0"></iframe>')

def build_ui():
    import gradio as gr
    sample = [[a["name"], a["gpa"], a["hours"], a["essay"]] for a in parse_applicants(SAMPLE)[0]]
    blank = lambda n: [["", None, None, None] for _ in range(n)]

    def run(table, top_n):
        apps, errors = table_to_applicants(table)                  # all input checks live in this function
        count, err = parse_top_n(str(int(top_n or 1)), len(apps)) if apps else (None, None)
        if err:
            errors.append(err)
        if errors:
            raise gr.Error("Please fix your input:\n" + "\n".join(errors[:8]))
        try:
            return player_html(build_payload(apps, count))
        except ValueError as exc:
            raise gr.Error(str(exc))

    with gr.Blocks(title="Applicant Ranker - Merge Sort") as demo:
        gr.HTML("<div style='text-align:center'><h1>Applicant Ranker - merge sort visualiser</h1>"
                "<p><b>Final score</b> = 40% GPA + 25% volunteer hours (capped at 200) + 35% essay, each scaled 0-100.</p>"
                "<p>Fill in the table like a spreadsheet: one row per applicant (name, GPA 0-4, volunteer hours, essay 0-10). "
                "Click a cell to edit it, paste rows copied from Excel (into the paste box, or straight into the table), clear several selected cells at once with the Delete key, and add as many applicants as you like (the table always keeps its four columns, its titles and at least 2 rows). "
                "Then choose N, press <b>Sort and visualise</b>, and pick <b>Watch</b> or <b>Game</b>. "
                "Hover over a box to see its score breakdown. Red arrows show where a box jumps to, and the "
                "<b>What's merge sort?</b> button gives a short lesson. Long lists scroll sideways.</p></div>")
        with gr.Row():
            with gr.Column(scale=1):
                pass                                          # empty side columns keep the page centred
            with gr.Column(scale=6):
                grid = dict(value=sample, headers=TABLE_HEADERS,
                            datatype=["str", "number", "number", "number"], type="array", interactive=True,
                            wrap=True, label="Applicants (click a cell to edit; empty rows are ignored)")
                try:        # newer Gradio: column_count / column_limits; rows can be added in the UI by default
                    table = gr.Dataframe(**grid, row_count=len(sample), row_limits=(MIN_ROWS, None),
                                         column_count=4, column_limits=(4, 4), show_row_numbers=True)
                except TypeError:   # older Gradio used col_count / row_count tuples instead
                    table = gr.Dataframe(**grid, row_count=(len(sample), "dynamic"), col_count=(4, "fixed"))
                last = gr.State(sample)                   # last valid table, used to undo a forbidden edit
                with gr.Row():
                    add = gr.Button("+ Add 5 empty rows")
                    load = gr.Button("Load sample data")
                    clear = gr.Button("Clear all values (keep the rows)")
                with gr.Accordion("Paste from Excel or Google Sheets", open=True):
                    paste_box = gr.Textbox(lines=4, label="Copy cells in your spreadsheet, then paste them here",
                                           placeholder="Name <tab> GPA <tab> Hours <tab> Essay  (a header line is skipped)")
                    paste_mode = gr.Radio(["Replace the table", "Add to the end"], value="Replace the table",
                                          label="When I press the button")
                    paste_btn = gr.Button("Paste into table")
                top_n = gr.Number(value=3, precision=0, minimum=1, label="Show Number of winners")
                go = gr.Button("Sort and visualise", variant="primary")
            with gr.Column(scale=1):
                pass
        out = gr.HTML()
        add.click(lambda t: as_rows(t) + blank(5), table, table)     # keep what is typed, append blank rows
        load.click(lambda: sample, None, table)
        clear.click(lambda t: blank(max(len(as_rows(t)), MIN_ROWS)), table, table)   # empty the cells, keep the rows

        def paste_into(t, text, mode):
            new = parse_pasted(text)
            if not new:
                raise gr.Error("Nothing to paste yet: copy some cells in your spreadsheet, then paste them into the box.")
            rows = new if mode == "Replace the table" else [r for r in as_rows(t) if not row_is_blank(r)] + new
            return rows + blank(MIN_ROWS - len(rows)), ""                              # pad to the 2-row minimum, empty the box

        paste_btn.click(paste_into, [table, paste_box, paste_mode], [table, paste_box])
        skip = getattr(gr, "skip", None) or gr.update              # "leave the table alone"

        def keep_shape(t, last_ok):
            rows = as_rows(t)
            if table_shape_ok(rows):
                return skip(), rows                                 # fine: just remember it as the last good table
            return gr.Dataframe(value=last_ok, headers=TABLE_HEADERS), last_ok   # undo, and put the titles back

        table.change(keep_shape, [table, last], [table, last], show_progress="hidden")
        go.click(run, [table, top_n], out)
    return demo

# ----------------------------------------------------------------- 7. TESTS
def run_tests():
    """Validate against sorted() - allowed here because this is only a test."""
    import random
    random.seed(1)
    for size in [1, 2, 3, 7, 30]:
        for _ in range(200):
            items = [{"name": f"p{k}", "score": random.choice([50, 60, 70, 80, random.random() * 100])}
                     for k in range(size)]                      # includes deliberate ties
            expected = sorted(items, key=lambda x: -x["score"])  # stable reference
            assert merge_sort(items) == expected, "merge sort result differs"
    assert final_score(4.0, 200, 10) == 100 and final_score(0, 0, 0) == 0
    assert abs(sum(p * w for _, p, w in score_breakdown(3.5, 60, 7.5)) - final_score(3.5, 60, 7.5)) < 0.01
    assert parse_applicants("A, 5, 1, 1")[1], "bad GPA should be rejected"
    assert collect_applicants(3, ["A", "", "C"], [3.5, None, 3.0], [10, None, 5], [8, None, 7])[0][1]["name"] == "C"  # blank row skipped
    assert collect_applicants(1, ["A"], [3.5], [None], [8])[1], "half-filled row must be reported"
    assert collect_applicants(1, ["", ], [3.5], [1], [8])[1], "missing name must be reported"
    assert check_applicant("A", float("nan"), 1, 1)[1], "NaN must be rejected"
    assert table_to_applicants([["A", 3.5, 10, 8], ["", None, None, None], ["B", "3.0", "5", " 7 "]])[0][1]["gpa"] == 3.0
    assert table_to_applicants([["A", "abc", 1, 1]])[1] == ["Row 1: GPA must be a number."]
    assert table_to_applicants([["A", float("nan"), 1, 1]])[1], "NaN = blank cell -> half-filled row reported"
    assert table_to_applicants([["", None, None, None]])[1] == ["Please enter at least one applicant."]
    assert len(table_to_applicants([[f"p{i}", 3, i, 5] for i in range(500)])[0]) == 500   # no applicant limit
    assert table_shape_ok([["A", 1, 2, 3], ["B", 1, 2, 3]]) and not table_shape_ok([["A", 1, 2, 3]])
    assert not table_shape_ok([["A", 1, 2], ["B", 1, 2]]), "a deleted column must be rejected"
    pasted = "Name\tGPA\tHours\tEssay\r\n\"Smith, Jo\"\t3.5\t120\t8\r\n\r\nLee\t3,9\t40\t\r\n"
    assert parse_pasted(pasted) == [["Smith, Jo", 3.5, 120.0, 8.0], ["Lee", "3,9", 40.0, None]], parse_pasted(pasted)
    assert parse_pasted("A, 3.5, 10, 8\nB, 3.0, 5, 7") == [["A", 3.5, 10.0, 8.0], ["B", 3.0, 5.0, 7.0]]
    assert parse_pasted("A\t3.5\t10") == [["A", 3.5, 10.0, None]] and parse_pasted("  \n ") == []
    assert row_is_blank(["", None, float("nan"), " "]) and not row_is_blank(["A", None, None, None])
    assert table_to_applicants(parse_pasted(pasted))[1] == ["Row 2: GPA must be a number."]
    assert parse_top_n("x", 5)[1] and parse_top_n("9", 5)[0] == 5
    print("All tests passed.")

# ------------------------------------------------------------------ 8. LAUNCH
if __name__ == "__main__":
    if "--test" in sys.argv:
        run_tests()
    else:
        demo = build_ui()
        demo.launch(
            server_name="0.0.0.0",                          # listen on all network interfaces
            server_port=int(os.environ.get("PORT", 7860))   # use the PORT environment variable if set
        )
