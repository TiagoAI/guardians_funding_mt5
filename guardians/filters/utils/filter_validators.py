#!/usr/bin/env python3
"""
FILTER VALIDATORS - Validaciones comunes para filtros
=====================================================

Utilidades para validaciones comunes de filtros,
extraídas del sistema MaxLossDaily.

Autor: AUTRADE Development Team
Versión: 2.1.0
"""

from datetime import time
from typing import Dict, Any, List, Tuple, Optional


class FilterValidator:
    """Validador base para filtros."""

    @staticmethod
    def validate_filter_name(name: str) -> Tuple[bool, Optional[str]]:
        """
        Validar nombre de filtro.

        Args:
            name: Nombre del filtro

        Returns:
            Tuple: (es_valido, mensaje_error)
        """
        if not name or not isinstance(name, str):
            return False, "El nombre del filtro es requerido y debe ser string"

        if len(name.strip()) < 3:
            return False, "El nombre del filtro debe tener al menos 3 caracteres"

        if len(name) > 50:
            return False, "El nombre del filtro no puede exceder 50 caracteres"

        # Caracteres válidos
        invalid_chars = ['<', '>', ':', '"', '|', '?', '*', '/', '\\']
        for char in invalid_chars:
            if char in name:
                return False, f"El nombre del filtro no puede contener el caracter: {char}"

        return True, None

    @staticmethod
    def validate_account_data(account_data: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        Validar datos de cuenta requeridos.

        Args:
            account_data: Datos de cuenta a validar

        Returns:
            Tuple: (es_valido, lista_errores)
        """
        errors = []

        if not isinstance(account_data, dict):
            errors.append("account_data debe ser un diccionario")
            return False, errors

        # Campos requeridos básicos
        required_fields = ['equity', 'balance']
        for field in required_fields:
            if field not in account_data:
                errors.append(f"Campo requerido faltante: {field}")

        # Validar tipos de datos
        for field in ['equity', 'balance']:
            if field in account_data:
                try:
                    float(account_data[field])
                except (ValueError, TypeError):
                    errors.append(f"{field} debe ser un número válido")

        # Validar valores no negativos
        for field in ['equity', 'balance']:
            if field in account_data:
                try:
                    value = float(account_data[field])
                    if value < 0:
                        errors.append(f"{field} no puede ser negativo")
                except:
                    pass  # Ya se validó arriba

        # Validar campos opcionales si están presentes
        optional_numeric_fields = ['margin', 'margin_free', 'profit']
        for field in optional_numeric_fields:
            if field in account_data:
                try:
                    float(account_data[field])
                except (ValueError, TypeError):
                    errors.append(f"{field} debe ser un número válido")

        # Validar contadores si están presentes
        count_fields = ['positions_count', 'orders_count', 'pending_orders_count']
        for field in count_fields:
            if field in account_data:
                try:
                    count = int(account_data[field])
                    if count < 0:
                        errors.append(f"{field} no puede ser negativo")
                except (ValueError, TypeError):
                    errors.append(f"{field} debe ser un número entero válido")

        return len(errors) == 0, errors

    @staticmethod
    def validate_time_format(time_str: str) -> bool:
        """
        Validar formato de hora HH:MM.
        Extraído de MaxLossDaily._is_valid_time_format()

        Args:
            time_str: String de tiempo a validar

        Returns:
            bool: True si el formato es válido
        """
        try:
            time.fromisoformat(time_str + ':00')
            return True
        except ValueError:
            return False

    @staticmethod
    def validate_timezone(timezone_str: str) -> bool:
        """
        Validar tipo de timezone.

        Args:
            timezone_str: String de timezone

        Returns:
            bool: True si es válido
        """
        valid_timezones = ['UTC', 'local', 'broker']
        return timezone_str in valid_timezones

    @staticmethod
    def validate_action_type(action_str: str) -> bool:
        """
        Validar tipo de acción.

        Args:
            action_str: String de acción

        Returns:
            bool: True si es válido
        """
        valid_actions = ['alert', 'pause', 'stop']
        return action_str in valid_actions

    @staticmethod
    def validate_percentage_value(value: float) -> bool:
        """
        Validar valor de porcentaje (0-100).

        Args:
            value: Valor a validar

        Returns:
            bool: True si está en rango válido
        """
        return 0.0 <= value <= 100.0

    @staticmethod
    def validate_positive_number(value: float) -> bool:
        """
        Validar número positivo.

        Args:
            value: Valor a validar

        Returns:
            bool: True si es positivo
        """
        return value > 0

    @staticmethod
    def validate_non_negative_number(value: float) -> bool:
        """
        Validar número no negativo.

        Args:
            value: Valor a validar

        Returns:
            bool: True si es no negativo
        """
        return value >= 0


class UnifiedFilterValidator(FilterValidator):
    """Validador unificado para todos los filtros Guardian - elimina duplicación masiva."""

    @staticmethod
    def validate_filter_configuration(filter_type: str, config: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        Validar configuración unificada para cualquier tipo de filtro.

        Args:
            filter_type: Tipo de filtro ('max_loss', 'equity_protection', 'max_drawdown')
            config: Configuración a validar

        Returns:
            Tuple: (es_valida, lista_errores)
        """
        errors = []

        # Validaciones comunes a todos los filtros
        errors.extend(UnifiedFilterValidator._validate_common_fields(config))

        # Validaciones específicas por tipo
        if filter_type == 'max_loss':
            errors.extend(UnifiedFilterValidator._validate_max_loss_specific(config))
        elif filter_type == 'equity_protection':
            errors.extend(UnifiedFilterValidator._validate_equity_protection_specific(config))
        elif filter_type == 'max_drawdown':
            errors.extend(UnifiedFilterValidator._validate_max_drawdown_specific(config))
        else:
            errors.append(f"Tipo de filtro no soportado: {filter_type}")

        return len(errors) == 0, errors

    @staticmethod
    def _validate_common_fields(config: Dict[str, Any]) -> List[str]:
        """Validar campos comunes a todos los filtros."""
        errors = []

        # Validar action (común a todos)
        action = config.get('action', 'alert')
        if not FilterValidator.validate_action_type(action):
            errors.append("action debe ser 'alert', 'pause' o 'stop'")

        # Validar warning_threshold (común a todos)
        warning_threshold = config.get('warning_threshold', 0.8)
        try:
            warning_threshold_float = float(warning_threshold)
            if not (0.0 <= warning_threshold_float <= 1.0):
                errors.append("warning_threshold debe estar entre 0.0 y 1.0")
        except (ValueError, TypeError):
            errors.append("warning_threshold debe ser un número válido")

        return errors

    @staticmethod
    def _validate_max_loss_specific(config: Dict[str, Any]) -> List[str]:
        """Validaciones específicas para MaxLossDaily."""
        errors = []

        # Validar tipo de pérdida
        loss_type = config.get('loss_type', 'fixed')
        if loss_type not in ['fixed', 'percentage']:
            errors.append("loss_type debe ser 'fixed' o 'percentage'")

        # Validar según tipo de pérdida
        if loss_type == 'fixed':
            max_loss = config.get('max_loss_amount', 0)
            try:
                max_loss_float = float(max_loss)
                if not FilterValidator.validate_positive_number(max_loss_float):
                    errors.append("max_loss_amount debe ser mayor a 0")
            except (ValueError, TypeError):
                errors.append("max_loss_amount debe ser un número válido")
        else:  # percentage
            max_loss_pct = config.get('max_loss_percentage', 0)
            try:
                max_loss_pct_float = float(max_loss_pct)
                if not FilterValidator.validate_percentage_value(max_loss_pct_float) or max_loss_pct_float <= 0:
                    errors.append("max_loss_percentage debe estar entre 0 y 100")
            except (ValueError, TypeError):
                errors.append("max_loss_percentage debe ser un número válido")

        # Validar reset time
        reset_time = config.get('reset_time', '00:00')
        if not FilterValidator.validate_time_format(reset_time):
            errors.append("reset_time debe estar en formato HH:MM")

        # Validar timezone
        timezone_type = config.get('timezone', 'UTC')
        if not FilterValidator.validate_timezone(timezone_type):
            errors.append("timezone debe ser 'UTC', 'local' o 'broker'")

        return errors

    @staticmethod
    def _validate_equity_protection_specific(config: Dict[str, Any]) -> List[str]:
        """Validaciones específicas para EquityProtection."""
        errors = []

        # Validar min_equity
        min_equity = config.get('min_equity', 0)
        try:
            min_equity_float = float(min_equity)
            if not FilterValidator.validate_non_negative_number(min_equity_float):
                errors.append("min_equity debe ser mayor o igual a 0")
        except (ValueError, TypeError):
            errors.append("min_equity debe ser un número válido")

        # Validar initial_equity si está presente
        initial_equity = config.get('initial_equity')
        if initial_equity is not None:
            try:
                initial_equity_float = float(initial_equity)
                if not FilterValidator.validate_non_negative_number(initial_equity_float):
                    errors.append("initial_equity debe ser mayor o igual a 0")
            except (ValueError, TypeError):
                errors.append("initial_equity debe ser un número válido")

        return errors

    @staticmethod
    def _validate_max_drawdown_specific(config: Dict[str, Any]) -> List[str]:
        """Validaciones específicas para MaxDrawdownProtection."""
        errors = []

        # Validar nombre
        name = config.get('name', '')
        name_valid, name_error = FilterValidator.validate_filter_name(name)
        if not name_valid and name_error:
            errors.append(name_error)

        # Validar target_equity (requerido)
        target_equity = config.get('target_equity')
        if target_equity is None:
            errors.append("target_equity es requerido")
        else:
            try:
                target_equity_float = float(target_equity)
                if target_equity_float <= 0:
                    errors.append("target_equity debe ser mayor que 0")
            except (ValueError, TypeError):
                errors.append("target_equity debe ser un número válido")

        # Validar initial_equity (opcional)
        initial_equity = config.get('initial_equity')
        if initial_equity is not None:
            try:
                initial_equity_float = float(initial_equity)
                if not FilterValidator.validate_non_negative_number(initial_equity_float):
                    errors.append("initial_equity debe ser mayor o igual a 0")

                # Validación específica: initial debe ser > target
                if target_equity is not None:
                    try:
                        target_equity_float = float(target_equity)
                        if initial_equity_float <= target_equity_float:
                            errors.append("initial_equity debe ser mayor que target_equity")
                    except (ValueError, TypeError):
                        pass  # Error ya capturado arriba
            except (ValueError, TypeError):
                errors.append("initial_equity debe ser un número válido")

        # Validar configuraciones específicas de drawdown
        bool_fields = ['continuous_protection', 'permanent_disable', 'auto_close_new_trades']
        defaults = [True, True, True]

        for field, default in zip(bool_fields, defaults):
            value = config.get(field, default)
            if not isinstance(value, bool):
                errors.append(f"{field} debe ser true o false")

        return errors

    @staticmethod
    def validate_state_consistency(filter_type: str, state_data: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        Validar consistencia del estado unificado para cualquier filtro.

        Args:
            filter_type: Tipo de filtro
            state_data: Datos de estado a validar

        Returns:
            Tuple: (es_consistente, lista_errores)
        """
        errors = []

        if filter_type == 'max_loss':
            errors.extend(UnifiedFilterValidator._validate_max_loss_state(state_data))
        elif filter_type in ['equity_protection', 'max_drawdown']:
            errors.extend(UnifiedFilterValidator._validate_equity_state(state_data))

        return len(errors) == 0, errors

    @staticmethod
    def _validate_max_loss_state(state_data: Dict[str, Any]) -> List[str]:
        """Validar estado específico de MaxLossDaily."""
        errors = []

        # Campos requeridos del estado
        required_fields = [
            'current_day', 'day_start_value', 'current_loss',
            'max_loss_reached', 'protection_active'
        ]

        for field in required_fields:
            if field not in state_data:
                errors.append(f"Campo de estado requerido faltante: {field}")

        # Validar valores numéricos
        numeric_fields = ['day_start_equity', 'day_start_balance', 'day_start_value',
                         'max_equity_today', 'current_loss']
        for field in numeric_fields:
            if field in state_data:
                try:
                    value = float(state_data[field])
                    if not FilterValidator.validate_non_negative_number(value):
                        errors.append(f"{field} debe ser no negativo")
                except (ValueError, TypeError):
                    errors.append(f"{field} debe ser un número válido")

        # Validar contadores
        if 'actions_count' in state_data:
            try:
                actions_count = int(state_data['actions_count'])
                if actions_count < 0:
                    errors.append("actions_count no puede ser negativo")
            except (ValueError, TypeError):
                errors.append("actions_count debe ser un número entero válido")

        # Validar consistencia lógica
        if ('day_start_value' in state_data and 'current_loss' in state_data):
            try:
                day_start = float(state_data['day_start_value'])
                current_loss = float(state_data['current_loss'])
                if current_loss > day_start and day_start > 0:
                    errors.append("current_loss no puede ser mayor que day_start_value")
            except:
                pass  # Ya se validaron arriba

        return errors

    @staticmethod
    def _validate_equity_state(state_data: Dict[str, Any]) -> List[str]:
        """Validar estado específico de filtros de equity."""
        errors = []

        # Campos básicos de equity
        equity_fields = ['current_equity', 'initial_equity', 'min_equity']
        for field in equity_fields:
            if field in state_data:
                try:
                    value = float(state_data[field])
                    if not FilterValidator.validate_non_negative_number(value):
                        errors.append(f"{field} debe ser no negativo")
                except (ValueError, TypeError):
                    errors.append(f"{field} debe ser un número válido")

        return errors


# Clases de compatibilidad hacia atrás - Deprecated pero mantenidas por compatibilidad
class MaxLossValidator(UnifiedFilterValidator):
    """[DEPRECATED] Usar UnifiedFilterValidator.validate_filter_configuration('max_loss', config)"""

    @staticmethod
    def validate_loss_configuration(config: Dict[str, Any]) -> Tuple[bool, List[str]]:
        return UnifiedFilterValidator.validate_filter_configuration('max_loss', config)

    @staticmethod
    def validate_state_consistency(state_data: Dict[str, Any]) -> Tuple[bool, List[str]]:
        return UnifiedFilterValidator.validate_state_consistency('max_loss', state_data)


class EquityProtectionValidator(UnifiedFilterValidator):
    """[DEPRECATED] Usar UnifiedFilterValidator.validate_filter_configuration('equity_protection', config)"""

    @staticmethod
    def validate_equity_configuration(config: Dict[str, Any]) -> Tuple[bool, List[str]]:
        return UnifiedFilterValidator.validate_filter_configuration('equity_protection', config)


class MaxDrawdownValidator(UnifiedFilterValidator):
    """[DEPRECATED] Usar UnifiedFilterValidator.validate_filter_configuration('max_drawdown', config)"""

    @staticmethod
    def validate_drawdown_configuration(config: Dict[str, Any]) -> Tuple[bool, List[str]]:
        return UnifiedFilterValidator.validate_filter_configuration('max_drawdown', config)


class ProfitTargetValidator(UnifiedFilterValidator):
    """Validator especifico para Profit Target Filter (logica inversa a MaxDrawdown)."""

    @staticmethod
    def validate_profit_target_configuration(config: Dict[str, Any], skip_runtime_fields: bool = True) -> Tuple[bool, List[str]]:
        """
        Validar configuracion completa de Profit Target.

        VALIDACION INVERSA A MAXDRAWDOWN:
        - MaxDrawdown: target < initial (proteger caida)
        - ProfitTarget: target > initial (asegurar ganancia)

        Args:
            config: Configuracion a validar
            skip_runtime_fields: Si True, no valida campos de runtime (equity, balance)
                                que solo estan disponibles durante ejecucion

        Returns:
            Tuple: (es_valida, lista_errores)
        """
        errors = []

        # Validar nombre si esta presente
        if 'name' in config:
            name = config.get('name', '')
            name_valid, name_error = FilterValidator.validate_filter_name(name)
            if not name_valid and name_error:
                errors.append(name_error)

        # Validar target_equity (REQUERIDO, pero puede calcularse desde target_profit_amount)
        target_equity = config.get('target_equity')
        target_profit_amount = config.get('target_profit_amount')

        # Si skip_runtime_fields y hay target_profit_amount, no requerir target_equity
        if target_equity is None and not (skip_runtime_fields and target_profit_amount is not None):
            errors.append("target_equity es requerido (o proporcionar target_profit_amount)")
        elif target_equity is not None:
            try:
                target_equity_float = float(target_equity)
                if target_equity_float <= 0:
                    errors.append("target_equity debe ser mayor que 0")
            except (ValueError, TypeError):
                errors.append("target_equity debe ser un numero valido")

        # Validar initial_equity (opcional, detectado automaticamente)
        initial_equity = config.get('initial_equity')
        if initial_equity is not None:
            try:
                initial_equity_float = float(initial_equity)
                if not FilterValidator.validate_non_negative_number(initial_equity_float):
                    errors.append("initial_equity debe ser mayor o igual a 0")

                # VALIDACION CRITICA: target debe ser MAYOR que initial (LOGICA INVERSA)
                if target_equity is not None:
                    try:
                        target_equity_float = float(target_equity)
                        if initial_equity_float >= target_equity_float:
                            errors.append(
                                f"target_equity ({target_equity_float}) debe ser MAYOR que "
                                f"initial_equity ({initial_equity_float}) para Profit Target"
                            )
                    except (ValueError, TypeError):
                        pass  # Error ya capturado arriba
            except (ValueError, TypeError):
                errors.append("initial_equity debe ser un numero valido")

        # Validar warning_threshold
        warning_threshold = config.get('warning_threshold', 0.95)
        try:
            threshold_float = float(warning_threshold)
            if not FilterValidator.validate_percentage_value(threshold_float * 100):
                errors.append("warning_threshold debe estar entre 0.0 y 1.0")
        except (ValueError, TypeError):
            errors.append("warning_threshold debe ser un numero valido")

        # Validar action type
        action = config.get('action', 'stop')
        if action not in ['alert', 'pause', 'stop']:
            errors.append("action debe ser 'alert', 'pause' o 'stop'")

        # Validar configuraciones booleanas especificas
        bool_fields = ['continuous_protection', 'permanent_disable', 'auto_close_new_trades',
                      'close_positions', 'close_orders', 'disable_trading']

        for field in bool_fields:
            if field in config:
                value = config.get(field)
                if not isinstance(value, bool):
                    errors.append(f"{field} debe ser true o false")

        return len(errors) == 0, errors

    @staticmethod
    def validate_profit_state_consistency(state_data: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        Validar consistencia del estado de Profit Target.

        Args:
            state_data: Datos de estado a validar

        Returns:
            Tuple: (es_consistente, lista_errores)
        """
        errors = []

        # Campos requeridos del estado
        required_fields = ['target_equity', 'initial_equity', 'current_equity']

        for field in required_fields:
            if field not in state_data:
                errors.append(f"Campo de estado requerido faltante: {field}")

        # Validar valores numericos
        numeric_fields = ['target_equity', 'initial_equity', 'current_equity',
                         'target_profit', 'current_profit', 'progress_percentage',
                         'distance_to_target']

        for field in numeric_fields:
            if field in state_data and state_data[field] is not None:
                try:
                    value = float(state_data[field])
                    # distance_to_target puede ser negativo (cuando se supera el target)
                    if field != 'distance_to_target':
                        if not FilterValidator.validate_non_negative_number(value):
                            errors.append(f"{field} debe ser no negativo")
                except (ValueError, TypeError):
                    errors.append(f"{field} debe ser un numero valido")

        # Validar booleanos
        bool_fields = ['is_above_target', 'is_near_target', 'continuous_protection',
                      'permanent_disable', 'auto_close_new_trades']

        for field in bool_fields:
            if field in state_data:
                value = state_data.get(field)
                if not isinstance(value, bool):
                    errors.append(f"{field} debe ser booleano")

        # Validar consistencia logica: target_equity > initial_equity (LOGICA INVERSA)
        if all(f in state_data for f in ['target_equity', 'initial_equity']):
            try:
                target = float(state_data['target_equity'])
                initial = float(state_data['initial_equity'])
                if target <= initial:
                    errors.append(
                        "Inconsistencia: target_equity debe ser MAYOR que initial_equity"
                    )
            except:
                pass  # Ya validado arriba

        # Validar target_profit calculado correctamente
        if all(f in state_data for f in ['target_equity', 'initial_equity', 'target_profit']):
            try:
                target = float(state_data['target_equity'])
                initial = float(state_data['initial_equity'])
                calculated_profit = target - initial
                stored_profit = float(state_data['target_profit'])
                if abs(calculated_profit - stored_profit) > 0.01:  # Tolerance for floating point
                    errors.append(
                        f"Inconsistencia en target_profit: calculado={calculated_profit}, "
                        f"almacenado={stored_profit}"
                    )
            except:
                pass

        # Validar warning_threshold en rango correcto
        if 'warning_threshold' in state_data:
            try:
                threshold = float(state_data['warning_threshold'])
                if not (0.0 <= threshold <= 1.0):
                    errors.append("warning_threshold debe estar entre 0.0 y 1.0")
            except (ValueError, TypeError):
                errors.append("warning_threshold debe ser un numero valido")

        return len(errors) == 0, errors
