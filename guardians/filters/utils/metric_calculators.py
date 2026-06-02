#!/usr/bin/env python3
"""
METRIC CALCULATORS - Calculadoras de métricas para filtros
==========================================================

Utilidades para cálculos de métricas especializadas,
extraídas del sistema MaxLossDaily.

Autor: AUTRADE Development Team
Versión: 2.1.0
"""

from typing import Dict, Any, Optional


class MetricCalculator:
    """Calculadora base de métricas para filtros."""

    @staticmethod
    def calculate_percentage(value: float, total: float) -> float:
        """
        Calcular porcentaje de un valor respecto al total.

        Args:
            value: Valor
            total: Total de referencia

        Returns:
            float: Porcentaje (0-100)
        """
        if total == 0:
            return 0.0
        return (value / total) * 100

    @staticmethod
    def calculate_remaining_amount(current: float, limit: float) -> float:
        """
        Calcular cantidad restante hasta límite.

        Args:
            current: Valor actual
            limit: Límite

        Returns:
            float: Cantidad restante
        """
        return max(0.0, limit - current)

    @staticmethod
    def calculate_excess_amount(current: float, limit: float) -> float:
        """
        Calcular exceso por encima del límite.

        Args:
            current: Valor actual
            limit: Límite

        Returns:
            float: Cantidad de exceso (0 si no hay exceso)
        """
        return max(0.0, current - limit)

    @staticmethod
    def calculate_threshold_usage(current: float, threshold: float) -> float:
        """
        Calcular porcentaje de uso de un threshold.

        Args:
            current: Valor actual
            threshold: Threshold máximo

        Returns:
            float: Porcentaje de uso (0-100+)
        """
        if threshold == 0:
            return 0.0
        return (current / threshold) * 100

    @staticmethod
    def is_near_threshold(current: float, threshold: float, warning_pct: float = 0.8) -> bool:
        """
        Verificar si un valor está cerca de un threshold.

        Args:
            current: Valor actual
            threshold: Threshold
            warning_pct: Porcentaje para considerar "cerca" (default 80%)

        Returns:
            bool: True si está cerca del threshold
        """
        if threshold == 0:
            return False
        return current >= (threshold * warning_pct)

    @staticmethod
    def is_exceeding_threshold(current: float, threshold: float) -> bool:
        """
        Verificar si un valor excede un threshold.

        Args:
            current: Valor actual
            threshold: Threshold

        Returns:
            bool: True si excede el threshold
        """
        return current >= threshold


