from app import db
from datetime import datetime

class OptimizationResult(db.Model):
    """Optimizasyon Sonuclari"""
    __tablename__ = 'optimization_results'

    id = db.Column(db.Integer, primary_key=True)
    transformer_id = db.Column(db.Integer, db.ForeignKey('transformer_specs.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)

    # Sonuc istatistikleri
    total_designs = db.Column(db.Integer, default=0)
    valid_designs = db.Column(db.Integer, default=0)
    duration_seconds = db.Column(db.Float, default=0)

    # En iyi sonuclar
    min_total_cost = db.Column(db.Float)
    min_active_cost = db.Column(db.Float)

    # CSV dosya yolu
    result_file = db.Column(db.String(255))

    # Durum
    status = db.Column(db.String(20), default='pending')  # pending, running, completed, error
    error_message = db.Column(db.Text)

    # Optimizasyon ayarlari (JSON formatinda)
    settings_json = db.Column(db.Text)

    # Iliski
    transformer = db.relationship('TransformerSpec', backref=db.backref('results', lazy=True))

    def to_dict(self):
        return {
            'id': self.id,
            'transformer_id': self.transformer_id,
            'transformer_name': self.transformer.name if self.transformer else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'total_designs': self.total_designs,
            'valid_designs': self.valid_designs,
            'duration_seconds': self.duration_seconds,
            'min_total_cost': self.min_total_cost,
            'min_active_cost': self.min_active_cost,
            'result_file': self.result_file,
            'status': self.status,
            'error_message': self.error_message,
            'settings_json': self.settings_json
        }

    def get_settings(self):
        """Ayarlari dict olarak dondur"""
        import json
        if self.settings_json:
            try:
                return json.loads(self.settings_json)
            except (json.JSONDecodeError, TypeError):
                return {}
        return {}
