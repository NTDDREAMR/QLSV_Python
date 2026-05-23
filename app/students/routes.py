from flask import jsonify, request
from flask_login import current_user, login_required
from app import db
from app.models import User, Class
from app.students import students_bp
from collections import defaultdict
from datetime import datetime

# Helper function giữ nguyên logic lọc nhưng đảm bảo tính ổn định
def get_filterable_students(search_term):
    query = User.query.filter_by(role='student')
    
    if search_term:
        query = query.filter(
            (User.student_code.ilike(f'%{search_term}%')) |
            (User.fullname.ilike(f'%{search_term}%'))
        )
    
    # Giáo viên chỉ xem được sinh viên trong các lớp mình phụ trách
    if current_user.role == 'teacher':
        assigned_class_ids = [c.id for c in current_user.classes]
        if not assigned_class_ids:
            return []
        query = query.filter(User.class_id.in_(assigned_class_ids))
        
    return query.all()

# Helper function - kiểm tra quyền quản lý sinh viên
def can_manage_student(student):
    if current_user.role == 'admin':
        return True
    if current_user.role == 'teacher':
        return student.class_id in [c.id for c in current_user.classes]
    return False

# Helper function - kiểm tra quyền xem sinh viên
def can_view_student(student):
    if current_user.role in ['admin', 'teacher']:
        return True
    if current_user.role == 'student':
        return current_user.id == student.id
    return False

@students_bp.route('/statistics', methods=['GET'])
@login_required
def student_statistics():
    if current_user.role == 'student':
        return jsonify({
            "success": False,
            "message": "Bạn không có quyền truy cập dữ liệu thống kê sinh viên."
        }), 403

    students = []
    teacher_class_count = None

    if current_user.role == 'admin':
        students = User.query.filter_by(role='student').all()
    elif current_user.role == 'teacher':
        teacher_class_count = len(current_user.classes)
        assigned_class_ids = [c.id for c in current_user.classes]
        if assigned_class_ids:
            students = User.query.filter_by(role='student').filter(User.class_id.in_(assigned_class_ids)).all()

    class_scores = defaultdict(list)
    gender_scores = defaultdict(list)
    
    # Khởi tạo mặc định các dải điểm/học lực để tránh thiếu hụt trường dữ liệu ở Frontend
    grade_stats = {
        "Giỏi": 0, "Khá": 0, "Trung bình": 0, "Yếu": 0, "Kém": 0, "Chưa có điểm": 0
    }
    score_ranges = {
        "8.0-10": 0, "7.0-8.5": 0, "5.5-7.0": 0, "4.0-5.5": 0, "0-4.0": 0, "Chưa có điểm": 0
    }
    
    total_students = len(students)
    valid_scores = []

    if students:
        for student in students:
            # Thống kê theo lớp (Theo cấu trúc một-nhiều thực tế của database)
            class_name = student.class_.name if student.class_ else 'Chưa phân lớp'
            
            # Thống kê theo giới tính
            gender = student.gender or 'Không xác định'
            
            # Thống kê chi tiết dựa trên điểm số (score)
            if student.score is not None:
                class_scores[class_name].append(student.score)
                gender_scores[gender].append(student.score)
                valid_scores.append(student.score)
                
                # Phân loại Học lực
                if student.score >= 8.0:
                    grade_stats['Giỏi'] += 1
                elif student.score >= 7.0:
                    grade_stats['Khá'] += 1
                elif student.score >= 5.5:
                    grade_stats['Trung bình'] += 1
                elif student.score >= 4.0:
                    grade_stats['Yếu'] += 1
                else:
                    grade_stats['Kém'] += 1
                    
                # Phân loại Dải điểm
                if student.score >= 8.0:
                    score_ranges['8.0-10'] += 1
                elif student.score >= 7.0:
                    score_ranges['7.0-8.5'] += 1
                elif student.score >= 5.5:
                    score_ranges['5.5-7.0'] += 1
                elif student.score >= 4.0:
                    score_ranges['4.0-5.5'] += 1
                else:
                    score_ranges['0-4.0'] += 1
            else:
                grade_stats['Chưa có điểm'] += 1
                score_ranges['Chưa có điểm'] += 1

    #Tính điểm trung bình
    avg_scores_by_class = {}
    for class_name, scores in class_scores.items():
        avg_scores_by_class[class_name] = round(sum(scores) / len(scores), 2) if scores else 0

    avg_scores_by_gender = {}
    for gender, scores in gender_scores.items():
        avg_scores_by_gender[gender] = round(sum(scores) / len(scores), 2) if scores else 0

    avg_score_total = round(sum(valid_scores) / len(valid_scores), 2) if valid_scores else 0
    total_classes = Class.query.count()

    return jsonify({
        "success": True,
        "message": "Lấy dữ liệu thống kê thành công.",
        "data": {
            "summary": {
                "totalStudents": total_students,
                "totalClasses": total_classes,
                "avgScoreTotal": avg_score_total,
                "teacherClassCount": teacher_class_count
            },
            "avgScoresByClass": avg_scores_by_class,
            "avgScoresByGender": avg_scores_by_gender,
            "gradeDistribution": grade_stats,
            "scoreRanges": score_ranges
        }
    }), 200

