"""
CAD Routes - 3D Model API Endpoints
"""

from flask import Blueprint, jsonify, request, send_file, current_app
from app.models import OptimizationResult
import os
import json
import subprocess
import sys
import tempfile
import pandas as pd

cad_bp = Blueprint('cad', __name__, url_prefix='/cad')


def get_result_params(result_id: int, row_index: int = 0) -> dict:
    """
    Optimizasyon sonucundan CAD parametrelerini al

    Args:
        result_id: OptimizationResult ID
        row_index: CSV'deki satir indeksi (0 = en iyi sonuc)

    Returns:
        CAD parametreleri dict
    """
    result = OptimizationResult.query.get(result_id)
    if not result or not result.result_file:
        return None

    # CSV dosyasini oku
    csv_path = os.path.join(current_app.root_path, '..', result.result_file)
    if not os.path.exists(csv_path):
        return None

    try:
        df = pd.read_csv(csv_path)
        if row_index >= len(df):
            row_index = 0

        row = df.iloc[row_index]

        # CSV kolonlarindan CAD parametrelerine donusum
        params = {
            # Nuve
            'core_a': float(row.get('core_a', 100)),
            'core_b': float(row.get('core_a', 100)),  # Kare kesit varsayimi
            'core_height': float(row.get('window_height', 300)),
            'core_width': float(row.get('window_width', 150)),

            # AG sargi
            'lv_inner_d': float(row.get('core_a', 100)) * 1.1,  # Nuve + izolasyon
            'lv_outer_d': float(row.get('core_a', 100)) * 1.1 + float(row.get('lv_thickness', 20)) * 2,
            'lv_height': float(row.get('lv_height', float(row.get('window_height', 300)) * 0.9)),

            # YG sargi
            'hv_inner_d': float(row.get('core_a', 100)) * 1.1 + float(row.get('lv_thickness', 20)) * 2 + 10,
            'hv_outer_d': float(row.get('core_a', 100)) * 1.1 + float(row.get('lv_thickness', 20)) * 2 + 10 + float(row.get('hv_thickness', 30)) * 2,
            'hv_height': float(row.get('hv_height', float(row.get('window_height', 300)) * 0.9)),
        }

        # Eger CSV'de direkt degerler varsa onlari kullan
        if 'lv_inner_d' in row:
            params['lv_inner_d'] = float(row['lv_inner_d'])
        if 'lv_outer_d' in row:
            params['lv_outer_d'] = float(row['lv_outer_d'])
        if 'hv_inner_d' in row:
            params['hv_inner_d'] = float(row['hv_inner_d'])
        if 'hv_outer_d' in row:
            params['hv_outer_d'] = float(row['hv_outer_d'])

        return params

    except Exception as e:
        current_app.logger.error(f"CSV okuma hatasi: {e}")
        return None


@cad_bp.route('/preview-data/<int:result_id>')
def preview_data(result_id):
    """
    Three.js icin 3D model parametrelerini dondur

    Query params:
        row: CSV satir indeksi (default: 0)
    """
    row_index = request.args.get('row', 0, type=int)
    params = get_result_params(result_id, row_index)

    if params is None:
        return jsonify({'success': False, 'error': 'Sonuc bulunamadi veya parametreler alinamadi'}), 404

    return jsonify({
        'success': True,
        'params': params
    })


@cad_bp.route('/export-step/<int:result_id>', methods=['POST'])
def export_step(result_id):
    """
    STEP dosyasi olustur ve indir

    JSON body:
        row: CSV satir indeksi (default: 0)
        include_tank: Tank dahil edilsin mi (default: false)
        params: Ozel parametreler (opsiyonel)
    """
    data = request.get_json() or {}
    row_index = data.get('row', 0)
    include_tank = data.get('include_tank', False)
    custom_params = data.get('params')

    # Parametreleri al
    if custom_params:
        params = custom_params
    else:
        params = get_result_params(result_id, row_index)

    if params is None:
        return jsonify({'success': False, 'error': 'Parametreler alinamadi'}), 404

    try:
        # CadQuery import (lazy loading)
        from app.services.cad_model import export_step as cad_export

        # Gecici dosya olustur
        temp_dir = tempfile.gettempdir()
        result = OptimizationResult.query.get(result_id)
        filename = f"transformer_{result.transformer.name}_{result_id}.step" if result else f"transformer_{result_id}.step"
        # Dosya adindaki ozel karakterleri temizle
        filename = "".join(c for c in filename if c.isalnum() or c in ('_', '-', '.')).strip()
        output_path = os.path.join(temp_dir, filename)

        # STEP export
        cad_export(params, output_path, include_tank)

        return send_file(
            output_path,
            as_attachment=True,
            download_name=filename,
            mimetype='application/step'
        )

    except ImportError as e:
        return jsonify({
            'success': False,
            'error': f'CadQuery yuklu degil: {str(e)}'
        }), 500
    except Exception as e:
        current_app.logger.error(f"STEP export hatasi: {e}")
        return jsonify({
            'success': False,
            'error': f'Export hatasi: {str(e)}'
        }), 500


@cad_bp.route('/launch-viewer/<int:result_id>', methods=['POST'])
def launch_viewer(result_id):
    """
    PyQt5 3D Viewer'i baslat

    JSON body:
        row: CSV satir indeksi (default: 0)
        params: Ozel parametreler (opsiyonel)
    """
    data = request.get_json() or {}
    row_index = data.get('row', 0)
    custom_params = data.get('params')

    # Parametreleri al
    if custom_params:
        params = custom_params
    else:
        params = get_result_params(result_id, row_index)

    if params is None:
        return jsonify({'success': False, 'error': 'Parametreler alinamadi'}), 404

    try:
        # Viewer script yolu
        viewer_script = os.path.join(
            current_app.root_path,
            'tools',
            'transformer_viewer.py'
        )

        if not os.path.exists(viewer_script):
            return jsonify({
                'success': False,
                'error': 'Viewer script bulunamadi'
            }), 404

        # Parametreleri JSON olarak gonder
        params_json = json.dumps(params)

        # Subprocess olarak baslat (arka planda)
        subprocess.Popen(
            [sys.executable, viewer_script, params_json],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True
        )

        return jsonify({
            'success': True,
            'message': '3D Viewer baslatildi'
        })

    except Exception as e:
        current_app.logger.error(f"Viewer baslatma hatasi: {e}")
        return jsonify({
            'success': False,
            'error': f'Viewer baslatma hatasi: {str(e)}'
        }), 500


@cad_bp.route('/default-params')
def default_params():
    """Varsayilan CAD parametrelerini dondur"""
    try:
        from app.services.cad_model import get_default_params
        return jsonify({
            'success': True,
            'params': get_default_params()
        })
    except ImportError:
        return jsonify({
            'success': False,
            'error': 'CadQuery yuklu degil'
        }), 500
