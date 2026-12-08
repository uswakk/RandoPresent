"""
RandoPresent(TM) - The Attendance System Nobody Asked For.
Run:  pip install flask  &&  python app.py   ->  http://localhost:5000

Flow: add students (CSV or manually) -> optionally configure bias -> click "Mark students".
Marking is random, final, and locked. There is no edit or delete. That's the feature.
"""
import csv, io, random, sqlite3
from datetime import datetime
from flask import Flask, request, redirect, render_template_string, g, abort

app = Flask(__name__)
DB = "attendance.db"

DEFAULTS = {
    "bias_on": "0",
    "gender_target": "none",   # none / male / female / other
    "gender_strength": "20",   # percentage points taken off the present-chance
    "age_min": "0",
    "age_max": "0",
    "age_strength": "20",
}

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
        g.db.execute("""CREATE TABLE IF NOT EXISTS students(
            sid TEXT PRIMARY KEY, name TEXT, gender TEXT, age INTEGER,
            status TEXT DEFAULT 'PENDING', chance INTEGER, reason TEXT, locked_at TEXT)""")
        g.db.execute("CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT)")
        # Fix rows saved by older versions of this app (status was NULL -> showed "None")
        g.db.execute("UPDATE students SET status='PENDING' WHERE status IS NULL")
        g.db.commit()
    return g.db

@app.teardown_appcontext
def close(_):
    d = g.pop("db", None)
    if d: d.close()

def get_settings():
    s = dict(DEFAULTS)
    for r in db().execute("SELECT k, v FROM settings"):
        s[r["k"]] = r["v"]
    return s

def add_student(name, sid, gender, age):
    # INSERT OR IGNORE: re-adding an existing ID does nothing (no rerolls!)
    db().execute(
        "INSERT OR IGNORE INTO students(sid,name,gender,age) VALUES (?,?,?,?)",
        (sid, name, (gender or "other").strip().lower(), age))

def mark_all():
    s = get_settings()
    pending = db().execute("SELECT * FROM students WHERE status='PENDING'").fetchall()
    for st in pending:
        chance = 50
        reasons = ["Fair coin flip"]
        if s["bias_on"] == "1":
            if s["gender_target"] != "none" and st["gender"] == s["gender_target"]:
                pts = int(s["gender_strength"])
                chance -= pts
                reasons.append(f"Gender bias against {st['gender']}: -{pts} pts")
            amin, amax = int(s["age_min"]), int(s["age_max"])
            if amax > 0 and amin <= st["age"] <= amax:
                pts = int(s["age_strength"])
                chance -= pts
                reasons.append(f"Age bias against {amin}-{amax}: -{pts} pts")
        chance = max(1, min(99, chance))
        present = random.randint(1, 100) <= chance
        db().execute(
            "UPDATE students SET status=?, chance=?, reason=?, locked_at=? WHERE sid=?",
            ("PRESENT" if present else "ABSENT", chance, "; ".join(reasons),
             datetime.now().strftime("%H:%M:%S"), st["sid"]))
    db().commit()
    return len(pending)