@students_bp.route('/list', methods=['GET'])
@login_required
def student_list():
    # 1. Lấy các tham số từ Query String (URL)
    search = request.args.get('search', '')
    sort_by = request.args.get('sort_by', 'student_code')
    sort_order = request.args.get('sort_order', 'asc')
    page = int(request.args.get('page', 1))
    per_page = 15

    # 2. Lấy danh sách sinh viên đã qua bộ lọc quyền hạn (Helper function)
    students_query_result = get_filterable_students(search)
    
    if not students_query_result and current_user.role == 'teacher':
        return jsonify({"success": True, "data": [], "message": "Bạn chưa được gán lớp nào"}), 200

    # 3. Logic phân quyền cho Role là Sinh viên
    if current_user.role == 'student':
        students = [current_user]
    else:
        students = students_query_result

    # 4. Thực hiện Sắp xếp (Sorting)
    reverse_order = (sort_order == 'desc')
    if sort_by == 'student_code':
        students = sorted(students, key=lambda x: x.student_code or '', reverse=reverse_order)
    elif sort_by == 'fullname':
        students = sorted(students, key=lambda x: x.fullname or '', reverse=reverse_order)
    elif sort_by == 'class_name':
        students = sorted(students, key=lambda x: x.class_.name if x.class_ else '', reverse=reverse_order)
    elif sort_by == 'score':
        # Lưu ý: Điểm này lấy từ cột score cũ trong bảng User hoặc bạn có thể sửa lại tính từ bảng Score
        students = sorted(students, key=lambda x: x.score if x.score is not None else -1, reverse=reverse_order)

    # 5. Thực hiện Phân trang (Pagination)
    total = len(students)
    total_pages = (total + per_page - 1) // per_page
    start = (page - 1) * per_page
    end = start + per_page
    students_page = students[start:end]

    # 6. Chuẩn bị dữ liệu JSON trả về
    student_data = []
    for s in students_page:
        student_data.append({
            "id": s.id,
            "student_code": s.student_code,
            "fullname": s.fullname,
            "email": s.email,
            "gender": s.gender,
            "class_name": s.class_.name if s.class_ else "Chưa xếp lớp",
            "score_average": s.score # Bạn có thể thay bằng s.average_score() nếu đã sửa hàm này
        })

    return jsonify({
        "success": True,
        "current_page": page,
        "per_page": per_page,
        "total_students": total,
        "total_pages": total_pages,
        "data": student_data,
        "permissions": {
            "can_create": current_user.role in ['admin', 'teacher']
        }
    }), 200

@students_bp.route('/create', methods=['POST'])
@login_required
def create_student():
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "message": "Dữ liệu không hợp lệ hoặc bị trống"}), 400
    required_fields = ['username', 'password', 'student_code', 'fullname', 'email', 'class_id']
    for field in required_fields:
        if not data.get(field):
            return jsonify({"success": False, "message": f"Trường '{field}' là bắt buộc"}), 400
    try:
        if User.query.filter_by(username=data['username']).first():
            return jsonify({"success": False, "message": "Tên đăng nhập đã tồn tại"}), 400
        
        if User.query.filter_by(student_code=data['student_code']).first():
            return jsonify({"success": False, "message": "Mã sinh viên đã tồn tại"}), 400
            
        if User.query.filter_by(email=data['email']).first():
            return jsonify({"success": False, "message": "Email đã tồn tại"}), 400

        class_id = int(data['class_id'])
        if current_user.role == 'teacher':
            assigned_class_ids = [c.id for c in current_user.classes]
            if class_id not in assigned_class_ids:
                return jsonify({
                    "success": False, 
                    "message": f"Bạn không có quyền thêm sinh viên vào lớp có ID {class_id}"
                }), 403

        birthdate = None
        if data.get('birthdate'):
            try:
                birthdate = datetime.strptime(data['birthdate'], '%Y-%m-%d').date()
            except ValueError:
                return jsonify({"success": False, "message": "Định dạng ngày sinh phải là YYYY-MM-DD"}), 400
        student = User(
            username=data['username'],
            role='student',
            student_code=data['student_code'],
            fullname=data['fullname'],
            birthdate=birthdate,
            gender=data.get('gender'),
            email=data['email'],
            class_id=class_id,
            avatar=data.get('avatar')
        )
        student.set_password(data['password'])

        db.session.add(student)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": f"Đã thêm sinh viên {student.fullname} thành công",
            "data": {
                "id": student.id,
                "student_code": student.student_code,
                "fullname": student.fullname,
                "class_id": student.class_id
            }
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"success": False, "message": f"Lỗi hệ thống: {str(e)}"}), 500

