"""
Transformator Optimizasyon Servisi
Mevcut TdOpt_Obround_v3_03.py kodunun moduier versiyonu
"""

import math
import numpy as np
import pandas as pd
import time
import os
from numba import jit
from app.models import (
    MaterialPrice, CoreMaterial, CalculationConstant,
    StructuralParam, ScanRange
)

def round_to_multiple(value, multiple, direction='nearest'):
    """Degeri belirtilen sayinin katina yuvarla

    Args:
        value: Yuvarlanacak deger
        multiple: Kat degeri (ornegin 5)
        direction: 'up' (yukari), 'down' (asagi), 'nearest' (en yakin)

    Returns:
        int: Yuvarlanmis deger
    """
    if direction == 'up':
        return int(math.ceil(value / multiple) * multiple)
    elif direction == 'down':
        return int(math.floor(value / multiple) * multiple)
    else:
        return int(round(value / multiple) * multiple)

def get_settings():
    """Veritabanindan ayarlari al"""
    from app import db

    # Session cache'i temizle - guncel degerleri oku
    db.session.expire_all()

    settings = {}

    # Malzeme fiyatlari
    for price in MaterialPrice.query.all():
        settings[price.name] = price.value

    # Hesaplama sabitleri
    for const in CalculationConstant.query.all():
        settings[const.name] = const.value

    # Tarama araliklari
    settings['scan_ranges'] = {}
    for sr in ScanRange.query.all():
        settings['scan_ranges'][sr.name] = {
            'min': sr.min_value,
            'max': sr.max_value,
            'step': sr.step
        }

    return settings

def get_structural_params(um_kv):
    """Um degerine gore yapisal parametreleri al"""
    param = StructuralParam.query.filter_by(um_kv=um_kv).first()
    if not param:
        # En yakin degeri bul
        params = StructuralParam.query.all()
        param = min(params, key=lambda p: abs(p.um_kv - um_kv))
    return param

def get_core_materials():
    """Aktif nuve malzemelerini al"""
    materials = {}
    for mat in CoreMaterial.query.filter_by(is_active=True).all():
        if mat.loss_type == 'polynomial':
            coefficients = [
                mat.coeff_0, mat.coeff_1, mat.coeff_2, mat.coeff_3, mat.coeff_4,
                mat.coeff_5, mat.coeff_6, mat.coeff_7, mat.coeff_8
            ]
            materials[mat.name] = {
                'coefficients': coefficients,
                'cost_per_ton': mat.cost_per_ton,
                'loss_type': 'polynomial'
            }
        else:  # power
            materials[mat.name] = {
                'power_a': mat.power_a,
                'power_n': mat.power_n,
                'cost_per_ton': mat.cost_per_ton,
                'loss_type': 'power'
            }
    return materials

def get_conductor_properties(material, settings):
    """Iletken ozelliklerini al"""
    if material == 'Cu':
        return {
            'density': settings.get('cu_density', 8.96),
            'cost_per_ton_foil': settings.get('lme_cu', 10120) + settings.get('cu_premium', 1880),
            'cost_per_ton_round': settings.get('lme_cu', 10120) + settings.get('cu_premium', 1880),
            'loss_K': settings.get('cu_loss_k', 2.4),
            'stray_K': settings.get('cu_stray_k', 9),
            'maks_j': settings.get('cu_max_j', 3.7)
        }
    else:  # Al
        return {
            'density': settings.get('al_density', 2.70),
            'cost_per_ton_foil': settings.get('lme_al', 2550) + settings.get('al_foil_premium', 1351),
            'cost_per_ton_round': settings.get('lme_al', 2550) + settings.get('al_round_premium', 2086),
            'loss_K': settings.get('al_loss_k', 13),
            'stray_K': settings.get('al_stray_k', 19),
            'maks_j': settings.get('al_max_j', 2.5)
        }


# ==================== NUMBA JIT FONKSIYONLARI ====================

@jit(nopython=True)
def find_valid_cores_(core_a_min, core_a_max, lv_turn_min, lv_turn_max, lv_v, f, Kr, Kf, Bmax):
    valid_cores = []
    core_a = core_a_min
    while core_a <= core_a_max:
        lv_turn = lv_turn_min
        while lv_turn <= lv_turn_max:
            # Core_b degerlerini 5'in katina yuvarla (numba uyumlu)
            core_b_min = int(math.ceil(core_a / 5) * 5)  # 5'in ust katina
            core_b_max = int(math.floor(2 * core_a / 5) * 5)  # 5'in alt katina
            core_b = core_b_min
            while core_b <= core_b_max:
                a_gross_main = core_a * core_b
                a_gross_obround = (math.pi * core_a**2 / 4)
                a_net = (a_gross_main + a_gross_obround * Kr) * Kf / 1e6
                e = lv_v / math.sqrt(3) / lv_turn
                b = e / (4.44 * f * a_net)
                if 1 <= b < Bmax:
                    valid_cores.append((core_a, core_b, lv_turn, b, a_net))
                core_b += 5
            lv_turn += 1
        core_a += 5
    return valid_cores

