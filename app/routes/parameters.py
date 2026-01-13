from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash, current_app
from werkzeug.utils import secure_filename
from app import db
from app.models import TransformerSpec, CoreMaterial
import pandas as pd
import os

parameters_bp = Blueprint('parameters', __name__)

ALLOWED_EXTENSIONS = {'xlsx', 'xls'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@parameters_bp.route('/')
def index():
    """Transformator listesi"""
    transformers = TransformerSpec.query.order_by(TransformerSpec.created_at.desc()).all()
    return render_template('parameters/index.html', transformers=transformers)

@parameters_bp.route('/new', methods=['GET', 'POST'])
def new():
    """Yeni transformator ekle"""
    core_materials = CoreMaterial.query.filter_by(is_active=True).all()

    if request.method == 'POST':
        try:
            transformer = TransformerSpec(
                name=request.form['name'],
                um_kv=float(request.form['um_kv']),
                s_kva=float(request.form['s_kva']),
                hv_voltage=float(request.form['hv_voltage']),
                lv_voltage=float(request.form['lv_voltage']),
                f_hz=float(request.form['f_hz']),
                uk_percent=float(request.form['uk_percent']),
                load_loss_max=float(request.form['load_loss_max']),
                no_load_loss_max=float(request.form['no_load_loss_max']),
                ambient_temp=float(request.form['ambient_temp']),
                w_rise_ave=float(request.form['w_rise_ave']),
                w_rise_hs=float(request.form['w_rise_hs']),
                oil_rise_top=float(request.form['oil_rise_top']),
                winding_material=request.form['winding_material'],
                core_material=request.form['core_material']
            )
            db.session.add(transformer)
            db.session.commit()
            flash('Transformator basariyla eklendi!', 'success')
            return redirect(url_for('parameters.index'))
        except Exception as e:
            flash(f'Hata: {str(e)}', 'danger')

    return render_template('parameters/form.html', transformer=None, core_materials=core_materials)

@parameters_bp.route('/edit/<int:id>', methods=['GET', 'POST'])
def edit(id):
    """Transformator duzenle"""
    transformer = TransformerSpec.query.get_or_404(id)
    core_materials = CoreMaterial.query.filter_by(is_active=True).all()

    if request.method == 'POST':
        try:
            transformer.name = request.form['name']
            transformer.um_kv = float(request.form['um_kv'])
            transformer.s_kva = float(request.form['s_kva'])
            transformer.hv_voltage = float(request.form['hv_voltage'])
            transformer.lv_voltage = float(request.form['lv_voltage'])
            transformer.f_hz = float(request.form['f_hz'])
            transformer.uk_percent = float(request.form['uk_percent'])
            transformer.load_loss_max = float(request.form['load_loss_max'])
            transformer.no_load_loss_max = float(request.form['no_load_loss_max'])
            transformer.ambient_temp = float(request.form['ambient_temp'])
            transformer.w_rise_ave = float(request.form['w_rise_ave'])
            transformer.w_rise_hs = float(request.form['w_rise_hs'])
            transformer.oil_rise_top = float(request.form['oil_rise_top'])
            transformer.winding_material = request.form['winding_material']
            transformer.core_material = request.form['core_material']
            db.session.commit()
            flash('Transformator guncellendi!', 'success')
            return redirect(url_for('parameters.index'))
        except Exception as e:
            flash(f'Hata: {str(e)}', 'danger')

    return render_template('parameters/form.html', transformer=transformer, core_materials=core_materials)

@parameters_bp.route('/delete/<int:id>', methods=['POST'])
def delete(id):
    """Transformator sil"""
    transformer = TransformerSpec.query.get_or_404(id)
    db.session.delete(transformer)
    db.session.commit()
    flash('Transformator silindi!', 'success')
    return redirect(url_for('parameters.index'))

@parameters_bp.route('/upload', methods=['GET', 'POST'])
def upload():
    """Excel dosyasindan yukle"""
    if request.method == 'POST':
        if 'file' not in request.files:
            flash('Dosya secilmedi!', 'danger')
            return redirect(request.url)

        file = request.files['file']
        if file.filename == '':
            flash('Dosya secilmedi!', 'danger')
            return redirect(request.url)

        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)

            try:
                df = pd.read_excel(filepath)
                count = 0
                for _, row in df.iterrows():
                    transformer = TransformerSpec(
                        name=row.get('output_filename', f'Trafo_{count+1}'),
                        um_kv=float(row.get('Um', 36)),
                        s_kva=float(row.get('s_kVA', 160)),
                        hv_voltage=float(row.get('hv_voltage', 33000)),
                        lv_voltage=float(row.get('lv_voltage', 400)),
                        f_hz=float(row.get('f_Hz', 50)),
                        uk_percent=float(row.get('uk_percent', 4.5)),
                        load_loss_max=float(row.get('load_loss_max', 1925)),
                        no_load_loss_max=float(row.get('no_load_loss_max', 208)),
                        ambient_temp=float(row.get('ambient_temp', 40)),
                        w_rise_ave=float(row.get('w_rise_ave', 65)),
                        w_rise_hs=float(row.get('w_rise_hs', 78)),
                        oil_rise_top=float(row.get('oil_rise_top', 60)),
                        winding_material=row.get('winding_material', 'Al'),
                        core_material=row.get('core_material', 'CRGO_27110')
                    )
                    db.session.add(transformer)
                    count += 1

                db.session.commit()
                flash(f'{count} transformator yuklendi!', 'success')
            except Exception as e:
                flash(f'Excel okuma hatasi: {str(e)}', 'danger')
            finally:
                os.remove(filepath)

            return redirect(url_for('parameters.index'))
        else:
            flash('Gecersiz dosya formati! Sadece .xlsx ve .xls desteklenir.', 'danger')

    return render_template('parameters/upload.html')

@parameters_bp.route('/api/list')
def api_list():
    """API: Transformator listesi"""
    transformers = TransformerSpec.query.all()
    return jsonify([t.to_dict() for t in transformers])
