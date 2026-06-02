#!/usr/bin/env python3
"""
BASE FILTER - Framework de filtros extensible
============================================

Clase base abstracta y registry para filtros defensivos.
Proporciona la interfaz estándar para todos los filtros.

Filtros implementados:
- MaxLossDailyFilter: Protección pérdida diaria con reset
- MaxDrawdownProtectionFilter: Protección drawdown sin reset
- ProfitTargetFilter: Protección objetivo de ganancia sin reset

Autor: AUTRADE Development Team
Versión: 2.1.0
"""

import logging
import threading
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Dict, Any, Optional, List, Callable
from enum import Enum

# Importar componentes modulares
from .components import (
    MT5Operations,
    TimeManager,
    DisplayFormatter,
    TradingProtection
)

# Importar StatePersistence desde components
from .components.state_persistence import StatePersistence

# NOTE: Unified managers no usados en package VPS independiente
# from ..core.unified_state_manager import UnifiedStateManager
# from ..config.unified_config import UnifiedConfigManager


class FilterResult(Enum):
    """Resultado de verificación de filtro."""
    NO_ACTION = "no_action"        # Condición no cumplida
    WARNING = "warning"            # Condición próxima a cumplirse
    TRIGGER = "trigger"            # Condición cumplida, ejecutar acción
    ERROR = "error"                # Error en verificación


class FilterAction(Enum):
    """Acciones que puede ejecutar un filtro."""
    NONE = "none"                  # No hacer nada
    PAUSE_ACCOUNT = "pause"        # Pausar trading de la cuenta
    STOP_ACCOUNT = "stop"          # Detener completamente la cuenta
    ALERT_ONLY = "alert"           # Solo generar alerta
    CUSTOM = "custom"              # Acción personalizada


