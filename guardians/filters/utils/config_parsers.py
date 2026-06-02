#!/usr/bin/env python3
"""
CONFIG PARSERS - Parsers de configuracion para filtros
======================================================

Utilidades para parsing y validacion de configuraciones de filtros,
extraidas del sistema MaxLossDaily.

Incluye parsers especificos:
- MaxLossDailyConfigParser: Parsing para filtro de perdida diaria
- MaxDrawdownConfigParser: Parsing para filtro de drawdown
- ProfitTargetConfigParser: Parsing para filtro de objetivo de ganancia

Autor: AUTRADE Development Team
Version: 2.1.0
"""

from datetime import time
from typing import Dict, Any, Optional, List, Tuple


class ConfigParser:
    """Parser base de configuraciones para filtros."""

    @staticmethod
    def parse_timezone(config: Dict[str, Any]) -> str:
        """
        Parsear configuración de timezone.

        Args:
            config: Configuración del filtro

        Returns:
            str: Timezone validado
        """
        timezone_type = config.get('timezone', 'UTC')

        if timezone_type not in ['UTC', 'local', 'broker']:
            return 'UTC'  # Default seguro

        return timezone_type

    @staticmethod
    def parse_reset_time(config: Dict[str, Any]) -> str:
        """
        Parsear hora de reset y validar formato.

        Args:
            config: Configuración del filtro

        Returns:
            str: Hora de reset validada en formato HH:MM
        """
        reset_time = config.get('reset_time', '00:00')

        try:
            time.fromisoformat(reset_time + ':00')
            return reset_time
        except ValueError:
            return '00:00'  # Default seguro

    @staticmethod
    def parse_action_type(config: Dict[str, Any]) -> str:
        """
        Parsear tipo de acción del filtro.

        Args:
            config: Configuración del filtro

        Returns:
            str: Tipo de acción validado
        """
        action = config.get('action', 'alert')

        if action not in ['alert', 'pause', 'stop']:
            return 'alert'  # Default seguro

        return action

    @staticmethod
    def parse_boolean_flag(config: Dict[str, Any], key: str, default: bool = True) -> bool:
        """
        Parsear flag booleano de configuración.

        Args:
            config: Configuración del filtro
            key: Clave del flag
            default: Valor por defecto

        Returns:
            bool: Valor del flag
        """
        return bool(config.get(key, default))

    @staticmethod
    def parse_float_value(config: Dict[str, Any], key: str, default: float = 0.0,
                         min_value: Optional[float] = None, max_value: Optional[float] = None) -> float:
        """
        Parsear valor float con validación de rango.

        Args:
            config: Configuración del filtro
            key: Clave del valor
            default: Valor por defecto
            min_value: Valor mínimo permitido
            max_value: Valor máximo permitido

        Returns:
            float: Valor parseado y validado
        """
        try:
            value = float(config.get(key, default))

            if min_value is not None and value < min_value:
                return default

            if max_value is not None and value > max_value:
                return default

            return value
        except (ValueError, TypeError):
            return default

    @staticmethod
    def parse_int_value(config: Dict[str, Any], key: str, default: int = 0,
                       min_value: Optional[int] = None, max_value: Optional[int] = None) -> int:
        """
        Parsear valor int con validación de rango.

        Args:
            config: Configuración del filtro
            key: Clave del valor
            default: Valor por defecto
            min_value: Valor mínimo permitido
            max_value: Valor máximo permitido

        Returns:
            int: Valor parseado y validado
        """
        try:
            value = int(config.get(key, default))

            if min_value is not None and value < min_value:
                return default

            if max_value is not None and value > max_value:
                return default

            return value
        except (ValueError, TypeError):
            return default


