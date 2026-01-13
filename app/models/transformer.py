from app import db
from datetime import datetime

class TransformerSpec(db.Model):
    """Transformator Spesifikasyonlari - Grup 1,2,3,4 birlesitirilmis"""
    __tablename__ = 'transformer_specs'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)  # Tanimlayici isim
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Grup 1: Transformator Spesifikasyonlari
    um_kv = db.Column(db.Float, nullable=False, default=36.0)  # Sistem gerilimi kV
    s_kva = db.Column(db.Float, nullable=False, default=160.0)  # Guc kVA
    hv_voltage = db.Column(db.Float, nullable=False, default=33000.0)  # YG gerilimi V
    lv_voltage = db.Column(db.Float, nullable=False, default=400.0)  # AG gerilimi V
    f_hz = db.Column(db.Float, nullable=False, default=50.0)  # Frekans Hz
    uk_percent = db.Column(db.Float, nullable=False, default=4.5)  # Kisa devre empedansi %

    # Grup 2: Kayip Limitleri
    load_loss_max = db.Column(db.Float, nullable=False, default=1925.0)  # Maks yuk kaybi W
    no_load_loss_max = db.Column(db.Float, nullable=False, default=208.0)  # Maks bosta kayip W

    # Grup 3: Sicaklik Limitleri
    ambient_temp = db.Column(db.Float, nullable=False, default=40.0)  # Ortam sicakligi C
    w_rise_ave = db.Column(db.Float, nullable=False, default=65.0)  # Ort sargi sicaklik artisi K
    w_rise_hs = db.Column(db.Float, nullable=False, default=78.0)  # Hot-spot sicaklik artisi K
    oil_rise_top = db.Column(db.Float, nullable=False, default=60.0)  # Ust yag sicaklik artisi K

    # Grup 4: Malzeme Secimi
    winding_material = db.Column(db.String(10), nullable=False, default='Al')  # Cu veya Al
    core_material = db.Column(db.String(20), nullable=False, default='CRGO_27110')  # Nuve malzemesi

    # Optimizasyon durumu
    is_optimized = db.Column(db.Boolean, default=False)
    optimization_date = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'um_kv': self.um_kv,
            's_kva': self.s_kva,
            'hv_voltage': self.hv_voltage,
            'lv_voltage': self.lv_voltage,
            'f_hz': self.f_hz,
            'uk_percent': self.uk_percent,
            'load_loss_max': self.load_loss_max,
            'no_load_loss_max': self.no_load_loss_max,
            'ambient_temp': self.ambient_temp,
            'w_rise_ave': self.w_rise_ave,
            'w_rise_hs': self.w_rise_hs,
            'oil_rise_top': self.oil_rise_top,
            'winding_material': self.winding_material,
            'core_material': self.core_material,
            'is_optimized': self.is_optimized
        }
