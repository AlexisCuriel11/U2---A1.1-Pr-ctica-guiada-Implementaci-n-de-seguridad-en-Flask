from flask import (
    Flask, render_template, request, redirect,
    url_for, flash, jsonify, abort
)
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    logout_user,
    login_required,
    current_user,
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.exceptions import HTTPException, BadRequest, MethodNotAllowed

import logging
from logging import FileHandler

# (Opcional) Sentry: descomentarlo si lo instalas con `pip install sentry-sdk`
# try:
#     import sentry_sdk
#     from sentry_sdk.integrations.flask import FlaskIntegration
#     sentry_sdk.init(
#         dsn="",  # pon aqui tu DSN de Sentry
#         integrations=[FlaskIntegration()],
#         traces_sample_rate=1.0,
#     )
# except ImportError:
#     pass

app = Flask(__name__)
app.secret_key = "cambia_esta_clave_super_secreta"

# Ajusta tu conexión aquí (puerto y password)
app.config["SQLALCHEMY_DATABASE_URI"] = "mysql+pymysql://root:alexis@127.0.0.1:3306/juegos"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# ---- LOGGING A ARCHIVO ----
file_handler = FileHandler("errors.log", encoding="utf-8")
file_handler.setLevel(logging.ERROR)
app.logger.setLevel(logging.ERROR)
app.logger.addHandler(file_handler)
# ---------------------------

db = SQLAlchemy(app)

# -----------------
# MODELOS
# -----------------

class Juego(db.Model):
    __tablename__ = "juegos"
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(255), nullable=False)
    descripcion = db.Column(db.String(255), nullable=False)
    precio = db.Column(db.Numeric(9, 2), nullable=False)

class User(db.Model, UserMixin):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(128), nullable=False)

    @property
    def password(self):
        raise AttributeError("password es write-only")

    @password.setter
    def password(self, pwd: str):
        self.password_hash = generate_password_hash(pwd)

    def verify_password(self, pwd: str) -> bool:
        return check_password_hash(self.password_hash, pwd)

# -----------------
# LOGIN MANAGER
# -----------------

login_manager = LoginManager(app)
# si alguien no logueado entra a ruta protegida, lo manda a /auth/login
login_manager.login_view = "login"
login_manager.session_protection = "strong"

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# opcional pero nice UX: mensaje cuando intentan entrar sin login
@login_manager.unauthorized_handler
def unauthorized():
    flash("Debes iniciar sesión para hacer eso.")
    return redirect(url_for("login"))

# -----------------
# RUTAS DE AUTENTICACIÓN
# -----------------

@app.route("/auth/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        pwd = request.form["password"]

        user = User.query.filter_by(username=username).first()
        if user and user.verify_password(pwd):
            login_user(user, remember=bool(request.form.get("remember")))
            flash("Has iniciado sesión.")
            return redirect(url_for("juegos"))

        flash("Usuario o contraseña incorrectos.")

    return render_template("login.html")

@app.route("/auth/logout")
@login_required
def logout():
    logout_user()
    flash("Sesión cerrada.")
    return redirect(url_for("login"))

@app.route("/auth/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        pwd = request.form["password"]

        if not username or not pwd:
            flash("Usuario y contraseña son obligatorios.")
            return render_template("register.html")

        if User.query.filter_by(username=username).first():
            flash("El usuario ya existe.")
            return render_template("register.html")

        nuevo = User(username=username)
        nuevo.password = pwd  # setter -> guarda hash
        db.session.add(nuevo)
        db.session.commit()

        flash("Usuario creado, ahora inicia sesión.")
        return redirect(url_for("login"))

    return render_template("register.html")

# -----------------
# RUTAS DEL CRUD DE JUEGOS
# -----------------

@app.route("/")
@app.route("/juegos")
def juegos():
    lista = Juego.query.order_by(Juego.id.desc()).all()
    return render_template("juegos.html", juegos=lista)

@app.route("/agregar_juego")
@login_required
def form_agregar():
    return render_template("agregar_juego.html")

@app.route("/guardar_juego", methods=["POST"])
@login_required
def guardar():
    nuevo = Juego(
        nombre=request.form["nombre"],
        descripcion=request.form["descripcion"],
        precio=request.form["precio"],
    )
    db.session.add(nuevo)
    db.session.commit()
    flash("Juego creado correctamente.")
    return redirect(url_for("juegos"))

@app.route("/formulario_editar_juego/<int:id>")
@login_required
def form_editar(id):
    juego = Juego.query.get_or_404(id)
    return render_template("editar_juego.html", juego=juego)

@app.route("/actualizar_juego", methods=["POST"])
@login_required
def actualizar():
    juego = Juego.query.get_or_404(request.form["id"])
    juego.nombre = request.form["nombre"]
    juego.descripcion = request.form["descripcion"]
    juego.precio = request.form["precio"]
    db.session.commit()
    flash("Juego actualizado.")
    return redirect(url_for("juegos"))

@app.route("/eliminar_juego", methods=["POST"])
@login_required
def eliminar():
    juego = Juego.query.get_or_404(request.form["id"])
    db.session.delete(juego)
    db.session.commit()
    flash("Juego eliminado.")
    return redirect(url_for("juegos"))

# -----------------
# RUTAS DE PRUEBA DE ERRORES
# -----------------

@app.route("/videogame/<int:id>")
def videogame_detail(id: int):
    """
    Ruta de prueba:
    - Si falta ?include=algo -> abort(400) y se muestra 400.html
    """
    include = request.args.get("include")
    if not include:
        abort(400)
    # Si todo bien, devolvemos un JSON sencillo
    return {"id": id, "include": include}

@app.route("/boom")
def boom():
    """
    Ruta para forzar un error 500 (1/0) y probar:
    - 500.html
    - registro en errors.log
    """
    return 1 / 0

# -----------------
# MANEJADORES DE ERRORES
# -----------------

@app.errorhandler(BadRequest)
def err_400(e):
    # Error 400 -> usa 400.html
    return render_template("400.html"), 400

@app.errorhandler(404)
def err_404(e):
    # Error 404 -> usa 404.html
    return render_template("404.html"), 404

@app.errorhandler(MethodNotAllowed)
def err_405(e):
    # Error 405 -> usa 405.html
    return render_template("405.html"), 405

@app.errorhandler(500)
def err_500(e):
    # Error 500 -> registra en el log y muestra 500.html
    app.logger.exception("Unhandled exception")
    return render_template("500.html"), 500

# Manejo genérico para devolver JSON en /api/*
@app.errorhandler(HTTPException)
def http_exception(e: HTTPException):
    """
    Si la ruta comienza con /api/, respondemos JSON:
    {code, name, description}
    Para el resto de rutas, dejamos que actúen los handlers HTML de arriba.
    """
    if request.path.startswith("/api/"):
        resp = e.get_response()
        resp.data = jsonify(
            code=e.code,
            name=e.name,
            description=e.description,
        ).data
        resp.content_type = "application/json"
        return resp
    # Para rutas normales, usa los handlers específicos (400, 404, 405, 500)
    return e

# -----------------
# ARRANQUE
# -----------------

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(port=8000)          # sin debug
    # o:
    # app.run(debug=False, port=8000)
