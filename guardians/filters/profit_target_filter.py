#!/usr/bin/env python3
"""
PROFIT TARGET FILTER - Proteccion INFINITA de ganancias alcanzadas
===================================================================

CARACTERISTICAS CRITICAS:
- PROTECCION INFINITA: Una vez activado, NUNCA se resetea
- NO RESET: Bloqueado metodo reset() - proteccion permanente
- CIERRE INMEDIATO: Cualquier nueva operacion se cierra al instante
- EQUITY IRRELEVANTE: Sigue activo aunque el equity baje despues

FUNCIONALIDAD:
- Activa cuando equity >= target_equity (ej: $110,000)
- Proteccion continua infinita (sin reset jamas)
- Cierre automatico inmediato de nuevas operaciones
- Monitoreo 24/7 con respuesta instantanea
- Anti-reset: Bloquea cualquier intento de reset

LOGICA INVERSA A MAXDRAWDOWN:
- MaxDrawdown: Protege cuando equity CAE por debajo del target (perdidas)
- ProfitTarget: Protege cuando equity SUBE hasta/sobre el target (ganancias)
- Ambos: Proteccion infinita sin reset

ARQUITECTURA:
- BaseFilter estable con componentes reutilizados de MaxDrawdown
- Logica especifica infinita basada en is_triggered
- Compatibilidad total con Guardian Engine y sistema modular

DIFERENCIAS vs MaxDrawdown:
- MaxDrawdown: equity < target_equity (caida) -> TRIGGER
- ProfitTarget: equity >= target_equity (subida) -> TRIGGER
- Ambos: NO reset NUNCA (PROTECCION INFINITA)

Autor: AUTRADE Development Team
Version: 2.1.0 (Proteccion Infinita)
"""

import time
from datetime import datetime
from typing import Dict, Any, Optional

from .base_filter import BaseFilter, FilterResult, FilterAction
from .utils.config_parsers import ProfitTargetConfigParser
from .utils.metric_calculators import ProfitCalculator
from .utils.filter_validators import ProfitTargetValidator
from .components import (
    TradingProtection,
    DisplayFormatter,
    CompactDashboardFormatter
)
# from ..core.unified_state_manager import StatePersistence
from .components.state_persistence import StatePersistence