class BaseFilter(ABC):
    """Clase base abstracta para todos los filtros defensivos con componentes modulares."""

    def __init__(self, name: str, config: Dict[str, Any]):
        """
        Inicializar filtro base con componentes modulares.

        Args:
            name: Nombre único del filtro
            config: Configuración específica del filtro
        """
        self.name = name
        self.config = config
        self.is_active = False
        self.is_triggered = False
        self.last_check = None
        self.trigger_time = None
        self.trigger_count = 0

        # Thread safety
        self._lock = threading.RLock()

        # Logger específico para el filtro
        self.logger = logging.getLogger(f"guardians.filter.{name}")

        # Callback para notificaciones
        self.on_trigger_callback: Optional[Callable] = None

        # COMPONENTES MODULARES DISPONIBLES PARA TODOS LOS FILTROS
        self.time_manager = TimeManager(
            config.get('timezone', 'UTC'),
            config.get('reset_time', '00:00')
        )
        self.display_formatter = DisplayFormatter()
        self.state_persistence = StatePersistence()
        self.trading_protection = TradingProtection()

        # MT5 Connector (inyección de dependencia)
        self.mt5_connector = None

    @abstractmethod
    def check_condition(self, account_data: Dict[str, Any]) -> FilterResult:
        """
        Verificar si se cumple la condición del filtro.

        Args:
            account_data: Datos actuales de la cuenta

        Returns:
            FilterResult: Resultado de la verificación
        """
        pass

    @abstractmethod
    def execute_action(self, account_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Ejecutar acción cuando se cumple la condición.

        Args:
            account_data: Datos actuales de la cuenta

        Returns:
            Dict con resultado de la acción ejecutada
        """
        pass

    @abstractmethod
    def get_action_type(self) -> FilterAction:
        """
        Obtener tipo de acción que ejecuta este filtro.

        Returns:
            FilterAction: Tipo de acción
        """
        pass

    def activate(self) -> bool:
        """Activar filtro."""
        with self._lock:
            if not self.is_active:
                self.is_active = True
                self.is_triggered = False
                self.trigger_time = None
                self.logger.info(f"Filtro '{self.name}' activado")
                return True
            return False

    def deactivate(self) -> bool:
        """Desactivar filtro."""
        with self._lock:
            if self.is_active:
                self.is_active = False
                self.is_triggered = False
                self.trigger_time = None
                self.logger.info(f"Filtro '{self.name}' desactivado")
                return True
            return False

    def reset(self) -> bool:
        """Resetear estado del filtro."""
        with self._lock:
            self.is_triggered = False
            self.trigger_time = None
            self.trigger_count = 0
            self.logger.info(f"Filtro '{self.name}' reseteado")
            return True

    def process(self, account_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Procesar datos de cuenta y ejecutar filtro si es necesario.

        Args:
            account_data: Datos actuales de la cuenta

        Returns:
            Dict con resultado del procesamiento
        """
        with self._lock:
            result = {
                'filter_name': self.name,
                'is_active': self.is_active,
                'check_result': FilterResult.NO_ACTION,
                'action_executed': False,
                'action_result': None,
                'timestamp': datetime.now().isoformat(),
                'error': None
            }

            try:
                # Solo procesar si está activo
                if not self.is_active:
                    return result

                # Verificar condición
                check_result = self.check_condition(account_data)
                result['check_result'] = check_result
                self.last_check = datetime.now()

                # Si se cumple la condición y no está ya triggered
                if check_result == FilterResult.TRIGGER and not self.is_triggered:
                    # Ejecutar acción
                    action_result = self.execute_action(account_data)

                    # Marcar como triggered
                    self.is_triggered = True
                    self.trigger_time = datetime.now()
                    self.trigger_count += 1

                    # Callback si existe
                    if self.on_trigger_callback:
                        try:
                            self.on_trigger_callback(self, account_data, action_result)
                        except Exception as e:
                            self.logger.error(f"Error en callback: {str(e)}")

                    result['action_executed'] = True
                    result['action_result'] = action_result

                    self.logger.warning(f"Filtro '{self.name}' TRIGGERED - Acción ejecutada")

                elif check_result == FilterResult.WARNING:
                    self.logger.info(f"Filtro '{self.name}' - WARNING: Condición próxima")

            except Exception as e:
                result['error'] = str(e)
                result['check_result'] = FilterResult.ERROR
                self.logger.error(f"Error procesando filtro '{self.name}': {str(e)}")

            return result

    def get_status(self) -> Dict[str, Any]:
        """Obtener estado actual del filtro."""
        with self._lock:
            return {
                'name': self.name,
                'is_active': self.is_active,
                'is_triggered': self.is_triggered,
                'trigger_time': self.trigger_time.isoformat() if self.trigger_time else None,
                'trigger_count': self.trigger_count,
                'last_check': self.last_check.isoformat() if self.last_check else None,
                'action_type': self.get_action_type().value,
                'config': self.config.copy()
            }

    def set_callback(self, callback: Callable) -> None:
        """Establecer callback para notificaciones."""
        self.on_trigger_callback = callback

    # MÉTODOS COMUNES DISPONIBLES USANDO COMPONENTES MODULARES

    def close_positions_and_orders(self, account_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Operación común: cerrar posiciones y órdenes usando componente MT5Operations.
        RESTAURADO AL MÉTODO ORIGINAL QUE FUNCIONABA.

        Args:
            account_data: Datos de la cuenta con posiciones y órdenes

        Returns:
            Dict con resultado de las operaciones
        """
        result = {
            'positions_closed': 0,
            'orders_cancelled': 0,
            'errors': [],
            'timestamp': datetime.now().isoformat()
        }

        if not self.mt5_connector:
            result['errors'].append("No MT5Connector available")
            return result

        try:
            # RESTAURAR MÉTODO ORIGINAL QUE FUNCIONABA
            # Usar componente MT5Operations para cerrar posiciones
            result['positions_closed'] = MT5Operations.close_all_positions(
                account_data, self.mt5_connector, self.logger
            )

            # Usar componente MT5Operations para cancelar órdenes
            result['orders_cancelled'] = MT5Operations.cancel_all_orders(
                account_data, self.logger
            )

        except Exception as e:
            result['errors'].append(f"Error en operaciones: {str(e)}")
            self.logger.error(f"Error en close_positions_and_orders: {str(e)}")

        return result


    def set_mt5_connector(self, mt5_connector):
        """
        Inyección MT5 común para todos los filtros con verificación AutoTrading.

        Args:
            mt5_connector: Conector MT5 a establecer
        """
        self.mt5_connector = mt5_connector
        self.logger.info("MT5Connector configurado")

        # Verificar AutoTrading usando componente
        if MT5Operations.check_autotrading_status(self.logger):
            self.logger.info("[AUTOTRADING] Habilitado - Listo para operaciones")
        else:
            self.logger.warning("[AUTOTRADING] Deshabilitado - Verificar configuración")


    def save_filter_state(self, filepath: str, additional_state: Dict[str, Any] = None) -> bool:
        """
        Guardar estado usando componente StatePersistence.

        Args:
            filepath: Ruta del archivo
            additional_state: Estado adicional específico del filtro

        Returns:
            bool: True si se guardó correctamente
        """
        # Crear estado base
        state_data = self.state_persistence.create_state_dict(self)

        # Añadir estado adicional si existe
        if additional_state:
            state_data.update(additional_state)

        return self.state_persistence.save_filter_state(
            self.name,
            self.__class__.__name__,
            state_data,
            self.config,
            filepath,
            self.logger
        )

    def load_filter_state(self, filepath: str) -> bool:
        """
        Cargar estado usando componente StatePersistence.

        Args:
            filepath: Ruta del archivo

        Returns:
            bool: True si se cargó correctamente
        """
        loaded_state = self.state_persistence.load_filter_state(filepath, self.logger)

        if loaded_state:
            return self.state_persistence.restore_filter_state(self, loaded_state, self.logger)

        return False

    def activate_trading_protection(self) -> Dict[str, Any]:
        """
        Activar protección de trading usando componente TradingProtection.

        Returns:
            Dict con resultado de activación
        """
        return self.trading_protection.activate_protection()

    def get_current_time(self) -> datetime:
        """
        Obtener tiempo actual usando componente TimeManager.

        Returns:
            datetime: Tiempo actual según configuración de timezone
        """
        return self.time_manager.get_current_time()

    def get_time_until_reset(self) -> str:
        """
        Obtener tiempo hasta próximo reset usando componente TimeManager.

        Returns:
            str: Tiempo formateado hasta reset
        """
        return self.time_manager.get_time_until_reset()

    def is_new_day_for_reset(self, current_day: str, reset_executed: bool) -> bool:
        """
        Verificar si es nuevo día para reset usando componente TimeManager.

        Args:
            current_day: Día actual en formato YYYY-MM-DD
            reset_executed: Si ya se ejecutó reset

        Returns:
            bool: True si es nuevo día para reset
        """
        current_time = self.get_current_time()
        return self.time_manager.is_new_day(current_day, current_time, reset_executed)

    def get_protection_status(self) -> Dict[str, Any]:
        """
        Obtener estado de protección usando componente TradingProtection.

        Returns:
            Dict con estado de protección
        """
        return self.trading_protection.get_protection_status()

    def __str__(self) -> str:
        """Representación string del filtro."""
        status = "ACTIVO" if self.is_active else "INACTIVO"
        triggered = " (TRIGGERED)" if self.is_triggered else ""
        return f"{self.name} [{status}]{triggered}"


class FilterRegistry:
    """Registro de filtros disponibles - Factory pattern."""

    def __init__(self):
        """Inicializar registry de filtros."""
        self._filters: Dict[str, type] = {}
        self._instances: Dict[str, BaseFilter] = {}
        self._lock = threading.RLock()
        self.logger = logging.getLogger(__name__)

        # Los filtros se registran dinámicamente cuando se importan
        # Filtros disponibles: MaxLossDaily, MaxDrawdownProtection, ProfitTarget

    def register_filter(self, filter_type: str, filter_class: type) -> bool:
        """
        Registrar nuevo tipo de filtro.

        Args:
            filter_type: Identificador único del filtro
            filter_class: Clase del filtro (debe heredar de BaseFilter)

        Returns:
            bool: True si se registró correctamente
        """
        with self._lock:
            try:
                if not issubclass(filter_class, BaseFilter):
                    raise ValueError("La clase debe heredar de BaseFilter")

                self._filters[filter_type] = filter_class
                self.logger.info(f"Filtro registrado: {filter_type}")
                return True

            except Exception as e:
                self.logger.error(f"Error registrando filtro {filter_type}: {str(e)}")
                return False

    def create_filter(self, filter_type: str, name: str, config: Dict[str, Any]) -> Optional[BaseFilter]:
        """
        Crear instancia de filtro.

        Args:
            filter_type: Tipo de filtro registrado
            name: Nombre único para la instancia
            config: Configuración del filtro

        Returns:
            BaseFilter: Instancia del filtro o None si error
        """
        with self._lock:
            try:
                if filter_type not in self._filters:
                    self.logger.error(f"Tipo de filtro no registrado: {filter_type}")
                    return None

                filter_class = self._filters[filter_type]
                filter_instance = filter_class(name, config)

                self._instances[name] = filter_instance
                self.logger.info(f"Filtro creado: {name} (tipo: {filter_type})")

                return filter_instance

            except Exception as e:
                self.logger.error(f"Error creando filtro {name}: {str(e)}")
                return None

    def get_filter(self, name: str) -> Optional[BaseFilter]:
        """Obtener instancia de filtro por nombre."""
        with self._lock:
            return self._instances.get(name)

    def get_available_types(self) -> List[str]:
        """Obtener lista de tipos de filtros disponibles."""
        with self._lock:
            return list(self._filters.keys())

    def get_active_filters(self) -> List[BaseFilter]:
        """Obtener lista de filtros activos."""
        with self._lock:
            return [f for f in self._instances.values() if f.is_active]

    def get_all_filters(self) -> List[BaseFilter]:
        """Obtener lista de todos los filtros."""
        with self._lock:
            return list(self._instances.values())

    def remove_filter(self, name: str) -> bool:
        """Eliminar filtro del registry."""
        with self._lock:
            if name in self._instances:
                # Desactivar antes de eliminar
                self._instances[name].deactivate()
                del self._instances[name]
                self.logger.info(f"Filtro eliminado: {name}")
                return True
            return False

    def get_placeholder_filters(self) -> List[Dict[str, Any]]:
        """
        Obtener lista de filtros implementados para mostrar en UI.
        """
        return [
            {
                'type': 'max_loss_daily',
                'name': 'Max Loss Daily',
                'description': 'Protección pérdida diaria con reset automático',
                'available': True,
                'reason': 'Implementado'
            },
            {
                'type': 'max_drawdown_protection',
                'name': 'Max Drawdown Protection',
                'description': 'Protección infinita contra drawdown sin reset',
                'available': True,
                'reason': 'Implementado'
            },
            {
                'type': 'profit_target',
                'name': 'Profit Target',
                'description': 'Protección infinita de ganancias alcanzadas',
                'available': True,
                'reason': 'Implementado'
            },
            {
                'type': 'time_filter',
                'name': 'Time Filter',
                'description': 'Filtros basados en horarios de trading',
                'available': False,
                'reason': 'En desarrollo'
            },
            {
                'type': 'connection_filter',
                'name': 'Connection Monitor',
                'description': 'Monitor de conexión MT5',
                'available': False,
                'reason': 'En desarrollo'
            }
        ]


# Instancia global del registry
filter_registry = FilterRegistry()