PAGE = """
<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>RandoPresent</title>
<style>
 :root{--ink:#1d1d1f;--yellow:#ffd23f;--cream:#fff8dc;--green:#b8f2b0;--red:#ffb8b8;--blue:#bfe3ff;--muted:#6b6b6b}
 *{box-sizing:border-box}
 body{font-family:"Comic Sans MS","Comic Neue",cursive;color:var(--ink);margin:0;padding:1.5rem 1rem 3rem;
  background:var(--cream);background-image:radial-gradient(#f3e2a0 1.5px,transparent 1.5px);background-size:22px 22px}
 .wrap{max-width:900px;margin:0 auto}
 header{text-align:center;margin-bottom:1.2rem}
 h1{margin:0;font-size:2.4rem}
 h1 span{display:inline-block;animation:wob 3s ease-in-out infinite}
 @keyframes wob{0%,100%{transform:rotate(-8deg)}50%{transform:rotate(8deg)}}
 .tag{margin:.3rem 0 0;color:var(--muted)}
 .card{background:#fff;border:3px solid var(--ink);border-radius:16px;box-shadow:5px 5px 0 var(--ink);
  padding:1rem 1.2rem;margin:1.1rem 0}
 .card h2{margin:0 0 .7rem;font-size:1.2rem;display:flex;align-items:center;gap:.6rem}
 .step{background:var(--yellow);border:2px solid var(--ink);border-radius:50%;width:2rem;height:2rem;
  display:inline-grid;place-items:center;font-size:1rem;flex:none}
 .row{display:flex;flex-wrap:wrap;gap:.6rem;align-items:center;margin:.5rem 0}
 .or{color:var(--muted);text-align:center;margin:.2rem 0}
 input,select,button{font:inherit;font-size:1rem}
 input[type=text],input[type=number],input:not([type]),select{padding:.45rem .6rem;border:2px solid var(--ink);
  border-radius:10px;background:#fff;min-width:0}
 input[type=file]{max-width:100%}
 input:focus,select:focus{outline:3px solid var(--blue)}
 .grow{flex:1 1 140px}
 .sm{width:5.2rem}
 button{cursor:pointer;border:2px solid var(--ink);border-radius:10px;padding:.45rem 1rem;background:var(--blue);
  box-shadow:2px 2px 0 var(--ink);transition:transform .08s,box-shadow .08s}
 button:hover{transform:translate(-1px,-1px);box-shadow:3px 3px 0 var(--ink)}
 button:active{transform:translate(2px,2px);box-shadow:0 0 0 var(--ink)}
 .big{display:block;width:100%;font-size:1.5rem;padding:.8rem;background:var(--yellow);border-width:3px;
  border-radius:14px;box-shadow:4px 4px 0 var(--ink)}
 .big:disabled{background:#e5e5e5;color:#888;cursor:not-allowed;transform:none;box-shadow:4px 4px 0 #aaa;border-color:#aaa}
 .msg{background:#fff1b8;border:2px dashed var(--ink);border-radius:12px;padding:.6rem 1rem;margin:1rem 0;text-align:center}
 .hint{color:var(--muted);font-size:.9rem}
 .switch{display:flex;align-items:center;gap:.6rem;font-weight:bold;cursor:pointer}
 .switch input{width:1.3rem;height:1.3rem;accent-color:#ff6b6b}
 #biasfields{transition:opacity .2s}
 #biasfields.off{opacity:.4;pointer-events:none}
 .chips{display:flex;flex-wrap:wrap;gap:.6rem;margin:.2rem 0 .8rem}
 .chip{border:2px solid var(--ink);border-radius:999px;padding:.2rem .9rem;background:#fff;font-size:.95rem}
 .chip.g{background:var(--green)}.chip.r{background:var(--red)}.chip.w{background:#eee}
 .tablewrap{overflow-x:auto}
 table{border-collapse:separate;border-spacing:0;width:100%;border:2px solid var(--ink);border-radius:12px;overflow:hidden}
 th{background:var(--yellow);text-align:left;padding:.55rem .8rem;border-bottom:2px solid var(--ink)}
 td{padding:.5rem .8rem;border-bottom:1px solid #e3e3e3}
 tr:last-child td{border-bottom:0}
 tbody tr:nth-child(even) td{background:#fffdf3}
 .pill{display:inline-block;min-width:5.5rem;text-align:center;border:2px solid var(--ink);border-radius:999px;
  padding:.1rem .8rem;font-weight:bold}
 .pill.PRESENT{background:var(--green)}.pill.ABSENT{background:var(--red)}.pill.PENDING{background:#eee;color:#888;font-weight:normal}
 .empty{text-align:center;padding:1.6rem;color:var(--muted)}
 footer{text-align:center;margin-top:1.5rem}
 footer a{color:var(--ink)}
</style></head><body><div class="wrap">

<header>
 <h1><span>🎲</span> RandoPresent™</h1>
 <p class="tag">Attendance, decided by fate. Results are <b>final</b>.</p>
</header>

{% if msg %}<div class="msg">{{msg}}</div>{% endif %}

<section class="card">
 <h2><span class="step">1</span> Add students</h2>
 <form method=post action=/upload enctype=multipart/form-data class="row">
  <input type=file name=file accept=.csv required class="grow">
  <button>⬆️ Upload CSV</button>
 </form>
 <div class="hint">CSV columns: name, id, gender, age</div>
 <div class="or">— or add one by hand —</div>
 <form method=post action=/add class="row">
  <input name=name placeholder="Name" required class="grow">
  <input name=sid placeholder="ID" required class="grow">
  <select name=gender><option>male<option>female<option>other</select>
  <input name=age type=number min=1 placeholder="Age" required class="sm">
  <button>➕ Add</button>
 </form>
</section>

<section class="card">
 <h2><span class="step">2</span> Bias settings <span class="hint">(optional)</span></h2>
 <form method=post action=/settings>
  <label class="switch"><input type=checkbox id=biasbox name=bias_on value=1 {{'checked' if s.bias_on=='1'}}>
   Enable bias</label>
  <div id="biasfields" class="{{'' if s.bias_on=='1' else 'off'}}">
   <div class="row">Be biased against gender
    <select name=gender_target>
     {% for g in ['none','male','female','other'] %}<option {{'selected' if s.gender_target==g}}>{{g}}</option>{% endfor %}
    </select>
    by <input name=gender_strength type=number min=0 max=49 value={{s.gender_strength}} class="sm"> pts
   </div>
   <div class="row">Be biased against ages
    <input name=age_min type=number min=0 value={{s.age_min}} class="sm"> to
    <input name=age_max type=number min=0 value={{s.age_max}} class="sm">
    by <input name=age_strength type=number min=0 max=49 value={{s.age_strength}} class="sm"> pts
   </div>
   <div class="hint">pts = percentage points taken off the 50% chance of being present. Set max age to 0 to skip the age bias.</div>
  </div>
  <div class="row"><button>💾 Save bias</button> <a href=/fairness>Fairness Report™</a></div>
 </form>
</section>

<section class="card">
 <h2><span class="step">3</span> Judgement time</h2>
 <form method=post action=/mark>
  <button class=big {{'disabled' if pending==0}}>
   {% if pending %}⚖️ Mark {{pending}} student{{'s' if pending!=1}}{% else %}Nobody left to judge{% endif %}</button>
 </form>
</section>

<section class="card">
 <h2>📋 Register
  {% if rows %}<form method=post action=/reset style="margin-left:auto"
   onsubmit="return confirm('Wipe ALL students and start over? The dice will forget everything.')">
   <button style="background:#ffb8b8">🗑️ Reset</button></form>{% endif %}
 </h2>
 <div class="chips">
  <span class="chip">👥 {{rows|length}} total</span>
  <span class="chip g">✅ {{present}} present</span>
  <span class="chip r">❌ {{absent}} absent</span>
  <span class="chip w">⏳ {{pending}} waiting</span>
 </div>
 {% if rows %}
 <div class="tablewrap"><table>
  <thead><tr><th>ID<th>Name<th>Gender<th>Age<th>Present</tr></thead>
  <tbody>{% for r in rows %}<tr>
   <td>{{r.sid}}<td>{{r.name}}<td>{{r.gender}}<td>{{r.age}}
   <td><span class="pill {{r.status}}">{{ '—' if r.status=='PENDING' else r.status.title() }}</span>
  </tr>{% endfor %}</tbody>
 </table></div>
 {% else %}<div class="empty">No students yet. Add some above 👆</div>{% endif %}
</section>

<footer class="hint">Marked students are locked. No edits. No deletes. No refunds.</footer>
</div>
<script>
 const b=document.getElementById('biasbox'),f=document.getElementById('biasfields');
 b.addEventListener('change',()=>f.classList.toggle('off',!b.checked));
</script>
</body></html>
"""

