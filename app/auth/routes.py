from flask import Blueprint, url_for, current_app, jsonify, request
from flask_login import login_user, logout_user, login_required, current_user
from app.models import User
from app import db, mail
from flask_mail import Message
from itsdangerous import URLSafeTimedSerializer
from datetime import datetime, timedelta

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    data = request.get_json()
    
    if not data:
        return jsonify({"success": False, "message": "Thiếu dữ liệu đăng nhập"}), 400

    username = data.get('username')
    password = data.get('password')
    role_requested = data.get('role') 

    user = User.query.filter_by(username=username).first()

    if not user or not user.check_password(password):
        return jsonify({
            "success": False, 
            "message": "Tên đăng nhập hoặc mật khẩu không đúng"
        }), 401 

    if user.role != role_requested:
        return jsonify({
            "success": False, 
            "message": f"Vai trò không khớp. Tài khoản này thuộc nhóm: {user.role}"
        }), 403 

    login_user(user)

    return jsonify({
        "success": True,
        "message": f"Đăng nhập thành công với vai trò {user.role}",
        "user": {
            "id": user.id,
            "username": user.username,
            "fullname": user.fullname,
            "role": user.role
        },
    }), 200

@auth_bp.route('/logout', methods=['POST', 'GET'])
@login_required
def logout():
    try:
        logout_user()
        return jsonify({
            "success": True,
            "message": "Bạn đã đăng xuất thành công khỏi hệ thống."
        }), 200
        
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Lỗi trong quá trình đăng xuất: {str(e)}"
        }), 500

@auth_bp.route('/forgot-password', methods=['POST'])
def forgot_password():
    data = request.get_json()
    identifier = data.get('email') 
    
    if not identifier:
        return jsonify({"success": False, "message": "Vui lòng nhập Email hoặc Username"}), 400

    if '@' in identifier:
        user = User.query.filter_by(email=identifier).first()
    else:
        user = User.query.filter_by(username=identifier).first()

    if user:
        s = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
        token = s.dumps(user.id, salt='reset-password')
        
        # Lưu token và thời gian hết hạn (1 giờ)
        user.reset_password_token = token
        user.reset_password_expires = datetime.now() + timedelta(hours=1)
        db.session.commit()

        reset_url = url_for('auth.reset_password', token=token, _external=True)

        if user.email:
            try:
                msg = Message('Đặt lại mật khẩu - Hệ thống QLSV', recipients=[user.email])
                msg.body = f'Chào {user.fullname},\n\nĐể đặt lại mật khẩu, vui lòng truy cập: {reset_url}'
                mail.send(msg)
                return jsonify({
                    "success": True, 
                    "message": "Hướng dẫn đã được gửi đến email của bạn."
                }), 200
            except Exception as e:
                return jsonify({
                    "success": True, 
                    "message": "Lỗi gửi mail nhưng đây là link reset của bạn",
                    "debug_link": reset_url
                }), 200
        else:
            return jsonify({
                "success": True, 
                "message": "Tài khoản không có email. Dùng link này để reset.",
                "reset_url": reset_url
            }), 200
            
    return jsonify({"success": False, "message": "Không tìm thấy tài khoản."}), 404

@auth_bp.route('/reset-password/<token>', methods=['POST'])
def reset_password(token):
    data = request.get_json()
    new_password = data.get('password')

    if not new_password:
        return jsonify({"success": False, "message": "Vui lòng nhập mật khẩu mới"}), 400

    s = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
    try:
        user_id = s.loads(token, salt='reset-password', max_age=3600) # Hết hạn sau 3600s
    except:
        return jsonify({"success": False, "message": "Liên kết đã hết hạn hoặc không hợp lệ"}), 400

    user = User.query.filter_by(id=user_id, reset_password_token=token).first()
    
    if not user:
        return jsonify({"success": False, "message": "Token không hợp lệ hoặc đã được sử dụng"}), 400
    
    if user.reset_password_expires < datetime.now():
        return jsonify({"success": False, "message": "Liên kết đã hết hạn"}), 400

    user.set_password(new_password)
    user.reset_password_token = None
    user.reset_password_expires = None
    db.session.commit()

    return jsonify({"success": True, "message": "Mật khẩu đã được cập nhật thành công!"}), 200

@auth_bp.route('/change-password', methods=['POST'])
@login_required
def change_password():
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "message": "Dữ liệu không hợp lệ"}), 400

    old_password = data.get('old_password')
    new_password = data.get('new_password')
    confirm_password = data.get('confirm_password')

    if not old_password or not new_password:
        return jsonify({"success": False, "message": "Vui lòng nhập đầy đủ mật khẩu cũ và mới"}), 400

    if confirm_password and new_password != confirm_password:
        return jsonify({"success": False, "message": "Mật khẩu mới và xác nhận không khớp"}), 400

    user = User.query.get(current_user.id)
    if not user.check_password(old_password):
        return jsonify({"success": False, "message": "Mật khẩu cũ không chính xác"}), 401

    try:
        user.set_password(new_password)
        db.session.commit()

        return jsonify({
            "success": True, 
            "message": "Đổi mật khẩu thành công! Vui lòng đăng nhập lại bằng mật khẩu mới."
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"success": False, "message": f"Lỗi hệ thống: {str(e)}"}), 500

