#!/usr/bin/env python3
"""
MAX LOSS DAILY FILTER HÍBRIDO - Versión funcional con componentes reutilizables
===============================================================================

Arquitectura híbrida que combina:
- BaseFilter probado y estable (del backup original)
- Componentes modulares reutilizables para futuros filtros
- Funcionalidad 100% garantizada

FUNCIONALIDAD: 100% del backup original
REUTILIZACIÓN: Máxima para futuros filtros
MANTENIBILIDAD: Componentes independientes

Autor: AUTRADE Development Team
Versión: 2.1.0 (Híbrido Funcional)
"""

from datetime import datetime, timezone, timedelta, time
from typing import Dict, Any, Optional

from .base_filter import BaseFilter, FilterResult, FilterAction
from .utils.config_parsers import MaxLossConfigParser
from .utils.metric_calculators import LossCalculator
from .utils.filter_validators import MaxLossValidator
from .components import (
    TimeManager,
    TradingProtection,
    DisplayFormatter,
    CompactDashboardFormatter
)
# from ..core.unified_state_manager import StatePersistence
from .components.state_persistence import StatePersistence


class MaxLossDailyState:
    """Estado específico del filtro Max Loss Daily - EXACTAMENTE como backup original."""

    def __init__(self):
        self.current_day: str = ""                    # "2024-09-22"
        self.day_start_equity: float = 0.0            # Equity al inicio del dia
        self.day_start_balance: float = 0.0           # Balance al inicio del dia
        self.day_start_value: float = 0.0             # Valor de referencia (max de balance/equity inicial)
        self.max_equity_today: float = 0.0            # Máximo equity alcanzado hoy (para display)
        self.current_loss: float = 0.0                # Perdida actual del dia
        self.max_loss_reached: bool = False           # Si ya se alcanzo el limite
        self.warning_sent: bool = False               # Si ya se envió warning
        self.last_check: Optional[datetime] = None    # Último check
        self.reset_executed: bool = False             # Si ya se hizo reset hoy

        # Protección continua - AHORA USA COMPONENTE TradingProtection
        self.protection_active: bool = False          # Si está en modo protección
        self.auto_close_enabled: bool = True          # Si debe cerrar automáticamente
        self.continuous_monitoring: bool = True       # Monitoreo continuo
        self.actions_count: int = 0                   # Contador de acciones tomadas
        self.last_action_time: Optional[datetime] = None  # Última acción ejecutada
        self.trading_disabled: bool = False           # Si trading está desactivado

    def to_dict(self) -> Dict[str, Any]:
        """Convertir estado a diccionario para persistencia."""
        return {
            'current_day': self.current_day,
            'day_start_equity': self.day_start_equity,
            'day_start_balance': self.day_start_balance,
            'day_start_value': self.day_start_value,
            'max_equity_today': self.max_equity_today,
            'current_loss': self.current_loss,
            'max_loss_reached': self.max_loss_reached,
            'warning_sent': self.warning_sent,
            'last_check': self.last_check.isoformat() if self.last_check else None,
            'reset_executed': self.reset_executed,
            'protection_active': self.protection_active,
            'auto_close_enabled': self.auto_close_enabled,
            'continuous_monitoring': self.continuous_monitoring,
            'actions_count': self.actions_count,
            'last_action_time': self.last_action_time.isoformat() if self.last_action_time else None,
            'trading_disabled': self.trading_disabled
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'MaxLossDailyState':
        """Crear estado desde diccionario."""
        state = cls()
        state.current_day = data.get('current_day', '')
        state.day_start_equity = data.get('day_start_equity', 0.0)
        state.day_start_balance = data.get('day_start_balance', 0.0)
        state.day_start_value = data.get('day_start_value', 0.0)
        state.max_equity_today = data.get('max_equity_today', 0.0)
        state.current_loss = data.get('current_loss', 0.0)
        state.max_loss_reached = data.get('max_loss_reached', False)
        state.warning_sent = data.get('warning_sent', False)

        last_check_str = data.get('last_check')
        if last_check_str:
            state.last_check = datetime.fromisoformat(last_check_str)

        state.reset_executed = data.get('reset_executed', False)
        state.protection_active = data.get('protection_active', False)
        state.auto_close_enabled = data.get('auto_close_enabled', True)
        state.continuous_monitoring = data.get('continuous_monitoring', True)
        state.actions_count = data.get('actions_count', 0)

        last_action_str = data.get('last_action_time')
        if last_action_str:
            state.last_action_time = datetime.fromisoformat(last_action_str)

        state.trading_disabled = data.get('trading_disabled', False)

        return state


class MaxLossDailyFilter(BaseFilter):
    """
    Filtro MaxLossDaily híbrido: BaseFilter estable + Componentes reutilizables.

    ARQUITECTURA:
    - Hereda BaseFilter (probado y funcional)
    - Usa componentes modulares reutilizables
    - Mantiene lógica original del backup funcional
    - Reset garantizado funcionando
    """

    def __init__(self, name: str, config: Dict[str, Any]):
        """
        Inicializar filtro híbrido con funcionalidad completa.

        Args:
            name: Nombre del filtro
            config: Configuración del filtro (igual que el original)
        """
        # Inicializar BaseFilter (base estable y probada)
        super().__init__(name, config)

        # 🔧 COMPONENTES MODULARES REUTILIZABLES
        self.config_parser = MaxLossConfigParser()
        self.loss_calculator = LossCalculator()
        self.validator = MaxLossValidator()
        self.trading_protection = TradingProtection()     # ✅ COMPONENTE CLAVE
        self.display_formatter = DisplayFormatter()       # ✅ REUTILIZABLE
        self.state_persistence = StatePersistence()       # ✅ REUTILIZABLE

        # Validar configuración completa
        is_valid, errors = self.validator.validate_loss_configuration(config)
        if not is_valid:
            raise ValueError(f"Configuración inválida: {errors}")

        # Configuración parseada (usando parser modular)
        parsed_config = self.config_parser.parse_max_loss_config(config)
        self.loss_type = parsed_config['loss_type']
        self.max_loss_amount = parsed_config['max_loss_amount']
        self.max_loss_percentage = parsed_config['max_loss_percentage']
        self.action = parsed_config['action']
        self.close_positions = parsed_config['close_positions']
        self.close_orders = parsed_config['close_orders']
        self.disable_trading = parsed_config['disable_trading']
        self.continuous_protection = parsed_config['continuous_protection']
        self.warning_threshold_pct = parsed_config['warning_threshold']

        # 📊 ESTADO ESPECÍFICO DEL MAXLOSS
        self.state = MaxLossDailyState()

        # Umbrales calculados
        self.max_loss_threshold = 0.0
        self.warning_threshold = 0.0

        # 🕒 TIME MANAGER REUTILIZABLE (configurado correctamente)
        self.time_manager = TimeManager(
            timezone_type=parsed_config['timezone'],
            reset_time=parsed_config['reset_time']
        )

        self.logger.info(f"[MAX LOSS HÍBRIDO] Inicializado - Tipo: {self.loss_type}, Base: BaseFilter, Componentes: Modulares")

    def check_condition(self, account_data: Dict[str, Any]) -> FilterResult:
        """
        Verificar condición del filtro - LÓGICA DEL BACKUP ORIGINAL con componentes.
        MANTIENE TODA LA FUNCIONALIDAD ORIGINAL.

        Args:
            account_data: Datos actuales de la cuenta

        Returns:
            FilterResult indicando el estado
        """
        try:
            # 🕒 USAR TIME MANAGER PARA TIEMPO ACTUAL
            current_time = self.time_manager.get_current_time()
            current_day = self.time_manager.get_current_day_string(current_time)
            current_equity = float(account_data.get('equity', 0))

            # Actualizar última verificación
            self.last_check = current_time
            self.state.last_check = current_time

            # 1. VERIFICAR RESET DIARIO USANDO TIME MANAGER
            reset_executed = False
            if self.time_manager.is_new_day(current_day, current_time, self.state.reset_executed):
                self._reset_daily_state_hybrid(account_data, current_day)
                reset_executed = True

            # 2. Calcular umbrales si es necesario
            if self.max_loss_threshold == 0:
                self._calculate_thresholds_hybrid(current_equity)

            # 3. DESPUÉS DE RESET: Recalcular pérdida actual con nuevos valores
            if reset_executed or not hasattr(self.state, 'current_loss'):
                # 🔢 USAR LOSS CALCULATOR PARA CÁLCULO
                loss_metrics = self.loss_calculator.calculate_daily_loss(
                    current_equity, self.state.day_start_value, self.max_loss_threshold
                )
                self.state.current_loss = loss_metrics['current_loss']

            # 4. VERIFICAR SI AÚN DEBE ESTAR EN PROTECCIÓN DESPUÉS DEL RESET
            if self.state.protection_active:
                # Si acabamos de hacer reset, verificar si aún excede el límite
                if reset_executed:
                    if self.state.current_loss < self.max_loss_threshold:
                        self.logger.info("[RESET] Proteccion desactivada - Perdida dentro del limite")
                        self.state.protection_active = False
                        self.is_triggered = False
                        self.trigger_time = None
                        # NO hacer reset adicional - ya se hizo en _reset_daily_state_hybrid

                # Si sigue en protección, usar modo protección
                if self.state.protection_active:
                    return self._check_protection_mode(account_data)

            # 5. MODO NORMAL (antes de activarse o después de reset que desactivó protección)
            return self._check_normal_mode(account_data, current_equity)

        except Exception as e:
            self.logger.error(f"Error verificando condición: {str(e)}")
            return FilterResult.ERROR

    def _check_protection_mode(self, account_data: Dict[str, Any]) -> FilterResult:
        """
        Modo protección: Vigilar y cerrar automáticamente nuevas posiciones/órdenes.
        LÓGICA ORIGINAL DEL BACKUP MANTENIDA.
        """
        positions_count = account_data.get('positions_count', 0)
        orders_count = account_data.get('pending_orders_count', 0)

        # Si hay posiciones u órdenes -> EJECUTAR CIERRE INMEDIATO
        if positions_count > 0 or orders_count > 0:
            self.logger.critical(f"[PROTECTION] DETECTADAS {positions_count} posiciones, {orders_count} ordenes - EJECUTANDO CIERRE AUTOMATICO")

            # EJECUTAR CIERRE INMEDIATO EN MODO PROTECCIÓN usando BaseFilter común
            try:
                action_result = self.execute_action(account_data)

                if action_result.get('action_executed', False):
                    positions_closed = action_result.get('positions_closed', 0)
                    orders_cancelled = action_result.get('orders_cancelled', 0)

                    self.logger.critical(f"[PROTECTION] ACCION EJECUTADA: {positions_closed} pos cerradas, {orders_cancelled} ordenes canceladas")

                    # Si se cerró algo exitosamente
                    if positions_closed > 0 or orders_cancelled > 0:
                        return FilterResult.TRIGGER  # Acción exitosa
                    else:
                        # No se pudo cerrar - verificar errores
                        errors = action_result.get('errors', [])
                        if errors:
                            self.logger.error(f"[PROTECTION] ERRORES EN CIERRE: {errors}")
                            # Verificar si es problema de AutoTrading
                            if any('AutoTrading disabled' in str(error) for error in errors):
                                self.logger.critical(f"[PROTECTION] AUTOTRADING DESHABILITADO - NO SE PUEDEN CERRAR OPERACIONES")
                                return FilterResult.WARNING  # AutoTrading disabled

                        return FilterResult.ERROR  # Error en cierre
                else:
                    errors = action_result.get('errors', [])
                    self.logger.error(f"[PROTECTION] ERROR EJECUTANDO ACCION: {errors}")
                    return FilterResult.ERROR

            except Exception as e:
                self.logger.critical(f"[PROTECTION] EXCEPTION EN CIERRE AUTOMATICO: {str(e)}")
                return FilterResult.ERROR

        # No hay posiciones/órdenes - protección en standby
        return FilterResult.NO_ACTION

    def _check_normal_mode(self, account_data: Dict[str, Any], current_equity: float) -> FilterResult:
        """Lógica normal de verificación antes de activarse - USANDO COMPONENTES MODULARES."""

        # Actualizar máximo del día (SOLO PARA DISPLAY)
        self.state.max_equity_today = max(self.state.max_equity_today, current_equity)

        # 🔢 USAR LOSS_CALCULATOR PARA CÁLCULOS
        if self.state.day_start_value <= 0:
            # Fallback si no hay day_start_value (primera inicialización)
            self.state.day_start_value = current_equity
            self._calculate_thresholds_hybrid(current_equity)

        # Usar LossCalculator para métricas completas
        loss_metrics = self.loss_calculator.calculate_daily_loss(
            current_equity, self.state.day_start_value, self.max_loss_threshold
        )

        self.state.current_loss = loss_metrics['current_loss']

        # Evaluar límites usando métricas del calculador
        if loss_metrics['exceeds_limit']:
            percentage_loss = loss_metrics['loss_percentage']
            self.logger.critical(f"LIMITE MAXIMO ALCANZADO: Perdida ${self.state.current_loss:,.2f} ({percentage_loss:.1f}%) desde inicio del dia")
            self.logger.critical(f"  Inicio del dia: ${self.state.day_start_value:,.2f}, Equity actual: ${current_equity:,.2f}")
            return FilterResult.TRIGGER
        elif loss_metrics['near_warning'] and not self.state.warning_sent:
            percentage_loss = loss_metrics['loss_percentage']
            self.logger.warning(f"WARNING: Perdida ${self.state.current_loss:,.2f} ({percentage_loss:.1f}%) cerca del limite ${self.max_loss_threshold:,.2f}")
            self.state.warning_sent = True
            return FilterResult.WARNING

        return FilterResult.NO_ACTION

    def _reset_daily_state_hybrid(self, account_data: Dict[str, Any], current_day: str):
        """Reset completo del estado diario - HÍBRIDO con componentes modulares."""

        current_equity = float(account_data.get('equity', 0))
        current_balance = float(account_data.get('balance', 0))

        # Log del reset
        if self.state.protection_active:
            self.logger.info(f"RESET DIARIO: Protección activa durante {self.state.actions_count} acciones - Reactivando monitoreo normal")

        # 🔢 USAR LOSS_CALCULATOR PARA CALCULAR DAY_START_VALUE
        day_start_value = self.loss_calculator.get_day_start_value(current_balance, current_equity)

        # Reset completo del estado
        self.state.current_day = current_day
        self.state.day_start_equity = current_equity
        self.state.day_start_balance = current_balance
        self.state.day_start_value = day_start_value    # REFERENCIA PRINCIPAL
        self.state.max_equity_today = current_equity    # Para display solamente
        self.state.current_loss = 0.0
        self.state.max_loss_reached = False
        self.state.warning_sent = False
        self.state.reset_executed = True

        # 🔧 USAR TRADING_PROTECTION COMPONENT PARA RESET
        reset_result = self.trading_protection.reset_protection()

        # Sincronizar estado específico con componente
        self.state.protection_active = self.trading_protection.protection_active
        self.state.actions_count = self.trading_protection.actions_count
        self.state.last_action_time = self.trading_protection.last_action_time
        self.state.trading_disabled = self.trading_protection.trading_disabled

        # ✅ CRÍTICO: Resetear flags del filtro base también
        self.is_triggered = False                    # Reset filtro base
        self.trigger_time = None

        # Recalcular umbrales para nuevo día basado en day_start_value
        self._calculate_thresholds_hybrid(day_start_value)

        self.logger.critical("="*60)
        self.logger.critical(f"[RESET DIARIO] MAX LOSS DAILY HÍBRIDO - {self.name}")
        self.logger.critical("="*60)
        self.logger.critical(f"[RESET] Nuevo dia iniciado: {current_day}")
        self.logger.critical(f"[RESET] Balance inicial: ${current_balance:,.2f}")
        self.logger.critical(f"[RESET] Equity inicial: ${current_equity:,.2f}")
        self.logger.critical(f"[RESET] Valor de referencia: ${day_start_value:,.2f} (mayor entre balance/equity)")
        self.logger.critical(f"[RESET] Limite de perdida: ${self.max_loss_threshold:,.2f}")
        self.logger.critical(f"[RESET] Proteccion: DESACTIVADA (vuelta a monitoreo normal)")
        self.logger.critical(f"[RESET] Estado: LIMPIO - Listo para nuevo dia")
        self.logger.critical(f"[RESET] Trading Protection Reset: {reset_result.get('success', False)}")
        self.logger.critical("="*60)

    def _calculate_thresholds_hybrid(self, reference_value: float):
        """Calcular umbrales usando LossCalculator."""
        thresholds = self.loss_calculator.calculate_loss_thresholds(
            reference_value,
            self.loss_type,
            self.max_loss_amount,
            self.max_loss_percentage,
            self.warning_threshold_pct
        )

        self.max_loss_threshold = thresholds['max_loss_threshold']
        self.warning_threshold = thresholds['warning_threshold']

    def execute_action(self, account_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Ejecutar acción usando componentes modulares.
        MANTIENE TODA LA FUNCIONALIDAD ORIGINAL DEL BACKUP.

        Args:
            account_data: Datos actuales de la cuenta

        Returns:
            Dict con resultado de la acción ejecutada
        """
        result = {
            'action_executed': False,
            'positions_closed': 0,
            'orders_cancelled': 0,
            'protection_activated': False,
            'trading_disabled': False,
            'errors': [],
            'timestamp': datetime.now().isoformat()
        }

        try:
            self.logger.critical("[GUARDIAN] EJECUTANDO ACCION PROTECTIVA - MaxLossDaily activado")

            # 1. 🔧 ACTIVAR PROTECCIÓN USANDO TRADING PROTECTION COMPONENT
            if not self.trading_protection.protection_active:
                protection_result = self.trading_protection.activate_protection()
                result['protection_activated'] = protection_result.get('protection_activated', False)

                # Sincronizar estado específico con componente
                self.state.protection_active = self.trading_protection.protection_active
                self.state.max_loss_reached = True
                self.logger.critical("[GUARDIAN] Modo protección activado")

            # Sincronizar contadores
            self.state.actions_count = self.trading_protection.actions_count
            self.state.last_action_time = self.trading_protection.last_action_time
            self.logger.critical(f"[GUARDIAN] Ejecutando acción protectiva #{self.state.actions_count}")

            # 2. CERRAR POSICIONES Y ÓRDENES USANDO BASEFILTER COMÚN
            if self.close_positions or self.close_orders:
                close_result = self.close_positions_and_orders(account_data)
                result['positions_closed'] = close_result.get('positions_closed', 0)
                result['orders_cancelled'] = close_result.get('orders_cancelled', 0)
                result['errors'].extend(close_result.get('errors', []))

                self.logger.critical(f"[GUARDIAN] {result['positions_closed']} posiciones cerradas")
                self.logger.critical(f"[GUARDIAN] {result['orders_cancelled']} ordenes canceladas")

            # 3. 🔧 DESACTIVAR TRADING USANDO TRADING PROTECTION COMPONENT
            if self.disable_trading and not self.trading_protection.trading_disabled:
                self.logger.critical("[GUARDIAN] Desactivando trading en la cuenta...")
                if self.trading_protection.disable_trading():
                    result['trading_disabled'] = True
                    self.state.trading_disabled = self.trading_protection.trading_disabled
                    self.logger.critical("[GUARDIAN] Trading desactivado exitosamente")
                else:
                    result['errors'].append("No se pudo desactivar el trading")

            result['action_executed'] = True

            # 4. Log de resumen de la acción
            self.logger.critical(f"[GUARDIAN] ACCION COMPLETADA:")
            self.logger.critical(f"[GUARDIAN]   - Posiciones cerradas: {result['positions_closed']}")
            self.logger.critical(f"[GUARDIAN]   - Ordenes canceladas: {result['orders_cancelled']}")
            self.logger.critical(f"[GUARDIAN]   - Trading desactivado: {result['trading_disabled']}")
            self.logger.critical(f"[GUARDIAN]   - Protección activa: {result['protection_activated']}")

            if result['errors']:
                self.logger.error(f"[GUARDIAN] Errores durante la acción: {result['errors']}")

            return result

        except Exception as e:
            error_msg = f"Error ejecutando acción del filtro: {str(e)}"
            self.logger.critical(f"[GUARDIAN] {error_msg}")
            result['errors'].append(error_msg)
            result['action_executed'] = False
            return result

    def get_action_type(self) -> FilterAction:
        """Obtener tipo de acción del filtro - ORIGINAL MANTENIDO."""
        action_mapping = {
            'alert': FilterAction.ALERT_ONLY,
            'pause': FilterAction.PAUSE_ACCOUNT,
            'stop': FilterAction.STOP_ACCOUNT
        }

        return action_mapping.get(self.action, FilterAction.STOP_ACCOUNT)

    def get_detailed_display(self, account_data: Dict[str, Any] = None) -> str:
        """
        Display detallado COMPACTO usando CompactDashboardFormatter.
        NUEVO: Dashboard simple, breve y limpio (12-15 lineas vs 40+ anteriores).

        Args:
            account_data: Datos actuales de la cuenta (opcional)

        Returns:
            String formateado para display compacto
        """
        # Preparar datos para el dashboard compacto
        current_equity = float(account_data.get('equity', self.state.day_start_equity)) if account_data else self.state.day_start_equity

        # Calcular metricas usando Loss Calculator
        daily_metrics = self.loss_calculator.calculate_daily_metrics(
            current_equity,
            self.state.day_start_value,
            self.state.max_equity_today,
            self.max_loss_threshold,
            self.state.day_start_balance,
            self.state.day_start_equity
        )

        current_loss = daily_metrics['current_loss']

        # Determinar estado
        if self.state.protection_active:
            status = "PROTECCION ACTIVA"
        elif current_loss >= self.max_loss_threshold * 0.8:
            status = "WARNING"
        else:
            status = "OK"

        # Calcular porcentaje de perdida usada
        loss_percentage = (current_loss / self.max_loss_threshold * 100) if self.max_loss_threshold > 0 else 0
        remaining = max(0, self.max_loss_threshold - current_loss)

        # Tiempo hasta reset
        time_until_reset = self.time_manager.get_time_until_reset()
        reset_time = f"{self.time_manager.reset_hour:02d}:{self.time_manager.reset_minute:02d}"

        # Configurar dashboard
        config = {
            'filter_name': 'MAX LOSS DAILY',
            'status': status,
            'values': {
                'Inicio': self.state.day_start_value,
                'Actual': current_equity,
                'Perdida': current_loss,
                'Limite': self.max_loss_threshold
            },
            'progress': {
                'percentage': min(100, loss_percentage),
                'label': 'PROGRESO DE PERDIDA',
                'remaining': remaining,
                'remaining_label': 'Margen'
            },
            'config_info': {
                'action': self.action.capitalize(),
                'close': 'SI' if self.close_positions else 'NO',
                'reset': f"{reset_time} ({time_until_reset})"
            }
        }

        # Agregar alerta si hay proteccion activa
        if self.state.protection_active:
            config['alert'] = f"Proteccion activa - {self.state.actions_count} acciones ejecutadas"

        return CompactDashboardFormatter.create_compact_display(config)

    def get_status_display(self) -> str:
        """Status display usando DisplayFormatter - ORIGINAL MANTENIDO."""
        filter_data = {
            'filter_name': self.name,
            'protection_active': self.state.protection_active,
            'current_loss': self.state.current_loss,
            'max_loss_threshold': self.max_loss_threshold,
            'time_until_reset': self.get_time_until_reset()
        }

        return self.display_formatter.create_status_display(filter_data)

    def get_time_until_reset(self) -> str:
        """Tiempo hasta reset usando TimeManager - DELEGADO AL COMPONENTE."""
        return self.time_manager.get_time_until_reset()

    def get_loss_metrics(self) -> Dict[str, Any]:
        """Metricas de perdida usando LossCalculator - MEJORADO CON COMPONENTE."""
        return self.loss_calculator.calculate_daily_metrics(
            self.state.day_start_equity if hasattr(self.state, 'day_start_equity') else 0,
            self.state.day_start_value,
            self.state.max_equity_today,
            self.max_loss_threshold,
            self.state.day_start_balance if hasattr(self.state, 'day_start_balance') else 0,
            self.state.day_start_equity
        )

    def get_status(self) -> Dict[str, Any]:
        """Obtener estado completo del filtro - ORIGINAL MANTENIDO PERO MEJORADO."""
        base_status = {
            'name': self.name,
            'type': 'MaxLossDaily',
            'is_active': self.is_active,
            'is_triggered': self.is_triggered,
            'loss_type': self.loss_type,
            'max_loss_amount': self.max_loss_amount if self.loss_type == 'fixed' else None,
            'max_loss_percentage': self.max_loss_percentage if self.loss_type == 'percentage' else None,
            'reset_time': f"{self.time_manager.reset_hour:02d}:{self.time_manager.reset_minute:02d}",
            'timezone': self.time_manager.timezone_type,
            'action': self.action,
            'trigger_count': self.trigger_count,
            'last_check': self.last_check.isoformat() if self.last_check else None,
            'trigger_time': self.trigger_time.isoformat() if self.trigger_time else None
        }

        # Agregar estado específico
        base_status.update({
            'current_day': self.state.current_day,
            'day_start_equity': self.state.day_start_equity,
            'day_start_balance': self.state.day_start_balance,
            'day_start_value': self.state.day_start_value,
            'max_equity_today': self.state.max_equity_today,
            'current_loss': self.state.current_loss,
            'max_loss_threshold': self.max_loss_threshold,
            'warning_threshold': self.warning_threshold,
            'protection_active': self.state.protection_active,
            'actions_count': self.state.actions_count,
            'trading_disabled': self.state.trading_disabled,
            'time_until_reset': self.get_time_until_reset(),
            'status_display': self.get_status_display()
        })

        # 🔢 AGREGAR MÉTRICAS USANDO COMPONENTE
        base_status.update(self.get_loss_metrics())

        return base_status

    def force_reset(self, account_data: Dict[str, Any] = None) -> bool:
        """
        FORZAR RESET MANUAL del filtro - EXACTAMENTE como funcionaba en backup.
        FUNCIONALIDAD CRÍTICA GARANTIZADA.

        Permite reset manual independientemente de la hora configurada.
        Útil para reset horario o cuando se necesita limpiar estado de protección.

        Args:
            account_data: Datos actuales de cuenta (opcional)

        Returns:
            bool: True si reset fue exitoso
        """
        try:
            # Obtener datos actuales si no se proporcionan
            if not account_data:
                # Si no hay datos, usar los últimos conocidos o defaults
                current_equity = self.state.day_start_equity if hasattr(self.state, 'day_start_equity') else 0
                account_data = {
                    'account_id': 'manual_reset',
                    'equity': current_equity,
                    'balance': current_equity,
                    'profit': 0.0
                }

            # 🕒 OBTENER DÍA ACTUAL USANDO TIME MANAGER
            current_time = self.time_manager.get_current_time()
            current_day = self.time_manager.get_current_day_string(current_time)

            self.logger.critical("="*60)
            self.logger.critical("[RESET MANUAL FORZADO] MaxLoss Daily Filter Híbrido")
            self.logger.critical("="*60)

            # Estado antes del reset
            old_protection_active = self.state.protection_active
            old_current_loss = self.state.current_loss
            old_day_start_value = self.state.day_start_value

            self.logger.critical(f"[ANTES] Protección activa: {old_protection_active}")
            self.logger.critical(f"[ANTES] Pérdida actual: ${old_current_loss:,.2f}")
            self.logger.critical(f"[ANTES] Valor inicial: ${old_day_start_value:,.2f}")

            # EJECUTAR RESET MANUAL
            self._reset_daily_state_hybrid(account_data, current_day)

            # Estado después del reset
            self.logger.critical(f"[DESPUES] Protección activa: {self.state.protection_active}")
            self.logger.critical(f"[DESPUES] Pérdida actual: ${self.state.current_loss:,.2f}")
            self.logger.critical(f"[DESPUES] Valor inicial: ${self.state.day_start_value:,.2f}")
            self.logger.critical(f"[DESPUES] Límite: ${self.max_loss_threshold:,.2f}")

            # VERIFICAR SI PROTECCIÓN DEBE SEGUIR ACTIVA
            if old_protection_active:
                # Recalcular pérdida con nuevos valores
                current_equity = float(account_data.get('equity', self.state.day_start_value))
                loss_metrics = self.loss_calculator.calculate_daily_loss(
                    current_equity, self.state.day_start_value, self.max_loss_threshold
                )
                self.state.current_loss = loss_metrics['current_loss']

                # Si la nueva pérdida está dentro del límite, desactivar protección
                if self.state.current_loss < self.max_loss_threshold:
                    self.logger.critical("[RESET MANUAL] Proteccion DESACTIVADA - Perdida dentro del limite despues del reset")
                    self.state.protection_active = False
                    self.is_triggered = False
                    self.trigger_time = None
                    # NO hacer reset adicional - ya se hizo en _reset_daily_state_hybrid
                else:
                    self.logger.critical("[RESET MANUAL] Proteccion PERMANECE ACTIVA - Perdida aun excede limite")

            self.logger.critical("[RESET MANUAL] Completado exitosamente")
            self.logger.critical("="*60)

            return True

        except Exception as e:
            self.logger.error(f"Error en reset manual: {str(e)}")
            return False

    def activate(self):
        """Activar el filtro - ORIGINAL MANTENIDO."""
        self.is_active = True

    def deactivate(self):
        """Desactivar el filtro - ORIGINAL MANTENIDO."""
        self.is_active = False
        self.is_triggered = False

        # Reset protección si estaba activa usando componente
        if self.state.protection_active:
            self.trading_protection.reset_protection()
            # Sincronizar estado
            self.state.protection_active = self.trading_protection.protection_active
            self.state.trading_disabled = self.trading_protection.trading_disabled

    def save_state(self, filepath: str):
        """Guardar estado usando StatePersistence - MEJORADO CON COMPONENTE."""
        additional_state = {
            'specific_state': self.state.to_dict(),
            'thresholds': {
                'max_loss_threshold': self.max_loss_threshold,
                'warning_threshold': self.warning_threshold
            },
            'trading_protection': self.trading_protection.to_dict()
        }

        return self.save_filter_state(filepath, additional_state)

    def load_state(self, filepath: str) -> bool:
        """Cargar estado usando StatePersistence - MEJORADO CON COMPONENTE."""
        if self.load_filter_state(filepath):
            # Restaurar estado específico si existe
            loaded_state = self.state_persistence.load_filter_state(filepath, self.logger)
            if loaded_state and 'state' in loaded_state:
                state_data = loaded_state['state']

                if 'specific_state' in state_data:
                    self.state = MaxLossDailyState.from_dict(state_data['specific_state'])

                if 'thresholds' in state_data:
                    thresholds = state_data['thresholds']
                    self.max_loss_threshold = thresholds.get('max_loss_threshold', 0.0)
                    self.warning_threshold = thresholds.get('warning_threshold', 0.0)

                if 'trading_protection' in state_data:
                    self.trading_protection = TradingProtection.from_dict(state_data['trading_protection'])

            return True

        return False

    def __str__(self) -> str:
        """Representación string del filtro híbrido."""
        status = "ACTIVO" if self.is_active else "INACTIVO"
        protection = " (PROTECTION)" if self.state.protection_active else ""
        loss_info = f" Pérdida: ${self.state.current_loss:,.2f}/${self.max_loss_threshold:,.2f}"
        return f"{self.name} [MAXLOSS-HÍBRIDO] [{status}]{protection}{loss_info}"