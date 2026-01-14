from flask import Blueprint, render_template, request, jsonify, current_app
from app import db
from app.models import TransformerSpec, OptimizationResult
from app.services.optimizer import run_optimization
from datetime import datetime
import threading
import json

optimize_bp = Blueprint('optimize', __name__)

# Aktif optimizasyon durumlarini tut
optimization_status = {}

@optimize_bp.route('/')
def index():
    """Optimizasyon sayfasi"""
    # Session cache'i temizle - guncel verileri oku
    db.session.expire_all()

    transformers = TransformerSpec.query.order_by(TransformerSpec.created_at.desc()).all()

    # Secili transformator icin gecmis optimizasyonlari al (convergence grafigi icin)
    import os
    selected_transformer_id = request.args.get('transformer_id', type=int)
    recent_results = []
    if selected_transformer_id:
        all_results = OptimizationResult.query.filter(
            OptimizationResult.transformer_id == selected_transformer_id,
            OptimizationResult.status == 'completed',
            OptimizationResult.min_total_cost.isnot(None),
            OptimizationResult.result_file.isnot(None)
        ).order_by(OptimizationResult.created_at.asc()).all()

        # Sadece dosyasi gercekten var olan kayitlari al ve duplikeleri filtrele
        seen_files = set()
        for r in all_results:
            # Dosya var mi kontrol et
            if not r.result_file or not os.path.exists(r.result_file):
                continue
            # Ayni dosya yoluna sahip kayitlari atla (duplikasyon)
            if r.result_file in seen_files:
                continue
            seen_files.add(r.result_file)
            recent_results.append(r)

    return render_template('optimize/index.html',
                          transformers=transformers,
                          recent_results=recent_results,
                          selected_transformer_id=selected_transformer_id)

# Aktif result_id'yi tut (basit cozum)
current_result_id = {'value': None}


@optimize_bp.route('/start', methods=['POST'])
def start():
    """Optimizasyonu baslat"""
    data = request.get_json()
    transformer_id = data.get('transformer_id')

    if not transformer_id:
        return jsonify({'success': False, 'error': 'Transformator ID gerekli'})

    transformer = TransformerSpec.query.get_or_404(transformer_id)

    # Ayni transformer icin zaten calisan optimizasyon var mi kontrol et
    running = OptimizationResult.query.filter_by(
        transformer_id=transformer_id,
        status='running'
    ).first()
    if running:
        return jsonify({
            'success': False,
            'error': 'Bu transformator icin zaten bir optimizasyon calisiyor',
            'result_id': running.id
        })

    # Yeni sonuc kaydi olustur
    result = OptimizationResult(
        transformer_id=transformer_id,
        status='running'
    )
    db.session.add(result)
    db.session.commit()

    # Aktif result_id'yi kaydet
    current_result_id['value'] = result.id

    # Durumu kaydet
    optimization_status[result.id] = {
        'status': 'running',
        'progress': 0,
        'message': 'Optimizasyon baslatiliyor...',
        'result_id': result.id
    }

    # Mevcut app referansini al
    app = current_app._get_current_object()

    # Arka planda calistir
    thread = threading.Thread(target=run_optimization_async,
                              args=(transformer.id, result.id, app))
    thread.daemon = True
    thread.start()

    return jsonify({
        'success': True,
        'result_id': result.id,
        'message': 'Optimizasyon baslatildi'
    })


@optimize_bp.route('/run/<int:id>', methods=['POST'])
def run(id):
    """Optimizasyonu baslat (eski endpoint, uyumluluk icin)"""
    transformer = TransformerSpec.query.get_or_404(id)

    # Yeni sonuc kaydi olustur
    result = OptimizationResult(
        transformer_id=id,
        status='running'
    )
    db.session.add(result)
    db.session.commit()

    current_result_id['value'] = result.id

    # Durumu kaydet
    optimization_status[result.id] = {
        'status': 'running',
        'progress': 0,
        'message': 'Optimizasyon baslatiliyor...',
        'result_id': result.id
    }

    # Mevcut app referansini al
    app = current_app._get_current_object()

    # Arka planda calistir
    thread = threading.Thread(target=run_optimization_async,
                              args=(transformer.id, result.id, app))
    thread.daemon = True
    thread.start()

    return jsonify({
        'success': True,
        'result_id': result.id,
        'message': 'Optimizasyon baslatildi'
    })

