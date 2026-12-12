import os
import hmac
from functools import wraps
from urllib.parse import urlparse
from flask import Flask, request, redirect, url_for, session, render_template_string, flash
import psycopg
from psycopg.rows import dict_row

app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "replace-this-session-secret-before-production")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
DATABASE_URL = os.environ.get("DATABASE_URL", "")

BASE = """
<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>FORBES KorGram</title><style>
:root{color-scheme:dark;--bg:#07130f;--panel:#10231b;--gold:#f3d889;--muted:#b7c8bd}
*{box-sizing:border-box}body{position:relative;margin:0;background:radial-gradient(ellipse at 50% 0%,#174b35 0%,#0b2118 42%,#07110e 100%);color:#fff9eb;font:16px Inter,system-ui,sans-serif;min-height:100vh}body:before{content:"FORBES";position:fixed;z-index:0;left:50%;top:48%;transform:translate(-50%,-50%) rotate(-13deg);font:1000 clamp(76px,18vw,220px)/.8 Impact,Haettenschweiler,"Arial Black",sans-serif;letter-spacing:-.06em;color:#d7b75a0a;-webkit-text-stroke:2px #e6ca791c;text-shadow:5px 5px 0 #e9d18a0a,-5px -4px 0 #0b09091c;white-space:nowrap;pointer-events:none;filter:drop-shadow(0 0 18px #d5b65a12)}
.wrap{position:relative;z-index:1;max-width:900px;margin:auto;padding:22px 14px 60px}.brand{text-align:center;color:#f5d98d;font:800 34px Georgia,serif;letter-spacing:5px;text-shadow:0 0 22px #e6bd5b66}.sub{text-align:center;color:#c5d8c8;font-size:12px;letter-spacing:3px;margin:6px 0 34px}.sub:before{content:"❄  ✦  ";color:#f3d889}.sub:after{content:"  ✦  ❄";color:#f3d889}
h1{font-size:25px;margin:0 0 8px} .muted{color:var(--muted)}.list{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:11px;margin-top:18px}
.person{position:relative;isolation:isolate;overflow:hidden;display:flex;flex-direction:column;align-items:center;text-align:center;gap:7px;min-height:176px;padding:14px 11px 12px;background:radial-gradient(ellipse at 50% -20%,#286747 0%,transparent 68%),linear-gradient(145deg,#173b2b,#0c1d16 76%);border:1px solid #b69a56;border-radius:22px;box-shadow:0 12px 32px #0009,0 0 22px #d5b65a12;transition:transform .2s,border-color .2s}
.person:before{content:"❄  ✧  ❄  ✧  ❄";position:absolute;inset:8px 0 auto;z-index:-1;color:#e8d59b22;font-size:22px;letter-spacing:13px;white-space:nowrap;pointer-events:none}.person:after{content:"✦";position:absolute;right:13px;bottom:8px;color:#e9cf8b55;font-size:23px;pointer-events:none}
.person:nth-child(3n){background:radial-gradient(ellipse at 50% -20%,#285d4a 0%,transparent 68%),linear-gradient(145deg,#173b2b,#0c1d16 76%);border-color:#8caa78}
.avatar{width:58px;height:58px;border-radius:50%;object-fit:cover;background:#173b2b;border:3px solid #e8cf8b;box-shadow:0 0 0 5px #e8cf8b24,0 8px 18px #0008}
.details{width:100%;min-width:0}.name{font-weight:800;font-size:15px;line-height:1.25;overflow-wrap:anywhere}.username{font-size:13px;color:#b8b4aa;margin-top:5px}.place{display:inline-block;font-size:12px;font-weight:800;letter-spacing:.7px;color:#ffe8a8;margin-top:9px;padding:5px 11px;border:1px solid #b99b58;border-radius:99px;background:#d6ad4f1c}
.balance{font-weight:900;color:#f3d58c;white-space:nowrap;font-size:15px;text-shadow:0 2px 12px #d6ad4f35}
.person.first-place{grid-column:auto;min-height:190px;padding:15px 11px;background:radial-gradient(ellipse at 50% -10%,#a17a32 0%,transparent 68%),linear-gradient(145deg,#24563a,#10251a 78%);border:1px solid #f1d68b;box-shadow:0 0 0 1px #f1d68b33,0 16px 40px #0009,0 0 34px #d6ad4f2b}
.first-place .avatar{width:64px;height:64px;border-color:#ffe6a2;box-shadow:0 0 0 6px #f0d58d33,0 10px 24px #0009}
.first-place .name{font-size:16px;color:#ffe4a3}.first-place .balance{font-size:16px}
@media(max-width:700px){.list{grid-template-columns:repeat(2,minmax(0,1fr));gap:9px}.person,.person.first-place{grid-column:auto;min-height:166px;padding:12px 9px}.avatar{width:52px;height:52px}.first-place .avatar{width:58px;height:58px}.name{font-size:14px}.balance{font-size:14px}.place{font-size:10px;padding:4px 8px;margin-top:5px}}@media(max-width:360px){.list{grid-template-columns:1fr}}
.card{background:#151515;border:1px solid #393126;border-radius:18px;padding:20px;margin:18px 0}
input{width:100%;padding:12px;border:1px solid #51452d;background:#0e0e0e;color:#fff;border-radius:10px;margin:6px 0 14px}label{font-size:13px;color:#c9b989}
button,.btn{display:inline-block;background:linear-gradient(120deg,#f1d88f,#a47d35);color:#16120a;border:0;border-radius:10px;padding:11px 16px;font-weight:800;text-decoration:none;cursor:pointer}
.actions{display:flex;gap:8px;flex-wrap:wrap}.danger{background:#5b2525;color:#fff}.flash{color:#f3d98d;margin:12px 0}
a{color:var(--gold)}.adminrow{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
footer{text-align:center;color:#777;font-size:11px;margin-top:35px;letter-spacing:2px}
@keyframes majorSpin{from{transform:rotate(0deg)}to{transform:rotate(360deg)}}
.major-float{position:fixed;left:18px;bottom:18px;width:58px;height:58px;z-index:50;border-radius:18px;overflow:visible;box-shadow:0 6px 24px #0009,0 0 18px #1685ff55;border:2px solid #6ab4ff;display:block;transform-origin:50% 50%;animation:majorSpin 4s linear infinite!important;will-change:transform}
.major-float img{display:block;width:100%;height:100%;object-fit:cover;border-radius:15px}
@media(max-width:480px){.major-float{width:48px;height:48px;left:12px;bottom:12px}.major-float img{border-radius:11px}}
</style></head><body><a class="major-float" href="https://major.tg/" target="_blank" rel="noopener noreferrer" title="Major — сторонний значок верификации" aria-label="Major"><img src="/static/major.svg" alt="Major"></a><main class="wrap"><div class="brand">FORBES</div><div class="sub">KORGRAM • PRIVATE LEADERBOARD</div>
{% with messages = get_flashed_messages() %}{% for m in messages %}<div class="flash">{{m}}</div>{% endfor %}{% endwith %}
{{ content|safe }}<footer>FORBES KORGRAM · ✨</footer></main></body></html>
"""

