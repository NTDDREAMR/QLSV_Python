from flask import jsonify, request
from flask_login import login_required, current_user
from app.models import User, Class, db, Score, Subject
from app.teachers import teachers_bp
from app.rules.permissions import admin_required, teacher_required

@teachers_bp.route('/list')
@login_required
def teacher_list():
    # 1. Lấy các tham số từ URL (Query params)
    search = request.args.get('search', '')
    sort_by = request.args.get('sort_by', 'teacher_code')
    sort_order = request.args.get('sort_order', 'asc')
    page = int(request.args.get('page', 1))
    per_page = 15

    # 2. Khởi tạo cấu trúc dữ liệu sẽ trả về
    response_data = {
        "success": True,
        "data": {
            "teachers": [],
            "statistics": {},
            "pagination": {
                "current_page": page,
                "total_pages": 1,
                "per_page": per_page
            }
        },
        "role": current_user.role
    }

    # 3. Xử lý Logic phân quyền và lấy dữ liệu
    if current_user.role == 'admin':
        query = User.query.filter_by(role='teacher')
        
        if search:
            query = query.filter((User.teacher_code.ilike(f'%{search}%')) | (User.fullname.ilike(f'%{search}%')))
        
        # Sắp xếp
        column = getattr(User, sort_by) if hasattr(User, sort_by) else User.teacher_code
        query = query.order_by(column.desc() if sort_order == 'desc' else column.asc())

        # Phân trang
        total = query.count()
        response_data["data"]["pagination"]["total_pages"] = (total + per_page - 1) // per_page
        teachers_list = query.offset((page - 1) * per_page).limit(per_page).all()

        # Chuyển object sang dict (Chỉ lấy các trường cần thiết)
        response_data["data"]["teachers"] = [
            {
                "id": t.id,
                "teacher_code": t.teacher_code,
                "fullname": t.fullname,
                "email": t.email,
                "phone": current_user.phone,
                "gender": current_user.gender
            } for t in teachers_list
        ]

        # Thống kê dành cho Admin
        total_classes = Class.query.count()
        all_students = User.query.filter_by(role='student').filter(User.score != None).all()
        avg_score = round(sum([s.score for s in all_students]) / len(all_students), 2) if all_students else 0
        
        response_data["data"]["statistics"] = {
            "total_classes": total_classes,
            "average_student_score": avg_score
        }

    elif current_user.role == 'teacher':
        # Giáo viên chỉ thấy chính mình
        response_data["data"]["teachers"] = [{
            "id": current_user.id,
            "teacher_code": current_user.teacher_code,
            "fullname": current_user.fullname,
            "email": current_user.email,
            "phone": current_user.phone,
            "gender": current_user.gender
        }]
    
    else:
        # Student hoặc các role khác không thấy gì
        response_data["success"] = False
        response_data["message"] = "Không có quyền truy cập danh sách này"

    # 4. Trả về JSON Response
    return jsonify(response_data)

@teachers_bp.route('/edit-profile', methods=['POST'])
@login_required
@teacher_required
def edit_profile():
    data = request.get_json()
    if not data:
        return jsonify({
            "success": False, 
            "message": "Dữ liệu gửi lên không đúng định dạng JSON hoặc bị trống!"
        }), 400

    try:
        # 2. Cập nhật các trường thông tin cho người dùng hiện tại (current_user)
        # Sử dụng .get('tên_trường', giá_trị_cũ) để nếu không gửi trường đó thì vẫn giữ nguyên giá trị cũ
        current_user.avatar = data.get('avatar', current_user.avatar)
        current_user.fullname = data.get('fullname', current_user.fullname)
        current_user.phone = data.get('phone', current_user.phone)
        current_user.gender = data.get('gender', current_user.gender)
        current_user.email = data.get('email', current_user.email)
        
        # Riêng ngày sinh, nếu DB là kiểu Date, cần xử lý cẩn thận
        if 'birthdate' in data:
            current_user.birthdate = data['birthdate']

        # 3. Lưu thay đổi vào Database
        db.session.commit()

        # 4. Trả về Response là DATA mới nhất để xác nhận
        return jsonify({
            "success": True,
            "message": "Cập nhật hồ sơ thành công!",
            "data": {
                "fullname": current_user.fullname,
                "email": current_user.email,
                "phone": current_user.phone,
                "avatar": current_user.avatar,
                "gender": current_user.gender,
                "birthdate": str(current_user.birthdate) # Ép kiểu chuỗi để JSON không bị lỗi
            }
        }), 200

    except Exception as e:
        # Nếu có lỗi (ví dụ email trùng bị ràng buộc Unique trong DB)
        db.session.rollback()
        return jsonify({
            "success": False,
            "message": f"Lỗi database: {str(e)}"
        }), 500

