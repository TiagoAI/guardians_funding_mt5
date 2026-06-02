"""
GUARDIANS FILTERS - Framework de filtros extensible
==================================================

Framework base para filtros defensivos:
- BaseFilter: Clase abstracta base
- FilterRegistry: Registro de filtros disponibles
- MaxLossDailyFilter: Protección pérdida diaria con reset
- MaxDrawdownProtectionFilter: Protección drawdown sin reset (reemplaza EquityProtection)
- ProfitTargetFilter: Protección objetivo de ganancia sin reset (logica inversa a MaxDrawdown)

Autor: AUTRADE Development Team
Version: 2.1.0
"""

from .base_filter import BaseFilter, FilterRegistry, FilterResult, FilterAction, filter_registry
from .max_drawdown_protection_filter import MaxDrawdownProtectionFilter
from .max_loss_daily_filter import MaxLossDailyFilter
from .profit_target_filter import ProfitTargetFilter

__all__ = [
    'BaseFilter',
    'FilterRegistry',
    'FilterResult',
    'FilterAction',
    'filter_registry',
    'MaxDrawdownProtectionFilter',
    'MaxLossDailyFilter',
    'ProfitTargetFilter'
]