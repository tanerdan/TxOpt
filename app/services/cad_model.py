"""
CadQuery Transformer Model Service
3 fazli kuru tip transformator 3D modeli
"""

import cadquery as cq
from typing import Dict, Any, Optional
import os
import tempfile


def create_core(params: Dict[str, Any]) -> cq.Workplane:
    """
    3 bacakli E-I tipi nuve olustur

    Parametreler:
    - core_a: Nuve kesit genisligi (mm)
    - core_b: Nuve kesit derinligi (mm)
    - core_height: Pencere yuksekligi (mm)
    - core_width: Pencere genisligi (mm)
    """
    a = params.get('core_a', 100)  # Kesit genisligi
    b = params.get('core_b', 100)  # Kesit derinligi
    h = params.get('core_height', 300)  # Pencere yuksekligi
    w = params.get('core_width', 150)  # Pencere genisligi

    # Toplam boyutlar
    total_width = 4 * a + 2 * w  # 3 bacak + 2 pencere
    total_height = h + 2 * a  # Pencere + ust/alt boyunduruk

    # Ana blok olustur
    core = (cq.Workplane("XY")
            .box(total_width, b, total_height)
            .translate((0, 0, total_height / 2)))

    # Sol pencere boslugu
    left_cutout = (cq.Workplane("XY")
                   .box(w, b + 2, h)
                   .translate((-a - w/2, 0, a + h/2)))

    # Sag pencere boslugu
    right_cutout = (cq.Workplane("XY")
                    .box(w, b + 2, h)
                    .translate((a + w/2, 0, a + h/2)))

    # Bosluklari cikar
    core = core.cut(left_cutout).cut(right_cutout)

    return core


def create_lv_winding(params: Dict[str, Any], phase: int = 0) -> cq.Workplane:
    """
    AG (Alcak Gerilim) sargisi olustur - silindirik

    Parametreler:
    - lv_inner_d: Ic cap (mm)
    - lv_outer_d: Dis cap (mm)
    - lv_height: Sargi yuksekligi (mm)
    - core_a: Nuve kesiti (faz pozisyonu icin)
    - core_width: Pencere genisligi (faz pozisyonu icin)

    phase: 0=orta, -1=sol, 1=sag
    """
    inner_d = params.get('lv_inner_d', 120)
    outer_d = params.get('lv_outer_d', 160)
    height = params.get('lv_height', 280)
    core_a = params.get('core_a', 100)
    core_width = params.get('core_width', 150)
    core_height = params.get('core_height', 300)

    # Faz pozisyonu hesapla
    phase_offset = phase * (core_a + core_width)

    # Silindirik sargi (hollow cylinder)
    winding = (cq.Workplane("XY")
               .circle(outer_d / 2)
               .circle(inner_d / 2)
               .extrude(height)
               .translate((phase_offset, 0, core_a + (core_height - height) / 2)))

    return winding


def create_hv_winding(params: Dict[str, Any], phase: int = 0) -> cq.Workplane:
    """
    YG (Yuksek Gerilim) sargisi olustur - silindirik

    Parametreler:
    - hv_inner_d: Ic cap (mm)
    - hv_outer_d: Dis cap (mm)
    - hv_height: Sargi yuksekligi (mm)

    phase: 0=orta, -1=sol, 1=sag
    """
    inner_d = params.get('hv_inner_d', 170)
    outer_d = params.get('hv_outer_d', 220)
    height = params.get('hv_height', 280)
    core_a = params.get('core_a', 100)
    core_width = params.get('core_width', 150)
    core_height = params.get('core_height', 300)

    # Faz pozisyonu hesapla
    phase_offset = phase * (core_a + core_width)

    # Silindirik sargi (hollow cylinder)
    winding = (cq.Workplane("XY")
               .circle(outer_d / 2)
               .circle(inner_d / 2)
               .extrude(height)
               .translate((phase_offset, 0, core_a + (core_height - height) / 2)))

    return winding


def create_tank(params: Dict[str, Any]) -> cq.Workplane:
    """
    Transformator tanki olustur (opsiyonel, yag tipi icin)

    Parametreler:
    - tank_length: Uzunluk (mm)
    - tank_width: Genislik (mm)
    - tank_height: Yukseklik (mm)
    - tank_thickness: Duvar kalinligi (mm)
    """
    length = params.get('tank_length', 600)
    width = params.get('tank_width', 400)
    height = params.get('tank_height', 500)
    thickness = params.get('tank_thickness', 5)

    # Dis kutu
    outer = (cq.Workplane("XY")
             .box(length, width, height)
             .translate((0, 0, height / 2)))

    # Ic bosluk (duvar kalinligini cikar)
    inner = (cq.Workplane("XY")
             .box(length - 2*thickness, width - 2*thickness, height - thickness)
             .translate((0, 0, height / 2 + thickness / 2)))

    tank = outer.cut(inner)

    return tank


