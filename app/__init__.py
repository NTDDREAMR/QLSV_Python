from flask import Flask, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from flask_mail import Mail
from flask_wtf.csrf import CSRFProtect
from config import Config

app = Flask(__name__)
app.config.from_object(Config)

login_manager = LoginManager(app)
login_manager.login_view = 'auth.login'

db = SQLAlchemy(app)
migrate = Migrate(app, db)
mail = Mail(app)
csrf = CSRFProtect(app)

from app.auth.routes import auth_bp
from app.students import students_bp
from app.reports import reports_bp
from app.teachers import teachers_bp
from app.classes import classes_bp

app.register_blueprint(auth_bp, url_prefix='/auth')
app.register_blueprint(students_bp, url_prefix='/students')
app.register_blueprint(reports_bp, url_prefix='/reports')
app.register_blueprint(teachers_bp, url_prefix='/teachers')
app.register_blueprint(classes_bp, url_prefix='/classes')

@login_manager.user_loader
def load_user(user_id):
    from app.models import User
    return User.query.get(int(user_id))

@login_manager.unauthorized_handler
def unauthorized():
    return jsonify({
        "success": False,
        "message": "Phiên làm việc hết hạn hoặc bạn chưa đăng nhập. Vui lòng login lại!"
    }), 401