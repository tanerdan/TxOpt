from flask import Blueprint, render_template, request, jsonify, flash, redirect, url_for
from app import db
from app.models import MaterialPrice, CoreMaterial, CalculationConstant, StructuralParam, ScanRange

settings_bp = Blueprint('settings', __name__)

@settings_bp.route('/')
def index():
    """Ayarlar ana sayfasi"""
    return render_template('settings/index.html')

# ==================== MALZEME FIYATLARI ====================
@settings_bp.route('/prices')
def prices():
    """Malzeme fiyatlari"""
    iletken = MaterialPrice.query.filter_by(category='iletken').all()
    izolasyon = MaterialPrice.query.filter_by(category='izolasyon').all()
    diger = MaterialPrice.query.filter_by(category='diger').all()
    return render_template('settings/prices.html',
                           iletken=iletken, izolasyon=izolasyon, diger=diger)

@settings_bp.route('/prices/update', methods=['POST'])
def update_prices():
    """Malzeme fiyatlarini guncelle"""
    try:
        for key, value in request.form.items():
            if key.startswith('price_'):
                price_id = int(key.replace('price_', ''))
                price = MaterialPrice.query.get(price_id)
                if price:
                    price.value = float(value)
        db.session.commit()
        flash('Fiyatlar guncellendi!', 'success')
    except Exception as e:
        flash(f'Hata: {str(e)}', 'danger')
    return redirect(url_for('settings.prices'))

# ==================== NUVE MALZEMELERI ====================
@settings_bp.route('/core-materials')
def core_materials():
    """Nuve malzemeleri"""
    materials = CoreMaterial.query.all()
    return render_template('settings/core_materials.html', materials=materials)

@settings_bp.route('/core-materials/update', methods=['POST'])
def update_core_materials():
    """Nuve malzeme fiyatlarini guncelle"""
    try:
        for key, value in request.form.items():
            if key.startswith('cost_'):
                mat_id = int(key.replace('cost_', ''))
                material = CoreMaterial.query.get(mat_id)
                if material:
                    material.cost_per_ton = float(value)
            elif key.startswith('active_'):
                mat_id = int(key.replace('active_', ''))
                material = CoreMaterial.query.get(mat_id)
                if material:
                    material.is_active = True
        # Aktif olmayanlari bul
        active_ids = [int(k.replace('active_', '')) for k in request.form.keys() if k.startswith('active_')]
        for mat in CoreMaterial.query.all():
            if mat.id not in active_ids:
                mat.is_active = False
        db.session.commit()
        flash('Nuve malzemeleri guncellendi!', 'success')
    except Exception as e:
        flash(f'Hata: {str(e)}', 'danger')
    return redirect(url_for('settings.core_materials'))

# ==================== HESAPLAMA SABITLERI ====================
@settings_bp.route('/constants')
def constants():
    """Hesaplama sabitleri"""
    limitler = CalculationConstant.query.filter_by(category='limitler').all()
    izolasyon = CalculationConstant.query.filter_by(category='izolasyon').all()
    iletken = CalculationConstant.query.filter_by(category='iletken').all()
    diger = CalculationConstant.query.filter_by(category='diger').all()
    return render_template('settings/constants.html',
                           limitler=limitler, izolasyon=izolasyon,
                           iletken=iletken, diger=diger)

@settings_bp.route('/constants/update', methods=['POST'])
def update_constants():
    """Sabitleri guncelle"""
    try:
        for key, value in request.form.items():
            if key.startswith('const_'):
                const_id = int(key.replace('const_', ''))
                const = CalculationConstant.query.get(const_id)
                if const:
                    const.value = float(value)
        db.session.commit()
        flash('Sabitler guncellendi!', 'success')
    except Exception as e:
        flash(f'Hata: {str(e)}', 'danger')
    return redirect(url_for('settings.constants'))

# ==================== YAPISAL PARAMETRELER ====================
@settings_bp.route('/structural')
def structural():
    """Yapisal parametreler (Um'ye gore)"""
    params = StructuralParam.query.order_by(StructuralParam.um_kv).all()
    return render_template('settings/structural.html', params=params)

@settings_bp.route('/structural/update', methods=['POST'])
def update_structural():
    """Yapisal parametreleri guncelle"""
    try:
        for param in StructuralParam.query.all():
            prefix = f'param_{param.id}_'
            param.a = float(request.form.get(f'{prefix}a', param.a))
            param.g = float(request.form.get(f'{prefix}g', param.g))
            param.gp = float(request.form.get(f'{prefix}gp', param.gp))
            param.alpha = float(request.form.get(f'{prefix}alpha', param.alpha))
            param.beta = float(request.form.get(f'{prefix}beta', param.beta))
            param.kf = float(request.form.get(f'{prefix}kf', param.kf))
            param.kr = float(request.form.get(f'{prefix}kr', param.kr))
            param.k1 = float(request.form.get(f'{prefix}k1', param.k1))
            param.u = float(request.form.get(f'{prefix}u', param.u))
        db.session.commit()
        flash('Yapisal parametreler guncellendi!', 'success')
    except Exception as e:
        flash(f'Hata: {str(e)}', 'danger')
    return redirect(url_for('settings.structural'))

# ==================== TARAMA ARALIKLARI ====================
@settings_bp.route('/ranges')
def ranges():
    """Tarama araliklari"""
    scan_ranges = ScanRange.query.all()
    return render_template('settings/ranges.html', ranges=scan_ranges)

@settings_bp.route('/ranges/update', methods=['POST'])
def update_ranges():
    """Tarama araliklarini guncelle"""
    try:
        for sr in ScanRange.query.all():
            # Template'deki input name formati: min_1, max_1, step_1
            sr.min_value = float(request.form.get(f'min_{sr.id}', sr.min_value))
            sr.max_value = float(request.form.get(f'max_{sr.id}', sr.max_value))
            sr.step = float(request.form.get(f'step_{sr.id}', sr.step))
        db.session.commit()
        flash('Tarama araliklari guncellendi!', 'success')
    except Exception as e:
        flash(f'Hata: {str(e)}', 'danger')
    return redirect(url_for('settings.ranges'))
