from flask import Blueprint, render_template, request, jsonify, send_file, current_app
from app.models import OptimizationResult, TransformerSpec, ScanRange
from app import db
import pandas as pd
import numpy as np
import os

results_bp = Blueprint('results', __name__)


# Parametre bazinda minimum adim degerleri
MIN_STEPS = {
    'core_a': 2,
    'lv_turn': 1,
    'j_lv': 0.01,
    'j_hv': 0.01,
    'lv_thickness': 0.05,
}


def get_min_step(param_name):
    """Parametre icin minimum adim degerini dondur"""
    return MIN_STEPS.get(param_name, 0.01)


def calculate_suggested_settings(df, current_settings):
    """
    Ilk 100 sonuca gore onerilen tarama ayarlarini hesapla.
    Guvenli yontem: min-max + guvenlik marji
    """
    if df.empty or not current_settings:
        return {}

    suggested = {}
    current_ranges = current_settings.get('tarama_araliklari', {})

    # Parametre eslesmeleri: CSV kolonu -> ayar adi
    param_mappings = {
        'core_a': {'csv_col': 'core_a', 'step_divisor': 2, 'margin_multiplier': 1},
        'lv_turn': {'csv_col': 'lv_turn', 'step_divisor': 2, 'margin_multiplier': 2},
        'j_lv': {'csv_col': 'j_lv', 'step_divisor': 2, 'margin_multiplier': 1},
        'j_hv': {'csv_col': 'j_hv', 'step_divisor': 2, 'margin_multiplier': 1},
        'lv_thickness': {'csv_col': 'lv_thickness', 'step_divisor': 2, 'margin_multiplier': 1},
    }

    for param_name, config in param_mappings.items():
        csv_col = config['csv_col']
        if csv_col not in df.columns:
            continue

        current = current_ranges.get(param_name, {})
        if not current:
            continue

        values = df[csv_col].dropna()
        if values.empty:
            continue

        # Mevcut ayarlar
        curr_min = current.get('min', 0)
        curr_max = current.get('max', 0)
        curr_step = current.get('step', 1)

        # Ilk 100 sonuctaki min/max
        data_min = values.min()
        data_max = values.max()

        # Guvenlik marji: mevcut adim * carpan
        margin = curr_step * config['margin_multiplier']

        # Yeni aralik: data min/max +/- guvenlik marji
        new_min = max(curr_min, data_min - margin)  # Mevcut min'den kucuk olamaz
        new_max = min(curr_max, data_max + margin)  # Mevcut max'tan buyuk olamaz

        # Yeni adim: mevcut adimin yarisi (daha hassas)
        new_step = curr_step / config['step_divisor']

        # Minimum adim kontrolu
        min_step = MIN_STEPS.get(param_name, 0.01)

        # Degerler icin uygun yuvarlamalar
        if param_name in ['core_a']:
            new_min = round(new_min / 5) * 5  # 5'in katlarina yuvarla
            new_max = round(new_max / 5) * 5
            new_step = max(min_step, round(new_step))
        elif param_name == 'lv_turn':
            new_min = int(new_min)
            new_max = int(new_max)
            new_step = max(min_step, int(new_step))
        else:
            new_min = round(new_min, 2)
            new_max = round(new_max, 2)
            new_step = max(min_step, round(new_step, 3))

        # Tahmini kombinasyon sayisi
        if new_step > 0:
            count = int((new_max - new_min) / new_step) + 1
        else:
            count = 1

        suggested[param_name] = {
            'current': {'min': curr_min, 'max': curr_max, 'step': curr_step},
            'suggested': {'min': new_min, 'max': new_max, 'step': new_step},
            'data_range': {'min': round(data_min, 3), 'max': round(data_max, 3)},
            'count': count
        }

    # Toplam tahmini kombinasyon sayisi
    total_combinations = 1
    for param in suggested.values():
        total_combinations *= param['count']
    suggested['_total_combinations'] = total_combinations

    return suggested


class ResultWrapper:
    """Template uyumlulugu icin wrapper sinifi"""
    def __init__(self, result, best_cost=None, result_count=0, is_best=False):
        self.id = result.id
        self.transformer = result.transformer
        self.created_at = result.created_at
        self.result_file = result.result_file
        self.status = result.status
        self.best_cost = best_cost or result.min_total_cost or 0
        self.result_count = result_count or result.valid_designs or 0
        self.is_best = is_best


@results_bp.route('/')
def index():
    """Sonuclar listesi"""
    results_raw = OptimizationResult.query.order_by(OptimizationResult.created_at.desc()).all()

    # Wrapper ile sar
    results = []
    min_cost = float('inf')
    for r in results_raw:
        if r.min_total_cost and r.min_total_cost < min_cost:
            min_cost = r.min_total_cost

    for r in results_raw:
        is_best = r.min_total_cost == min_cost if r.min_total_cost else False
        results.append(ResultWrapper(r, is_best=is_best))

    return render_template('results/index.html', results=results)