@jit(nopython=True)
def calc_lv_with_optimization(j_lv, lv_thickness, lv_turn, core_a, core_b, a_param, i_lv,
                             lv_layer_ins_thick, lv_density, lv_cost_per_ton, lv_layer_ins_cost,
                             lv_loss_K, lv_stray_K, f, lv_maks_i2R, max_cool_channels=10):
    nr_cool_channels = 0

    for attempt in range(max_cool_channels + 1):
        lv_cond_height_raw = i_lv / (j_lv * lv_thickness)
        # lv_cond_height'i 5'in katina yuvarla (asagi)
        lv_cond_height = math.floor(lv_cond_height_raw / 5) * 5
        lv_rw_a_raw = lv_turn * lv_thickness + (lv_turn-1)*lv_layer_ins_thick
        # lv_rw_a'yi 0.5'in ust katina yuvarla (23.43 -> 23.5)
        lv_rw_a = math.ceil(lv_rw_a_raw * 2) / 2
        lv_rw_b = lv_rw_a
        lv_id_a = core_a + 2 * a_param
        lv_id_b = core_b
        lv_od_a = lv_id_a + 2 * lv_rw_a
        lv_od_b = lv_id_b
        lv_obr_b = lv_id_a + lv_rw_a + nr_cool_channels * 4.5

        lv_in_circumf = 2 * lv_id_b + math.pi * lv_id_a
        lv_in_equiv_d = lv_in_circumf / math.pi
        lv_out_circumf = 2 * lv_od_b + math.pi * lv_obr_b
        lv_out_equiv_d = lv_out_circumf / math.pi
        lv_mean_equiv_d = (lv_in_equiv_d + lv_out_equiv_d) / 2
        lv_mean_len = lv_mean_equiv_d * math.pi
        lv_cond_len = lv_mean_len * lv_turn
        lv_cond_q = lv_thickness * lv_cond_height

        lv_cond_weight = lv_cond_len * lv_cond_q * lv_density * 1e-6
        lv_cond_cost = lv_cond_weight * lv_cost_per_ton * 3 / 1000

        lv_ins_volume = lv_turn * lv_layer_ins_thick * lv_mean_len * lv_cond_height * 1e-9
        lv_ins_cost = lv_ins_volume * lv_layer_ins_cost * 3

        lv_i2R = lv_loss_K * j_lv**2 * lv_cond_weight
        h_ave = lv_cond_height - 15
        b_leak = 1.78 * i_lv * lv_turn / h_ave * 1e-3
        lv_stray_loss = lv_stray_K * f**2 * b_leak**2 * lv_thickness**2 * lv_cond_weight * 1e-3
        lv_bp_loss = 0.045 * i_lv**1.25 * (f / 50)**1.5
        lv_loss = lv_i2R + lv_stray_loss + lv_bp_loss

        if lv_loss <= lv_maks_i2R:
            base_area = lv_out_circumf * lv_cond_height * 0.9 * 1e-6
            extra_area = 4 * nr_cool_channels * lv_id_a * lv_cond_height * 0.9 * 1e-6
            lv_cool_area = base_area + extra_area

            lv_q = (lv_i2R + lv_stray_loss) / lv_cool_area
            lv_g1 = lv_q**0.8 / 31.4
            lv_g2 = lv_q * (lv_layer_ins_thick * lv_turn / 1000 / 2) / 0.15
            lv_g = lv_g1 + lv_g2

            if 8 <= lv_g <= 25:
                return [lv_cond_height, lv_rw_a, lv_rw_b, lv_id_a, lv_id_b, lv_od_a, lv_od_b, lv_obr_b,
                       lv_in_circumf, lv_in_equiv_d, lv_out_circumf, lv_out_equiv_d, lv_mean_equiv_d,
                       lv_mean_len, lv_cond_len, lv_cond_q, lv_cond_weight, lv_cond_cost,
                       lv_ins_volume, lv_ins_cost, lv_i2R, h_ave, b_leak, lv_stray_loss,
                       lv_bp_loss, lv_loss, lv_cool_area, lv_q, lv_g1, lv_g2, lv_g, nr_cool_channels]

            elif lv_g > 25 and attempt < max_cool_channels:
                nr_cool_channels += 1
                continue

            elif 8 <= lv_g <= 60:
                return [lv_cond_height, lv_rw_a, lv_rw_b, lv_id_a, lv_id_b, lv_od_a, lv_od_b, lv_obr_b,
                       lv_in_circumf, lv_in_equiv_d, lv_out_circumf, lv_out_equiv_d, lv_mean_equiv_d,
                       lv_mean_len, lv_cond_len, lv_cond_q, lv_cond_weight, lv_cond_cost,
                       lv_ins_volume, lv_ins_cost, lv_i2R, h_ave, b_leak, lv_stray_loss,
                       lv_bp_loss, lv_loss, lv_cool_area, lv_q, lv_g1, lv_g2, lv_g, nr_cool_channels]
            else:
                return None
        else:
            return None

    return None