PUBLIC = """
<h1>Таблица лидеров</h1><div class="muted">Участники сообщества · рейтинг по местам</div>
<div class="list">{% for p in people %}
<div class="person rank-card {% if p.place == 1 %}first-place{% endif %}"><div class="place">№ {{p.place}} · {% if p.place == 1 %}👑 ЛИДЕР{% elif p.place == 2 %}🥈 ТОП-2{% elif p.place == 3 %}🥉 ТОП-3{% else %}МЕСТО В РЕЙТИНГЕ{% endif %}</div><img class="avatar" src="{{p.avatar or 'https://placehold.co/120x120/24211b/e8c978?text=K'}}" onerror="this.src='https://placehold.co/120x120/24211b/e8c978?text=K'">
<div class="details"><div class="name">{{p.name}}</div>{% if p.username %}<div class="username">{{p.username}}</div>{% endif %}</div>
<div class="balance">{{'{:,.0f}'.format(p.balance).replace(',', '.')}} ✨</div></div>
{% else %}<div class="card muted">Пока участников нет. Скоро здесь появится рейтинг.</div>{% endfor %}</div>
"""

LOGIN = """
<div class="card"><h1>Вход администратора</h1><p class="muted">Закрытая панель управления участниками.</p>
<form method="post"><label>Пароль</label><input type="password" name="password" required autofocus><button>Войти</button></form></div>
"""

