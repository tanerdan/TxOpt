from app import db

class MaterialPrice(db.Model):
    """Grup 5: Malzeme Fiyatlari"""
    __tablename__ = 'material_prices'

    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(50), nullable=False)  # iletken, izolasyon, diger
    name = db.Column(db.String(50), nullable=False, unique=True)
    display_name = db.Column(db.String(100), nullable=False)
    value = db.Column(db.Float, nullable=False)
    unit = db.Column(db.String(20), nullable=False, default='$/ton')
    description = db.Column(db.String(200))

    def to_dict(self):
        return {
            'id': self.id,
            'category': self.category,
            'name': self.name,
            'display_name': self.display_name,
            'value': self.value,
            'unit': self.unit,
            'description': self.description
        }


class CoreMaterial(db.Model):
    """Nuve Malzemeleri ve Kayip Egrileri"""
    __tablename__ = 'core_materials'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False, unique=True)
    display_name = db.Column(db.String(100), nullable=False)
    cost_per_ton = db.Column(db.Float, nullable=False)
    loss_type = db.Column(db.String(20), nullable=False)  # polynomial veya power
    # Polinom katsayilari (JSON olarak saklanabilir veya ayri sutunlar)
    coeff_0 = db.Column(db.Float, default=0)
    coeff_1 = db.Column(db.Float, default=0)
    coeff_2 = db.Column(db.Float, default=0)
    coeff_3 = db.Column(db.Float, default=0)
    coeff_4 = db.Column(db.Float, default=0)
    coeff_5 = db.Column(db.Float, default=0)
    coeff_6 = db.Column(db.Float, default=0)
    coeff_7 = db.Column(db.Float, default=0)
    coeff_8 = db.Column(db.Float, default=0)
    # Power fonksiyonu icin (a * b^n)
    power_a = db.Column(db.Float, default=0)
    power_n = db.Column(db.Float, default=0)
    is_active = db.Column(db.Boolean, default=True)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'display_name': self.display_name,
            'cost_per_ton': self.cost_per_ton,
            'loss_type': self.loss_type,
            'is_active': self.is_active
        }


class CalculationConstant(db.Model):
    """Grup 6: Hesaplama Sabitleri"""
    __tablename__ = 'calculation_constants'

    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(50), nullable=False)  # limitler, geometri, katsayilar
    name = db.Column(db.String(50), nullable=False, unique=True)
    display_name = db.Column(db.String(100), nullable=False)
    value = db.Column(db.Float, nullable=False)
    unit = db.Column(db.String(20))
    description = db.Column(db.String(200))

    def to_dict(self):
        return {
            'id': self.id,
            'category': self.category,
            'name': self.name,
            'display_name': self.display_name,
            'value': self.value,
            'unit': self.unit,
            'description': self.description
        }


class StructuralParam(db.Model):
    """Um degerine gore yapisal parametreler"""
    __tablename__ = 'structural_params'

    id = db.Column(db.Integer, primary_key=True)
    um_kv = db.Column(db.Float, nullable=False, unique=True)  # Sistem gerilimi
    a = db.Column(db.Float, nullable=False, default=3)
    g = db.Column(db.Float, nullable=False, default=9)
    gp = db.Column(db.Float, nullable=False, default=10)
    alpha = db.Column(db.Float, nullable=False, default=0.85)
    beta = db.Column(db.Float, nullable=False, default=0.85)
    kf = db.Column(db.Float, nullable=False, default=0.97)
    kr = db.Column(db.Float, nullable=False, default=0.934)
    k1 = db.Column(db.Float, nullable=False, default=1.04)
    u = db.Column(db.Float, nullable=False, default=5)

    def to_dict(self):
        return {
            'id': self.id,
            'um_kv': self.um_kv,
            'a': self.a,
            'g': self.g,
            'gp': self.gp,
            'alpha': self.alpha,
            'beta': self.beta,
            'kf': self.kf,
            'kr': self.kr,
            'k1': self.k1,
            'u': self.u
        }


class ScanRange(db.Model):
    """Grup 7: Tarama Araliklari"""
    __tablename__ = 'scan_ranges'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False, unique=True)
    display_name = db.Column(db.String(100), nullable=False)
    min_value = db.Column(db.Float, nullable=False)
    max_value = db.Column(db.Float, nullable=False)
    step = db.Column(db.Float, nullable=False, default=1.0)
    unit = db.Column(db.String(20))
    description = db.Column(db.String(200))

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'display_name': self.display_name,
            'min_value': self.min_value,
            'max_value': self.max_value,
            'step': self.step,
            'unit': self.unit,
            'description': self.description
        }