class LossCalculator(MetricCalculator):
    """Calculadora específica de pérdidas para MaxLossDaily."""

    @staticmethod
    def calculate_daily_loss(current_equity: float, day_start_value: float,
                           max_loss_threshold: float) -> Dict[str, Any]:
        """
        Calcular métricas de pérdida diaria.
        Basado en la lógica del MaxLossDaily original.

        Args:
            current_equity: Equity actual
            day_start_value: Valor al inicio del día
            max_loss_threshold: Umbral máximo de pérdida

        Returns:
            Dict con métricas de pérdida
        """
        # Calcular pérdida actual (solo valores positivos)
        raw_loss = day_start_value - current_equity
        current_loss = max(0.0, raw_loss)

        # Calcular porcentaje de pérdida respecto al inicio
        loss_percentage = MetricCalculator.calculate_percentage(current_loss, day_start_value)

        # Calcular uso del límite
        threshold_usage = MetricCalculator.calculate_threshold_usage(current_loss, max_loss_threshold)

        # Verificar estados
        exceeds_limit = MetricCalculator.is_exceeding_threshold(current_loss, max_loss_threshold)
        near_warning = MetricCalculator.is_near_threshold(current_loss, max_loss_threshold, 0.8)

        # Calcular cantidades restantes/excedidas
        if exceeds_limit:
            excess_amount = MetricCalculator.calculate_excess_amount(current_loss, max_loss_threshold)
            remaining_amount = 0.0
        else:
            excess_amount = 0.0
            remaining_amount = MetricCalculator.calculate_remaining_amount(current_loss, max_loss_threshold)

        return {
            'current_loss': current_loss,
            'loss_percentage': loss_percentage,
            'threshold_usage': threshold_usage,
            'exceeds_limit': exceeds_limit,
            'near_warning': near_warning,
            'excess_amount': excess_amount,
            'remaining_amount': remaining_amount,
            'day_start_value': day_start_value,
            'current_equity': current_equity,
            'max_loss_threshold': max_loss_threshold
        }

    @staticmethod
    def calculate_loss_thresholds(day_start_value: float, loss_type: str,
                                max_loss_amount: float = 0.0, max_loss_percentage: float = 0.0,
                                warning_threshold_pct: float = 0.8) -> Dict[str, float]:
        """
        Calcular umbrales de pérdida.
        Basado en MaxLossDaily._calculate_thresholds()

        Args:
            day_start_value: Valor de referencia al inicio del día
            loss_type: Tipo de pérdida ('fixed' o 'percentage')
            max_loss_amount: Cantidad fija máxima de pérdida
            max_loss_percentage: Porcentaje máximo de pérdida
            warning_threshold_pct: Porcentaje para warning

        Returns:
            Dict con umbrales calculados
        """
        if loss_type == 'fixed':
            max_loss_threshold = max_loss_amount
        else:  # percentage
            max_loss_threshold = day_start_value * (max_loss_percentage / 100.0)

        warning_threshold = max_loss_threshold * warning_threshold_pct

        return {
            'max_loss_threshold': max_loss_threshold,
            'warning_threshold': warning_threshold,
            'loss_type': loss_type,
            'reference_value': day_start_value
        }

    @staticmethod
    def get_day_start_value(current_balance: float, current_equity: float) -> float:
        """
        Calcular valor de referencia para inicio del día.
        Basado en la lógica del MaxLossDaily reset.

        Args:
            current_balance: Balance actual
            current_equity: Equity actual

        Returns:
            float: Valor de referencia (mayor entre balance y equity)
        """
        return max(current_balance, current_equity)

    @staticmethod
    def calculate_daily_metrics(current_equity: float, day_start_value: float,
                              max_equity_today: float, max_loss_threshold: float,
                              day_start_balance: float = 0.0, day_start_equity: float = 0.0) -> Dict[str, Any]:
        """
        Calcular métricas diarias completas para UI.
        Basado en MaxLossDaily._calculate_daily_metrics()

        Args:
            current_equity: Equity actual
            day_start_value: Valor de referencia del día
            max_equity_today: Máximo equity alcanzado hoy
            max_loss_threshold: Umbral máximo de pérdida
            day_start_balance: Balance al inicio del día
            day_start_equity: Equity al inicio del día

        Returns:
            Dict con métricas para display
        """
        if day_start_value <= 0:
            # Inicialización fallback
            return {
                'day_start_value': 0,
                'current_equity': current_equity,
                'max_equity_today': current_equity,
                'current_loss': 0,
                'loss_percentage': 0,
                'limit_amount': max_loss_threshold,
                'used_amount': 0,
                'used_percentage': 0,
                'available_amount': max_loss_threshold,
                'available_percentage': 100
            }

        # Calcular pérdida desde inicio del día
        current_loss = max(0, day_start_value - current_equity)
        loss_percentage = (current_loss / day_start_value * 100) if day_start_value > 0 else 0

        # Calcular uso del límite
        used_percentage = (current_loss / max_loss_threshold * 100) if max_loss_threshold > 0 else 0
        available_amount = max(0, max_loss_threshold - current_loss)
        available_percentage = max(0, 100 - used_percentage)

        return {
            'day_start_value': day_start_value,
            'day_start_balance': day_start_balance,
            'day_start_equity': day_start_equity,
            'current_equity': current_equity,
            'max_equity_today': max_equity_today,
            'current_loss': current_loss,
            'loss_percentage': loss_percentage,
            'limit_amount': max_loss_threshold,
            'used_amount': current_loss,
            'used_percentage': used_percentage,
            'available_amount': available_amount,
            'available_percentage': available_percentage
        }


class EquityCalculator(MetricCalculator):
    """Calculadora específica de equity para EquityProtection."""

    @staticmethod
    def calculate_equity_metrics(current_equity: float, min_equity: float,
                               initial_equity: Optional[float] = None,
                               warning_threshold: float = 0.9) -> Dict[str, Any]:
        """
        Calcular métricas de equity.

        Args:
            current_equity: Equity actual
            min_equity: Equity mínimo permitido
            initial_equity: Equity inicial (opcional)
            warning_threshold: Threshold para warning (90% por defecto)

        Returns:
            Dict con métricas de equity
        """
        # Estado básico
        is_below_minimum = current_equity <= min_equity
        margin = current_equity - min_equity

        # Warning level
        warning_level = min_equity / warning_threshold if warning_threshold > 0 else min_equity
        is_near_warning = current_equity <= warning_level and current_equity > min_equity

        # Cálculos con equity inicial si está disponible
        if initial_equity and initial_equity > 0:
            equity_change = current_equity - initial_equity
            equity_change_pct = (equity_change / initial_equity) * 100
            drawdown_from_initial = max(0, initial_equity - current_equity)
            drawdown_pct = (drawdown_from_initial / initial_equity) * 100
        else:
            equity_change = 0
            equity_change_pct = 0
            drawdown_from_initial = 0
            drawdown_pct = 0

        return {
            'current_equity': current_equity,
            'min_equity': min_equity,
            'initial_equity': initial_equity,
            'is_below_minimum': is_below_minimum,
            'is_near_warning': is_near_warning,
            'margin': margin,
            'warning_level': warning_level,
            'equity_change': equity_change,
            'equity_change_pct': equity_change_pct,
            'drawdown_from_initial': drawdown_from_initial,
            'drawdown_pct': drawdown_pct
        }


