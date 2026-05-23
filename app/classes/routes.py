from flask import request, jsonify
from flask_login import login_required
from app.models import Class
from datetime import datetime
from app.classes import classes_bp
from app.rules.permissions import admin_required
from app import db

@classes_bp.route('/list', methods=['GET'])
@login_required
def class_list():
    try:
        classes = Class.query.order_by(Class.name).all()
        class_data = []
        for c in classes:
            class_data.append({
                "id": c.id,
                "name": c.name,
                "student_count": len(c.students), #
                "teacher_names": [t.fullname for t in c.teachers] 
            })
            
        return jsonify({
            "success": True,
            "total": len(classes),
            "data": class_data
        }), 200

    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Lỗi lấy danh sách lớp: {str(e)}"
        }), 500

@classes_bp.route('/create', methods=['POST'])
@login_required
@admin_required
def create_class():
    data = request.get_json()
    name = data.get('name')
    
    if not name:
        return jsonify({"success": False, "message": "Tên lớp không được để trống"}), 400
        
    if Class.query.filter_by(name=name).first():
        return jsonify({"success": False, "message": "Lớp này đã tồn tại"}), 400
        
    try:
        new_class = Class(name=name)
        db.session.add(new_class)
        db.session.commit()
        
        # Trả về response đầy đủ thông tin của object vừa tạo
        return jsonify({
            "success": True, 
            "message": f"Đã tạo lớp {name} thành công",
            "data": {
                "id": new_class.id,
                "name": new_class.name,
                "created_at": datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"success": False, "message": f"Lỗi: {str(e)}"}), 500

@classes_bp.route('/<int:id>/edit', methods=['POST'])
@login_required
@admin_required
def edit_class(id):
    class_obj = Class.query.get_or_404(id)
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "message": "Dữ liệu không hợp lệ"}), 400
    new_name = data.get('name')
    if not new_name:
        return jsonify({"success": False, "message": "Tên lớp không được để trống"}), 400
    try:
        existing_class = Class.query.filter(Class.name == new_name, Class.id != id).first()
        if existing_class:
            return jsonify({
                "success": False, 
                "message": f"Tên lớp '{new_name}' đã tồn tại! Vui lòng chọn tên khác."
            }), 400
        old_name = class_obj.name
        class_obj.name = new_name
        db.session.commit()
        return jsonify({
            "success": True,
            "message": f"Đã cập nhật tên lớp từ '{old_name}' thành '{new_name}' thành công.",
            "data": {
                "id": class_obj.id,
                "name": class_obj.name
            }
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"success": False, "message": f"Lỗi hệ thống: {str(e)}"}), 500
    
@classes_bp.route('/<int:id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_class(id):
    target_class = Class.query.get(id)
    if not target_class:
        return jsonify({"success": False, "message": "Không tìm thấy lớp"}), 404
        
    if len(target_class.students) > 0:
        return jsonify({
            "success": False, 
            "message": "Không thể xóa lớp đang có sinh viên. Hãy chuyển sinh viên sang lớp khác trước!"
        }), 400
        
    db.session.delete(target_class)
    db.session.commit()
    return jsonify({"success": True, "message": "Đã xóa lớp thành công"}), 200