ADMIN = """
<div class="adminrow"><div><h1>Управление участниками</h1><div class="muted">Добавляй и редактируй карточки рейтинга.</div></div><a class="btn" href="{{url_for('logout')}}">Выйти</a></div>
<div class="card"><h2>{{'Изменить участника' if edit else 'Добавить участника'}}</h2>
<form method="post" action="{{url_for('save_person')}}"><input type="hidden" name="id" value="{{edit.id if edit else ''}}">
<label>Имя</label><input name="name" maxlength="80" required value="{{edit.name if edit else ''}}">
<label>Никнейм (например, @govno)</label><input name="username" maxlength="40" placeholder="@username" value="{{edit.username if edit and edit.username else ''}}">\n<label>Ссылка на аватарку (URL)</label><input name="avatar" type="url" placeholder="https://..." value="{{edit.avatar if edit else ''}}">
<label>Баланс ✨</label><input name="balance" type="number" min="0" step="1" required value="{{edit.balance if edit else 0}}">
<label>Место в рейтинге</label><input name="place" type="number" min="1" required value="{{edit.place if edit else 1}}">
<button>Сохранить</button>{% if edit %} <a class="btn" href="{{url_for('admin')}}">Отмена</a>{% endif %}</form></div>
<div class="list">{% for p in people %}<div class="person"><img class="avatar" src="{{p.avatar or 'https://placehold.co/120x120/24211b/e8c978?text=K'}}"><div class="details"><div class="name">{{p.name}}</div><div class="place">{{p.place}} место</div></div><div class="balance">{{'{:,.0f}'.format(p.balance).replace(',', ' ')}} ✨</div><div class="actions"><a class="btn" href="{{url_for('admin',edit=p.id)}}">Изменить</a><form method="post" action="{{url_for('delete_person',person_id=p.id)}}" onsubmit="return confirm('Удалить участника?')"><button class="danger">Удалить</button></form></div></div>{% endfor %}</div>
"""

def db():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not configured")
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)

