#!/usr/bin/env python3
"""
DASHBOARD FORMATTER - Sistema unificado de formateo para filtros
================================================================

Componente unificado que combina:
- CompactDashboardFormatter (dashboards compactos 12-15 lineas)
- DisplayFormatter (utilidades auxiliares)

NUEVO en v2.1.1: Fusion de ambos formatters en un solo archivo.

Autor: AUTRADE Development Team
Version: 2.1.1 (Unificado)
"""

from datetime import datetime
from typing import Dict, Any, List, Optional


class DashboardFormatter:
    """
    Formateador unificado de dashboards para filtros Guardian.

    Combina funcionalidad de CompactDashboardFormatter y DisplayFormatter.
    """

    # Caracteres de borde ASCII (compatibles con Windows)
    TOP_LEFT = "+"
    TOP_RIGHT = "+"
    BOTTOM_LEFT = "+"
    BOTTOM_RIGHT = "+"
    HORIZONTAL = "="
    VERTICAL = "|"
    LEFT_T = "+"
    RIGHT_T = "+"

    # Ancho fijo del dashboard
    WIDTH = 57  # Total ancho incluyendo bordes
    INNER_WIDTH = WIDTH - 4  # Ancho interno (sin bordes y espacios)

    # ==========================================================================
    # DASHBOARDS COMPACTOS (PRINCIPAL)
    # ==========================================================================

    @staticmethod
    def create_compact_display(config: Dict[str, Any]) -> str:
        """
        Crear dashboard compacto unificado (12-15 lineas).

        Este es el metodo PRINCIPAL para dashboards de filtros.

        Args:
            config: Configuracion del dashboard
                - filter_name: Nombre del filtro
                - status: Estado (OK/WARNING/PROTECCION/etc)
                - values: Dict con valores clave (max 4)
                - progress: Dict con info de progreso (percentage, label, remaining)
                - config_info: Dict con configuracion (action, close, reset)
                - alert: Mensaje de alerta opcional

        Returns:
            str: Dashboard formateado
        """
        lines = []

        # 1. Header
        lines.extend(DashboardFormatter._build_header(
            config.get('filter_name', 'UNKNOWN'),
            config.get('status', 'OK')
        ))

        # 2. Valores clave
        lines.extend(DashboardFormatter._build_values_section(
            config.get('values', {})
        ))

        # 3. Progreso
        lines.extend(DashboardFormatter._build_progress_section(
            config.get('progress', {})
        ))

        # 4. Configuracion
        lines.extend(DashboardFormatter._build_config_section(
            config.get('config_info', {})
        ))

        # 5. Alerta (opcional)
        alert = config.get('alert')
        if alert:
            lines.extend(DashboardFormatter._build_alert_section(alert))

        # Footer
        lines.append(f"{DashboardFormatter.BOTTOM_LEFT}{DashboardFormatter.HORIZONTAL * (DashboardFormatter.WIDTH - 2)}{DashboardFormatter.BOTTOM_RIGHT}")

        return "\n".join(lines)

    @staticmethod
    def _build_header(filter_name: str, status: str) -> List[str]:
        """Construir header del dashboard."""
        lines = []

        # Top border
        lines.append(f"{DashboardFormatter.TOP_LEFT}{DashboardFormatter.HORIZONTAL * (DashboardFormatter.WIDTH - 2)}{DashboardFormatter.TOP_RIGHT}")

        # Title line
        title = f"{filter_name} - Estado: {status}"
        padding = DashboardFormatter.INNER_WIDTH - len(title)
        lines.append(f"{DashboardFormatter.VERTICAL}  {title}{' ' * padding}  {DashboardFormatter.VERTICAL}")

        # Separator
        lines.append(f"{DashboardFormatter.LEFT_T}{DashboardFormatter.HORIZONTAL * (DashboardFormatter.WIDTH - 2)}{DashboardFormatter.RIGHT_T}")

        return lines

    @staticmethod
    def _build_values_section(values: Dict[str, Any]) -> List[str]:
        """Construir seccion de valores clave (max 4 valores en 2 lineas)."""
        lines = []

        # Section title
        lines.append(f"{DashboardFormatter.VERTICAL}  VALORES CLAVE{' ' * (DashboardFormatter.INNER_WIDTH - 13)}  {DashboardFormatter.VERTICAL}")

        # Convert values to list
        items = list(values.items())

        if not items:
            lines.append(f"{DashboardFormatter.VERTICAL}    Sin datos{' ' * (DashboardFormatter.INNER_WIDTH - 13)}  {DashboardFormatter.VERTICAL}")
        else:
            # First line (first 2 values)
            line1_items = items[:2]
            line1_parts = []
            for key, value in line1_items:
                formatted_value = DashboardFormatter._format_value(value)
                line1_parts.append(f"{key}: {formatted_value}")

            line1 = "  - " + "   - ".join(line1_parts)
            padding1 = DashboardFormatter.INNER_WIDTH - len(line1)
            lines.append(f"{DashboardFormatter.VERTICAL}  {line1}{' ' * padding1}  {DashboardFormatter.VERTICAL}")

            # Second line (next 2 values if exist)
            if len(items) > 2:
                line2_items = items[2:4]
                line2_parts = []
                for key, value in line2_items:
                    formatted_value = DashboardFormatter._format_value(value)
                    line2_parts.append(f"{key}: {formatted_value}")

                line2 = "  - " + "   - ".join(line2_parts)
                padding2 = DashboardFormatter.INNER_WIDTH - len(line2)
                lines.append(f"{DashboardFormatter.VERTICAL}  {line2}{' ' * padding2}  {DashboardFormatter.VERTICAL}")

        # Separator
        lines.append(f"{DashboardFormatter.LEFT_T}{DashboardFormatter.HORIZONTAL * (DashboardFormatter.WIDTH - 2)}{DashboardFormatter.RIGHT_T}")

        return lines

    @staticmethod
    def _build_progress_section(progress: Dict[str, Any]) -> List[str]:
        """Construir seccion de progreso con barra visual."""
        lines = []

        # Section title
        label = progress.get('label', 'PROGRESO')
        lines.append(f"{DashboardFormatter.VERTICAL}  {label}{' ' * (DashboardFormatter.INNER_WIDTH - len(label))}  {DashboardFormatter.VERTICAL}")

        # Progress bar (usando caracteres ASCII compatibles con Windows)
        percentage = float(progress.get('percentage', 0))
        percentage = max(0, min(100, percentage))  # Clamp 0-100

        bar_length = 30
        filled = int((percentage / 100) * bar_length)
        bar = "#" * filled + "-" * (bar_length - filled)  # ASCII compatible
        bar_line = f"  [{bar}] {percentage:.1f}%"
        padding_bar = DashboardFormatter.INNER_WIDTH - len(bar_line)
        lines.append(f"{DashboardFormatter.VERTICAL}  {bar_line}{' ' * padding_bar}  {DashboardFormatter.VERTICAL}")

        # Stats line
        remaining = progress.get('remaining')
        remaining_label = progress.get('remaining_label', 'Faltante')

        if remaining is not None:
            formatted_remaining = DashboardFormatter._format_value(remaining)
            stats_line = f"  Completado: {percentage:.1f}% | {remaining_label}: {formatted_remaining}"
        else:
            stats_line = f"  Completado: {percentage:.1f}%"

        padding_stats = DashboardFormatter.INNER_WIDTH - len(stats_line)
        lines.append(f"{DashboardFormatter.VERTICAL}  {stats_line}{' ' * padding_stats}  {DashboardFormatter.VERTICAL}")

        # Separator
        lines.append(f"{DashboardFormatter.LEFT_T}{DashboardFormatter.HORIZONTAL * (DashboardFormatter.WIDTH - 2)}{DashboardFormatter.RIGHT_T}")

        return lines

    @staticmethod
    def _build_config_section(config_info: Dict[str, Any]) -> List[str]:
        """Construir seccion de configuracion (una linea compacta)."""
        lines = []

        # Build compact config line
        action = config_info.get('action', 'N/A')
        close = config_info.get('close', 'N/A')
        reset = config_info.get('reset', 'N/A')

        config_line = f"  CONFIG: Accion: {action} | Cierre: {close} | Reset: {reset}"
        padding = DashboardFormatter.INNER_WIDTH - len(config_line)
        lines.append(f"{DashboardFormatter.VERTICAL}  {config_line}{' ' * padding}  {DashboardFormatter.VERTICAL}")

        return lines

    @staticmethod
    def _build_alert_section(alert: str) -> List[str]:
        """Construir seccion de alerta (opcional)."""
        lines = []

        # Separator before alert
        lines.append(f"{DashboardFormatter.LEFT_T}{DashboardFormatter.HORIZONTAL * (DashboardFormatter.WIDTH - 2)}{DashboardFormatter.RIGHT_T}")

        # Alert message (truncate if too long)
        max_alert_len = DashboardFormatter.INNER_WIDTH - 9  # "  ALERTA: "
        if len(alert) > max_alert_len:
            alert = alert[:max_alert_len - 3] + "..."

        alert_line = f"  ALERTA: {alert}"
        padding = DashboardFormatter.INNER_WIDTH - len(alert_line)
        lines.append(f"{DashboardFormatter.VERTICAL}  {alert_line}{' ' * padding}  {DashboardFormatter.VERTICAL}")

        return lines

    @staticmethod
    def _format_value(value: Any) -> str:
        """Formatear valor para display compacto."""
        if isinstance(value, float):
            # Si es un valor monetario grande, usar formato con comas
            if abs(value) >= 1000:
                return f"${value:,.2f}"
            # Si es porcentaje o valor pequeno
            elif abs(value) < 1:
                return f"{value:.4f}"
            else:
                return f"${value:.2f}"
        elif isinstance(value, int):
            if abs(value) >= 1000:
                return f"${value:,}"
            return str(value)
        else:
            return str(value)

    # ==========================================================================
    # UTILIDADES AUXILIARES (del DisplayFormatter original)
    # ==========================================================================

    @staticmethod
    def create_status_display(filter_data: Dict[str, Any]) -> str:
        """
        Status display simple para filtros.

        Args:
            filter_data: Datos del filtro para status
                - filter_name: Nombre del filtro
                - protection_active: Si proteccion esta activa
                - current_loss: Perdida actual (opcional)
                - max_loss_threshold: Limite maximo (opcional)
                - time_until_reset: Tiempo hasta reset (opcional)

        Returns:
            str: Status formateado
        """
        try:
            filter_name = filter_data.get('filter_name', 'UNKNOWN')
            protection_active = filter_data.get('protection_active', False)
            current_loss = filter_data.get('current_loss', 0)
            max_loss_threshold = filter_data.get('max_loss_threshold', 0)
            time_until_reset = filter_data.get('time_until_reset', 'N/A')

            if not protection_active:
                if max_loss_threshold > 0:
                    loss_pct = (current_loss / max_loss_threshold * 100)
                    return f"NORMAL - {loss_pct:.1f}% del limite usado"
                else:
                    return "NORMAL - Inicializando"
            else:
                return f"PROTECCION ACTIVA - Reset en {time_until_reset}"

        except Exception:
            return "ERROR EN STATUS"

    @staticmethod
    def format_metrics_table(metrics: Dict[str, Any], title: str = "METRICAS") -> List[str]:
        """
        Tabla de metricas formateada.

        Args:
            metrics: Diccionario de metricas
            title: Titulo de la tabla

        Returns:
            List[str]: Lineas de la tabla formateada
        """
        try:
            lines = []
            lines.append(f"[{title}]")
            lines.append("+" + "-" * 39 + "+")

            for key, value in metrics.items():
                # Formatear valor segun tipo
                if isinstance(value, float):
                    if abs(value) >= 1000:
                        formatted_value = f"${value:,.2f}"
                    else:
                        formatted_value = f"{value:.2f}"
                elif isinstance(value, int):
                    formatted_value = str(value)
                else:
                    formatted_value = str(value)

                # Truncar si es muy largo
                line = f"| {key}: {formatted_value}".ljust(39) + " |"
                if len(line) > 41:
                    line = line[:38] + "... |"
                lines.append(line)

            lines.append("+" + "-" * 39 + "+")

            return lines

        except Exception:
            return [f"[{title}] ERROR EN FORMATEO"]

    @staticmethod
    def create_simple_banner(text: str, width: int = 60) -> str:
        """
        Crear banner simple para separar secciones.

        Args:
            text: Texto del banner
            width: Ancho del banner

        Returns:
            str: Banner formateado
        """
        try:
            padding = max(0, (width - len(text) - 2) // 2)
            banner = "=" * width
            title_line = f"{'=' * padding} {text} {'=' * padding}"

            # Ajustar si no cuadra exacto
            if len(title_line) < width:
                title_line += "=" * (width - len(title_line))
            elif len(title_line) > width:
                title_line = title_line[:width]

            return f"{banner}\n{title_line}\n{banner}"

        except Exception:
            return f"{'=' * width}\n{text}\n{'=' * width}"


# Alias de compatibilidad
CompactDashboardFormatter = DashboardFormatter
DisplayFormatter = DashboardFormatter
