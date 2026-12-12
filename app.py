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
:root{color-scheme:dark;--bg:#090909;--panel:#151515;--gold:#e8c978;--muted:#a5a5a5}
*{box-sizing:border-box}body{margin:0;background:linear-gradient(rgba(5,8,24,.58),rgba(5,8,24,.78)),url("/static/korgram-bg.jpg") center top / cover fixed no-repeat;color:#f5f2ea;font:16px Inter,system-ui,sans-serif;min-height:100vh}
.wrap{max-width:720px;margin:auto;padding:22px 14px 60px}.brand{text-align:center;color:var(--gold);font:800 34px Georgia,serif;letter-spacing:5px}.sub{text-align:center;color:var(--muted);font-size:12px;letter-spacing:3px;margin:6px 0 34px}
h1{font-size:25px;margin:0 0 8px} .muted{color:var(--muted)}.list{display:grid;gap:8px;margin-top:18px}
.person{display:flex;align-items:center;gap:10px;background:linear-gradient(110deg,#1b1a18,#121212);border:1px solid #393126;border-radius:14px;padding:9px 12px}
.avatar{width:44px;height:44px;border-radius:50%;object-fit:cover;background:#292929;border:2px solid #9a7a3d}.details{flex:1;min-width:0}.name{font-weight:750;font-size:15px}.username{font-size:12px;color:#aaa;margin-top:3px}.place{font-size:12px;color:var(--gold);margin-top:4px}.person.first-place{border:1px solid #d6ad4f;background:linear-gradient(110deg,#302615,#17130d);box-shadow:0 0 24px #d6ad4f22}.first-place .name{font-size:17px;color:#f5d98b}.first-place .balance{font-size:17px}.balance{font-weight:800;color:var(--gold);white-space:nowrap;font-size:15px}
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
<div class="person {% if p.place == 1 %}first-place{% endif %}"><img class="avatar" src="{{p.avatar or 'https://placehold.co/120x120/24211b/e8c978?text=K'}}" onerror="this.src='https://placehold.co/120x120/24211b/e8c978?text=K'">
<div class="details"><div class="name">{{p.name}}</div>{% if p.username %}<div class="username">{{p.username}}</div>{% endif %}<div class="place">🏆 {{p.place}} место</div></div>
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