class DrawdownCalculator(MetricCalculator):
    """Calculadora específica de drawdown para MaxDrawdownProtection."""

    @staticmethod
    def calculate_drawdown_metrics(current_equity: float, target_equity: float,
                                 initial_equity: Optional[float] = None,
                                 warning_threshold: float = 0.95) -> Dict[str, Any]:
        """
        Calcular métricas de drawdown - adaptado de EquityCalculator.

        Args:
            current_equity: Equity actual
            target_equity: Límite de drawdown (target)
            initial_equity: Equity inicial (opcional)
            warning_threshold: Threshold para warning (95% por defecto)

        Returns:
            Dict con métricas de drawdown
        """
        # Estado básico - lógica idéntica a EquityCalculator pero con nomenclatura de drawdown
        is_below_target = current_equity <= target_equity
        margin = current_equity - target_equity

        # Warning level - para drawdown, warning debe estar ligeramente por encima del target
        # Si target = $70,000 y threshold = 0.95, warning = $70,000 + ($70,000 * 0.05) = $73,500
        warning_margin_pct = (1 - warning_threshold) if warning_threshold < 1.0 else 0.05
        warning_level = target_equity * (1 + warning_margin_pct) if warning_threshold > 0 else target_equity * 1.05
        is_near_warning = current_equity <= warning_level and current_equity > target_equity

        # Cálculos con equity inicial si está disponible - idénticos a EquityCalculator
        if initial_equity and initial_equity > 0:
            equity_change = current_equity - initial_equity
            equity_change_pct = (equity_change / initial_equity) * 100
            drawdown_from_initial = max(0, initial_equity - current_equity)
            drawdown_pct = (drawdown_from_initial / initial_equity) * 100
        else:
            equity_change = 0
            equity_change_pct = 0
            drawdown_from_initial = 0
            drawdown_pct = 0

        return {
            'current_equity': current_equity,
            'target_equity': target_equity,
            'initial_equity': initial_equity,
            'is_below_target': is_below_target,
            'is_near_warning': is_near_warning,
            'margin': margin,
            'warning_level': warning_level,
            'equity_change': equity_change,
            'equity_change_pct': equity_change_pct,
            'drawdown_from_initial': drawdown_from_initial,
            'drawdown_pct': drawdown_pct
        }

    @staticmethod
    def calculate_target_distance(current_equity: float, target_equity: float) -> Dict[str, Any]:
        """
        Calcular distancia al target de drawdown.

        Args:
            current_equity: Equity actual
            target_equity: Target de drawdown

        Returns:
            Dict con métricas de distancia
        """
        distance = current_equity - target_equity
        distance_pct = (distance / target_equity * 100) if target_equity > 0 else 0

        return {
            'distance_to_target': distance,
            'distance_percentage': distance_pct,
            'is_at_target': current_equity <= target_equity,
            'safety_margin': max(0, distance)
        }

    @staticmethod
    def calculate_protection_metrics(current_equity: float, target_equity: float,
                                   initial_equity: Optional[float] = None) -> Dict[str, Any]:
        """
        Calcular métricas completas para protección de drawdown.

        Args:
            current_equity: Equity actual
            target_equity: Target de drawdown
            initial_equity: Equity inicial (opcional)

        Returns:
            Dict con métricas completas para UI
        """
        # Métricas básicas
        base_metrics = DrawdownCalculator.calculate_drawdown_metrics(
            current_equity, target_equity, initial_equity
        )

        # Métricas de distancia
        distance_metrics = DrawdownCalculator.calculate_target_distance(
            current_equity, target_equity
        )

        # Combinar todas las métricas
        combined_metrics = {**base_metrics, **distance_metrics}

        # Agregar métricas adicionales para display
        if initial_equity and initial_equity > 0:
            combined_metrics['total_drawdown'] = initial_equity - current_equity
            combined_metrics['total_drawdown_pct'] = ((initial_equity - current_equity) / initial_equity * 100)
            combined_metrics['protected_amount'] = max(0, current_equity - target_equity)

        return combined_metrics