def create_transformer(params: Dict[str, Any], include_tank: bool = False) -> cq.Assembly:
    """
    Tam transformator modelini olustur

    Returns:
        CadQuery Assembly with all components
    """
    assembly = cq.Assembly()

    # Nuve (gri renk)
    core = create_core(params)
    assembly.add(core, name="core", color=cq.Color(0.5, 0.5, 0.5, 1.0))

    # AG sargilari (bakir/turuncu renk) - 3 faz
    for phase in [-1, 0, 1]:
        lv = create_lv_winding(params, phase)
        assembly.add(lv, name=f"lv_phase_{phase}", color=cq.Color(0.8, 0.5, 0.2, 1.0))

    # YG sargilari (kirmizi renk) - 3 faz
    for phase in [-1, 0, 1]:
        hv = create_hv_winding(params, phase)
        assembly.add(hv, name=f"hv_phase_{phase}", color=cq.Color(0.8, 0.2, 0.2, 1.0))

    # Tank (opsiyonel, mavi/seffaf)
    if include_tank:
        tank = create_tank(params)
        assembly.add(tank, name="tank", color=cq.Color(0.2, 0.4, 0.8, 0.3))

    return assembly


def export_step(params: Dict[str, Any], output_path: str, include_tank: bool = False) -> str:
    """
    Transformator modelini STEP formatinda kaydet

    Returns:
        Kaydedilen dosya yolu
    """
    assembly = create_transformer(params, include_tank)

    # Dizin yoksa olustur
    os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else '.', exist_ok=True)

    # STEP olarak kaydet
    assembly.save(output_path, exportType="STEP")

    return output_path


def export_step_to_temp(params: Dict[str, Any], include_tank: bool = False) -> str:
    """
    Gecici dosyaya STEP export et

    Returns:
        Gecici dosya yolu
    """
    temp_dir = tempfile.gettempdir()
    output_path = os.path.join(temp_dir, "transformer_model.step")
    return export_step(params, output_path, include_tank)


def get_model_bounds(params: Dict[str, Any]) -> Dict[str, float]:
    """
    Model sinir boyutlarini hesapla (Three.js icin)
    """
    core_a = params.get('core_a', 100)
    core_b = params.get('core_b', 100)
    core_height = params.get('core_height', 300)
    core_width = params.get('core_width', 150)

    total_width = 4 * core_a + 2 * core_width
    total_height = core_height + 2 * core_a

    return {
        'width': total_width,
        'depth': core_b,
        'height': total_height,
        'center_x': 0,
        'center_y': 0,
        'center_z': total_height / 2
    }


def params_from_result(result_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Optimizasyon sonucundan CAD parametrelerini olustur

    result_data: CSV/DataFrame'den gelen satir verisi
    """
    # Optimizasyon sonuclarindan CAD parametrelerine donusum
    params = {
        # Nuve parametreleri
        'core_a': result_data.get('core_a', 100),
        'core_b': result_data.get('core_b', result_data.get('core_a', 100)),  # Genellikle kare kesit
        'core_height': result_data.get('window_height', 300),
        'core_width': result_data.get('window_width', 150),

        # AG sargi (LV)
        'lv_inner_d': result_data.get('lv_inner_d', result_data.get('core_a', 100) * 1.1),
        'lv_outer_d': result_data.get('lv_outer_d', result_data.get('core_a', 100) * 1.5),
        'lv_height': result_data.get('lv_height', result_data.get('window_height', 300) * 0.9),

        # YG sargi (HV)
        'hv_inner_d': result_data.get('hv_inner_d', result_data.get('core_a', 100) * 1.6),
        'hv_outer_d': result_data.get('hv_outer_d', result_data.get('core_a', 100) * 2.0),
        'hv_height': result_data.get('hv_height', result_data.get('window_height', 300) * 0.9),

        # Tank (opsiyonel)
        'tank_length': result_data.get('tank_length', 600),
        'tank_width': result_data.get('tank_width', 400),
        'tank_height': result_data.get('tank_height', 500),
    }

    return params


def get_default_params() -> Dict[str, Any]:
    """Varsayilan model parametreleri"""
    return {
        'core_a': 100,
        'core_b': 100,
        'core_height': 300,
        'core_width': 150,
        'lv_inner_d': 120,
        'lv_outer_d': 160,
        'lv_height': 280,
        'hv_inner_d': 170,
        'hv_outer_d': 220,
        'hv_height': 280,
        'tank_length': 600,
        'tank_width': 400,
        'tank_height': 500,
        'tank_thickness': 5,
    }


# Test fonksiyonu
if __name__ == "__main__":
    params = get_default_params()
    output = export_step_to_temp(params, include_tank=False)
    print(f"Model kaydedildi: {output}")
