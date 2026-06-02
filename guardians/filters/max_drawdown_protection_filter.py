#!/usr/bin/env python3
"""
MAX DRAWDOWN PROTECTION FILTER - Protección INFINITA contra drawdown
====================================================================

CARACTERÍSTICAS CRÍTICAS:
- PROTECCIÓN INFINITA: Una vez activado, NUNCA se resetea (diferencia clave vs MaxLoss)
- NO RESET: Bloqueado método reset() - protección permanente
- CIERRE INMEDIATO: Cualquier nueva operación se cierra al instante
- PRECIO IRRELEVANTE: Sigue activo aunque el precio se recupere

FUNCIONALIDAD:
- Activa cuando equity < target_equity (ej: $91,000)
- Protección continua infinita (sin reset jamás)
- Cierre automático inmediato de nuevas operaciones
- Monitoreo 24/7 con respuesta instantánea
- Anti-reset: Bloquea cualquier intento de reset

ARQUITECTURA:
- BaseFilter estable con componentes reutilizados de MaxLoss
- Lógica específica infinita basada en is_triggered (no trading_protection.protection_active)
- Compatibilidad total con Guardian Engine y sistema modular

DIFERENCIAS vs MaxLoss:
- MaxLoss: Reset diario automático ✅
- MaxDrawdown: NO reset NUNCA ❌ (PROTECCIÓN INFINITA)

Autor: AUTRADE Development Team
Versión: 2.1.0 (Protección Infinita Corregida)
"""

import time
from datetime import datetime
from typing import Dict, Any, Optional

from .base_filter import BaseFilter, FilterResult, FilterAction
from .utils.config_parsers import MaxDrawdownConfigParser
from .utils.metric_calculators import DrawdownCalculator
from .utils.filter_validators import MaxDrawdownValidator
from .components import (
    TradingProtection,
    CompactDashboardFormatter
)
# from ..core.unified_state_manager import StatePersistence
from .components.state_persistence import StatePersistence