@results_bp.route('/view/<int:result_id>')
def view(result_id):
    """Sonuc detayi"""
    result_raw = OptimizationResult.query.get_or_404(result_id)

    # Kaydedilmis ayarlar (o optimizasyon icin kullanilan - tarihsel kayit)
    saved_settings = result_raw.get_settings() if hasattr(result_raw, 'get_settings') else {}

    # Guncel veritabani tarama araliklari
    current_scan_ranges = {}
    for sr in ScanRange.query.all():
        current_scan_ranges[sr.name] = {
            'min': sr.min_value,
            'max': sr.max_value,
            'step': sr.step
        }

    # opt_settings'i guncel araliklarla olustur (onerilen ayarlar hesabi icin)
    opt_settings = saved_settings.copy() if saved_settings else {}
    opt_settings['tarama_araliklari'] = current_scan_ranges

    # CSV dosyasini oku
    all_results = []
    top_results = []
    total_count = 0
    all_costs = []
    suggested_settings = {}

    if result_raw.result_file and os.path.exists(result_raw.result_file):
        try:
            df = pd.read_csv(result_raw.result_file, sep=';', decimal=',')

            # Sutun isimlerini normalize et (CSV kolonlari -> template kolonlari)
            # total_cost
            if 'total_Tx_cost' in df.columns:
                df['total_cost'] = df['total_Tx_cost']
            elif 'Toplam_Maliyet' in df.columns:
                df['total_cost'] = df['Toplam_Maliyet']
            else:
                df['total_cost'] = 0

            # load_loss - CSV'de "Load Loss Total" olarak geliyor
            if 'Load Loss Total' in df.columns:
                df['load_loss'] = df['Load Loss Total']
            elif 'Yuk_Kaybi' in df.columns:
                df['load_loss'] = df['Yuk_Kaybi']
            else:
                df['load_loss'] = 0

            # no_load_loss - CSV'de mevcut
            if 'no_load_loss' not in df.columns:
                if 'Bosta_Kayip' in df.columns:
                    df['no_load_loss'] = df['Bosta_Kayip']
                else:
                    df['no_load_loss'] = 0

            # core_weight - CSV'de mevcut
            if 'core_weight' not in df.columns:
                if 'Nuve_Agirligi' in df.columns:
                    df['core_weight'] = df['Nuve_Agirligi']
                else:
                    df['core_weight'] = 0

            # winding_weight - CSV'de lv_cond_weight + hv_cond_weight
            if 'winding_weight' not in df.columns:
                lv_w = df['lv_cond_weight'] if 'lv_cond_weight' in df.columns else 0
                hv_w = df['hv_cond_weight'] if 'hv_cond_weight' in df.columns else 0
                df['winding_weight'] = lv_w + hv_w

            # J_lv - CSV'de j_lv olarak (kucuk harf)
            if 'j_lv' in df.columns:
                df['J_lv'] = df['j_lv']
            elif 'lv_g' in df.columns:
                df['J_lv'] = df['lv_g']
            else:
                df['J_lv'] = 0

            # J_hv - CSV'de j_hv olarak (kucuk harf)
            if 'j_hv' in df.columns:
                df['J_hv'] = df['j_hv']
            elif 'hv_g' in df.columns:
                df['J_hv'] = df['hv_g']
            else:
                df['J_hv'] = 0

            # Bt - CSV'deki 'b' kolonu (LV iletken kalinligi degil, manyetik akis)
            if 'b' in df.columns:
                df['Bt'] = df['b']
            else:
                df['Bt'] = 0

            # D - core_a (nuve kisa kenar)
            if 'core_a' in df.columns:
                df['D'] = df['core_a']
            else:
                df['D'] = 0

            # d - core_b (nuve uzun kenar)
            if 'core_b' in df.columns:
                df['d'] = df['core_b']
            else:
                df['d'] = 0

            # H - Yukseklik (core_w_height)
            if 'core_w_height' in df.columns:
                df['H'] = df['core_w_height']
            else:
                df['H'] = 0

            # Maliyete gore sirala
            if 'total_cost' in df.columns:
                df = df.sort_values('total_cost')

            total_count = len(df)  # Tum gecerli cozum sayisi
            top_results = df.head(10).to_dict('records')
            all_results = df.head(100).to_dict('records')

            # Grafik icin tum sonuclarin maliyet degerleri
            all_costs = df['total_cost'].tolist()

            # Onerilen ayarlari hesapla (ilk 100 sonuca gore)
            suggested_settings = calculate_suggested_settings(df.head(100), opt_settings)
        except Exception as e:
            print(f"CSV okuma hatasi: {e}")
            total_count = 0
            all_costs = []
            suggested_settings = {}

    # Result wrapper olustur
    # total_designs = optimizer'dan gelen toplam gecerli tasarim sayisi (nuve kayip hesabi sonrasi)
    # total_count = CSV'deki satir sayisi (FIXED_DESIGN_COUNT ile sinirli)
    actual_total = result_raw.total_designs or total_count
    result = ResultWrapper(
        result_raw,
        best_cost=result_raw.min_total_cost or (top_results[0]['total_cost'] if top_results else 0),
        result_count=actual_total  # Gercek toplam gecerli tasarim sayisi
    )

    return render_template('results/view.html',
                          result=result,
                          top_results=top_results,
                          all_results=all_results,
                          all_costs=all_costs,
                          opt_settings=opt_settings,
                          suggested_settings=suggested_settings,
                          get_min_step=get_min_step)