@jit(nopython=True)
def calc_hv_with_optimization(j_hv, lv_od_a, lv_od_b, lv_cond_height, lv_loss, lv_rw_a, lv_rw_b, lv_obr_b, e, lv_turn,
                             i_hv, hv_v, hv_density, hv_loss_K, hv_stray_K, f,
                             load_loss_max, x_min, x_max, g, i_lv, s, hv_layer_ins_cost,
                             hv_cost_per_ton, lv_out_equiv_d, max_cool_channels=15):
    nr_cool_channels = 0

    for attempt in range(max_cool_channels + 1):
        hv_cond_q = i_hv / j_hv
        hv_cond_d_raw = math.sqrt(4 * hv_cond_q / math.pi)
        # hv_cond_d'yi 0.05'in ust katina yuvarla (numba uyumlu)
        hv_cond_d = math.ceil(hv_cond_d_raw * 20) / 20
        hv_cond_d_insulated = hv_cond_d + 0.11
        hv_el_height = lv_cond_height - 30
        h_ave = lv_cond_height - 15
        hv_turns_per_layer = math.floor(hv_el_height / hv_cond_d_insulated) - 1

        if hv_turns_per_layer <= 0:
            return None

        hv_turn = round(hv_v / e)
        hv_nr_of_layers = math.ceil(hv_turn * 1.05 / hv_turns_per_layer)

        if hv_nr_of_layers > 80:
            return None

        hv_layer_ins = (hv_turns_per_layer * 4 * e / 5500) * 2 / 3
        hv_rw_a_raw = hv_nr_of_layers * (hv_cond_d_insulated + hv_layer_ins)
        # hv_rw_a'yi 0.5'in ust katina yuvarla (numba uyumlu)
        hv_rw_a = math.ceil(hv_rw_a_raw * 2) / 2
        hv_rw_b = hv_rw_a

        hv_id_a = lv_od_a + 2 * g
        hv_id_b = lv_od_b
        hv_od_a = hv_id_a + 2 * hv_rw_a
        hv_od_b = hv_id_b
        hv_obr_b = lv_obr_b + hv_rw_a + nr_cool_channels * 4.5

        hv_in_circumf = 2 * hv_id_b + math.pi * (lv_obr_b + g)
        hv_in_equiv_d = hv_in_circumf / math.pi
        hv_out_circumf = 2 * hv_od_b + math.pi * hv_obr_b
        hv_out_equiv_d = hv_out_circumf / math.pi
        hv_mean_equiv_d = (hv_in_equiv_d + hv_out_equiv_d) / 2
        hv_mean_turn_len = hv_mean_equiv_d * math.pi
        hv_cond_len = hv_mean_turn_len * hv_turn * 1.05
        hv_cond_weight = hv_cond_q * hv_density * hv_cond_len * 1e-6
        hv_cond_cost = hv_cond_weight * hv_cost_per_ton * 3 / 1000

        hv_layer_ins_volume = hv_nr_of_layers * hv_layer_ins * hv_mean_turn_len * hv_el_height * 1e-9
        hv_ins_cost = hv_layer_ins_volume * hv_layer_ins_cost * 3

        hv_i2R = hv_loss_K * j_hv**2 * hv_cond_weight
        b_leak = 1.78 * i_lv * lv_turn / h_ave * 1e-3
        hv_stray_loss = hv_stray_K * f**2 * b_leak**2 * hv_cond_d**2 * hv_cond_weight * 0.49 * 1e-3
        hv_bp_loss = 0.045 * i_hv**1.25 * (f / 50)**1.5
        hv_loss_total = hv_i2R + hv_stray_loss + hv_bp_loss

        hv_loss_limit = load_loss_max - lv_loss * 3
        if hv_loss_total > hv_loss_limit / 3:
            return None

        base_area = (hv_in_circumf + hv_out_circumf) * hv_el_height * 0.9 * 1e-6
        extra_area = 4 * nr_cool_channels * hv_id_a * hv_el_height * 0.9 * 1e-6
        hv_cool_area = base_area + extra_area

        hv_q = (hv_i2R + hv_stray_loss) / hv_cool_area
        hv_g1 = hv_q**0.75 / 25
        hv_g2 = hv_q * ((hv_layer_ins + 0.11) * hv_nr_of_layers / 2 / 1000) / 0.15
        hv_g = hv_g1 + hv_g2

        if hv_g < 8:
            return None

        w_tot = lv_rw_a + g + hv_rw_a
        krog = 1 - w_tot / (math.pi * h_ave)
        d_m = (lv_out_equiv_d + hv_in_equiv_d) / 2
        w_x = (lv_rw_a + hv_rw_a) / 3 + g
        x = (1.24 * s * d_m * w_x * krog * 1.04 * (f / 50)) / (3 * e**2 * hv_el_height * 10)

        if x < x_min or x > x_max:
            return None

        if 8 <= hv_g <= 25:
            return [j_hv, hv_cond_q, hv_cond_d, hv_cond_d_insulated, hv_el_height, h_ave,
                   hv_turns_per_layer, hv_turn, hv_nr_of_layers, hv_layer_ins, hv_rw_a, hv_rw_b,
                   hv_id_a, hv_id_b, hv_od_a, hv_od_b, hv_mean_turn_len, hv_cond_weight,
                   hv_cond_cost, hv_layer_ins_volume, hv_ins_cost, hv_i2R, b_leak, hv_stray_loss,
                   hv_bp_loss, hv_loss_total, hv_cool_area, hv_q, hv_g1, hv_g2, hv_g, w_tot,
                   krog, d_m, w_x, x, nr_cool_channels]

        elif hv_g > 25 and attempt < max_cool_channels:
            nr_cool_channels += 1
            continue

        elif 8 <= hv_g <= 60:
            return [j_hv, hv_cond_q, hv_cond_d, hv_cond_d_insulated, hv_el_height, h_ave,
                   hv_turns_per_layer, hv_turn, hv_nr_of_layers, hv_layer_ins, hv_rw_a, hv_rw_b,
                   hv_id_a, hv_id_b, hv_od_a, hv_od_b, hv_mean_turn_len, hv_cond_weight,
                   hv_cond_cost, hv_layer_ins_volume, hv_ins_cost, hv_i2R, b_leak, hv_stray_loss,
                   hv_bp_loss, hv_loss_total, hv_cool_area, hv_q, hv_g1, hv_g2, hv_g, w_tot,
                   krog, d_m, w_x, x, nr_cool_channels]
        else:
            return None

    return None


