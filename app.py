import os, re, sqlite3
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, g
from werkzeug.security import generate_password_hash, check_password_hash

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "levelup.db")
XP = {"facil": 10, "media": 25, "dificil": 50}   # XP por dificuldade
XP_POR_NIVEL = 100                               # nivel = xp_total // 100 + 1
EMAIL_RE = re.compile(r"^[\w.+-]+@[\w-]+(\.[\w-]+)+$")

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-troque-em-producao")
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")


# ---------- Banco de dados ----------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

@app.teardown_appcontext
def close_db(_):
    db = g.pop("db", None)
    if db:
        db.close()

def init_db():
    with sqlite3.connect(DB) as c:
        c.executescript(open(os.path.join(BASE, "schema.sql"), encoding="utf-8").read())

init_db()


# ---------- VALIDAÇÕES (back-end) ----------
def so_digitos(s):
    return re.sub(r"\D", "", s or "")

def cpf_valido(cpf):
    """Valida CPF pelo cálculo real dos dois dígitos verificadores."""
    c = so_digitos(cpf)
    if len(c) != 11 or c == c[0] * 11:          # barra 111.111.111-11 etc.
        return False
    for n in (9, 10):
        soma = sum(int(c[i]) * (n + 1 - i) for i in range(n))
        if (soma * 10 % 11) % 10 != int(c[n]):
            return False
    return True

def telefone_valido(tel):
    return re.fullmatch(r"[1-9]{2}9?\d{8}", so_digitos(tel)) is not None   # DDD + 8/9 dígitos

def senha_forte(s):
    return bool(len(s) >= 8 and re.search(r"[A-Z]", s) and re.search(r"[a-z]", s)
                and re.search(r"[\d\W_]", s))

def validar_usuario(f, uid=None):
    d = {k: f.get(k, "").strip() for k in ("nome", "email", "cpf", "telefone")}
    d["email"] = d["email"].lower()
    senha, e = f.get("senha", ""), {}
    for k, v in d.items():
        if not v:
            e[k] = "Campo obrigatório."
    if uid is None and not senha:
        e["senha"] = "Campo obrigatório."
    if "nome" not in e and len(d["nome"]) < 3:
        e["nome"] = "Informe ao menos 3 letras."
    if "email" not in e and not EMAIL_RE.match(d["email"]):
        e["email"] = "E-mail inválido."
    if "cpf" not in e and not cpf_valido(d["cpf"]):
        e["cpf"] = "CPF inválido."
    if "telefone" not in e and not telefone_valido(d["telefone"]):
        e["telefone"] = "Telefone inválido. Use DDD + número."
    if senha and not senha_forte(senha):
        e["senha"] = "Mínimo 8 caracteres, com maiúscula, minúscula e número ou símbolo."
    if senha and "senha" not in e and senha != f.get("confirmar", ""):
        e["confirmar"] = "As senhas não conferem."
    d["cpf"], d["telefone"] = so_digitos(d["cpf"]), so_digitos(d["telefone"])
    # Bloqueio de duplicidade (lógica); o UNIQUE do banco é a 2ª barreira
    db = get_db()
    if "email" not in e and db.execute("SELECT 1 FROM usuarios WHERE email=? AND id!=?", (d["email"], uid or 0)).fetchone():
        e["email"] = "E-mail já cadastrado."
    if "cpf" not in e and db.execute("SELECT 1 FROM usuarios WHERE cpf=? AND id!=?", (d["cpf"], uid or 0)).fetchone():
        e["cpf"] = "CPF já cadastrado."
    return e, d


# ---------- Sessão ----------
def usuario_atual():
    uid = session.get("uid")
    return get_db().execute("SELECT * FROM usuarios WHERE id=?", (uid,)).fetchone() if uid else None

def login_required(f):
    @wraps(f)
    def w(*a, **k):
        if not usuario_atual():
            session.clear()
            flash("Faça login para continuar.", "error")
            return redirect(url_for("login"))
        return f(*a, **k)
    return w

