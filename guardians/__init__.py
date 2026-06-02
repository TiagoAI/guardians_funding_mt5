"""
GUARDIANS MODULE - Sistema de Filtrado Defensivo 24/7
=====================================================

Módulo para monitoreo y protección de cuentas MT5 en tiempo real.
Proporciona filtros defensivos configurables que operan 24/7.

Componentes principales:
- GuardianEngine: Motor de monitoreo continuo
- AccountMonitor: Monitor de cuentas MT5 en tiempo real
- StateManager: Gestión de estados y persistencia
- BaseFilter: Framework para filtros extensibles

Autor: AUTRADE Development Team
Versión: 2.1.0
Fecha: Octubre 2025
"""

from .main import GuardianManagerMain

__all__ = ['GuardianManagerMain']