@students_bp.route('/<int:id>/edit', methods=['PUT', 'POST'])
@login_required
def edit_student(id):
    # 1. Tìm sinh viên
    student = User.query.filter_by(id=id, role='student').first()
    if not student:
        return jsonify({"success": False, "message": "Không tìm thấy sinh viên"}), 404

    # 2. Kiểm tra quyền quản lý
    if not can_manage_student(student):
        return jsonify({
            "success": False, 
            "message": "Bạn không có quyền sửa thông tin sinh viên này"
        }), 403

    data = request.get_json()
    if not data:
        return jsonify({"success": False, "message": "Dữ liệu trống"}), 400

    try:
        # --- QUAN TRỌNG: CHỈNH SỬA VỀ MỘT - NHIỀU ---
        # Lấy class_id đơn lẻ từ data
        new_class_id = data.get('class_id')
        
        if new_class_id is not None:
            # Nếu data gửi lên là mảng [10], ta lấy phần tử đầu tiên cho chắc chắn
            if isinstance(new_class_id, list):
                new_class_id = new_class_id[0] if len(new_class_id) > 0 else None
            
            # Kiểm tra quyền nếu là giáo viên (chỉ được gán vào lớp mình dạy)
            if current_user.role == 'teacher' and new_class_id:
                teacher_class_ids = [c.id for c in current_user.classes]
                if int(new_class_id) not in teacher_class_ids:
                    return jsonify({
                        "success": False, 
                        "message": "Bạn không có quyền gán sinh viên vào lớp này"
                    }), 403
            
            # Gán trực tiếp vào cột class_id (Quan hệ Một - Nhiều)
            student.class_id = new_class_id

        # 3. Cập nhật các thông tin cá nhân khác
        new_email = data.get('email')
        if new_email and new_email != student.email:
            if User.query.filter(User.email == new_email, User.id != id).first():
                return jsonify({"success": False, "message": "Email đã được sử dụng"}), 400
            student.email = new_email

        new_code = data.get('student_code')
        if new_code and new_code != student.student_code:
            if User.query.filter(User.student_code == new_code, User.id != id).first():
                return jsonify({"success": False, "message": "Mã sinh viên đã tồn tại"}), 400
            student.student_code = new_code

        student.fullname = data.get('fullname', student.fullname)
        student.gender = data.get('gender', student.gender)
        
        # Cập nhật điểm (score) nếu có gửi lên
        if 'score' in data:
            student.score = data.get('score')

        if data.get('birthdate'):
            try:
                student.birthdate = datetime.strptime(data['birthdate'], '%Y-%m-%d').date()
            except ValueError:
                return jsonify({"success": False, "message": "Định dạng ngày sinh sai (YYYY-MM-DD)"}), 400
            
        if data.get('password'):
            student.set_password(data['password'])

        db.session.commit()
        db.session.refresh(student)
        # 4. TRẢ VỀ RESPONSE (Sử dụng s.class_ để lấy thông tin 1 lớp duy nhất)
        return jsonify({
            "success": True,
            "message": f"Cập nhật thông tin sinh viên {student.fullname} thành công",
            "data": {
                "id": student.id,
                "fullname": student.fullname,
                "student_code": student.student_code,
                "email": student.email,
                "code_class": student.class_id if student.class_id else "Chưa xếp lớp"
            }
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"success": False, "message": f"Lỗi: {str(e)}"}), 500    

@students_bp.route('/delete', methods=['DELETE'])
@login_required
def delete_students():
    data = request.get_json()
    student_ids = data.get('student_ids', []) if data else []
    if not student_ids:
        return jsonify({
            "success": False, 
            "message": "Không có sinh viên nào được chọn để xoá."
        }), 400
    if current_user.role not in ['admin', 'teacher']:
        return jsonify({
            "success": False, 
            "message": "Bạn không có quyền thực hiện chức năng xóa."
        }), 403
    deleted_count = 0
    forbidden_count = 0
    not_found_count = 0

    try:
        for s_id in student_ids:
            student = User.query.filter_by(id=s_id, role='student').first()
            if not student:
                not_found_count += 1
                continue
            if can_manage_student(student):
                db.session.delete(student)
                deleted_count += 1
            else:
                forbidden_count += 1
        if deleted_count > 0:
            db.session.commit()
            message = f"Đã xoá thành công {deleted_count} sinh viên."
        else:
            message = "Không có sinh viên nào được xóa (do sai ID hoặc không đủ quyền)."
        return jsonify({
            "success": True if deleted_count > 0 else False,
            "message": message,
            "details": {
                "deleted": deleted_count,
                "forbidden": forbidden_count,
                "not_found": not_found_count
            }
        }), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({
            "success": False,
            "message": f"Lỗi hệ thống trong quá trình xoá: {str(e)}"
        }), 500
    