@teachers_bp.route('/create', methods=['POST'])
@login_required
@admin_required
def create_teacher():
    # 1. Lấy dữ liệu JSON từ body của request
    data = request.get_json()
    
    if not data:
        return jsonify({"success": False, "message": "Dữ liệu không hợp lệ!"}), 400

    try:
        # 2. Kiểm tra xem username và email đã tồn tại
        if User.query.filter_by(username=data.get('username')).first():
            return jsonify({"success": False, "message": "Tên đăng nhập đã tồn tại!"}), 400
        
        if User.query.filter_by(email=data.get('email')).first():
            return jsonify({"success": False, "message": "Email đã tồn tại!"}), 400
        
        if User.query.filter_by(teacher_code=data.get('teacher_code')).first():
            return jsonify({"success": False, "message": "Mã giáo viên đã tồn tại!"}), 400

        # 3. Tạo object User mới
        new_teacher = User(
            teacher_code=data.get('teacher_code'),
            fullname=data.get('fullname'),
            username=data.get('username'),
            email=data.get('email'),
            phone=data.get('phone'),
            birthdate=data.get('birthdate'),
            gender=data.get('gender'),
            avatar=data.get('avatar'),
            role='teacher'
        )
        
        # 4. Thiết lập mật khẩu (sử dụng hàm băm mật khẩu trong model của bạn)
        password = data.get('password')
        if password:
            new_teacher.set_password(password)
        else:
            return jsonify({"success": False, "message": "Mật khẩu là bắt buộc!"}), 400

        # 5. Gán các lớp phụ trách (Xử lý danh sách ID lớp)
        class_ids = data.get('classes', []) # Mong đợi một list [1, 2, 3]
        if class_ids:
            new_teacher.classes = Class.query.filter(Class.id.in_(class_ids)).all()

        # 6. Lưu vào Database
        db.session.add(new_teacher)
        db.session.commit()

        # 7. Trả về thông tin giáo viên vừa tạo
        return jsonify({
            "success": True,
            "message": "Thêm giảng viên thành công!",
            "data": {
                "id": new_teacher.id,
                "teacher_code": new_teacher.teacher_code,
                "username": new_teacher.username,
                "fullname": new_teacher.fullname,
                "role": new_teacher.role,
                "classes": [c.id for c in new_teacher.classes]
            }
        }), 200 

    except Exception as e:
        db.session.rollback()
        return jsonify({"success": False, "message": f"Lỗi hệ thống: {str(e)}"}), 500

@teachers_bp.route('/delete', methods=['DELETE'])
@login_required
@admin_required
def delete_teachers():
    data = request.get_json()
    id_list = data.get('teacher_ids', []) if data else []

    if not id_list:
        return jsonify({"success": False, "message": "Không có giảng viên nào được chọn."}), 400

    deleted_count = 0
    not_found_count = 0

    try:
        for uid in id_list:
            user = User.query.filter_by(id=uid, role='teacher').first()
            
            if user:
                user.classes = [] 
                Score.query.filter_by(student_id=uid).delete()
                db.session.delete(user)
                deleted_count += 1
            else:
                not_found_count += 1
        
        db.session.commit()

        return jsonify({
            "success": True,
            "message": f"Đã xoá thành công {deleted_count} giảng viên.",
            "details": {"deleted": deleted_count, "not_found": not_found_count}
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"success": False, "message": f"Lỗi trong quá trình xoá: {str(e)}"}), 500
    