def nivel_info(xp):
    atual = xp % XP_POR_NIVEL
    return {"nivel": xp // XP_POR_NIVEL + 1, "atual": atual, "por_nivel": XP_POR_NIVEL,
            "pct": atual * 100 // XP_POR_NIVEL}


# ---------- Autenticação e Usuários ----------
@app.route("/")
def index():
    return redirect(url_for("dashboard" if session.get("uid") else "login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    erros, email = {}, ""
    if request.method == "POST":
        email, senha = request.form.get("email", "").strip().lower(), request.form.get("senha", "")
        if not email:
            erros["email"] = "Campo obrigatório."
        if not senha:
            erros["senha"] = "Campo obrigatório."
        if not erros:
            u = get_db().execute("SELECT * FROM usuarios WHERE email=?", (email,)).fetchone()
            if u and check_password_hash(u["senha_hash"], senha):   # compara com o hash
                session.clear()
                session["uid"] = u["id"]
                return redirect(url_for("dashboard"))
            erros["senha"] = "E-mail ou senha inválidos."
    return render_template("login.html", erros=erros, email=email)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/cadastro", methods=["GET", "POST"])
def cadastro():
    erros, dados = {}, {}
    if request.method == "POST":
        erros, dados = validar_usuario(request.form)
        if not erros:
            try:
                db = get_db()
                db.execute("INSERT INTO usuarios (nome,email,cpf,telefone,senha_hash) VALUES (?,?,?,?,?)",
                           (dados["nome"], dados["email"], dados["cpf"], dados["telefone"],
                            generate_password_hash(request.form["senha"])))   # senha NUNCA em texto puro
                db.commit()
                flash("Herói criado! Faça login para começar.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                erros["email"] = "E-mail ou CPF já cadastrado."
        flash("Corrija os campos destacados.", "error")
    return render_template("usuario_form.html", erros=erros, dados=dados, editando=False)

@app.route("/perfil", methods=["GET", "POST"])
@login_required
def perfil():
    u = usuario_atual()
    erros, dados = {}, dict(u)
    if request.method == "POST":
        erros, dados = validar_usuario(request.form, u["id"])
        if not erros:
            try:
                db = get_db()
                db.execute("UPDATE usuarios SET nome=?,email=?,cpf=?,telefone=? WHERE id=?",
                           (dados["nome"], dados["email"], dados["cpf"], dados["telefone"], u["id"]))
                if request.form.get("senha"):
                    db.execute("UPDATE usuarios SET senha_hash=? WHERE id=?",
                               (generate_password_hash(request.form["senha"]), u["id"]))
                db.commit()
                flash("Perfil atualizado.", "success")
                return redirect(url_for("perfil"))
            except sqlite3.IntegrityError:
                erros["email"] = "E-mail ou CPF já cadastrado."
        flash("Corrija os campos destacados.", "error")
    return render_template("usuario_form.html", erros=erros, dados=dados, editando=True)

@app.route("/perfil/excluir", methods=["POST"])
@login_required
def perfil_excluir():
    db = get_db()
    db.execute("DELETE FROM usuarios WHERE id=?", (session["uid"],))   # tarefas saem em CASCADE
    db.commit()
    session.clear()
    flash("Conta excluída.", "success")
    return redirect(url_for("login"))


# ---------- Missões (tarefas) ----------
def tarefa_do_usuario(tid):
    return get_db().execute("SELECT * FROM tarefas WHERE id=? AND usuario_id=?", (tid, session["uid"])).fetchone()

def validar_tarefa(f):
    d = {"titulo": f.get("titulo", "").strip(), "descricao": f.get("descricao", "").strip(),
         "dificuldade": f.get("dificuldade", "")}
    if not d["titulo"]:
        return "O título da missão é obrigatório.", d
    if len(d["titulo"]) > 80 or len(d["descricao"]) > 200:
        return "Título até 80 e descrição até 200 caracteres.", d
    if d["dificuldade"] not in XP:
        return "Dificuldade inválida.", d
    return None, d

@app.route("/dashboard")
@login_required
def dashboard():
    u = usuario_atual()
    tarefas = get_db().execute("SELECT * FROM tarefas WHERE usuario_id=? ORDER BY concluida, id DESC", (u["id"],)).fetchall()
    return render_template("dashboard.html", u=u, nv=nivel_info(u["xp_total"]), tarefas=tarefas, xp=XP)

@app.route("/tarefas/nova", methods=["POST"])
@login_required
def nova_tarefa():
    erro, d = validar_tarefa(request.form)
    if erro:
        flash(erro, "error")
    else:
        db = get_db()
        db.execute("INSERT INTO tarefas (usuario_id,titulo,descricao,dificuldade,xp) VALUES (?,?,?,?,?)",
                   (session["uid"], d["titulo"], d["descricao"], d["dificuldade"], XP[d["dificuldade"]]))
        db.commit()
        flash("Missão adicionada!", "success")
    return redirect(url_for("dashboard"))

@app.route("/tarefas/<int:tid>/editar", methods=["GET", "POST"])
@login_required
def editar_tarefa(tid):
    t = tarefa_do_usuario(tid)
    if not t or t["concluida"]:
        flash("Missão não encontrada ou já concluída.", "error")
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        erro, d = validar_tarefa(request.form)
        if erro:
            flash(erro, "error")
        else:
            db = get_db()
            db.execute("UPDATE tarefas SET titulo=?,descricao=?,dificuldade=?,xp=? WHERE id=?",
                       (d["titulo"], d["descricao"], d["dificuldade"], XP[d["dificuldade"]], tid))
            db.commit()
            flash("Missão atualizada.", "success")
            return redirect(url_for("dashboard"))
    return render_template("tarefa_editar.html", t=t, xp=XP)

@app.route("/tarefas/<int:tid>/concluir", methods=["POST"])
@login_required
def concluir(tid):
    t, u = tarefa_do_usuario(tid), usuario_atual()
    if t and not t["concluida"]:
        db = get_db()
        db.execute("UPDATE tarefas SET concluida=1, concluida_em=CURRENT_TIMESTAMP WHERE id=?", (tid,))
        db.execute("UPDATE usuarios SET xp_total = xp_total + ? WHERE id=?", (t["xp"], u["id"]))
        db.commit()
        flash(f"Missão cumprida! +{t['xp']} XP", "success")
        novo = nivel_info(u["xp_total"] + t["xp"])["nivel"]
        if novo > nivel_info(u["xp_total"])["nivel"]:
            flash(f"LEVEL UP! Você chegou ao nível {novo}!", "success")
    return redirect(url_for("dashboard"))

@app.route("/tarefas/<int:tid>/excluir", methods=["POST"])
@login_required
def excluir_tarefa(tid):
    if tarefa_do_usuario(tid):
        db = get_db()
        db.execute("DELETE FROM tarefas WHERE id=?", (tid,))
        db.commit()
        flash("Missão excluída.", "success")
    return redirect(url_for("dashboard"))


if __name__ == "__main__":
    app.run(debug=True)
