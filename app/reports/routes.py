from flask import send_file, flash, after_this_request, redirect, url_for, jsonify, request
from flask_login import current_user, login_required
from app import app
from app.models import User
from app.reports import reports_bp
from app.students.routes import get_filterable_students
import pandas as pd
import tempfile
import os
import io
import traceback
from app.rules.permissions import admin_required

def create_and_send_temp_file_with_name(data, file_type, custom_name):
    """Tạo và gửi file tạm thời Excel với tên file tuỳ chỉnh"""
    temp_filename = None
    try:
        if file_type == 'excel':
            df = data
            temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx')
            temp_filename = temp_file.name
            temp_file.close()
            with pd.ExcelWriter(temp_filename, engine='openpyxl') as writer:
                df.to_excel(writer, index=False, sheet_name='Danh sách GV')
            app.logger.info(f'Đã tạo file Excel tạm thành công')
            mime_type = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            download_name = custom_name
        else:
            raise ValueError(f'Loại file không hỗ trợ: {file_type}')
        @after_this_request
        def remove_file(response):
            try:
                if temp_filename and os.path.exists(temp_filename):
                    os.unlink(temp_filename)
                    app.logger.info(f'Đã xóa file tạm thành công')
            except Exception as e:
                app.logger.error(f'Lỗi khi xóa file tạm: {str(e)}')
            return response
        return send_file(
            temp_filename,
            mimetype=mime_type,
            as_attachment=True,
            download_name=download_name
        )
    except Exception as e:
        app.logger.error(f'Lỗi khi tạo và gửi file: {str(e)}')
        app.logger.error(traceback.format_exc())
        flash(f'Lỗi khi tạo và gửi file: {str(e)}', 'danger')
        return redirect(url_for('teachers.teacher_list')) 
    

@reports_bp.route('/export-excel-student', methods=['GET'])
@login_required
def export_excel():
    if current_user.role not in ['admin', 'teacher']:
        return jsonify({"success": False, "message": "Bạn không có quyền xuất báo cáo."}), 403

    search = request.args.get('search', '')
    students = get_filterable_students(search)
    
    if not students:
        return jsonify({"success": False, "message": "Không có dữ liệu sinh viên để xuất"}), 404
    data = []
    for student in students:
        data.append({
            'Mã SV': student.student_code,
            'Họ và tên': student.fullname,
            'Ngày sinh': student.birthdate.strftime('%d/%m/%Y') if student.birthdate else '',
            'Giới tính': student.gender or '',
            'Email': student.email or '',
            'Lớp': student.class_.name if student.class_ else '',
            'Điểm TB': student.score if student.score is not None else 'Chưa có điểm'
        })

    df = pd.DataFrame(data)
    output = io.BytesIO()
    
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        df.to_excel(writer, index=False, sheet_name='Danh sách sinh viên')
        
    output.seek(0)
    filename = f"Danh_sach_sinh_vien.xlsx"
    return send_file(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=filename
    )

@reports_bp.route('/export-excel-teachers', methods=['GET'])
@login_required
@admin_required
def export_excel_teachers():
    search = ""
    # Lấy danh sách giảng viên
    query = User.query.filter_by(role='teacher')
    if search:
        query = query.filter((User.teacher_code.ilike(f'%{search}%')) | (User.fullname.ilike(f'%{search}%')))
    teachers = query.all()
    if not teachers:
        flash('Không có dữ liệu giảng viên để xuất', 'warning')
        return redirect(url_for('teachers.teacher_list'))
    data = []
    for teacher in teachers:
        data.append({
            'Mã GV': teacher.teacher_code,
            'Họ và tên': teacher.fullname,
            'Tên đăng nhập': teacher.username,
            'Email': teacher.email or '',
            'SĐT': teacher.phone or '',
            'Ngày sinh': teacher.birthdate.strftime('%d/%m/%Y') if teacher.birthdate else '',
            'Giới tính': teacher.gender or '',
            'Các lớp phụ trách': ', '.join([c.name for c in teacher.classes])
        })
    df = pd.DataFrame(data)
    return create_and_send_temp_file_with_name(df, 'excel', 'danh_sach_giang_vien.xlsx')

