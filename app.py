from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash
from db import get_connection
from datetime import date, timedelta
from functools import wraps

app = Flask(__name__)
app.secret_key = "troque_por_uma_chave_muito_secreta_aqui"

# ---------------- helpers ----------------
def login_required(f):
    @wraps(f)
    def wrapped(*args, **kwargs):
        if 'user_id' not in session:
            flash('Faça login para continuar.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return wrapped

def role_required(allowed_roles):
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            if 'cargo' not in session:
                flash('Faça login.', 'warning')
                return redirect(url_for('login'))
            if session.get('cargo') not in allowed_roles:
                return render_template('forbidden.html'), 403
            return f(*args, **kwargs)
        return wrapped
    return decorator

def query_one(sql, params=()):
    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute(sql, params)
    r = cur.fetchone()
    conn.close()
    return r

def query_all(sql, params=()):
    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute(sql, params)
    r = cur.fetchall()
    conn.close()
    return r

# ---------------- Auth ----------------
@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        nome = request.form.get('nome','').strip()
        cargo = request.form.get('cargo','Atendente').strip()
        email = request.form.get('email','').strip().lower()
        senha = request.form.get('senha','').strip()

        if not (nome and cargo and email and senha):
            flash('Preencha todos os campos.', 'danger')
            return redirect(url_for('register'))
        if len(senha) < 6:
            flash('Senha deve ter pelo menos 6 caracteres.', 'danger')
            return redirect(url_for('register'))

        hashed = generate_password_hash(senha)
        conn = get_connection()
        cur = conn.cursor()
        try:
            cur.execute("INSERT INTO usuarios (nome,cargo,email,senha) VALUES (%s,%s,%s,%s)",
                        (nome,cargo,email,hashed))
            conn.commit()
            flash('Conta criada com sucesso. Faça login.', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            conn.rollback()
            flash('Erro ao cadastrar — email pode já existir.', 'danger')
            return redirect(url_for('register'))
        finally:
            conn.close()

    return render_template('register.html')

@app.route('/', methods=['GET','POST'])
@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email','').strip().lower()
        senha = request.form.get('senha','').strip()
        if not (email and senha):
            flash('Email e senha são obrigatórios.', 'danger')
            return redirect(url_for('login'))

        user = query_one("SELECT * FROM usuarios WHERE email=%s", (email,))
        if user and check_password_hash(user['senha'], senha):
            session['user_id'] = user['id']
            session['user_name'] = user['nome']
            session['cargo'] = user['cargo']
            flash(f'Bem-vindo, {user["nome"]}!', 'success')
            return redirect(url_for('estoque'))
        else:
            flash('Email ou senha incorretos.', 'danger')
            return redirect(url_for('login'))
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Você saiu.', 'info')
    return redirect(url_for('login'))

# ---------------- Estoque (CRUD) ----------------
@app.route('/estoque')
@login_required
def estoque():
    q = request.args.get('q','').strip()
    categoria = request.args.get('categoria','').strip()

    sql = "SELECT * FROM produtos"
    where = []
    params = []
    if q:
        where.append("(nome LIKE %s OR codigo_indice LIKE %s OR localizacao LIKE %s)")
        params.extend([f"%{q}%", f"%{q}%", f"%{q}%"])
    if categoria:
        where.append("categoria = %s")
        params.append(categoria)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY validade IS NULL, validade ASC"

    produtos = query_all(sql, tuple(params))
    hoje = date.today()
    proximidade = hoje + timedelta(days=7)
    return render_template('estoque.html', produtos=produtos, hoje=hoje, proximidade=proximidade, q=q, categoria=categoria)

@app.route('/add', methods=['GET','POST'])
@login_required
def add():
    if request.method == 'POST':
        nome = request.form.get('nome','').strip()
        categoria = request.form.get('categoria','').strip()
        codigo = request.form.get('codigo_indice','').strip()
        quantidade = int(request.form.get('quantidade') or 0)
        validade = request.form.get('validade') or None
        localizacao = request.form.get('localizacao','').strip()
        if not nome:
            flash('Nome do produto obrigatório.', 'danger')
            return redirect(url_for('add'))
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""INSERT INTO produtos (nome,categoria,codigo_indice,quantidade,validade,localizacao)
                       VALUES (%s,%s,%s,%s,%s,%s)""",
                    (nome,categoria,codigo,quantidade,validade,localizacao))
        conn.commit()
        conn.close()
        flash('Produto adicionado.', 'success')
        return redirect(url_for('estoque'))
    return render_template('add.html')

@app.route('/delete/<int:id>', methods=['POST'])
@login_required
@role_required(['Gerente','Administrador'])
def delete(id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM produtos WHERE id=%s", (id,))
    conn.commit()
    conn.close()
    flash('Produto excluído.', 'warning')
    return redirect(url_for('estoque'))

# ---------------- Settings ----------------
@app.route('/settings', methods=['GET','POST'])
@login_required
def settings():
    if request.method == 'POST':
        theme = request.form.get('theme','auto')
        session['theme'] = theme
        flash('Configurações salvas (temporárias).', 'success')
        return redirect(url_for('settings'))
    return render_template('settings.html')

# ---------------- Run ----------------
import os

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)

