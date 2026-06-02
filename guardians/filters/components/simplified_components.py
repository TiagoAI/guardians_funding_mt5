#!/usr/bin/env python3
"""
SIMPLIFIED COMPONENTS - Componentes simplificados para filtros
==============================================================

Modulo que re-exporta solo los componentes esenciales activos.
Package VPS independiente - sin dependencias de unified managers.

Autor: AUTRADE Development Team
Version: 2.1.0
"""

# Re-exports de componentes esenciales que se mantienen
from .mt5_operations import MT5Operations
from .time_manager import TimeManager
from .trading_protection import TradingProtection

__all__ = [
    'MT5Operations',
    'TimeManager',
    'TradingProtection'
]