@results_bp.route('/download/<int:result_id>')
def download_csv(result_id):
    """CSV indir"""
    result = OptimizationResult.query.get_or_404(result_id)

    if result.result_file and os.path.exists(result.result_file):
        return send_file(
            result.result_file,
            as_attachment=True,
            download_name=f'{result.transformer.name}_results.csv'
        )
    return "Dosya bulunamadi", 404


@results_bp.route('/download-excel/<int:result_id>')
def download_excel(result_id):
    """Excel olarak indir - ayarlar ayri sheet'te"""
    result = OptimizationResult.query.get_or_404(result_id)

    if result.result_file and os.path.exists(result.result_file):
        try:
            df = pd.read_csv(result.result_file, sep=';', decimal=',')
            excel_path = result.result_file.replace('.csv', '.xlsx')

            # Excel writer ile birden fazla sheet olustur
            with pd.ExcelWriter(excel_path, engine='openpyxl') as writer:
                # Sonuclar sheet'i
                df.to_excel(writer, sheet_name='Sonuclar', index=False)

                # Ayarlar sheet'i
                opt_settings = result.get_settings() if hasattr(result, 'get_settings') else {}
                if opt_settings:
                    settings_data = []

                    # Tarama araliklari
                    if opt_settings.get('tarama_araliklari'):
                        settings_data.append({'Kategori': 'TARAMA ARALIKLARI', 'Parametre': '', 'Deger': ''})
                        for name, vals in opt_settings['tarama_araliklari'].items():
                            settings_data.append({
                                'Kategori': '',
                                'Parametre': name,
                                'Deger': f"Min: {vals['min']}, Max: {vals['max']}, Adim: {vals['step']}"
                            })

                    # Malzeme fiyatlari
                    if opt_settings.get('malzeme_fiyatlari'):
                        settings_data.append({'Kategori': 'MALZEME FIYATLARI', 'Parametre': '', 'Deger': ''})
                        for name, val in opt_settings['malzeme_fiyatlari'].items():
                            settings_data.append({'Kategori': '', 'Parametre': name, 'Deger': f"{val} $/ton"})

                    # Hesaplama sabitleri
                    if opt_settings.get('hesaplama_sabitleri'):
                        settings_data.append({'Kategori': 'HESAPLAMA SABITLERI', 'Parametre': '', 'Deger': ''})
                        for name, val in opt_settings['hesaplama_sabitleri'].items():
                            settings_data.append({'Kategori': '', 'Parametre': name, 'Deger': str(val)})

                    # Nuve malzemeleri
                    if opt_settings.get('nuve_malzemeleri'):
                        settings_data.append({'Kategori': 'NUVE MALZEMELERI', 'Parametre': '', 'Deger': ''})
                        settings_data.append({
                            'Kategori': '',
                            'Parametre': 'Aktif malzemeler',
                            'Deger': ', '.join(opt_settings['nuve_malzemeleri'])
                        })

                    if settings_data:
                        df_settings = pd.DataFrame(settings_data)
                        df_settings.to_excel(writer, sheet_name='Ayarlar', index=False)

            return send_file(
                excel_path,
                as_attachment=True,
                download_name=f'{result.transformer.name}_results.xlsx'
            )
        except Exception as e:
            return f"Excel olusturma hatasi: {e}", 500
    return "Dosya bulunamadi", 404