class ProfitTargetState:
    """Estado especifico del filtro Profit Target - Optimizado."""

    def __init__(self):
        self.target_equity: float = 0.0                    # Equity objetivo (ej: $110,000)
        self.initial_equity: Optional[float] = None        # Equity inicial (detectado automaticamente)
        self.current_equity: float = 0.0                   # Equity actual
        self.target_profit: float = 0.0                    # Ganancia objetivo (target - initial)
        self.current_profit: float = 0.0                   # Ganancia actual (current - initial)
        self.warning_threshold: float = 0.95               # Umbral de warning (95% del progreso)
        self.continuous_protection: bool = True            # Proteccion continua habilitada
        self.permanent_disable: bool = True                # Desactivacion permanente del trading
        self.auto_close_new_trades: bool = True            # Cerrar automaticamente nuevas operaciones
        self.action_type: str = "stop"                     # Tipo de accion (alert/pause/stop)

        # Metricas calculadas - actualizadas dinamicamente
        self.distance_to_target: float = 0.0               # Distancia al target (positiva = falta)
        self.progress_percentage: float = 0.0              # % de progreso hacia target
        self.is_above_target: bool = False                 # Si alcanzo o supero el target
        self.is_near_target: bool = False                  # Si esta cerca del target (warning)

    def to_dict(self) -> Dict[str, Any]:
        """Convertir estado a diccionario para persistencia."""
        return {
            'target_equity': self.target_equity,
            'initial_equity': self.initial_equity,
            'current_equity': self.current_equity,
            'target_profit': self.target_profit,
            'current_profit': self.current_profit,
            'warning_threshold': self.warning_threshold,
            'continuous_protection': self.continuous_protection,
            'permanent_disable': self.permanent_disable,
            'auto_close_new_trades': self.auto_close_new_trades,
            'action_type': self.action_type,
            'distance_to_target': self.distance_to_target,
            'progress_percentage': self.progress_percentage,
            'is_above_target': self.is_above_target,
            'is_near_target': self.is_near_target
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ProfitTargetState':
        """Crear estado desde diccionario."""
        state = cls()
        state.target_equity = data.get('target_equity', 0.0)
        state.initial_equity = data.get('initial_equity')
        state.current_equity = data.get('current_equity', 0.0)
        state.target_profit = data.get('target_profit', 0.0)
        state.current_profit = data.get('current_profit', 0.0)
        state.warning_threshold = data.get('warning_threshold', 0.95)
        state.continuous_protection = data.get('continuous_protection', True)
        state.permanent_disable = data.get('permanent_disable', True)
        state.auto_close_new_trades = data.get('auto_close_new_trades', True)
        state.action_type = data.get('action_type', 'stop')
        state.distance_to_target = data.get('distance_to_target', 0.0)
        state.progress_percentage = data.get('progress_percentage', 0.0)
        state.is_above_target = data.get('is_above_target', False)
        state.is_near_target = data.get('is_near_target', False)
        return state


class ProfitTargetFilter(BaseFilter):
    """
    Filtro Profit Target hibrido: BaseFilter estable + Componentes reutilizados.

    ARQUITECTURA:
    - Hereda BaseFilter (probado y funcional)
    - REUTILIZA TradingProtection de MaxDrawdown (proteccion comun)
    - REUTILIZA DisplayFormatter de MaxDrawdown (display comun)
    - REUTILIZA StatePersistence de MaxDrawdown (persistencia comun)
    - USA ProfitCalculator especifico para calculos
    - NO necesita TimeManager (no tiene reset diario)
    """

    def __init__(self, name: str, config: Dict[str, Any]):
        """
        Inicializar filtro hibrido Profit Target con maxima reutilizacion.

        Args:
            name: Nombre del filtro
            config: Configuracion del filtro
        """
        # Inicializar BaseFilter (base estable y probada)
        super().__init__(name, config)

        # COMPONENTES REUTILIZADOS DE MAXDRAWDOWN
        self.trading_protection = TradingProtection()     # REUTILIZADO 100%
        self.display_formatter = DisplayFormatter()       # REUTILIZADO 100%
        self.state_persistence = StatePersistence()       # REUTILIZADO 100%

        # COMPONENTES ESPECIFICOS DE PROFIT TARGET
        self.config_parser = ProfitTargetConfigParser()
        self.profit_calculator = ProfitCalculator()
        self.validator = ProfitTargetValidator()

        # Validar configuracion especifica (sin validar account_data en init)
        is_valid, errors = self.validator.validate_profit_target_configuration(config, skip_runtime_fields=True)
        if not is_valid:
            raise ValueError(f"Configuracion invalida: {errors}")

        # Parsear configuracion usando parser especifico
        parsed_config = self.config_parser.parse_profit_target_config(config)

        # ESTADO ESPECIFICO DEL PROFIT TARGET
        self.state = ProfitTargetState()

        # Configuracion especifica de Profit Target
        self.state.target_equity = parsed_config['target_equity']
        self.state.action_type = parsed_config['action']
        self.state.initial_equity = parsed_config['initial_equity']
        self.state.warning_threshold = parsed_config['warning_threshold']
        self.state.continuous_protection = parsed_config['continuous_protection']
        self.state.permanent_disable = parsed_config['permanent_disable']
        self.state.auto_close_new_trades = parsed_config['auto_close_new_trades']

        # Calcular ganancia objetivo
        if self.state.initial_equity:
            self.state.target_profit = self.state.target_equity - self.state.initial_equity

        # Configuracion de acciones (reutilizada de BaseFilter)
        self.close_positions = parsed_config.get('close_positions', True)
        self.close_orders = parsed_config.get('close_orders', True)
        self.disable_trading = parsed_config.get('disable_trading', True)

        self.logger.info(f"[PROFIT TARGET HIBRIDO] Inicializado - Target: ${self.state.target_equity:,.2f}, Base: BaseFilter, Componentes: Reutilizados")

    def get_display_status(self) -> str:
        """
        Obtener estado de display FIJO para Profit Target.

        CRITICO: Una vez triggered, SIEMPRE mostrar OBJETIVO ALCANZADO.
        CORREGIDO: No verificar is_near_target que causa oscilacion.
        """
        if self.is_triggered:
            # ESTADO FIJO - NUNCA cambiar una vez activado
            return "OBJETIVO ALCANZADO"
        elif hasattr(self, 'state') and getattr(self.state, 'is_near_target', False):
            # Solo mostrar WARNING si NO esta en proteccion
            return "WARNING"
        else:
            return "OK"

    def is_in_protection_mode(self) -> bool:
        """Verificar si esta en modo proteccion infinita."""
        return self.is_triggered

    def get_action_type(self) -> str:
        """
        Obtener tipo de accion del filtro.

        Returns:
            str: Tipo de accion ('alert', 'pause', 'stop')
        """
        return self.state.action_type

    def reset(self) -> bool:
        """
        OVERRIDE: Profit Target NO permite reset - PROTECCION INFINITA PERMANENTE.

        Una vez que se alcanza el objetivo de ganancia, la proteccion es permanente
        para asegurar que las ganancias no se pierdan.

        Returns:
            False - Profit Target nunca se resetea
        """
        self.logger.warning(f"[PROFIT TARGET] INTENTO DE RESET BLOQUEADO - Proteccion INFINITA permanece activa")
        self.logger.warning(f"[PROFIT TARGET] Una vez activado, el filtro Profit Target NUNCA se resetea")
        return False

    def deactivate(self) -> bool:
        """
        OVERRIDE: Profit Target permite desactivacion pero mantiene proteccion infinita.
        """
        was_active = self.is_active
        result = super().deactivate()

        if was_active and self.is_triggered:
            self.logger.warning(f"[PROFIT TARGET] {self.name} desactivado - Proteccion permanece activa (sin reset)")

        return result

    def process(self, account_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        OVERRIDE: Procesamiento especial para Profit Target con PROTECCION INFINITA.

        CRITICO: Una vez triggered (is_triggered=True), SIEMPRE ejecuta acciones
        cuando detecta operaciones, SIN IMPORTAR el equity actual.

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
                # Solo procesar si esta activo
                if not self.is_active:
                    return result

                # Verificar condicion
                check_result = self.check_condition(account_data)
                result['check_result'] = check_result
                self.last_check = datetime.now()

                # PROTECCION INFINITA: Una vez triggered, siempre activo
                if (self.is_triggered and check_result == FilterResult.TRIGGER):
                    # Ejecutar accion de proteccion
                    action_result = self.execute_action(account_data)
                    self.trigger_count += 1

                    # Callback si existe
                    if self.on_trigger_callback:
                        try:
                            self.on_trigger_callback(self, account_data, action_result)
                        except Exception as e:
                            self.logger.error(f"Callback error: {str(e)}")

                    result['action_executed'] = True
                    result['action_result'] = action_result

                # PRIMERA ACTIVACION: Iniciar proteccion infinita
                elif check_result == FilterResult.TRIGGER and not self.is_triggered:
                    action_result = self.execute_action(account_data)

                    self.is_triggered = True
                    self.trigger_time = datetime.now()
                    self.trigger_count += 1

                    # Callback si existe
                    if self.on_trigger_callback:
                        try:
                            self.on_trigger_callback(self, account_data, action_result)
                        except Exception as e:
                            self.logger.error(f"Callback error: {str(e)}")

                    result['action_executed'] = True
                    result['action_result'] = action_result

                    self.logger.warning(f"[PROFIT TARGET] {self.name} - OBJETIVO ALCANZADO - Proteccion infinita activada")

                elif check_result == FilterResult.WARNING:
                    self.logger.info(f"Filtro '{self.name}' - WARNING: Proximo a alcanzar objetivo")

            except Exception as e:
                result['error'] = str(e)
                result['check_result'] = FilterResult.ERROR
                self.logger.error(f"Error procesando filtro '{self.name}': {str(e)}")

            return result

    def check_condition(self, account_data: Dict[str, Any]) -> FilterResult:
        """
        Verificar condicion del filtro con PROTECCION INFINITA.

        Una vez activado (is_triggered=True), NUNCA sale del modo proteccion.

        LOGICA INVERSA A MAXDRAWDOWN:
        - MaxDrawdown: equity < target -> TRIGGER (proteger perdidas)
        - ProfitTarget: equity >= target -> TRIGGER (asegurar ganancias)
        """
        try:
            # PROTECCION INFINITA: Una vez activado, siempre en modo proteccion
            if self.is_triggered:
                return self._check_protection_mode(account_data)

            # MODO NORMAL: Solo antes de la primera activacion
            current_equity = float(account_data.get('equity', 0))

            # Detectar initial_equity automaticamente si no existe
            if self.state.initial_equity is None:
                self.state.initial_equity = current_equity
                self.state.target_profit = self.state.target_equity - self.state.initial_equity
                self.logger.info(f"[PROFIT TARGET] Initial equity detectado: ${self.state.initial_equity:,.2f}")
                self.logger.info(f"[PROFIT TARGET] Ganancia objetivo: ${self.state.target_profit:,.2f}")

            # Actualizar equity actual
            self.state.current_equity = current_equity

            # Calcular metricas de ganancia usando el calculator
            profit_metrics = self.profit_calculator.calculate_profit_metrics(
                current_equity=current_equity,
                initial_equity=self.state.initial_equity,
                target_equity=self.state.target_equity
            )

            # Actualizar metricas en el estado (SOLO si NO esta triggered)
            if not self.is_triggered:
                self.state.current_profit = profit_metrics['current_profit']
                self.state.distance_to_target = profit_metrics['distance_to_target']
                self.state.progress_percentage = profit_metrics['progress_percentage']
                self.state.is_above_target = profit_metrics['is_above_target']
                self.state.is_near_target = profit_metrics['is_near_target']

            # VERIFICACION PRINCIPAL: equity >= target_equity (LOGICA INVERSA)
            if current_equity >= self.state.target_equity:
                self.logger.warning(
                    f"[PROFIT TARGET] OBJETIVO ALCANZADO! "
                    f"Equity: ${current_equity:,.2f} >= Target: ${self.state.target_equity:,.2f}"
                )
                return FilterResult.TRIGGER

            # VERIFICACION WARNING: Proximo a alcanzar objetivo (95% del progreso)
            warning_threshold_percentage = self.state.warning_threshold * 100
            if self.state.progress_percentage >= warning_threshold_percentage:
                self.logger.info(
                    f"[PROFIT TARGET] WARNING: Progreso {self.state.progress_percentage:.1f}% "
                    f"(Umbral: {warning_threshold_percentage:.0f}%)"
                )
                return FilterResult.WARNING

            # Condicion no cumplida
            return FilterResult.NO_ACTION

        except Exception as e:
            self.logger.error(f"Error verificando condicion: {str(e)}")
            return FilterResult.ERROR

    def _check_protection_mode(self, account_data: Dict[str, Any]) -> FilterResult:
        """
        Verificar proteccion infinita activa.

        CRITICO: Una vez en modo proteccion, SIEMPRE retorna TRIGGER si detecta operaciones.
        NO recalcula metricas (estado FIJO).

        Args:
            account_data: Datos de la cuenta

        Returns:
            FilterResult.TRIGGER si hay operaciones a cerrar, NO_ACTION si no
        """
        try:
            # Actualizar equity actual (solo para informacion)
            current_equity = float(account_data.get('equity', 0))
            self.state.current_equity = current_equity

            # NO RECALCULAR METRICAS - Estado fijo
            # self.state.is_above_target permanece True (fijo)

            # Verificar si hay operaciones abiertas
            positions_count = account_data.get('positions_count', 0)
            orders_count = account_data.get('pending_orders_count', 0)  # CORREGIDO: usar pending_orders_count
            total_operations = positions_count + orders_count

            if total_operations > 0:
                self.logger.warning(
                    f"[PROFIT TARGET] PROTECCION INFINITA ACTIVA - "
                    f"Detectadas {positions_count} posiciones y {orders_count} ordenes - "
                    f"Cerrando inmediatamente"
                )
                return FilterResult.TRIGGER

            # Sin operaciones, proteccion continua activa pero sin accion
            return FilterResult.NO_ACTION

        except Exception as e:
            self.logger.error(f"Error en modo proteccion: {str(e)}")
            return FilterResult.ERROR

    def execute_action(self, account_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Ejecutar accion de proteccion (cierre de operaciones).

        USA BaseFilter.close_positions_and_orders() - Mismo metodo que MaxDrawdownProtectionFilter.

        Args:
            account_data: Datos de la cuenta

        Returns:
            Dict con resultado de la accion
        """
        result = {
            'action_type': self.state.action_type,
            'timestamp': datetime.now().isoformat(),
            'positions_closed': 0,
            'orders_closed': 0,
            'success': False,
            'error': None
        }

        try:
            # Cerrar operaciones usando metodo de BaseFilter (IGUAL que MaxDrawdown)
            close_result = self.close_positions_and_orders(account_data)

            result['positions_closed'] = close_result.get('positions_closed', 0)
            result['orders_closed'] = close_result.get('orders_closed', 0)
            result['success'] = close_result.get('success', False)

            if result['success']:
                self.logger.info(
                    f"[PROFIT TARGET] Accion ejecutada - "
                    f"Posiciones cerradas: {result['positions_closed']}, "
                    f"Ordenes cerradas: {result['orders_closed']}"
                )
            else:
                result['error'] = close_result.get('error', 'Error desconocido')

        except Exception as e:
            result['error'] = str(e)
            self.logger.error(f"Error ejecutando accion: {str(e)}")

        return result

    def get_detailed_metrics(self) -> Dict[str, Any]:
        """
        Obtener metricas detalladas del filtro.

        Returns:
            Dict con metricas completas
        """
        return {
            'filter_name': self.name,
            'filter_type': 'profit_target',
            'is_active': self.is_active,
            'is_triggered': self.is_triggered,
            'display_status': self.get_display_status(),
            'target_equity': self.state.target_equity,
            'initial_equity': self.state.initial_equity,
            'current_equity': self.state.current_equity,
            'target_profit': self.state.target_profit,
            'current_profit': self.state.current_profit,
            'progress_percentage': self.state.progress_percentage,
            'distance_to_target': self.state.distance_to_target,
            'is_above_target': self.state.is_above_target,
            'is_near_target': self.state.is_near_target,
            'warning_threshold': self.state.warning_threshold,
            'continuous_protection': self.state.continuous_protection,
            'trigger_time': self.trigger_time.isoformat() if self.trigger_time else None,
            'trigger_count': self.trigger_count,
            'last_check': self.last_check.isoformat() if self.last_check else None
        }

    def get_detailed_display(self, account_data: Dict[str, Any] = None) -> str:
        """
        Display detallado COMPACTO usando CompactDashboardFormatter.
        NUEVO: Dashboard simple, breve y limpio (12-15 lineas vs 120+ anteriores).

        Args:
            account_data: Datos actuales de la cuenta (opcional)

        Returns:
            String formateado para display compacto
        """
        # Preparar datos para el dashboard compacto
        current_equity = float(account_data.get('equity', self.state.current_equity)) if account_data else self.state.current_equity

        # Actualizar equity actual si hay datos nuevos
        if account_data and current_equity != self.state.current_equity:
            self.state.current_equity = current_equity
            # Recalcular ganancia actual
            if self.state.initial_equity:
                self.state.current_profit = current_equity - self.state.initial_equity

        # Determinar estado
        if self.is_triggered:
            status = "OBJETIVO ALCANZADO"
        elif self.state.is_near_target:
            status = "WARNING"
        else:
            status = "OK"

        # Calcular progreso y valores
        progress = min(100, self.state.progress_percentage)
        remaining = max(0, self.state.target_profit - self.state.current_profit)

        # Configurar dashboard
        config = {
            'filter_name': 'PROFIT TARGET',
            'status': status,
            'values': {
                'Inicial': self.state.initial_equity or 0,
                'Actual': current_equity,
                'Objetivo': self.state.target_equity,
                'Ganancia': self.state.current_profit
            },
            'progress': {
                'percentage': progress,
                'label': 'PROGRESO HACIA OBJETIVO',
                'remaining': remaining if not self.is_triggered else abs(self.state.current_profit - self.state.target_profit),
                'remaining_label': 'Faltante' if not self.is_triggered else 'Exceso'
            },
            'config_info': {
                'action': self.state.action_type.capitalize(),
                'close': 'SI',
                'reset': 'NUNCA'
            }
        }

        # Agregar alerta si hay proteccion o warning
        if self.is_triggered:
            config['alert'] = 'PROTECCION INFINITA ACTIVA - Objetivo alcanzado'
        elif self.state.is_near_target:
            config['alert'] = 'Proximo a alcanzar el objetivo de ganancia'

        return CompactDashboardFormatter.create_compact_display(config)

    def get_state_for_persistence(self) -> Dict[str, Any]:
        """
        Obtener estado para persistencia.

        Returns:
            Dict con estado completo para guardar
        """
        base_state = {
            'name': self.name,
            'is_active': self.is_active,
            'is_triggered': self.is_triggered,
            'trigger_time': self.trigger_time.isoformat() if self.trigger_time else None,
            'trigger_count': self.trigger_count,
            'last_check': self.last_check.isoformat() if self.last_check else None
        }

        # Agregar estado especifico
        base_state.update(self.state.to_dict())

        return base_state

    def restore_state_from_persistence(self, state_data: Dict[str, Any]) -> bool:
        """
        Restaurar estado desde persistencia.

        Args:
            state_data: Datos de estado guardados

        Returns:
            bool: True si se restauro correctamente
        """
        try:
            # Restaurar estado base
            self.is_active = state_data.get('is_active', False)
            self.is_triggered = state_data.get('is_triggered', False)
            self.trigger_count = state_data.get('trigger_count', 0)

            if state_data.get('trigger_time'):
                self.trigger_time = datetime.fromisoformat(state_data['trigger_time'])

            if state_data.get('last_check'):
                self.last_check = datetime.fromisoformat(state_data['last_check'])

            # Restaurar estado especifico
            self.state = ProfitTargetState.from_dict(state_data)

            self.logger.info(f"[PROFIT TARGET] Estado restaurado - Triggered: {self.is_triggered}")
            return True

        except Exception as e:
            self.logger.error(f"Error restaurando estado: {str(e)}")
            return False