class ProfitCalculator(MetricCalculator):
    """Calculadora especifica de ganancias para Profit Target (logica inversa a DrawdownCalculator)."""

    @staticmethod
    def calculate_profit_metrics(current_equity: float, initial_equity: float,
                                target_equity: float, warning_threshold: float = 0.95) -> Dict[str, Any]:
        """
        Calcular metricas de ganancia - LOGICA INVERSA A DRAWDOWN.

        DIFERENCIAS CLAVE:
        - Drawdown: Monitorea cuando equity CAE hacia target (proteger perdidas)
        - Profit: Monitorea cuando equity SUBE hacia target (asegurar ganancias)

        Args:
            current_equity: Equity actual
            initial_equity: Equity inicial (detectado automaticamente)
            target_equity: Objetivo de ganancia
            warning_threshold: Threshold para warning (95% por defecto)

        Returns:
            Dict con metricas de ganancia
        """
        # Calcular ganancia actual y objetivo
        current_profit = current_equity - initial_equity
        target_profit = target_equity - initial_equity

        # Calcular progreso hacia el objetivo
        if target_profit > 0:
            progress_percentage = (current_profit / target_profit) * 100
        else:
            progress_percentage = 0.0

        # Estado basico - LOGICA INVERSA: is_above_target en lugar de is_below_target
        is_above_target = current_equity >= target_equity
        distance_to_target = target_equity - current_equity  # Positivo = falta, Negativo = superado

        # Warning level - LOGICA INVERSA: warning cuando se acerca al target DESDE ABAJO
        # Si target = $110k y threshold = 0.95, warning cuando progress >= 95%
        warning_percentage = warning_threshold * 100
        is_near_target = progress_percentage >= warning_percentage and not is_above_target

        # Calcular cambio de equity
        equity_change = current_equity - initial_equity
        equity_change_pct = (equity_change / initial_equity) * 100 if initial_equity > 0 else 0

        return {
            'current_equity': current_equity,
            'initial_equity': initial_equity,
            'target_equity': target_equity,
            'current_profit': current_profit,
            'target_profit': target_profit,
            'progress_percentage': progress_percentage,
            'is_above_target': is_above_target,         # INVERSO: True cuando alcanza target
            'is_near_target': is_near_target,           # INVERSO: True cuando se acerca desde abajo
            'distance_to_target': distance_to_target,   # INVERSO: Positivo = falta, Negativo = superado
            'equity_change': equity_change,
            'equity_change_pct': equity_change_pct,
            'warning_threshold': warning_threshold,
            'warning_percentage': warning_percentage
        }

    @staticmethod
    def calculate_target_distance(current_equity: float, target_equity: float,
                                initial_equity: float) -> Dict[str, Any]:
        """
        Calcular distancia al target de ganancia - LOGICA INVERSA A DRAWDOWN.

        Args:
            current_equity: Equity actual
            target_equity: Target de ganancia
            initial_equity: Equity inicial

        Returns:
            Dict con metricas de distancia
        """
        # Distancia al target (positivo = falta, negativo = superado)
        distance = target_equity - current_equity

        # Progreso hacia el target
        target_profit = target_equity - initial_equity
        current_profit = current_equity - initial_equity
        progress_pct = (current_profit / target_profit * 100) if target_profit > 0 else 0

        return {
            'distance_to_target': distance,
            'progress_percentage': progress_pct,
            'is_at_target': current_equity >= target_equity,  # INVERSO: >= en lugar de <=
            'remaining_profit_needed': max(0, distance)
        }

    @staticmethod
    def calculate_protection_metrics(current_equity: float, target_equity: float,
                                   initial_equity: float, warning_threshold: float = 0.95) -> Dict[str, Any]:
        """
        Calcular metricas completas para proteccion de ganancia.

        Args:
            current_equity: Equity actual
            target_equity: Target de ganancia
            initial_equity: Equity inicial
            warning_threshold: Threshold para warning

        Returns:
            Dict con metricas completas para UI
        """
        # Metricas basicas de ganancia
        profit_metrics = ProfitCalculator.calculate_profit_metrics(
            current_equity, initial_equity, target_equity, warning_threshold
        )

        # Metricas de distancia
        distance_metrics = ProfitCalculator.calculate_target_distance(
            current_equity, target_equity, initial_equity
        )

        # Combinar todas las metricas
        combined_metrics = {**profit_metrics, **distance_metrics}

        # Metricas adicionales para display
        combined_metrics['total_gain'] = current_equity - initial_equity
        combined_metrics['total_gain_pct'] = ((current_equity - initial_equity) / initial_equity * 100) if initial_equity > 0 else 0
        combined_metrics['secured_profit'] = max(0, current_equity - target_equity) if current_equity >= target_equity else 0

        return combined_metrics