@results_bp.route('/delete/<int:result_id>', methods=['POST'])
def delete(result_id):
    """Sonuc sil"""
    result = OptimizationResult.query.get_or_404(result_id)

    try:
        # Dosyayi sil
        if result.result_file and os.path.exists(result.result_file):
            os.remove(result.result_file)
            # Excel varsa onu da sil
            excel_path = result.result_file.replace('.csv', '.xlsx')
            if os.path.exists(excel_path):
                os.remove(excel_path)

        db.session.delete(result)
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@results_bp.route('/api/data/<int:id>')
def api_data(id):
    """API: Sonuc verileri (grafikler icin)"""
    result = OptimizationResult.query.get_or_404(id)

    if result.result_file and os.path.exists(result.result_file):
        try:
            df = pd.read_csv(result.result_file, sep=';', decimal=',')

            # Grafik verileri
            data = {
                'total_costs': df['total_Tx_cost'].head(50).tolist(),
                'active_costs': df['active_part_cost'].head(50).tolist(),
                'core_weights': df['core_weight'].head(50).tolist() if 'core_weight' in df.columns else [],
                'materials': df['material_name'].value_counts().to_dict() if 'material_name' in df.columns else {},
                'lv_g': df['lv_g'].head(50).tolist() if 'lv_g' in df.columns else [],
                'hv_g': df['hv_g'].head(50).tolist() if 'hv_g' in df.columns else [],
            }
            return jsonify(data)
        except Exception as e:
            return jsonify({'error': str(e)}), 500
    return jsonify({'error': 'Dosya bulunamadi'}), 404

@results_bp.route('/compare')
def compare():
    """Sonuclari karsilastir"""
    result_ids = request.args.getlist('ids')

    if not result_ids or len(result_ids) < 2:
        return "En az 2 sonuc secmelisiniz", 400

    results_raw = OptimizationResult.query.filter(OptimizationResult.id.in_(result_ids)).all()

    # Wrapper ile sar
    results = [ResultWrapper(r) for r in results_raw]

    # En iyi sonuclari oku
    best_results = []
    for r in results_raw:
        if r.result_file and os.path.exists(r.result_file):
            try:
                df = pd.read_csv(r.result_file, sep=';', decimal=',', nrows=1)
                # Sutun isimlerini normalize et
                if 'total_Tx_cost' in df.columns:
                    df['total_cost'] = df['total_Tx_cost']
                if 'lv_g' in df.columns:
                    df['J_lv'] = df['lv_g']
                if 'hv_g' in df.columns:
                    df['J_hv'] = df['hv_g']
                if 'Load Loss Total' in df.columns:
                    df['load_loss'] = df['Load Loss Total']
                if 'core_a' in df.columns:
                    df['d'] = df['core_a']
                if 'core_b' in df.columns:
                    df['b'] = df['core_b']
                if 'hv_od_a' in df.columns:
                    df['D'] = df['hv_od_a']
                if 'core_w_height' in df.columns:
                    df['H'] = df['core_w_height']

                best = df.iloc[0].to_dict()
                best_results.append(type('Best', (), best)())
            except:
                best_results.append(None)
        else:
            best_results.append(None)

    min_cost = min(r.best_cost for r in results if r.best_cost)
    overall_best_cost = min(b.total_cost for b in best_results if b and hasattr(b, 'total_cost')) if best_results else 0

    return render_template('results/compare.html',
                          results=results,
                          best_results=best_results,
                          min_cost=min_cost,
                          overall_best_cost=overall_best_cost)


@results_bp.route('/compare/select')
def compare_select():
    """Karsilastirma icin sonuc sec"""
    results_raw = OptimizationResult.query.filter_by(status='completed').order_by(
        OptimizationResult.created_at.desc()).all()
    results = [ResultWrapper(r) for r in results_raw]
    return render_template('results/compare_select.html', results=results)


@results_bp.route('/design/<int:result_id>/<int:row_index>')
def design(result_id, row_index):
    """Detay dizayn sayfasi - Tab yapisi ile parametreleri goster/duzenle"""
    result = OptimizationResult.query.get_or_404(result_id)

    if not result.result_file or not os.path.exists(result.result_file):
        return "Sonuc dosyasi bulunamadi", 404

    try:
        # CSV'den veri oku
        df = pd.read_csv(result.result_file, sep=';', decimal=',')

        # Maliyete gore sirala
        if 'total_Tx_cost' in df.columns:
            df = df.sort_values('total_Tx_cost')

        # Satir index kontrolu
        if row_index >= len(df):
            row_index = 0

        # Secilen satirin verilerini al
        row_data = df.iloc[row_index].to_dict()

        # NaN degerleri temizle
        for key, value in row_data.items():
            if pd.isna(value):
                row_data[key] = 0

        # Transformer bilgileri
        transformer = result.transformer

        return render_template('results/design.html',
                              result=result,
                              transformer=transformer,
                              row_data=row_data,
                              row_index=row_index)

    except Exception as e:
        return f"Veri okuma hatasi: {str(e)}", 500