@teachers_bp.route('/<int:id>/edit', methods=['POST'])
@login_required
@admin_required
def edit_teacher(id):
    # 1. Tìm giáo viên theo ID, đảm bảo đúng role là teacher
    user = User.query.filter_by(id=id, role='teacher').first()
    
    if not user:
        return jsonify({
            "success": False,
            "message": "Không tìm thấy giảng viên yêu cầu."
        }), 404

    # 2. Lấy dữ liệu JSON từ request body
    data = request.get_json()
    # --- KIỂM TRA TRÙNG LẶP TRƯỚC KHI SỬA ---
    if not data:
        return jsonify({"success": False, "message": "Dữ liệu trống!"}), 400
    
    new_email = data.get('email')
    if new_email and new_email != user.email:
        # Tìm xem có AI KHÁC đã dùng email này chưa
        existing_user = User.query.filter(User.email == new_email, User.id != id).first()
        if existing_user:
            return jsonify({
                "success": False, 
                "message": f"Email '{new_email}' đã được sử dụng bởi một tài khoản khác!"
            }), 400

    new_username = data.get('username')
    if new_username and new_username != user.username:
        existing_username = User.query.filter(User.username == new_username, User.id != id).first()
        if existing_username:
            return jsonify({
                "success": False, 
                "message": f"Tên đăng nhập '{new_username}' đã tồn tại!"
            }), 400
    try:
        # 3. Cập nhật các thông tin cơ bản
        user.teacher_code = data.get('teacher_code', user.teacher_code)
        user.fullname = data.get('fullname', user.fullname)
        user.email = new_email if new_email else user.email
        user.username = new_username if new_username else user.username
        user.phone = data.get('phone', user.phone)
        user.birthdate = data.get('birthdate', user.birthdate)
        user.gender = data.get('gender', user.gender)
        user.avatar = data.get('avatar', user.avatar)

        # 4. Gán lại danh sách các lớp phụ trách (nếu có gửi kèm)
        if 'classes' in data:
            class_ids = data.get('classes', [])
            user.classes = Class.query.filter(Class.id.in_(class_ids)).all()

        # 5. Lưu thay đổi
        db.session.commit()

        # 6. Trả về thông tin sau khi cập nhật
        return jsonify({
            "success": True,
            "message": "Cập nhật thông tin giảng viên thành công!",
            "data": {
                "id": user.id,
                "teacher_code": user.teacher_code,
                "fullname": user.fullname,
                "email": user.email,
                "classes": [c.id for c in user.classes]
            }
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({
            "success": False,
            "message": f"Lỗi database: {str(e)}"
        }), 500

@teachers_bp.route('/input-score', methods=['POST'])
@login_required
def input_score():
    # 1. Kiểm tra quyền (Chỉ Admin hoặc Teacher mới được nhập điểm)
    if current_user.role not in ['admin', 'teacher']:
        return jsonify({"success": False, "message": "Bạn không có quyền nhập điểm"}), 403

    data = request.get_json()
    if not data:
        return jsonify({"success": False, "message": "Dữ liệu JSON không hợp lệ!"}), 400

    student_id = data.get('student_id')
    subject_id = data.get('subject_id')
    process_score = data.get('process_score')
    final_score = data.get('final_score')
    semester = data.get('semester', 'Học kỳ 2 - 2026')

    if not student_id or not subject_id:
        return jsonify({"success": False, "message": "Thiếu student_id hoặc subject_id"}), 400

    try:
        # 2. Tìm sinh viên để lấy thông tin trả về sau này
        student = User.query.get(student_id)
        if not student:
            return jsonify({"success": False, "message": "Không tìm thấy sinh viên này"}), 404

        # 3. Tìm môn học
        subject = Subject.query.get(subject_id)
        if not subject:
            return jsonify({"success": False, "message": "Môn học không tồn tại"}), 404

        # 4. Xử lý lưu điểm (Upsert)
        score_entry = Score.query.filter_by(student_id=student_id, subject_id=subject_id).first()

        if score_entry:
            score_entry.process_score = process_score
            score_entry.final_score = final_score
            score_entry.semester = semester
            message = "Cập nhật điểm thành công!"
        else:
            score_entry = Score(
                student_id=student_id,
                subject_id=subject_id,
                process_score=process_score,
                final_score=final_score,
                semester=semester
            )
            db.session.add(score_entry)
            message = "Nhập điểm mới thành công!"

        db.session.commit()

        # 5. Trả về Response đầy đủ thông tin theo yêu cầu
        return jsonify({
            "success": True,
            "message": message,
            "data": {
                "student_info": {
                    "id": student.id,
                    "fullname": student.fullname,
                    "student_code": student.student_code,
                    "email": student.email,
                    "phone": student.phone,
                },
                "score_info": {
                    "subject": subject.name,
                    "process_score": score_entry.process_score,
                    "final_score": score_entry.final_score,
                    "semester": score_entry.semester
                }
            }
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"success": False, "message": f"Lỗi database: {str(e)}"}), 500
    
@teachers_bp.route('/class-scores/<int:class_id>', methods=['GET'])
@login_required
def get_class_scores(class_id):
    # 1. Tìm lớp học
    target_class = Class.query.get_or_404(class_id)

    # 2. Lấy danh sách sinh viên thuộc lớp này (Dùng quan hệ N-N assigned_classes)
    # Cách lấy từ relationship:
    students = target_class.students 
    
    if not students:
        return jsonify({
            "success": True, 
            "message": f"Lớp {target_class.name} chưa có sinh viên nào.",
            "data": []
        }), 200

    student_ids = [s.id for s in students]

    # 3. Lấy tất cả điểm của các sinh viên này
    scores = Score.query.filter(Score.student_id.in_(student_ids)).all()

    results = []
    for s in scores:
        # Lấy thông tin từ relationship để không phải query db lần nữa (.get)
        # student_info = s.student (Dùng backref 'student' từ model Score)
        # subject_info = s.subject (Dùng backref 'subject' từ model Score)
        
        # Tính điểm trung bình môn
        p_score = s.process_score if s.process_score is not None else 0
        f_score = s.final_score if s.final_score is not None else 0
        avg = round((p_score * 0.3) + (f_score * 0.7), 2)

        results.append({
            "student_code": s.student.student_code,
            "student_name": s.student.fullname,
            "subject_name": s.subject.name,
            "process_score": s.process_score,
            "final_score": s.final_score,
            "average": avg,
            "semester": s.semester
        })

    return jsonify({
        "success": True,
        "class_name": target_class.name,
        "total_records": len(results),
        "data": results
    }), 200