class MaxDrawdownState:
    """Estado específico del filtro MaxDrawdown Protection - Optimizado."""

    def __init__(self):
        self.target_equity: float = 0.0                    # Equity mínimo objetivo
        self.initial_equity: Optional[float] = None        # Equity inicial (referencia)
        self.current_equity: float = 0.0                   # Equity actual
        self.warning_threshold: float = 0.95               # Umbral de warning (95% del target)
        self.continuous_protection: bool = True            # Protección continua habilitada
        self.permanent_disable: bool = True                # Desactivación permanente del trading
        self.auto_close_new_trades: bool = True            # Cerrar automáticamente nuevas operaciones
        self.action_type: str = "stop"                     # Tipo de acción (alert/pause/stop)

        # Métricas calculadas - actualizadas dinámicamente
        self.distance_to_target: float = 0.0               # Distancia al target
        self.safety_margin: float = 0.0                    # Margen de seguridad
        self.is_below_target: bool = False                 # Si está por debajo del target
        self.is_near_warning: bool = False                 # Si está cerca del warning

    def to_dict(self) -> Dict[str, Any]:
        """Convertir estado a diccionario para persistencia."""
        return {
            'target_equity': self.target_equity,
            'initial_equity': self.initial_equity,
            'current_equity': self.current_equity,
            'warning_threshold': self.warning_threshold,
            'continuous_protection': self.continuous_protection,
            'permanent_disable': self.permanent_disable,
            'auto_close_new_trades': self.auto_close_new_trades,
            'action_type': self.action_type,
            'distance_to_target': self.distance_to_target,
            'safety_margin': self.safety_margin,
            'is_below_target': self.is_below_target,
            'is_near_warning': self.is_near_warning
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'MaxDrawdownState':
        """Crear estado desde diccionario."""
        state = cls()
        state.target_equity = data.get('target_equity', 0.0)
        state.initial_equity = data.get('initial_equity')
        state.current_equity = data.get('current_equity', 0.0)
        state.warning_threshold = data.get('warning_threshold', 0.95)
        state.continuous_protection = data.get('continuous_protection', True)
        state.permanent_disable = data.get('permanent_disable', True)
        state.auto_close_new_trades = data.get('auto_close_new_trades', True)
        state.action_type = data.get('action_type', 'stop')
        state.distance_to_target = data.get('distance_to_target', 0.0)
        state.safety_margin = data.get('safety_margin', 0.0)
        state.is_below_target = data.get('is_below_target', False)
        state.is_near_warning = data.get('is_near_warning', False)
        return state


class MaxDrawdownProtectionFilter(BaseFilter):
    """
    Filtro MaxDrawdown Protection híbrido: BaseFilter estable + Componentes reutilizados.

    ARQUITECTURA:
    - Hereda BaseFilter (probado y funcional)
    - REUTILIZA TradingProtection de MaxLoss (protección común)
    - REUTILIZA CompactDashboardFormatter unificado (display común compacto)
    - REUTILIZA StatePersistence de MaxLoss (persistencia común)
    - USA DrawdownCalculator específico para cálculos
    - NO necesita TimeManager (no tiene reset diario)
    """

    def __init__(self, name: str, config: Dict[str, Any]):
        """
        Inicializar filtro híbrido MaxDrawdown con máxima reutilización.

        Args:
            name: Nombre del filtro
            config: Configuración del filtro
        """
        # Inicializar BaseFilter (base estable y probada)
        super().__init__(name, config)

        # 🔧 COMPONENTES REUTILIZADOS DE MAXLOSS
        self.trading_protection = TradingProtection()     # ✅ REUTILIZADO 100%
        # Dashboard formatter unificado desde FASE 2.1
        # (No se instancia, se usa como clase estática)
        self.state_persistence = StatePersistence()       # ✅ REUTILIZADO 100%

        # 🔧 COMPONENTES ESPECÍFICOS DE MAXDRAWDOWN
        self.config_parser = MaxDrawdownConfigParser()
        self.drawdown_calculator = DrawdownCalculator()
        self.validator = MaxDrawdownValidator()

        # Validar configuración específica
        is_valid, errors = self.validator.validate_drawdown_configuration(config)
        if not is_valid:
            raise ValueError(f"Configuración inválida: {errors}")

        # Parsear configuración usando parser específico
        parsed_config = self.config_parser.parse_drawdown_config(config)

        # 📊 ESTADO ESPECÍFICO DEL MAXDRAWDOWN
        self.state = MaxDrawdownState()

        # Configuración específica de MaxDrawdown
        self.state.target_equity = parsed_config['target_equity']
        self.state.action_type = parsed_config['action']
        self.state.initial_equity = parsed_config['initial_equity']
        self.state.warning_threshold = parsed_config['warning_threshold']
        self.state.continuous_protection = parsed_config['continuous_protection']
        self.state.permanent_disable = parsed_config['permanent_disable']
        self.state.auto_close_new_trades = parsed_config['auto_close_new_trades']

        # Configuración de acciones (reutilizada de BaseFilter)
        self.close_positions = parsed_config.get('close_positions', True)
        self.close_orders = parsed_config.get('close_orders', True)
        self.disable_trading = parsed_config.get('disable_trading', True)

        self.logger.info(f"[MAX DRAWDOWN HÍBRIDO] Inicializado - Target: ${self.state.target_equity:,.2f}, Base: BaseFilter, Componentes: Reutilizados")

    def get_display_status(self) -> str:
        """
        Obtener estado de display FIJO para MaxDrawdown.

        CRÍTICO: Una vez triggered, SIEMPRE mostrar PROTECCIÓN INFINITA.
        CORREGIDO: No verificar is_near_warning que causa oscilación.
        """
        if self.is_triggered:
            # ESTADO FIJO - NUNCA cambiar una vez activado
            return "PROTECCIÓN INFINITA"
        elif hasattr(self, 'state') and getattr(self.state, 'is_near_warning', False):
            # Solo mostrar WARNING si NO está en protección
            return "WARNING"
        else:
            return "OK"

    def is_in_protection_mode(self) -> bool:
        """Verificar si está en modo protección infinita."""
        return self.is_triggered

    def reset(self) -> bool:
        """
        OVERRIDE: MaxDrawdown NO permite reset - PROTECCIÓN INFINITA PERMANENTE.

        Basado en backup original que indica:
        "MaxDrawdown NO permite reset (protección permanente)"

        Returns:
            False - MaxDrawdown nunca se resetea
        """
        self.logger.warning(f"[MAX DRAWDOWN] INTENTO DE RESET BLOQUEADO - Protección INFINITA permanece activa")
        self.logger.warning(f"[MAX DRAWDOWN] Una vez activado, el filtro MaxDrawdown NUNCA se resetea")
        return False

    def deactivate(self) -> bool:
        """
        OVERRIDE: MaxDrawdown permite desactivación pero mantiene protección infinita.
        """
        was_active = self.is_active
        result = super().deactivate()

        if was_active and self.is_triggered:
            self.logger.warning(f"[MAX DRAWDOWN] {self.name} desactivado - Protección permanece activa (sin reset)")

        return result

    def process(self, account_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        OVERRIDE: Procesamiento especial para MaxDrawdown con PROTECCIÓN INFINITA.

        CRÍTICO: Una vez triggered (is_triggered=True), SIEMPRE ejecuta acciones
        cuando detecta operaciones, SIN IMPORTAR el precio actual.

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

                # PROTECCIÓN INFINITA: Una vez triggered, siempre activo
                if (self.is_triggered and check_result == FilterResult.TRIGGER):
                    # Ejecutar acción de protección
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

                # PRIMERA ACTIVACIÓN: Iniciar protección infinita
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

                    self.logger.warning(f"[DRAWDOWN] {self.name} - PROTECCIÓN INFINITA ACTIVADA")

                elif check_result == FilterResult.WARNING:
                    self.logger.info(f"Filtro '{self.name}' - WARNING: Condición próxima")

            except Exception as e:
                result['error'] = str(e)
                result['check_result'] = FilterResult.ERROR
                self.logger.error(f"Error procesando filtro '{self.name}': {str(e)}")

            return result

    def check_condition(self, account_data: Dict[str, Any]) -> FilterResult:
        """
        Verificar condición del filtro con PROTECCIÓN INFINITA.

        Una vez activado (is_triggered=True), NUNCA sale del modo protección.
        """
        try:
            # PROTECCIÓN INFINITA: Una vez activado, siempre en modo protección
            if self.is_triggered:
                return self._check_protection_mode(account_data)

            # MODO NORMAL: Solo antes de la primera activación
            current_equity = float(account_data.get('equity', 0))
            self.state.current_equity = current_equity

            return self._check_normal_mode(account_data, current_equity)

        except Exception as e:
            self.logger.error(f"Error verificando condición: {str(e)}")
            return FilterResult.ERROR

    def _check_protection_mode(self, account_data: Dict[str, Any]) -> FilterResult:
        """
        Modo protección INFINITA: Estado consistente de protección permanente.

        SIMPLE Y EFECTIVO:
        - SIEMPRE en modo protección cuando is_triggered=True
        - Cierre automático cuando hay operaciones
        - Estado visual consistente: PROTECCIÓN INFINITA
        """
        positions_count = account_data.get('positions_count', 0)
        orders_count = account_data.get('pending_orders_count', 0)

        # PROTECCIÓN INFINITA ACTIVA - Estado consistente
        self._protection_status = "INFINITE_PROTECTION_ACTIVE"

        # Si hay operaciones → cerrar inmediatamente
        if positions_count > 0 or orders_count > 0:
            try:
                close_result = self.close_positions_and_orders(account_data)
                positions_closed = close_result.get('positions_closed', 0)
                orders_cancelled = close_result.get('orders_cancelled', 0)

                # Incrementar contador de acciones
                self.trading_protection.actions_count += 1
                self.trading_protection.last_action_time = datetime.now()

                # Log simple solo cuando efectivamente se cierra algo
                if positions_closed > 0 or orders_cancelled > 0:
                    self.logger.warning(f"[DRAWDOWN] Cerrado: {positions_closed}P/{orders_cancelled}O")

            except Exception as e:
                self.logger.error(f"[DRAWDOWN] Error: {str(e)}")

        # SIEMPRE devolver estado consistente de protección infinita
        return FilterResult.TRIGGER

    def _check_normal_mode(self, account_data: Dict[str, Any], current_equity: float) -> FilterResult:
        """Lógica normal de verificación antes de activarse - Específica para drawdown."""

        # 🔢 USAR DRAWDOWN CALCULATOR PARA MÉTRICAS COMPLETAS
        drawdown_metrics = self.drawdown_calculator.calculate_drawdown_metrics(
            current_equity,
            self.state.target_equity,
            self.state.initial_equity,
            self.state.warning_threshold
        )

        # Calcular también métricas de distancia
        distance_metrics = self.drawdown_calculator.calculate_target_distance(
            current_equity,
            self.state.target_equity
        )

        # CRÍTICO: Solo actualizar estado si NO está en modo protección
        # Esto evita la oscilación entre WARNING y PROTECCIÓN
        if not self.is_triggered:
            self.state.distance_to_target = distance_metrics['distance_to_target']
            self.state.safety_margin = distance_metrics['safety_margin']
            self.state.is_below_target = drawdown_metrics['is_below_target']
            self.state.is_near_warning = drawdown_metrics['is_near_warning']

        # Si está en modo protección, mantener estado fijo
        if self.is_triggered:
            # Estado fijo para protección infinita - no oscilar
            self.state.is_below_target = True  # Mantener como activado
            self.state.is_near_warning = False  # No warning, sino protección total
            return FilterResult.NO_ACTION  # Ya en protección, no trigger adicional

        # Evaluar condiciones específicas de MaxDrawdown (solo si NO está triggered)
        if self.state.is_below_target:
            self.logger.critical(f"LIMITE DRAWDOWN ALCANZADO: Equity ${current_equity:,.2f} < Target ${self.state.target_equity:,.2f}")
            self.logger.critical(f"Proteccion INFINITA activada - Trading sera deshabilitado permanentemente")
            return FilterResult.TRIGGER

        if self.state.is_near_warning:
            warning_level = drawdown_metrics.get('warning_level', 0)
            self.logger.warning(f"WARNING DRAWDOWN: Equity ${current_equity:,.2f} < Warning ${warning_level:,.2f}")
            return FilterResult.WARNING

        return FilterResult.NO_ACTION

    def execute_action(self, account_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Ejecutar acción - EXACTAMENTE IGUAL AL MAXLOSS - 100% REUTILIZADO.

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
            # 1. ACTIVAR PROTECCIÓN (solo log la primera vez)
            if not self.trading_protection.protection_active:
                protection_result = self.trading_protection.activate_protection()
                result['protection_activated'] = protection_result.get('protection_activated', False)
                self.logger.critical(f"[DRAWDOWN] PROTECCIÓN INFINITA ACTIVADA - Target: ${self.state.target_equity:,.0f}")
            else:
                result['protection_activated'] = True

            # 2. CERRAR OPERACIONES (log solo si hay algo que cerrar)
            if self.close_positions or self.close_orders:
                close_result = self.close_positions_and_orders(account_data)
                result['positions_closed'] = close_result.get('positions_closed', 0)
                result['orders_cancelled'] = close_result.get('orders_cancelled', 0)
                result['errors'].extend(close_result.get('errors', []))

                # Solo log si efectivamente cerró algo
                if result['positions_closed'] > 0 or result['orders_cancelled'] > 0:
                    self.logger.critical(f"[DRAWDOWN] CERRADO: {result['positions_closed']}P/{result['orders_cancelled']}O")

            # 3. DESACTIVAR TRADING (solo log la primera vez)
            if self.disable_trading and not self.trading_protection.trading_disabled:
                if self.trading_protection.disable_trading():
                    result['trading_disabled'] = True
                    self.logger.critical("[DRAWDOWN] Trading desactivado PERMANENTEMENTE")
                else:
                    result['errors'].append("No se pudo desactivar el trading")
            else:
                result['trading_disabled'] = self.trading_protection.trading_disabled

            result['action_executed'] = True

            # Log de errores solo si existen
            if result['errors']:
                # Solo log errores no conocidos (filtrar MT5 missing)
                relevant_errors = [e for e in result['errors'] if 'No MT5Connector' not in str(e)]
                if relevant_errors:
                    self.logger.error(f"[DRAWDOWN] Errores: {relevant_errors}")

            return result

        except Exception as e:
            error_msg = f"Error ejecutando acción MaxDrawdown: {str(e)}"
            self.logger.critical(f"[GUARDIAN] {error_msg}")
            result['errors'].append(error_msg)
            result['action_executed'] = False
            return result

    def get_protection_status_display(self) -> str:
        """
        Obtener estado de protección FIJO para display SIN modificar estado interno.

        CRÍTICO: Una vez triggered, SIEMPRE devuelve "PROTECCIÓN INFINITA".
        CORREGIDO: No verificar estados dinámicos que causan oscilación.

        Returns:
            str: Estado fijo de protección
        """
        if self.is_triggered:
            # ESTADO COMPLETAMENTE FIJO - NUNCA cambiar
            return "PROTECCIÓN INFINITA ACTIVA"
        else:
            # Verificar estado solo si NO está en protección
            # Usar getattr para evitar errores si no existen los atributos
            if getattr(self.state, 'is_near_warning', False):
                return "WARNING - Cerca del límite"
            elif getattr(self.state, 'is_below_target', False):
                return "LIMITE ALCANZADO - Activando protección"
            else:
                return "MONITOREO NORMAL"

    def get_action_type(self) -> FilterAction:
        """Tipo de acción específico de MaxDrawdown."""
        action_mapping = {
            'alert': FilterAction.ALERT_ONLY,
            'pause': FilterAction.PAUSE_ACCOUNT,
            'stop': FilterAction.STOP_ACCOUNT
        }
        return action_mapping.get(self.state.action_type, FilterAction.STOP_ACCOUNT)

    def get_detailed_display(self, account_data: Dict[str, Any] = None) -> str:
        """
        Display detallado COMPACTO usando CompactDashboardFormatter unificado.
        Dashboard simple, breve y limpio (12-15 lineas vs 60+ anteriores).

        Args:
            account_data: Datos actuales de la cuenta (opcional)

        Returns:
            String formateado para display compacto
        """
        # Preparar datos para el dashboard compacto
        current_equity = float(account_data.get('equity', self.state.current_equity)) if account_data else self.state.current_equity

        # Calcular metricas usando Drawdown Calculator
        drawdown_metrics = self.drawdown_calculator.calculate_drawdown_metrics(
            current_equity,
            self.state.target_equity,
            self.state.initial_equity,
            self.state.warning_threshold
        )

        # Determinar estado
        if self.is_triggered:
            status = "PROTECCION INFINITA"
        elif drawdown_metrics.get('is_near_warning', False):
            status = "WARNING"
        else:
            status = "OK"

        # Calcular progreso hacia limite (inverso: 0% = lejos, 100% = en limite)
        distance = self.state.distance_to_target
        if self.state.initial_equity and self.state.initial_equity > self.state.target_equity:
            max_distance = self.state.initial_equity - self.state.target_equity
            progress_percentage = max(0, 100 - (distance / max_distance * 100)) if max_distance > 0 else 0
        else:
            progress_percentage = 100 if distance <= 0 else 0

        # Configurar dashboard
        config = {
            'filter_name': 'MAX DRAWDOWN',
            'status': status,
            'values': {
                'Actual': current_equity,
                'Target': self.state.target_equity,
                'Inicial': self.state.initial_equity or 0,
                'Margen': abs(self.state.safety_margin)
            },
            'progress': {
                'percentage': min(100, progress_percentage),
                'label': 'DISTANCIA AL LIMITE',
                'remaining': max(0, distance),
                'remaining_label': 'Falta' if distance > 0 else 'Exceso'
            },
            'config_info': {
                'action': 'Stop',
                'close': 'SI',
                'reset': 'NUNCA'
            }
        }

        # Agregar alerta si hay proteccion o warning
        if self.is_triggered:
            config['alert'] = 'PROTECCION INFINITA ACTIVA - Limite alcanzado'
        elif drawdown_metrics.get('is_near_warning', False):
            config['alert'] = 'Proximo a limite de drawdown'

        return CompactDashboardFormatter.create_compact_display(config)

    def get_drawdown_metrics(self) -> Dict[str, Any]:
        """Métricas específicas de MaxDrawdown para display."""
        # Métricas específicas de MaxDrawdown
        drawdown_metrics = {
            'target_equity': self.state.target_equity,
            'current_equity': self.state.current_equity,
            'distance_to_target': self.state.distance_to_target,
            'safety_margin': self.state.safety_margin,
            'is_below_target': self.state.is_below_target,
            'is_near_warning': self.state.is_near_warning,
            'warning_threshold': self.state.warning_threshold,
            'continuous_protection': self.state.continuous_protection,
            'permanent_disable': self.state.permanent_disable,
            'auto_close_new_trades': self.state.auto_close_new_trades
        }

        if self.state.initial_equity:
            additional_metrics = self.drawdown_calculator.calculate_protection_metrics(
                self.state.current_equity,
                self.state.target_equity,
                self.state.initial_equity
            )
            drawdown_metrics.update({
                'initial_equity': self.state.initial_equity,
                'equity_change': additional_metrics.get('equity_change', 0),
                'equity_change_pct': additional_metrics.get('equity_change_pct', 0),
                'total_drawdown': additional_metrics.get('total_drawdown', 0),
                'total_drawdown_pct': additional_metrics.get('total_drawdown_pct', 0),
                'protected_amount': additional_metrics.get('protected_amount', 0)
            })

        # 🔧 AGREGAR MÉTRICAS DE TRADING PROTECTION (REUTILIZADO)
        trading_metrics = self.trading_protection.get_protection_status()
        drawdown_metrics.update(trading_metrics)

        return drawdown_metrics

    def get_status(self) -> Dict[str, Any]:
        """Estado completo del filtro - BaseFilter + específico MaxDrawdown."""
        # Estado base de BaseFilter
        base_status = {
            'name': self.name,
            'type': 'MaxDrawdownProtection',
            'is_active': self.is_active,
            'is_triggered': self.is_triggered,
            'trigger_count': self.trigger_count,
            'last_check': self.last_check.isoformat() if self.last_check else None,
            'trigger_time': self.trigger_time.isoformat() if self.trigger_time else None
        }

        # Estado específico de MaxDrawdown
        drawdown_status = {
            'filter_type': 'MaxDrawdownProtection',
            'target_equity': self.state.target_equity,
            'current_equity': self.state.current_equity,
            'initial_equity': self.state.initial_equity,
            'warning_threshold': self.state.warning_threshold,
            'continuous_protection': self.state.continuous_protection,
            'permanent_disable': self.state.permanent_disable,
            'auto_close_new_trades': self.state.auto_close_new_trades,
            'action_type': self.state.action_type,
            'distance_to_target': self.state.distance_to_target,
            'safety_margin': self.state.safety_margin,
            'is_below_target': self.state.is_below_target,
            'is_near_warning': self.state.is_near_warning
        }

        # 🔧 AGREGAR MÉTRICAS USANDO COMPONENTE REUTILIZADO
        drawdown_status.update(self.get_drawdown_metrics())

        return {**base_status, **drawdown_status}

    def activate(self):
        """Activar el filtro - Basado en BaseFilter."""
        self.is_active = True
        self.logger.info(f"[MAX DRAWDOWN] {self.name} activado - Target: ${self.state.target_equity:,.2f}")

    def deactivate(self):
        """
        Desactivar filtro - MaxDrawdown NO permite reset completo (protección permanente).

        Una vez que MaxDrawdown se activa, la protección es INFINITA y permanente.
        Solo se puede desactivar el filtro pero la protección sigue activa.
        """
        self.is_active = False
        self.logger.warning(f"[MAX DRAWDOWN] {self.name} desactivado - PROTECCIÓN PERMANECE ACTIVA (sin reset)")

        # NO resetear trading_protection - la protección es permanente
        # La protección de drawdown una vez activada debe ser infinita

    def save_state(self, filepath: str) -> bool:
        """Guardar estado usando StatePersistence - REUTILIZADO."""
        additional_state = {
            'drawdown_state': self.state.to_dict(),
            'trading_protection': self.trading_protection.to_dict()  # REUTILIZADO
        }

        return self.save_filter_state(filepath, additional_state)

    def load_state(self, filepath: str) -> bool:
        """Cargar estado usando StatePersistence - REUTILIZADO."""
        if self.load_filter_state(filepath):
            # Restaurar estado específico si existe
            loaded_state = self.state_persistence.load_filter_state(filepath, self.logger)
            if loaded_state and 'state' in loaded_state:
                state_data = loaded_state['state']

                if 'drawdown_state' in state_data:
                    self.state = MaxDrawdownState.from_dict(state_data['drawdown_state'])

                if 'trading_protection' in state_data:
                    self.trading_protection = TradingProtection.from_dict(state_data['trading_protection'])

            self.logger.info(f"[MAX DRAWDOWN] Estado cargado para {self.name}")
            return True

        return False

    def force_reset(self, account_data: Dict[str, Any] = None) -> bool:
        """
        MaxDrawdown NO permite reset - Protección permanente infinita.

        Una vez que se activa MaxDrawdown, la protección debe ser permanente.
        No se permite reset como MaxLoss porque es protección de capital crítica.

        Returns:
            bool: Siempre False (no se permite reset)
        """
        self.logger.error(f"[MAX DRAWDOWN] RESET NO PERMITIDO - {self.name} tiene protección INFINITA")
        self.logger.error(f"[MAX DRAWDOWN] Una vez activado, la protección de drawdown es PERMANENTE")
        return False

    def __str__(self) -> str:
        """Representación string del filtro híbrido."""
        status = "ACTIVO" if self.is_active else "INACTIVO"
        protection = " (PROTECTION-INFINITA)" if self.trading_protection.protection_active else ""
        drawdown_info = f" Target: ${self.state.target_equity:,.2f} | Margin: ${self.state.safety_margin:,.2f}"
        return f"{self.name} [DRAWDOWN-INFINITO] [{status}]{protection}{drawdown_info}"

# =============================================================================
# CORRECCIONES IMPLEMENTADAS (OCTUBRE 2025):
# =============================================================================
#
# PROBLEMA ORIGINAL:
# - MaxDrawdown se reseteaba cuando el precio volvía a subir
# - Usaba trading_protection.protection_active que podía ser reseteado por MaxLoss
# - Retraso de 2-3 ciclos para cerrar operaciones
#
# SOLUCIONES IMPLEMENTADAS:
# 1. PROTECCIÓN INFINITA: Usa self.is_triggered en lugar de trading_protection
# 2. ANTI-RESET: Override del método reset() que siempre retorna False
# 3. CIERRE INMEDIATO: Override del método process() para ejecución continua
# 4. MODO INFINITO: check_condition() usa patrón del backup original
#
# RESULTADO:
# - Una vez activado MaxDrawdown, NUNCA se resetea
# - Cierra operaciones inmediatamente en cada ciclo
# - Precio irrelevante - protección permanente
# - Compatible con arquitectura modular existente
# - Estado FIJO sin fluctuaciones entre protección/warning
# - Polling ultra-agresivo (1s) cuando hay operaciones
#
# PROBLEMAS ESPECÍFICOS CORREGIDOS:
# - Estado fluctuante entre "protección" y "warning" → FIJO en protección
# - Retraso de 15 segundos en cierre → Respuesta de 1 segundo
# - Reset cuando precio sube → BLOQUEADO completamente
# - Dependencia de trading_protection.protection_active → Usa is_triggered
# - Logging repetitivo y spam → Throttling y logs concisos
# - Valores incorrectos en alertas → Target_equity correcto
# =============================================================================