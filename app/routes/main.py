from flask import Blueprint, render_template
from app.models import TransformerSpec, OptimizationResult

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def index():
    """Ana sayfa - Dashboard"""
    # Istatistikler
    total_transformers = TransformerSpec.query.count()
    optimized_count = TransformerSpec.query.filter_by(is_optimized=True).count()
    recent_results = OptimizationResult.query.order_by(OptimizationResult.created_at.desc()).limit(5).all()

    return render_template('index.html',
                           total_transformers=total_transformers,
                           optimized_count=optimized_count,
                           recent_results=recent_results)
