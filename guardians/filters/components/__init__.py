#!/usr/bin/env python3
"""
FILTER COMPONENTS - Sistema simplificado de componentes
=======================================================

Sistema simplificado que mantiene solo componentes esenciales.
Package VPS independiente - sin dependencias de unified managers.

COMPONENTES ACTIVOS:
- MT5Operations, TimeManager, TradingProtection (esenciales)
- DashboardFormatter (dashboards unificados)

Autor: AUTRADE Development Team
Version: 2.1.0
"""

# Importar desde modulo simplificado
from .simplified_components import (
    MT5Operations,
    TimeManager,
    TradingProtection
)

# Importar Dashboard Formatter unificado
from .dashboard_formatter import (
    DashboardFormatter,
    DisplayFormatter  # Alias de compatibilidad
)

__all__ = [
    'MT5Operations',
    'TimeManager',
    'TradingProtection',
    'DashboardFormatter',
    'DisplayFormatter'
]

# Alias de compatibilidad
CompactDashboardFormatter = DashboardFormatter
__all__.append('CompactDashboardFormatter')