@app.get("/")
def index():
    rows = db().execute("SELECT * FROM students ORDER BY rowid DESC").fetchall()
    pending = sum(1 for r in rows if r["status"] == "PENDING")
    present = sum(1 for r in rows if r["status"] == "PRESENT")
    absent = sum(1 for r in rows if r["status"] == "ABSENT")
    return render_template_string(PAGE, rows=rows, pending=pending,
                                  present=present, absent=absent,
                                  s=type("S", (), get_settings())(),
                                  msg=request.args.get("msg"))

@app.post("/add")
def add():
    add_student(request.form["name"].strip(), request.form["sid"].strip(),
                request.form["gender"], int(request.form["age"]))
    db().commit()
    return redirect("/")

@app.post("/upload")
def upload():
    text = request.files["file"].read().decode("utf-8-sig")
    n = 0
    for row in csv.DictReader(io.StringIO(text)):
        r = {k.strip().lower(): (v or "").strip() for k, v in row.items()}
        add_student(r["name"], r["id"], r.get("gender", "other"), int(r.get("age") or 20))
        n += 1
    db().commit()
    return redirect(f"/?msg=Loaded {n} rows. Now click Mark students.")

@app.post("/settings")
def settings():
    data = {"bias_on": "1" if request.form.get("bias_on") else "0"}
    for k in ("gender_target", "gender_strength", "age_min", "age_max", "age_strength"):
        data[k] = request.form.get(k, DEFAULTS[k])
    for k, v in data.items():
        db().execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (k, v))
    db().commit()
    return redirect("/?msg=Bias settings saved.")

@app.post("/mark")
def mark():
    n = mark_all()
    return redirect(f"/?msg=Judged {n} students. Their fate is sealed.")

@app.post("/reset")
def reset():
    db().execute("DELETE FROM students")
    db().commit()
    return redirect("/?msg=Register wiped. Everyone gets a fresh chance at fate.")

@app.post("/appeal/<sid>")
def appeal(sid):
    return redirect("/?msg=Appeal denied. The dice have spoken. Try again in 4-6 business years.")

@app.get("/fairness")
def fairness():
    s = get_settings()
    out = ["<h1>Fairness Report™</h1><p>Our model is 100% transparent about being unfair.</p><ul>"]
    out.append(f"<li>Bias enabled: <b>{'YES' if s['bias_on']=='1' else 'no'}</b></li>")
    out.append(f"<li>Gender target: <b>{s['gender_target']}</b> (-{s['gender_strength']} pts)</li>")
    out.append(f"<li>Age target: <b>{s['age_min']}-{s['age_max']}</b> (-{s['age_strength']} pts)</li>")
    out.append("</ul><a href=/>Back</a>")
    return "".join(out)

# No edit route. No per-student delete. Only the big red Reset button.
@app.route("/edit/<sid>", methods=["GET", "POST"])
@app.route("/delete/<sid>", methods=["GET", "POST"])
def nope(sid):
    abort(403, "Locked. Forever. Like your attendance.")

if __name__ == "__main__":
    app.run()