def calc_core(material_name, material_data, lv_cond_height, hv_od_a,
             core_a, core_net_area, b, no_load_loss_max, gp, u, end_insul_lv, build_factor):
    """Nuve hesabi"""
    core_w_height = lv_cond_height + 2 * end_insul_lv + 2 * u
    # Bacak merkez mesafesini yukari yuvarlayarak tamsayi yap
    core_leg_center = math.ceil(hv_od_a + gp)
    w_max = core_a
    w_along = (3 * core_w_height + 4 * (core_leg_center - w_max)) * core_net_area * 7.65
    w_across = 6 * w_max * core_net_area * 7.65
    core_weight = w_along + w_across

    cost_per_ton = material_data['cost_per_ton']

    if material_data['loss_type'] == 'polynomial':
        coefficients = material_data['coefficients']
        specific_loss = sum(coeff * (b ** power) for power, coeff in enumerate(coefficients))
        specific_loss = max(0.0, specific_loss)
    else:  # power
        specific_loss = material_data['power_a'] * (b ** material_data['power_n'])

    no_load_loss = build_factor * specific_loss * core_weight

    if no_load_loss_max * 0.60 <= no_load_loss <= no_load_loss_max:
        core_cost = cost_per_ton * core_weight / 1000
        return [core_w_height, core_leg_center, w_max, w_along, w_across, core_weight,
                specific_loss, no_load_loss, core_cost, material_name, cost_per_ton]
    else:
        return None


