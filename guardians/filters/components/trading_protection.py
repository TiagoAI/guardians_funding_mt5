#!/usr/bin/env python3
"""
TRADING PROTECTION - Sistema de protección y control de trading
===============================================================

Componente para manejo de protección de trading y estados de filtros,
extraído del sistema MaxLossDaily.

Autor: AUTRADE Development Team
Versión: 2.1.0
"""

from datetime import datetime
from typing import Dict, Any, Optional


class TradingProtection:
    """Sistema de protección y control de trading."""

    def __init__(self):
        """Inicializar sistema de protección."""
        self.protection_active = False
        self.actions_count = 0
        self.last_action_time: Optional[datetime] = None
        self.trading_disabled = False
        self.auto_close_enabled = True
        self.continuous_monitoring = True

    def activate_protection(self) -> Dict[str, Any]:
        """
        Activar modo protección.
        Basado en lógica del MaxLossDaily.

        Returns:
            Dict con resultado de activación
        """
        result = {
            'protection_activated': False,
            'was_already_active': self.protection_active,
            'actions_count_before': self.actions_count,
            'timestamp': datetime.now().isoformat()
        }

        try:
            if not self.protection_active:
                self.protection_active = True
                result['protection_activated'] = True

            # Incrementar contador de acciones
            self.actions_count += 1
            self.last_action_time = datetime.now()

            result['actions_count_after'] = self.actions_count
            result['success'] = True

            return result

        except Exception as e:
            result['error'] = str(e)
            result['success'] = False
            return result

    def deactivate_protection(self) -> Dict[str, Any]:
        """
        Desactivar modo protección.

        Returns:
            Dict con resultado de desactivación
        """
        result = {
            'protection_deactivated': False,
            'was_active': self.protection_active,
            'timestamp': datetime.now().isoformat()
        }

        try:
            if self.protection_active:
                self.protection_active = False
                result['protection_deactivated'] = True

                # Reactivar trading si estaba deshabilitado
                if self.trading_disabled:
                    self.enable_trading()

            result['success'] = True
            return result

        except Exception as e:
            result['error'] = str(e)
            result['success'] = False
            return result

    def reset_protection(self) -> Dict[str, Any]:
        """
        Reset completo del sistema de protección.
        Basado en lógica del MaxLossDaily reset.

        Returns:
            Dict con resultado del reset
        """
        result = {
            'protection_was_active': self.protection_active,
            'actions_count_before': self.actions_count,
            'trading_was_disabled': self.trading_disabled,
            'timestamp': datetime.now().isoformat()
        }

        try:
            # Reset completo del estado de protección
            self.protection_active = False
            self.actions_count = 0
            self.last_action_time = None

            # Reactivar trading si estaba desactivado
            if self.trading_disabled:
                self.enable_trading()

            result['protection_reset'] = True
            result['success'] = True

            return result

        except Exception as e:
            result['error'] = str(e)
            result['success'] = False
            return result

    def disable_trading(self) -> bool:
        """
        Intentar desactivar el trading.
        Extraído de MaxLossDaily._disable_account_trading()

        Returns:
            bool: True si se desactivó correctamente
        """
        try:
            self.trading_disabled = True
            return True
        except Exception:
            return False

    def enable_trading(self) -> bool:
        """
        Reactivar trading.
        Extraído de MaxLossDaily._enable_account_trading()

        Returns:
            bool: True si se reactivó correctamente
        """
        try:
            self.trading_disabled = False
            return True
        except Exception:
            return False

    def get_protection_status(self) -> Dict[str, Any]:
        """
        Obtener estado completo del sistema de protección.

        Returns:
            Dict con estado de protección
        """
        return {
            'protection_active': self.protection_active,
            'actions_count': self.actions_count,
            'last_action_time': self.last_action_time.isoformat() if self.last_action_time else None,
            'trading_disabled': self.trading_disabled,
            'auto_close_enabled': self.auto_close_enabled,
            'continuous_monitoring': self.continuous_monitoring
        }

    def should_execute_action(self) -> bool:
        """
        Determinar si se debe ejecutar una acción protectiva.

        Returns:
            bool: True si se debe ejecutar acción
        """
        # Siempre permitir acciones si la protección está configurada
        return self.auto_close_enabled

    def is_in_protection_mode(self) -> bool:
        """
        Verificar si está en modo protección.

        Returns:
            bool: True si está en protección activa
        """
        return self.protection_active

    def get_actions_summary(self) -> Dict[str, Any]:
        """
        Obtener resumen de acciones ejecutadas.

        Returns:
            Dict con resumen de acciones
        """
        return {
            'total_actions': self.actions_count,
            'last_action_time': self.last_action_time.isoformat() if self.last_action_time else None,
            'protection_active': self.protection_active,
            'trading_status': 'DISABLED' if self.trading_disabled else 'ENABLED'
        }

    def to_dict(self) -> Dict[str, Any]:
        """
        Convertir estado a diccionario para persistencia.

        Returns:
            Dict con estado serializable
        """
        return {
            'protection_active': self.protection_active,
            'actions_count': self.actions_count,
            'last_action_time': self.last_action_time.isoformat() if self.last_action_time else None,
            'trading_disabled': self.trading_disabled,
            'auto_close_enabled': self.auto_close_enabled,
            'continuous_monitoring': self.continuous_monitoring
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TradingProtection':
        """
        Crear instancia desde diccionario.

        Args:
            data: Datos de estado

        Returns:
            TradingProtection: Nueva instancia con estado restaurado
        """
        instance = cls()

        instance.protection_active = data.get('protection_active', False)
        instance.actions_count = data.get('actions_count', 0)
        instance.trading_disabled = data.get('trading_disabled', False)
        instance.auto_close_enabled = data.get('auto_close_enabled', True)
        instance.continuous_monitoring = data.get('continuous_monitoring', True)

        # Restaurar timestamp
        last_action_str = data.get('last_action_time')
        if last_action_str:
            try:
                instance.last_action_time = datetime.fromisoformat(last_action_str)
            except:
                instance.last_action_time = None

        return instance

    def update_config(self, config: Dict[str, Any]) -> None:
        """
        Actualizar configuración de protección.

        Args:
            config: Nueva configuración
        """
        if 'auto_close_enabled' in config:
            self.auto_close_enabled = config['auto_close_enabled']

        if 'continuous_monitoring' in config:
            self.continuous_monitoring = config['continuous_monitoring']

    def get_time_since_last_action(self) -> Optional[float]:
        """
        Obtener tiempo en segundos desde la última acción.

        Returns:
            float: Segundos desde última acción o None
        """
        if self.last_action_time is None:
            return None

        try:
            time_diff = datetime.now() - self.last_action_time
            return time_diff.total_seconds()
        except Exception:
            return None