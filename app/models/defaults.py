from app import db
from app.models.settings import MaterialPrice, CoreMaterial, CalculationConstant, StructuralParam, ScanRange

def load_defaults():
    """Varsayilan degerleri veritabanina yukler (sadece bos ise)"""

    # Malzeme Fiyatlari
    if MaterialPrice.query.count() == 0:
        prices = [
            # Iletken fiyatlari
            {'category': 'iletken', 'name': 'lme_al', 'display_name': 'LME Aluminyum', 'value': 2550, 'unit': '$/ton', 'description': 'London Metal Exchange Al fiyati'},
            {'category': 'iletken', 'name': 'lme_cu', 'display_name': 'LME Bakir', 'value': 10120, 'unit': '$/ton', 'description': 'London Metal Exchange Cu fiyati'},
            {'category': 'iletken', 'name': 'al_foil_premium', 'display_name': 'Al Folyo Primi', 'value': 1351, 'unit': '$/ton', 'description': 'Aluminyum folyo iscilik farki'},
            {'category': 'iletken', 'name': 'al_round_premium', 'display_name': 'Al Yuvarlak Primi', 'value': 2086, 'unit': '$/ton', 'description': 'Aluminyum yuvarlak tel iscilik farki'},
            {'category': 'iletken', 'name': 'cu_premium', 'display_name': 'Cu Primi', 'value': 1880, 'unit': '$/ton', 'description': 'Bakir iscilik farki'},
            # Izolasyon fiyatlari
            {'category': 'izolasyon', 'name': 'lv_layer_ins_cost', 'display_name': 'AG Katman Izolasyon', 'value': 3500, 'unit': '$/m3', 'description': 'AG sargi katman izolasyonu'},
            {'category': 'izolasyon', 'name': 'hv_layer_ins_cost', 'display_name': 'YG Katman Izolasyon', 'value': 3500, 'unit': '$/m3', 'description': 'YG sargi katman izolasyonu'},
            # Diger malzemeler
            {'category': 'diger', 'name': 'oil_cost', 'display_name': 'Trafo Yagi', 'value': 1850, 'unit': '$/ton', 'description': 'Transformator yagi'},
            {'category': 'diger', 'name': 'tank_cost', 'display_name': 'Tank Maliyeti', 'value': 3500, 'unit': '$/ton', 'description': 'Celik tank maliyeti'},
        ]
        for p in prices:
            db.session.add(MaterialPrice(**p))

    # Nuve Malzemeleri
    if CoreMaterial.query.count() == 0:
        materials = [
            {'name': 'CRGO_27110', 'display_name': 'CRGO 27/110', 'cost_per_ton': 2200, 'loss_type': 'polynomial',
             'coeff_0': 0.10731928, 'coeff_1': 0.17336857, 'coeff_2': -2.83758493, 'coeff_3': 7.4084827,
             'coeff_4': -8.66322559, 'coeff_5': 5.1386823, 'coeff_6': -1.21657537, 'coeff_7': 0.24151621, 'coeff_8': -0.01052815},
            {'name': 'CRGO_23095', 'display_name': 'CRGO 23/095', 'cost_per_ton': 2360, 'loss_type': 'polynomial',
             'coeff_0': 0.90283597, 'coeff_1': -5.87031004, 'coeff_2': 15.78821878, 'coeff_3': -22.61150049,
             'coeff_4': 18.56431665, 'coeff_5': -8.78609624, 'coeff_6': 2.54370260, 'coeff_7': -0.26868395, 'coeff_8': 0.01139676},
            {'name': 'JGSE23_070', 'display_name': 'JGSE23 0.70', 'cost_per_ton': 3310, 'loss_type': 'power', 'power_a': 0.1888, 'power_n': 2.47},
            {'name': 'JGSE23_075', 'display_name': 'JGSE23 0.75', 'cost_per_ton': 2600, 'loss_type': 'power', 'power_a': 0.1888, 'power_n': 2.60},
            {'name': 'JGSE23_080', 'display_name': 'JGSE23 0.80', 'cost_per_ton': 2480, 'loss_type': 'power', 'power_a': 0.1986, 'power_n': 2.626},
            {'name': 'JGSE27_085', 'display_name': 'JGSE27 0.85', 'cost_per_ton': 2440, 'loss_type': 'power', 'power_a': 0.2568, 'power_n': 2.256},
            {'name': 'JGSE27_090', 'display_name': 'JGSE27 0.90', 'cost_per_ton': 2400, 'loss_type': 'power', 'power_a': 0.2669, 'power_n': 2.291},
        ]
        for m in materials:
            db.session.add(CoreMaterial(**m))

    # Hesaplama Sabitleri
    if CalculationConstant.query.count() == 0:
        constants = [
            # Limitler
            {'category': 'limitler', 'name': 'bmax', 'display_name': 'Maksimum B', 'value': 1.80, 'unit': 'T', 'description': 'Maksimum manyetik akis yogunlugu'},
            {'category': 'limitler', 'name': 'g_min', 'display_name': 'Minimum G', 'value': 8.0, 'unit': 'K', 'description': 'Minimum sicaklik artisi'},
            {'category': 'limitler', 'name': 'g_max', 'display_name': 'Maksimum G', 'value': 25.0, 'unit': 'K', 'description': 'Maksimum sicaklik artisi'},
            # Izolasyon kalinliklari
            {'category': 'izolasyon', 'name': 'lv_layer_ins_thick', 'display_name': 'AG Katman Izolasyon Kalinligi', 'value': 0.125, 'unit': 'mm', 'description': 'AG sargi katman izolasyon kalinligi'},
            {'category': 'izolasyon', 'name': 'end_insul_lv', 'display_name': 'AG Uc Izolasyonu', 'value': 10, 'unit': 'mm', 'description': 'AG sargi uc izolasyonu'},
            {'category': 'izolasyon', 'name': 'end_insul_hv', 'display_name': 'YG Uc Izolasyonu', 'value': 25, 'unit': 'mm', 'description': 'YG sargi uc izolasyonu'},
            # Iletken ozellikleri
            {'category': 'iletken', 'name': 'cu_density', 'display_name': 'Bakir Yogunlugu', 'value': 8.96, 'unit': 'g/cm3', 'description': 'Bakir yogunlugu'},
            {'category': 'iletken', 'name': 'al_density', 'display_name': 'Aluminyum Yogunlugu', 'value': 2.70, 'unit': 'g/cm3', 'description': 'Aluminyum yogunlugu'},
            {'category': 'iletken', 'name': 'cu_loss_k', 'display_name': 'Cu Kayip Katsayisi', 'value': 2.4, 'unit': '', 'description': 'Bakir I2R kayip katsayisi'},
            {'category': 'iletken', 'name': 'al_loss_k', 'display_name': 'Al Kayip Katsayisi', 'value': 13.0, 'unit': '', 'description': 'Aluminyum I2R kayip katsayisi'},
            {'category': 'iletken', 'name': 'cu_stray_k', 'display_name': 'Cu Stray Katsayisi', 'value': 9.0, 'unit': '', 'description': 'Bakir stray kayip katsayisi'},
            {'category': 'iletken', 'name': 'al_stray_k', 'display_name': 'Al Stray Katsayisi', 'value': 19.0, 'unit': '', 'description': 'Aluminyum stray kayip katsayisi'},
            {'category': 'iletken', 'name': 'cu_max_j', 'display_name': 'Cu Maks J', 'value': 3.7, 'unit': 'A/mm2', 'description': 'Bakir maksimum akim yogunlugu'},
            {'category': 'iletken', 'name': 'al_max_j', 'display_name': 'Al Maks J', 'value': 2.5, 'unit': 'A/mm2', 'description': 'Aluminyum maksimum akim yogunlugu'},
            # Diger sabitler
            {'category': 'diger', 'name': 'build_factor', 'display_name': 'Build Factor', 'value': 1.3, 'unit': '', 'description': 'Nuve kayip build faktoru'},
            {'category': 'diger', 'name': 'fixed_design_count', 'display_name': 'Maks Tasarim Sayisi', 'value': 1000, 'unit': '', 'description': 'Kayit edilecek maksimum tasarim sayisi'},
        ]
        for c in constants:
            db.session.add(CalculationConstant(**c))

    # Yapisal Parametreler (Um'ye gore)
    if StructuralParam.query.count() == 0:
        params = [
            {'um_kv': 1.1, 'a': 3, 'g': 9, 'gp': 10, 'alpha': 0.85, 'beta': 0.85, 'kf': 0.97, 'kr': 0.934, 'k1': 1.04, 'u': 5},
            {'um_kv': 3.6, 'a': 3, 'g': 9, 'gp': 10, 'alpha': 0.85, 'beta': 0.85, 'kf': 0.97, 'kr': 0.934, 'k1': 1.04, 'u': 5},
            {'um_kv': 7.2, 'a': 3, 'g': 9, 'gp': 10, 'alpha': 0.85, 'beta': 0.85, 'kf': 0.97, 'kr': 0.934, 'k1': 1.04, 'u': 5},
            {'um_kv': 12, 'a': 3, 'g': 9, 'gp': 10, 'alpha': 0.85, 'beta': 0.85, 'kf': 0.97, 'kr': 0.934, 'k1': 1.04, 'u': 5},
            {'um_kv': 17.5, 'a': 3, 'g': 9, 'gp': 10, 'alpha': 0.85, 'beta': 0.85, 'kf': 0.97, 'kr': 0.934, 'k1': 1.04, 'u': 7.5},
            {'um_kv': 24, 'a': 3, 'g': 9, 'gp': 10, 'alpha': 0.85, 'beta': 0.85, 'kf': 0.97, 'kr': 0.934, 'k1': 1.04, 'u': 10},
            {'um_kv': 36, 'a': 3, 'g': 9, 'gp': 10, 'alpha': 0.85, 'beta': 0.85, 'kf': 0.97, 'kr': 0.934, 'k1': 1.04, 'u': 10},
        ]
        for p in params:
            db.session.add(StructuralParam(**p))

    # Tarama Araliklari
    if ScanRange.query.count() == 0:
        ranges = [
            {'name': 'core_a', 'display_name': 'Nuve A Boyutu', 'min_value': 80, 'max_value': 150, 'step': 5, 'unit': 'mm', 'description': 'Nuve kisa kenar'},
            {'name': 'lv_turn', 'display_name': 'AG Sarim Sayisi', 'min_value': 10, 'max_value': 50, 'step': 1, 'unit': '', 'description': 'AG sargi sarim sayisi'},
            {'name': 'j_lv', 'display_name': 'AG Akim Yogunlugu', 'min_value': 1.0, 'max_value': 2.5, 'step': 0.1, 'unit': 'A/mm2', 'description': 'AG sargi akim yogunlugu'},
            {'name': 'j_hv', 'display_name': 'YG Akim Yogunlugu', 'min_value': 1.0, 'max_value': 3.7, 'step': 0.1, 'unit': 'A/mm2', 'description': 'YG sargi akim yogunlugu'},
            {'name': 'lv_thickness', 'display_name': 'AG Iletken Kalinligi', 'min_value': 0.5, 'max_value': 2.5, 'step': 0.1, 'unit': 'mm', 'description': 'AG folyo kalinligi'},
        ]
        for r in ranges:
            db.session.add(ScanRange(**r))

    db.session.commit()