class MaxLossConfigParser(ConfigParser):
    """Parser específico para configuraciones de MaxLossDaily."""

    @staticmethod
    def parse_max_loss_config(config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parsear configuración completa de MaxLossDaily.
        Basado en la inicialización del MaxLossDaily original.

        Args:
            config: Configuración raw del filtro

        Returns:
            Dict con configuración parseada y validada
        """
        parsed_config = {}

        # Configuración básica
        parsed_config['loss_type'] = config.get('loss_type', 'fixed')
        if parsed_config['loss_type'] not in ['fixed', 'percentage']:
            parsed_config['loss_type'] = 'fixed'

        # Valores de pérdida
        parsed_config['max_loss_amount'] = ConfigParser.parse_float_value(
            config, 'max_loss_amount', 4500.0, min_value=0.0
        )
        parsed_config['max_loss_percentage'] = ConfigParser.parse_float_value(
            config, 'max_loss_percentage', 0.0, min_value=0.0, max_value=100.0
        )

        # Tiempo y reset
        parsed_config['reset_time'] = ConfigParser.parse_reset_time(config)
        parsed_config['timezone'] = ConfigParser.parse_timezone(config)

        # Acciones
        parsed_config['action'] = ConfigParser.parse_action_type(config)
        parsed_config['close_positions'] = ConfigParser.parse_boolean_flag(config, 'close_positions', True)
        parsed_config['close_orders'] = ConfigParser.parse_boolean_flag(config, 'close_orders', True)
        parsed_config['disable_trading'] = ConfigParser.parse_boolean_flag(config, 'disable_trading', True)

        # Protección continua
        parsed_config['continuous_protection'] = ConfigParser.parse_boolean_flag(config, 'continuous_protection', True)

        # Warning threshold
        parsed_config['warning_threshold'] = ConfigParser.parse_float_value(
            config, 'warning_threshold', 0.8, min_value=0.0, max_value=1.0
        )

        return parsed_config

    @staticmethod
    def validate_max_loss_config(config: Dict[str, Any]) -> tuple:
        """
        Validar configuración de MaxLossDaily.
        Basado en MaxLossDaily._validate_config()

        Args:
            config: Configuración a validar

        Returns:
            tuple: (es_valida: bool, errores: list)
        """
        errors = []

        loss_type = config.get('loss_type', 'fixed')
        if loss_type not in ['fixed', 'percentage']:
            errors.append("loss_type debe ser 'fixed' o 'percentage'")

        if loss_type == 'fixed':
            max_loss = config.get('max_loss_amount', 0)
            if max_loss <= 0:
                errors.append("max_loss_amount debe ser mayor a 0")
        else:
            max_loss_pct = config.get('max_loss_percentage', 0)
            if max_loss_pct <= 0 or max_loss_pct > 100:
                errors.append("max_loss_percentage debe estar entre 0 y 100")

        # Validar reset time
        reset_time = config.get('reset_time', '00:00')
        try:
            time.fromisoformat(reset_time + ':00')
        except ValueError:
            errors.append("reset_time debe estar en formato HH:MM")

        return len(errors) == 0, errors

    @staticmethod
    def get_default_config() -> Dict[str, Any]:
        """
        Obtener configuración por defecto de MaxLossDaily.

        Returns:
            Dict con configuración por defecto
        """
        return {
            'loss_type': 'fixed',
            'max_loss_amount': 4500.0,
            'max_loss_percentage': 0.0,
            'reset_time': '19:00',
            'timezone': 'local',
            'action': 'stop',
            'close_positions': True,
            'close_orders': True,
            'disable_trading': True,
            'continuous_protection': True,
            'warning_threshold': 0.8
        }


class EquityProtectionConfigParser(ConfigParser):
    """Parser específico para configuraciones de EquityProtection."""

    @staticmethod
    def parse_equity_protection_config(config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parsear configuración completa de EquityProtection.

        Args:
            config: Configuración raw del filtro

        Returns:
            Dict con configuración parseada y validada
        """
        parsed_config = {}

        # Valores básicos
        parsed_config['min_equity'] = ConfigParser.parse_float_value(
            config, 'min_equity', 0.0, min_value=0.0
        )

        # Equity inicial para cálculos de porcentaje
        parsed_config['initial_equity'] = ConfigParser.parse_float_value(
            config, 'initial_equity', 0.0, min_value=0.0
        ) if 'initial_equity' in config else None

        # Acciones
        parsed_config['action'] = ConfigParser.parse_action_type(config)

        # Warning threshold (90% del mínimo por defecto)
        parsed_config['warning_threshold'] = ConfigParser.parse_float_value(
            config, 'warning_threshold', 0.9, min_value=0.0, max_value=1.0
        )

        return parsed_config

    @staticmethod
    def validate_equity_protection_config(config: Dict[str, Any]) -> tuple:
        """
        Validar configuración de EquityProtection.

        Args:
            config: Configuración a validar

        Returns:
            tuple: (es_valida: bool, errores: list)
        """
        errors = []

        min_equity = config.get('min_equity', 0)
        if min_equity < 0:
            errors.append("min_equity debe ser mayor o igual a 0")

        initial_equity = config.get('initial_equity')
        if initial_equity is not None and initial_equity < 0:
            errors.append("initial_equity debe ser mayor o igual a 0")

        return len(errors) == 0, errors

    @staticmethod
    def get_default_config() -> Dict[str, Any]:
        """
        Obtener configuración por defecto de EquityProtection.

        Returns:
            Dict con configuración por defecto
        """
        return {
            'min_equity': 1000.0,
            'action': 'alert',
            'initial_equity': None,
            'warning_threshold': 0.9
        }


class MaxDrawdownConfigParser(ConfigParser):
    """Parser específico para configuraciones de MaxDrawdownProtection."""

    @staticmethod
    def parse_drawdown_config(config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parsear configuración completa de MaxDrawdownProtection.
        Basado en EquityProtectionConfigParser con mejoras.

        Args:
            config: Configuración raw del filtro

        Returns:
            Dict con configuración parseada y validada
        """
        parsed_config = {}

        # Valor target (límite de drawdown)
        parsed_config['target_equity'] = ConfigParser.parse_float_value(
            config, 'target_equity', 0.0, min_value=0.0
        )

        # Equity inicial para cálculos de porcentaje (opcional)
        parsed_config['initial_equity'] = ConfigParser.parse_float_value(
            config, 'initial_equity', 0.0, min_value=0.0
        ) if 'initial_equity' in config else None

        # Acciones
        parsed_config['action'] = ConfigParser.parse_action_type(config)

        # Warning threshold (95% del target por defecto - más cerca que EquityProtection)
        parsed_config['warning_threshold'] = ConfigParser.parse_float_value(
            config, 'warning_threshold', 0.95, min_value=0.0, max_value=1.0
        )

        # Comportamiento más agresivo que EquityProtection
        parsed_config['continuous_protection'] = ConfigParser.parse_boolean_flag(
            config, 'continuous_protection', True
        )
        parsed_config['permanent_disable'] = ConfigParser.parse_boolean_flag(
            config, 'permanent_disable', True
        )
        parsed_config['auto_close_new_trades'] = ConfigParser.parse_boolean_flag(
            config, 'auto_close_new_trades', True
        )

        return parsed_config

    @staticmethod
    def validate_drawdown_config(config: Dict[str, Any]) -> tuple:
        """
        Validar configuración de MaxDrawdownProtection.

        Args:
            config: Configuración del filtro

        Returns:
            tuple: (is_valid: bool, errors: List[str])
        """
        errors = []

        # Validar target_equity requerido
        target_equity = config.get('target_equity', 0)
        if not target_equity or target_equity <= 0:
            errors.append("target_equity debe ser mayor que 0")

        # Validar action
        valid_actions = ['alert', 'pause', 'stop']
        action = config.get('action', 'alert')
        if action not in valid_actions:
            errors.append(f"action debe ser uno de: {valid_actions}")

        # Validar warning_threshold
        warning_threshold = config.get('warning_threshold', 0.95)
        if not (0.0 <= warning_threshold <= 1.0):
            errors.append("warning_threshold debe estar entre 0.0 y 1.0")

        # Validar initial_equity si se proporciona
        initial_equity = config.get('initial_equity')
        if initial_equity is not None:
            if initial_equity <= 0:
                errors.append("initial_equity debe ser mayor que 0 si se especifica")
            elif initial_equity <= target_equity:
                errors.append("initial_equity debe ser mayor que target_equity")

        return len(errors) == 0, errors

    @staticmethod
    def get_default_drawdown_config() -> Dict[str, Any]:
        """
        Obtener configuración por defecto para MaxDrawdownProtection.

        Returns:
            Dict con configuración por defecto
        """
        return {
            'target_equity': 91000.0,
            'action': 'stop',
            'initial_equity': None,
            'warning_threshold': 0.95,
            'continuous_protection': True,
            'permanent_disable': True,
            'auto_close_new_trades': True
        }


class ProfitTargetConfigParser(ConfigParser):
    """Parser especifico para configuraciones de Profit Target."""

    @staticmethod
    def parse_profit_target_config(config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parsear configuracion completa de Profit Target.

        LOGICA INVERSA A MAXDRAWDOWN:
        - MaxDrawdown: target_equity debe ser < initial_equity (proteger caida)
        - ProfitTarget: target_equity debe ser > initial_equity (asegurar ganancia)

        Args:
            config: Configuracion raw del filtro

        Returns:
            Dict con configuracion parseada y validada
        """
        parsed_config = {}

        # Target equity (objetivo de ganancia) - REQUERIDO
        parsed_config['target_equity'] = ConfigParser.parse_float_value(
            config, 'target_equity', 0.0, min_value=0.0
        )

        # Initial equity (detectado automaticamente si no se provee)
        parsed_config['initial_equity'] = ConfigParser.parse_float_value(
            config, 'initial_equity', 0.0, min_value=0.0
        ) if 'initial_equity' in config else None

        # Warning threshold (95% del progreso por defecto)
        parsed_config['warning_threshold'] = ConfigParser.parse_float_value(
            config, 'warning_threshold', 0.95, min_value=0.0, max_value=1.0
        )

        # Accion a ejecutar
        parsed_config['action'] = ConfigParser.parse_action_type(config)

        # Flags de proteccion
        parsed_config['close_positions'] = ConfigParser.parse_boolean_flag(config, 'close_positions', True)
        parsed_config['close_orders'] = ConfigParser.parse_boolean_flag(config, 'close_orders', True)
        parsed_config['disable_trading'] = ConfigParser.parse_boolean_flag(config, 'disable_trading', True)

        # Proteccion infinita (siempre True para Profit Target)
        parsed_config['continuous_protection'] = True  # FIJO
        parsed_config['permanent_disable'] = True      # FIJO
        parsed_config['auto_close_new_trades'] = True  # FIJO

        return parsed_config

    @staticmethod
    def validate_profit_target_config(config: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        Validar configuracion de Profit Target.

        VALIDACION INVERSA A MAXDRAWDOWN:
        - MaxDrawdown: target < initial (proteger caida)
        - ProfitTarget: target > initial (asegurar ganancia)

        Args:
            config: Configuracion a validar

        Returns:
            Tuple: (es_valida, lista_errores)
        """
        errors = []

        # Validar target_equity
        if 'target_equity' not in config:
            errors.append("target_equity es requerido")
        else:
            target_equity = config.get('target_equity', 0)
            try:
                target_equity = float(target_equity)
                if target_equity <= 0:
                    errors.append("target_equity debe ser mayor a 0")
            except (ValueError, TypeError):
                errors.append("target_equity debe ser un numero valido")

        # Validar initial_equity si esta presente
        if 'initial_equity' in config and config['initial_equity'] is not None:
            try:
                initial_equity = float(config['initial_equity'])
                if initial_equity <= 0:
                    errors.append("initial_equity debe ser mayor a 0")

                # VALIDACION CRITICA: target debe ser MAYOR que initial (logica inversa)
                target_equity = float(config.get('target_equity', 0))
                if initial_equity >= target_equity:
                    errors.append(
                        f"target_equity ({target_equity}) debe ser MAYOR que "
                        f"initial_equity ({initial_equity}) para Profit Target"
                    )
            except (ValueError, TypeError):
                errors.append("initial_equity debe ser un numero valido")

        # Validar warning_threshold
        if 'warning_threshold' in config:
            try:
                threshold = float(config['warning_threshold'])
                if not (0.0 <= threshold <= 1.0):
                    errors.append("warning_threshold debe estar entre 0.0 y 1.0")
            except (ValueError, TypeError):
                errors.append("warning_threshold debe ser un numero valido")

        return len(errors) == 0, errors

    @staticmethod
    def get_default_profit_target_config() -> Dict[str, Any]:
        """
        Obtener configuracion por defecto para Profit Target.

        Returns:
            Dict con configuracion por defecto
        """
        return {
            'target_equity': 110000.0,      # Objetivo: $110k (ganancia de $10k si inicial es $100k)
            'action': 'stop',
            'initial_equity': None,         # Se detecta automaticamente
            'warning_threshold': 0.95,      # Warning al 95% del progreso
            'continuous_protection': True,
            'permanent_disable': True,
            'auto_close_new_trades': True,
            'close_positions': True,
            'close_orders': True,
            'disable_trading': True
        }