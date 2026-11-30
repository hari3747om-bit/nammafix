import sqlite3, math, re, datetime
from flask import Flask, request, jsonify, send_from_directory
app = Flask(__name__, static_folder="static")
DB = "nammafix.db"
def db():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row; return c
with db() as c:
    c.execute("""CREATE TABLE IF NOT EXISTS complaints(id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT, locality TEXT, lat REAL, lng REAL, text TEXT, formal TEXT,
    status TEXT DEFAULT 'Submitted', count INTEGER DEFAULT 1, created TEXT)""")

CATS = {
 "Garbage": ["garbage","kasa","trash","waste","\u0c95\u0cb8"],
 "Water Supply": ["water","neeru","tap","\u0ca8\u0cc0\u0cb0\u0cc1"],
 "Streetlight": ["streetlight","light","deepa","kambha","\u0ca6\u0cc0\u0caa","\u0cb2\u0cc8\u0c9f\u0ccd"],
 "Drainage": ["drain","sewage","charalu","charandi","\u0c9a\u0cb0\u0c82\u0ca1\u0cbf"],
 "Pothole / Road Damage": ["pothole","gundi","road","rasthe","rastey","\u0c97\u0cc1\u0c82\u0ca1\u0cbf","\u0cb0\u0cb8\u0ccd\u0ca4\u0cc6"],
}
DEPT = {"Garbage":"Solid Waste Management Dept","Water Supply":"BWSSB",
 "Streetlight":"BESCOM / Electrical Dept","Drainage":"Storm Water Drain Dept",
 "Pothole / Road Damage":"Roads & Infrastructure Dept","Other":"Ward Office"}

def categorize(t):
    t = t.lower()
    for cat, kws in CATS.items():
        if any(k in t for k in kws): return cat
    return "Other"

def find_locality(t, given):
    if given.strip(): return given.strip()
    m = re.search(r"([A-Za-z]+(?: [A-Za-z]+)?)\s+(nagar|layout|road|circle|cross|main|colony)", t, re.I)
    return m.group(0).title() if m else "Unknown"

def dist_m(a, b, c, d):
    R = 6371000; p1, p2 = math.radians(a), math.radians(c)
    x = math.sin((p2-p1)/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(math.radians(d-b)/2)**2
    return 2*R*math.asin(math.sqrt(x))

def formal(cat, loc, text, n):
    d = datetime.date.today().strftime("%d %B %Y")
    return (f"Date: {d}\nTo: The Officer-in-Charge, {DEPT[cat]}\n"
      f"Subject: Complaint regarding {cat} at {loc}\n\nRespected Sir/Madam,\n\n"
      f"I wish to bring to your attention a civic issue concerning {cat.lower()} at {loc}. "
      f"As reported by the resident: \"{text}\". "
      f"This has been reported by {n} resident(s) in the area and affects public safety and daily life. "
      f"I request you to inspect the site and take corrective action at the earliest.\n\nThank you.\nYours faithfully,\nA Concerned Citizen")

@app.route("/")
def home(): return send_from_directory("static", "index.html")

@app.route("/api/complaint", methods=["POST"])
def add():
    j = request.json; text = j["text"].strip()
    cat = categorize(text); loc = find_locality(text, j.get("locality",""))
    lat, lng = j.get("lat"), j.get("lng")
    with db() as c:
        dup = None
        for r in c.execute("SELECT * FROM complaints WHERE category=? AND status!='Resolved'", (cat,)):
            near = lat and r["lat"] and dist_m(lat, lng, r["lat"], r["lng"]) < 200
            if near or (loc != "Unknown" and r["locality"].lower() == loc.lower()):
                dup = r; break
        if dup:
            n = dup["count"] + 1
            c.execute("UPDATE complaints SET count=?, formal=? WHERE id=?", (n, formal(cat, dup["locality"], dup["text"], n), dup["id"]))
            return jsonify(id=dup["id"], grouped=True, category=cat, count=n)
        cur = c.execute("INSERT INTO complaints(category,locality,lat,lng,text,formal,created) VALUES(?,?,?,?,?,?,?)",
            (cat, loc, lat, lng, text, formal(cat, loc, text, 1), datetime.datetime.now().strftime("%d-%b %H:%M")))
        return jsonify(id=cur.lastrowid, grouped=False, category=cat, count=1)

@app.route("/api/complaints")
def lst():
    with db() as c: return jsonify([dict(r) for r in c.execute("SELECT * FROM complaints ORDER BY id DESC")])

@app.route("/api/status/<int:i>", methods=["POST"])
def status(i):
    with db() as c: c.execute("UPDATE complaints SET status=? WHERE id=?", (request.json["status"], i))
    return jsonify(ok=True)

if __name__ == "__main__": app.run(debug=True, port=5000)