def run_optimization_async(transformer_id, result_id, app):
    """Optimizasyonu arka planda calistir"""
    from app import db

    with app.app_context():
        # Session cache'i temizle - guncel degerleri oku
        db.session.expire_all()
        try:
            transformer = TransformerSpec.query.get(transformer_id)
            result = OptimizationResult.query.get(result_id)

            if not result:
                return

            # Optimizasyonu calistir
            optimization_status[result_id]['message'] = 'Hesaplamalar yapiliyor...'
            optimization_status[result_id]['progress'] = 10

            output = run_optimization(transformer, result_id, optimization_status)

            # Sonuclari kaydet - fresh query ile
            result = OptimizationResult.query.get(result_id)
            if result:
                result.status = 'completed'
                result.total_designs = output.get('total_designs', 0)
                result.valid_designs = output.get('valid_designs', 0)
                result.duration_seconds = output.get('duration', 0)
                result.min_total_cost = output.get('min_total_cost', 0)
                result.min_active_cost = output.get('min_active_cost', 0)
                result.result_file = output.get('result_file', '')

                # Kullanilan ayarlari JSON olarak kaydet
                if output.get('settings'):
                    result.settings_json = json.dumps(output['settings'], ensure_ascii=False)

                transformer = TransformerSpec.query.get(transformer_id)
                if transformer:
                    transformer.is_optimized = True
                    transformer.optimization_date = datetime.now()

                db.session.commit()

            optimization_status[result_id] = {
                'status': 'completed',
                'progress': 100,
                'message': 'Optimizasyon tamamlandi!'
            }

        except Exception as e:
            try:
                result = OptimizationResult.query.get(result_id)
                if result:
                    result.status = 'error'
                    result.error_message = str(e)
                    db.session.commit()
            except:
                pass

            optimization_status[result_id] = {
                'status': 'error',
                'progress': 0,
                'message': f'Hata: {str(e)}'
            }

@optimize_bp.route('/status')
@optimize_bp.route('/status/<int:result_id>')
def status(result_id=None):
    """Optimizasyon durumunu sorgula"""
    # Eger result_id verilmediyse aktif olani kullan
    if result_id is None:
        result_id = current_result_id.get('value')

    if result_id is None:
        return jsonify({'status': 'idle', 'progress': 0, 'message': 'Aktif optimizasyon yok'})

    if result_id in optimization_status:
        status_data = optimization_status[result_id].copy()
        status_data['result_id'] = result_id

        # Tamamlandiysa sonuc sayisini ekle
        if status_data.get('status') == 'completed':
            result = OptimizationResult.query.get(result_id)
            if result:
                status_data['result_count'] = result.valid_designs or 0

        return jsonify(status_data)
    else:
        result = OptimizationResult.query.get(result_id)
        if result:
            return jsonify({
                'status': result.status,
                'progress': 100 if result.status == 'completed' else 0,
                'message': result.error_message or '',
                'result_id': result_id,
                'result_count': result.valid_designs or 0
            })
        return jsonify({'status': 'not_found', 'progress': 0, 'message': 'Sonuc bulunamadi'})

@optimize_bp.route('/start-with-settings', methods=['POST'])
def start_with_settings():
    """Onerilen ayarlarla optimizasyon baslat"""
    from app.models import ScanRange

    data = request.get_json()
    transformer_id = data.get('transformer_id')
    suggested_ranges = data.get('suggested_ranges', {})

    if not transformer_id:
        return jsonify({'success': False, 'error': 'Transformator ID gerekli'})

    transformer = TransformerSpec.query.get_or_404(transformer_id)

    # Onerilen ayarlari veritabanina kaydet
    for param_name, values in suggested_ranges.items():
        scan_range = ScanRange.query.filter_by(name=param_name).first()
        if scan_range:
            scan_range.min_value = values['min']
            scan_range.max_value = values['max']
            scan_range.step = values['step']

    db.session.commit()

    # Yeni sonuc kaydi olustur
    result = OptimizationResult(
        transformer_id=transformer_id,
        status='running'
    )
    db.session.add(result)
    db.session.commit()

    current_result_id['value'] = result.id

    # Durumu kaydet
    optimization_status[result.id] = {
        'status': 'running',
        'progress': 0,
        'message': 'Onerilen ayarlarla optimizasyon baslatiliyor...',
        'result_id': result.id
    }

    # Mevcut app referansini al
    app = current_app._get_current_object()

    # Arka planda calistir
    thread = threading.Thread(target=run_optimization_async,
                              args=(transformer.id, result.id, app))
    thread.daemon = True
    thread.start()

    return jsonify({
        'success': True,
        'result_id': result.id,
        'message': 'Optimizasyon onerilen ayarlarla baslatildi'
    })


@optimize_bp.route('/run-batch', methods=['POST'])
def run_batch():
    """Toplu optimizasyon"""
    data = request.get_json()
    transformer_ids = data.get('ids', [])

    # Mevcut app referansini al
    app = current_app._get_current_object()

    results = []
    for tid in transformer_ids:
        transformer = TransformerSpec.query.get(tid)
        if transformer:
            result = OptimizationResult(
                transformer_id=tid,
                status='pending'
            )
            db.session.add(result)
            db.session.commit()
            results.append({'id': tid, 'result_id': result.id})

    # Sirasyla calistir (ileride queue sistemi eklenebilir)
    for r in results:
        thread = threading.Thread(target=run_optimization_async,
                                  args=(r['id'], r['result_id'], app))
        thread.daemon = True
        thread.start()

    return jsonify({
        'success': True,
        'results': results,
        'message': f'{len(results)} optimizasyon baslatildi'
    })