def run_optimization(transformer, result_id, status_dict):
    """
    Ana optimizasyon fonksiyonu
    """
    start_time = time.time()

    # Ayarlari al
    settings = get_settings()
    struct_params = get_structural_params(transformer.um_kv)
    core_materials = get_core_materials()

    # Parametreler
    Um = transformer.um_kv
    s = transformer.s_kva
    uk = transformer.uk_percent
    load_loss_max = transformer.load_loss_max
    no_load_loss_max = transformer.no_load_loss_max
    f = transformer.f_hz
    hv_v = transformer.hv_voltage
    lv_v = transformer.lv_voltage
    lv_mat = transformer.winding_material
    hv_mat = transformer.winding_material

    # Yapisal parametreler
    a = struct_params.a
    g = struct_params.g
    gp = struct_params.gp
    Kr = struct_params.kr
    Kf = struct_params.kf
    u = struct_params.u

    # Sabitler
    Bmax = settings.get('bmax', 1.80)
    lv_layer_ins_thick = settings.get('lv_layer_ins_thick', 0.125)
    end_insul_lv = settings.get('end_insul_lv', 10)
    build_factor = settings.get('build_factor', 1.3)
    FIXED_DESIGN_COUNT = int(settings.get('fixed_design_count', 1000))

    # Malzeme ozellikleri
    lv_props = get_conductor_properties(lv_mat, settings)
    hv_props = get_conductor_properties(hv_mat, settings)

    # Hesaplama sabitleri
    i_lv = s / math.sqrt(3) / lv_v * 1000
    i_hv = s / 3 / hv_v * 1000
    lv_maks_i2R = (load_loss_max / 3) * 0.60
    x_min = uk * 0.80
    x_max = uk * 1.20

    # Tarama araliklari
    scan = settings.get('scan_ranges', {})

    # Core_a degerlerini 5'in katina yuvarla
    core_a_raw = scan.get('core_a', {'min': 80, 'max': 150, 'step': 5})
    core_a_range = {
        'min': round_to_multiple(core_a_raw['min'], 5, 'up'),
        'max': round_to_multiple(core_a_raw['max'], 5, 'down'),
        'step': 5
    }
    lv_turn_range = scan.get('lv_turn', {'min': 10, 'max': 50, 'step': 1})
    j_lv_range = scan.get('j_lv', {'min': 1.0, 'max': 2.5, 'step': 0.1})

    # lv_thickness degerlerini 0.5'in katina yuvarla
    lv_thick_raw = scan.get('lv_thickness', {'min': 0.5, 'max': 2.5, 'step': 0.5})
    lv_thick_range = {
        'min': round_to_multiple(lv_thick_raw['min'] * 2, 1, 'up') / 2,  # 0.5'in katina yuvarla
        'max': round_to_multiple(lv_thick_raw['max'] * 2, 1, 'down') / 2,
        'step': 0.5
    }

    j_hv_range = scan.get('j_hv', {'min': 1.0, 'max': 3.7, 'step': 0.1})

    # DEBUG: Kullanilan araliklari logla
    print(f"\n[OPT-{result_id}] ===== KULLANILAN ARALIKLAR =====")
    print(f"  core_a: {core_a_range['min']} - {core_a_range['max']} (adim: {core_a_range['step']})")
    print(f"  lv_turn: {lv_turn_range['min']} - {lv_turn_range['max']} (adim: {lv_turn_range['step']})")
    print(f"  j_lv: {j_lv_range['min']} - {j_lv_range['max']} (adim: {j_lv_range['step']})")
    print(f"  j_hv: {j_hv_range['min']} - {j_hv_range['max']} (adim: {j_hv_range['step']})")
    print(f"  lv_thickness: {lv_thick_range['min']} - {lv_thick_range['max']} (adim: {lv_thick_range['step']})")
    print(f"[OPT-{result_id}] ================================\n")

    # Fiyatlar
    lv_layer_ins_cost = settings.get('lv_layer_ins_cost', 3500)
    hv_layer_ins_cost = settings.get('hv_layer_ins_cost', 3500)
    oil_cost_per_ton = settings.get('oil_cost', 1850)
    tank_cost_per_ton = settings.get('tank_cost', 3500)

    # 1. Core kombinasyonlari
    status_dict[result_id]['message'] = 'Nuve kombinasyonlari hesaplaniyor...'
    status_dict[result_id]['progress'] = 10
    status_dict[result_id]['stats'] = {
        'cores': 0, 'lv_designs': 0, 'hv_designs': 0,
        'cores_total': 0, 'cores_valid': 0, 'cores_invalid': 0,
        'lv_total': 0, 'lv_valid': 0, 'lv_invalid': 0,
        'hv_total': 0, 'hv_valid': 0, 'hv_invalid': 0
    }

    # Toplam nuve kombinasyon sayisini hesapla
    core_a_count = int((core_a_range['max'] - core_a_range['min']) / 5) + 1
    lv_turn_count = int(lv_turn_range['max'] - lv_turn_range['min']) + 1
    core_b_avg_count = int((core_a_range['max'] + core_a_range['min']) / 5)  # ortalama core_b adedi
    total_core_combinations = core_a_count * lv_turn_count * core_b_avg_count
    status_dict[result_id]['stats']['cores_total'] = total_core_combinations

    valid_cores = find_valid_cores_(
        core_a_range['min'], core_a_range['max'],
        int(lv_turn_range['min']), int(lv_turn_range['max']),
        float(lv_v), float(f), Kr, Kf, Bmax
    )

    if len(valid_cores) == 0:
        raise Exception("Gecerli nuve kombinasyonu bulunamadi")

    status_dict[result_id]['stats']['cores'] = len(valid_cores)
    status_dict[result_id]['stats']['cores_valid'] = len(valid_cores)
    status_dict[result_id]['stats']['cores_invalid'] = total_core_combinations - len(valid_cores)
    status_dict[result_id]['message'] = f'{len(valid_cores)} gecerli / {total_core_combinations - len(valid_cores)} gecersiz nuve'

    # 2. LV hesaplamalari
    status_dict[result_id]['message'] = f'AG sargi hesaplaniyor... ({len(valid_cores)} nuve kombinasyonu)'
    status_dict[result_id]['progress'] = 25

    j_lv_values = np.arange(j_lv_range['min'], lv_props['maks_j'] + 0.05, j_lv_range['step']).round(2)
    lv_thickness_values = np.arange(lv_thick_range['min'], lv_thick_range['max'] + 0.05, lv_thick_range['step']).round(2)

    core_lv_results = []
    lv_valid_count = 0
    lv_invalid_count = 0
    lv_skip_count = 0
    lv_seen_keys = set()  # Ayni kombinasyonlari atlamak icin

    for core_a, core_b, lv_turn, b, a_net in valid_cores:
        e = lv_v / math.sqrt(3) / lv_turn
        for j_lv in j_lv_values:
            for lv_thickness in lv_thickness_values:
                # Yuvarlanmis lv_cond_height'i onceden hesapla
                lv_cond_height_raw = i_lv / (j_lv * lv_thickness)
                lv_cond_height_rounded = math.floor(lv_cond_height_raw / 5) * 5

                # Bu kombinasyon daha once hesaplandi mi?
                lv_key = (core_a, core_b, lv_turn, lv_thickness, lv_cond_height_rounded)
                if lv_key in lv_seen_keys:
                    lv_skip_count += 1
                    continue
                lv_seen_keys.add(lv_key)

                result = calc_lv_with_optimization(
                    j_lv, lv_thickness, lv_turn, core_a, core_b, a, i_lv,
                    lv_layer_ins_thick, lv_props['density'], lv_props['cost_per_ton_foil'],
                    lv_layer_ins_cost, lv_props['loss_K'], lv_props['stray_K'], f,
                    lv_maks_i2R, max_cool_channels=10
                )
                if result is not None:
                    lv_data = [core_a, core_b, lv_turn, b, e, a_net, j_lv, lv_thickness] + result
                    core_lv_results.append(lv_data)
                    lv_valid_count += 1
                else:
                    lv_invalid_count += 1

    if len(core_lv_results) == 0:
        raise Exception("Gecerli AG tasarimi bulunamadi")

    lv_total = lv_valid_count + lv_invalid_count + lv_skip_count
    status_dict[result_id]['stats']['lv_total'] = lv_total
    status_dict[result_id]['stats']['lv_designs'] = lv_valid_count
    status_dict[result_id]['stats']['lv_valid'] = lv_valid_count
    status_dict[result_id]['stats']['lv_invalid'] = lv_invalid_count
    status_dict[result_id]['stats']['lv_skipped'] = lv_skip_count
    status_dict[result_id]['message'] = f'{lv_valid_count} gecerli / {lv_invalid_count} gecersiz / {lv_skip_count} atlanan AG'
    print(f"[OPT-{result_id}] AG: {lv_valid_count} gecerli, {lv_invalid_count} gecersiz, {lv_skip_count} atlanan (duplicate)")

    columns_lv = ['core_a', 'core_b', 'lv_turn', 'b', 'e', 'a_net', 'j_lv', 'lv_thickness',
                 'lv_cond_height', 'lv_rw_a', 'lv_rw_b', 'lv_id_a', 'lv_id_b', 'lv_od_a', 'lv_od_b', 'lv_obr_b',
                 'lv_in_circumf', 'lv_in_equiv_d', 'lv_out_circumf', 'lv_out_equiv_d', 'lv_mean_equiv_d',
                 'lv_mean_len', 'lv_cond_len', 'lv_cond_q', 'lv_cond_weight', 'lv_cond_cost',
                 'lv_ins_volume', 'lv_ins_cost', 'lv_i2R', 'h_ave', 'b_leak', 'lv_stray_loss',
                 'lv_bp_loss', 'lv_loss', 'lv_cool_area', 'lv_q', 'lv_g1', 'lv_g2', 'lv_g',
                 'lv_nr_of_cool_channel']

    df_lv = pd.DataFrame(core_lv_results, columns=columns_lv)

    # 3. HV hesaplamalari
    status_dict[result_id]['message'] = f'YG sargi hesaplaniyor... ({len(core_lv_results)} AG tasarimi)'
    status_dict[result_id]['progress'] = 50

    j_hv_values = np.arange(j_hv_range['min'], hv_props['maks_j'] + 0.05, j_hv_range['step']).round(2)

    hv_results = []
    hv_valid_count = 0
    hv_invalid_count = 0
    hv_skip_count = 0
    hv_seen_keys = set()  # Ayni kombinasyonlari atlamak icin

    for row in df_lv.itertuples():
        for j_hv in j_hv_values:
            # Yuvarlanmis hv_cond_d'yi onceden hesapla
            hv_cond_q = i_hv / j_hv
            hv_cond_d_raw = math.sqrt(4 * hv_cond_q / math.pi)
            hv_cond_d_rounded = math.ceil(hv_cond_d_raw * 20) / 20

            # Bu kombinasyon daha once hesaplandi mi?
            hv_key = (row.core_a, row.core_b, row.lv_turn, row.lv_thickness,
                      row.lv_cond_height, hv_cond_d_rounded)
            if hv_key in hv_seen_keys:
                hv_skip_count += 1
                continue
            hv_seen_keys.add(hv_key)

            result = calc_hv_with_optimization(
                j_hv, row.lv_od_a, row.lv_od_b, row.lv_cond_height, row.lv_loss,
                row.lv_rw_a, row.lv_rw_b, row.lv_obr_b, row.e, row.lv_turn, i_hv, hv_v,
                hv_props['density'], hv_props['loss_K'], hv_props['stray_K'], f,
                load_loss_max, x_min, x_max, g, i_lv, s, hv_layer_ins_cost,
                hv_props['cost_per_ton_round'], row.lv_out_equiv_d, max_cool_channels=15
            )

            if result is not None:
                row_dict = {
                    'core_a': row.core_a, 'core_b': row.core_b, 'lv_turn': row.lv_turn,
                    'b': row.b, 'e': row.e, 'a_net': row.a_net, 'j_lv': row.j_lv,
                    'lv_thickness': row.lv_thickness,
                    'lv_nr_of_cool_channel': row.lv_nr_of_cool_channel,
                    'lv_cond_height': row.lv_cond_height, 'lv_rw_a': row.lv_rw_a,
                    'lv_cond_weight': row.lv_cond_weight, 'lv_cond_cost': row.lv_cond_cost,
                    'lv_ins_cost': row.lv_ins_cost, 'lv_loss': row.lv_loss,
                    'lv_g': row.lv_g, 'lv_out_equiv_d': row.lv_out_equiv_d,
                    'lv_od_a': row.lv_od_a, 'lv_od_b': row.lv_od_b, 'lv_obr_b': row.lv_obr_b
                }

                hv_keys = ['j_hv', 'hv_cond_q', 'hv_cond_d', 'hv_cond_d_insulated', 'hv_el_height', 'h_ave_hv',
                          'hv_turns_per_layer', 'hv_turn', 'hv_nr_of_layers', 'hv_layer_ins', 'hv_rw_a', 'hv_rw_b',
                          'hv_id_a', 'hv_id_b', 'hv_od_a', 'hv_od_b', 'hv_mean_turn_len', 'hv_cond_weight',
                          'hv_cond_cost', 'hv_layer_ins_volume', 'hv_ins_cost', 'hv_i2R', 'b_leak_hv', 'hv_stray_loss',
                          'hv_bp_loss', 'hv_loss_total', 'hv_cool_area', 'hv_q', 'hv_g1', 'hv_g2', 'hv_g', 'w_tot',
                          'krog', 'd_m', 'w_x', 'x', 'hv_nr_of_cool_channel']

                for i, key in enumerate(hv_keys):
                    row_dict[key] = result[i]

                hv_results.append(row_dict)
                hv_valid_count += 1
            else:
                hv_invalid_count += 1

    if len(hv_results) == 0:
        raise Exception("Gecerli YG tasarimi bulunamadi")

    hv_total = hv_valid_count + hv_invalid_count + hv_skip_count
    status_dict[result_id]['stats']['hv_total'] = hv_total
    status_dict[result_id]['stats']['hv_designs'] = hv_valid_count
    status_dict[result_id]['stats']['hv_valid'] = hv_valid_count
    status_dict[result_id]['stats']['hv_invalid'] = hv_invalid_count
    status_dict[result_id]['stats']['hv_skipped'] = hv_skip_count
    status_dict[result_id]['message'] = f'{hv_valid_count} gecerli / {hv_invalid_count} gecersiz / {hv_skip_count} atlanan YG'
    print(f"[OPT-{result_id}] YG: {hv_valid_count} gecerli, {hv_invalid_count} gecersiz, {hv_skip_count} atlanan (duplicate)")

    df_hv = pd.DataFrame(hv_results)

    # 4. Core hesaplamalari
    active_materials = list(core_materials.keys())
    status_dict[result_id]['message'] = f'Nuve kayiplari hesaplaniyor... ({len(active_materials)} malzeme)'
    status_dict[result_id]['progress'] = 70

    core_results = []
    core_loss_valid_count = 0
    core_loss_invalid_count = 0
    for row in df_hv.itertuples():
        for material_name, material_data in core_materials.items():
            result = calc_core(
                material_name, material_data, row.lv_cond_height, row.hv_od_a,
                row.core_a, row.a_net, row.b, no_load_loss_max, gp, u, end_insul_lv, build_factor
            )

            if result is not None:
                active_part_cost = row.lv_cond_cost + row.lv_ins_cost + row.hv_cond_cost + row.hv_ins_cost + result[8]

                row_dict = row._asdict()
                del row_dict['Index']

                core_keys = ['core_w_height', 'core_leg_center', 'w_max', 'w_along', 'w_across',
                           'core_weight', 'specific_loss', 'no_load_loss', 'core_cost', 'material_name', 'cost_per_ton']
                for i, key in enumerate(core_keys):
                    row_dict[key] = result[i]

                row_dict['active_part_cost'] = active_part_cost
                core_results.append(row_dict)
                core_loss_valid_count += 1
            else:
                core_loss_invalid_count += 1

    if len(core_results) == 0:
        raise Exception("Gecerli nuve tasarimi bulunamadi")

    core_loss_total = core_loss_valid_count + core_loss_invalid_count
    status_dict[result_id]['stats']['core_loss_total'] = core_loss_total
    status_dict[result_id]['stats']['core_loss_valid'] = core_loss_valid_count
    status_dict[result_id]['stats']['core_loss_invalid'] = core_loss_invalid_count
    status_dict[result_id]['message'] = f'{core_loss_valid_count} gecerli / {core_loss_invalid_count} gecersiz nuve kayip'

    df_core = pd.DataFrame(core_results)

    # En ucuz tasarimlari sec
    status_dict[result_id]['message'] = f'En iyi {min(FIXED_DESIGN_COUNT, len(core_results))} tasarim seciliyor...'
    status_dict[result_id]['progress'] = 85

    threshold_count = min(FIXED_DESIGN_COUNT, len(df_core))
    df_core_sorted = df_core.sort_values('active_part_cost')
    df_core_filtered = df_core_sorted.head(threshold_count).copy()

    # 5. Tank ve yag hesaplamalari
    status_dict[result_id]['message'] = f'Tank ve yag hesaplaniyor... ({len(df_core_filtered)} tasarim)'
    status_dict[result_id]['progress'] = 90

    df_core_filtered['cca_len'] = 3 * df_core_filtered['hv_od_a'] + 2 * gp
    df_core_filtered['cca_width'] = (df_core_filtered['hv_od_b'] + df_core_filtered['hv_od_a'] +
                                     2 * df_core_filtered['lv_nr_of_cool_channel'] * 4.5 +
                                     2 * df_core_filtered['hv_nr_of_cool_channel'] * 4.5)
    df_core_filtered['cca_height'] = df_core_filtered['core_w_height'] + 2 * df_core_filtered['w_max'] + 75

    tank_clearance_long = 30
    tank_clearance_short = 40
    df_core_filtered['tank_length'] = df_core_filtered['cca_len'] + 2 * tank_clearance_long
    df_core_filtered['tank_width'] = df_core_filtered['cca_width'] + 2 * tank_clearance_short
    tank_top_clearance = 200
    df_core_filtered['tank_height'] = df_core_filtered['cca_height'] + tank_top_clearance
    df_core_filtered['tank_volume_liters'] = (df_core_filtered['tank_length'] * df_core_filtered['tank_width'] * df_core_filtered['tank_height']) / 1e6

    df_core_filtered['winding_displacement'] = df_core_filtered['lv_cond_weight'] * 3 / lv_props['density'] + df_core_filtered['hv_cond_weight'] * 3 / hv_props['density']
    df_core_filtered['core_displacement'] = df_core_filtered['core_weight'] / 7.65

    df_core_filtered['oil_volume_liters'] = df_core_filtered['tank_volume_liters'] - df_core_filtered['winding_displacement'] - df_core_filtered['core_displacement']
    df_core_filtered['oil_weight'] = df_core_filtered['oil_volume_liters'] * 0.87
    df_core_filtered['oil_cost'] = df_core_filtered['oil_weight'] * oil_cost_per_ton / 1000

    df_core_filtered['tank_surface_area_yanal'] = 2 * df_core_filtered['tank_height'] * (df_core_filtered['tank_length'] + df_core_filtered['tank_width']) / 1e6
    df_core_filtered['tank_surface_area_cover'] = df_core_filtered['tank_width'] * df_core_filtered['tank_length'] / 1e6
    df_core_filtered['tank_surface_area_taban'] = df_core_filtered['tank_width'] * df_core_filtered['tank_length'] / 1e6

    df_core_filtered['tank_weight'] = (df_core_filtered['tank_surface_area_yanal'] * 4/1000 +
                                       df_core_filtered['tank_surface_area_cover'] * 6/1000 +
                                       df_core_filtered['tank_surface_area_taban'] * 6/1000) * 7850
    df_core_filtered['tank_cost'] = df_core_filtered['tank_weight'] * tank_cost_per_ton / 1000

    df_core_filtered['total_Tx_cost'] = df_core_filtered['active_part_cost'] + df_core_filtered['oil_cost'] + df_core_filtered['tank_cost']
    df_core_filtered['Load Loss Total'] = (df_core_filtered['lv_loss'] + df_core_filtered['hv_loss_total']) * 3

    # Kritik tasarim parametrelerine gore duplicate'leri kaldir
    design_columns = ['core_a', 'core_b', 'lv_turn', 'lv_thickness', 'lv_cond_height',
                      'hv_cond_d', 'hv_rw_a', 'material_name']
    df_deduplicated = df_core_filtered.drop_duplicates(subset=design_columns, keep='first')
    duplicate_count = len(df_core_filtered) - len(df_deduplicated)
    if duplicate_count > 0:
        print(f"[OPT-{result_id}] {duplicate_count} duplicate tasarim kaldirildi")

    # Sirala
    df_final = df_deduplicated.sort_values('total_Tx_cost').reset_index(drop=True)

    # Dosyaya kaydet
    status_dict[result_id]['message'] = f'Sonuclar kaydediliyor... ({len(df_final)} tasarim)'
    status_dict[result_id]['progress'] = 95

    output_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'results')
    os.makedirs(output_dir, exist_ok=True)
    output_filename = os.path.join(output_dir, f'{transformer.name}_{result_id}.csv')
    df_final.to_csv(output_filename, index=False, sep=';', decimal=',')

    end_time = time.time()
    duration = end_time - start_time

    # Kullanilan ayarlari hazirla
    used_settings = {
        'tarama_araliklari': {
            'core_a': {'min': core_a_range['min'], 'max': core_a_range['max'], 'step': core_a_range.get('step', 5)},
            'lv_turn': {'min': lv_turn_range['min'], 'max': lv_turn_range['max'], 'step': lv_turn_range.get('step', 1)},
            'j_lv': {'min': j_lv_range['min'], 'max': j_lv_range['max'], 'step': j_lv_range.get('step', 0.1)},
            'lv_thickness': {'min': lv_thick_range['min'], 'max': lv_thick_range['max'], 'step': lv_thick_range.get('step', 0.1)},
            'j_hv': {'min': j_hv_range['min'], 'max': j_hv_range['max'], 'step': j_hv_range.get('step', 0.1)},
        },
        'malzeme_fiyatlari': {
            'lme_cu': settings.get('lme_cu', 0),
            'lme_al': settings.get('lme_al', 0),
            'oil_cost': settings.get('oil_cost', 0),
            'tank_cost': settings.get('tank_cost', 0),
        },
        'hesaplama_sabitleri': {
            'bmax': settings.get('bmax', 1.8),
            'build_factor': settings.get('build_factor', 1.3),
            'fixed_design_count': settings.get('fixed_design_count', 1000),
        },
        'nuve_malzemeleri': list(core_materials.keys()),
    }

    return {
        'total_designs': len(core_results),
        'valid_designs': len(df_final),
        'duration': duration,
        'min_total_cost': df_final['total_Tx_cost'].min(),
        'min_active_cost': df_final['active_part_cost'].min(),
        'result_file': output_filename,
        'settings': used_settings
    }