def init_db():
    with db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS participants(
            id BIGSERIAL PRIMARY KEY, name VARCHAR(80) NOT NULL,
            avatar TEXT NOT NULL DEFAULT '', username VARCHAR(40) NOT NULL DEFAULT '', balance BIGINT NOT NULL DEFAULT 0,
            place INTEGER NOT NULL DEFAULT 1, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )""")
        conn.execute("ALTER TABLE participants ADD COLUMN IF NOT EXISTS username VARCHAR(40) NOT NULL DEFAULT ''")
        conn.execute("""INSERT INTO participants(name, username, avatar, balance, place)
            SELECT 'крутой', '@govno', '', 340520, 1
            WHERE NOT EXISTS (SELECT 1 FROM participants WHERE username = '@govno')""")
        conn.execute("UPDATE participants SET balance = 395851, place = 1 WHERE username = '@govno'")
        conn.execute("UPDATE participants SET name = 'king #ebin', balance = 376683, place = 2 WHERE username = '@bugatti'")
        conn.execute("""INSERT INTO participants(name, username, avatar, balance, place)
            SELECT 'king #ebin', '@bugatti', '', 376683, 2
            WHERE NOT EXISTS (SELECT 1 FROM participants WHERE username = '@bugatti')""")
        conn.execute("UPDATE participants SET name = 'Nebrat', balance = 160084, place = 3 WHERE username = '@developer'")
        conn.execute("""INSERT INTO participants(name, username, avatar, balance, place)
            SELECT 'Nebrat', '@developer', '', 160084, 3
            WHERE NOT EXISTS (SELECT 1 FROM participants WHERE username = '@developer')""")
        conn.execute("UPDATE participants SET name = 'Кошкомальчик#мур', balance = 86706, place = 4 WHERE username = '@mogged'")
        conn.execute("""INSERT INTO participants(name, username, avatar, balance, place)
            SELECT 'Кошкомальчик#мур', '@mogged', '', 86706, 4
            WHERE NOT EXISTS (SELECT 1 FROM participants WHERE username = '@mogged')""")
        conn.execute("UPDATE participants SET name = 'kaizen #бог', balance = 86506, place = 5 WHERE username = '@kaizen_tag'")
        conn.execute("""INSERT INTO participants(name, username, avatar, balance, place)
            SELECT 'kaizen #бог', '@kaizen_tag', '', 86506, 5
            WHERE NOT EXISTS (SELECT 1 FROM participants WHERE username = '@kaizen_tag')""")

def page(content, **kwargs):
    return render_template_string(BASE, content=render_template_string(content, **kwargs))

def admin_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("admin"))
        return fn(*args, **kwargs)
    return wrapped

@app.get("/health")
def health():
    init_db()
    return {"ok": True}, 200

@app.get("/")
def index():
    init_db()
    with db() as conn:
        people = conn.execute("SELECT * FROM participants ORDER BY place ASC, id ASC").fetchall()
    return page(PUBLIC, people=people)

@app.route("/admin", methods=["GET", "POST"])
def admin():
    if request.method == "POST" and not session.get("admin"):
        supplied = request.form.get("password", "")
        if ADMIN_PASSWORD and hmac.compare_digest(supplied, ADMIN_PASSWORD):
            session["admin"] = True
            return redirect(url_for("admin"))
        flash("Неверный пароль.")
    if not session.get("admin"):
        return page(LOGIN)
    init_db()
    with db() as conn:
        people = conn.execute("SELECT * FROM participants ORDER BY place ASC, id ASC").fetchall()
        edit_id = request.args.get("edit", type=int)
        edit = conn.execute("SELECT * FROM participants WHERE id=%s", (edit_id,)).fetchone() if edit_id else None
    return page(ADMIN, people=people, edit=edit)

@app.post("/admin/save")
@admin_required
def save_person():
    name = request.form.get("name", "").strip()
    avatar = request.form.get("avatar", "").strip()
    username = request.form.get("username", "").strip()
    balance = request.form.get("balance", type=int)
    place = request.form.get("place", type=int)
    parsed = urlparse(avatar) if avatar else None
    if not name or balance is None or balance < 0 or place is None or place < 1 or (avatar and parsed.scheme not in ("http", "https")):
        flash("Проверь имя, ссылку на аватар, баланс и место.")
        return redirect(url_for("admin"))
    person_id = request.form.get("id", type=int)
    with db() as conn:
        if person_id:
            conn.execute("UPDATE participants SET name=%s, username=%s, avatar=%s, balance=%s, place=%s WHERE id=%s", (name, username, avatar, balance, place, person_id))
        else:
            conn.execute("INSERT INTO participants(name,username,avatar,balance,place) VALUES(%s,%s,%s,%s,%s)", (name, username, avatar, balance, place))
    flash("Участник сохранён.")
    return redirect(url_for("admin"))

@app.post("/admin/delete/<int:person_id>")
@admin_required
def delete_person(person_id):
    with db() as conn:
        conn.execute("DELETE FROM participants WHERE id=%s", (person_id,))
    flash("Участник удалён.")
    return redirect(url_for("admin"))

@app.get("/admin/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "10000")))
