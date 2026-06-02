#!/usr/bin/env python3
"""
TIME MANAGER - Gestión completa de tiempo y timezones
====================================================

Componente extraído del MaxLossDaily filter para manejo avanzado
de tiempo, timezones y resets diarios en filtros.

Autor: AUTRADE Development Team
Versión: 2.1.0
"""

import logging
from datetime import datetime, timezone, timedelta, time
from typing import Optional


class TimeManager:
    """Gestión completa de tiempo y timezones para filtros."""

    def __init__(self, timezone_type: str = 'UTC', reset_time: str = '00:00'):
        """
        Inicializar TimeManager.

        Args:
            timezone_type: Tipo de timezone ('UTC', 'local', 'broker')
            reset_time: Hora de reset en formato HH:MM
        """
        self.timezone_type = timezone_type
        self.reset_time_str = reset_time
        self.reset_hour, self.reset_minute = self._parse_reset_time()

        # Cache para optimización
        self._cached_timezone = self._get_timezone_for_reset()
        self._reset_time_cache = {}  # Cache: date_string -> datetime

    def _parse_reset_time(self) -> tuple:
        """
        Parse de hora de reset.
        Extraído de MaxLossDaily._parse_reset_time()

        Returns:
            tuple: (hora, minuto)
        """
        try:
            reset_time = time.fromisoformat(self.reset_time_str + ':00')
            return reset_time.hour, reset_time.minute
        except ValueError:
            # Fallback a medianoche si formato inválido
            return 0, 0

    def get_current_time(self) -> datetime:
        """
        Obtener tiempo actual según configuración de timezone.
        Extraído de MaxLossDaily._get_current_time()

        Returns:
            datetime: Tiempo actual según timezone configurado
        """
        if self.timezone_type == 'UTC':
            return datetime.now(timezone.utc)
        elif self.timezone_type == 'local':
            return datetime.now()  # Hora local del sistema
        elif self.timezone_type == 'broker':
            # Obtener tiempo real del servidor MT5 del broker
            return self._get_mt5_server_time()
        else:
            return datetime.now(timezone.utc)

    def _get_mt5_server_time(self) -> datetime:
        """
        Obtener tiempo actual del servidor MT5 del broker.
        Extraído de MaxLossDaily._get_mt5_server_time()

        Returns:
            datetime: Tiempo del servidor MT5 o UTC como fallback
        """
        try:
            import MetaTrader5 as mt5

            # Verificar conexión MT5
            if not mt5.initialize():
                return datetime.now(timezone.utc)

            # Obtener tick más reciente para extraer timestamp del servidor
            # Usar un símbolo común que siempre tenga datos
            symbols_to_try = ['EURUSD', 'GBPUSD', 'USDJPY', 'USDCHF']

            for symbol in symbols_to_try:
                tick = mt5.symbol_info_tick(symbol)
                if tick and tick.time > 0:
                    # El timestamp del tick representa el tiempo del servidor
                    server_time = datetime.fromtimestamp(tick.time)
                    mt5.shutdown()
                    return server_time

            # Si no se pudo obtener tick, usar tiempo UTC como fallback
            mt5.shutdown()
            return datetime.now(timezone.utc)

        except Exception:
            return datetime.now(timezone.utc)

    def _get_timezone_for_reset(self):
        """
        Obtener timezone object para cálculos de reset.
        Extraído de MaxLossDaily._get_timezone_for_reset()

        Returns:
            timezone: Objeto timezone o None para local
        """
        if self.timezone_type == 'UTC':
            return timezone.utc
        elif self.timezone_type == 'local':
            return None  # timezone local del sistema
        elif self.timezone_type == 'broker':
            # Para broker timezone, no usar timezone object fijo
            # sino obtener el tiempo directamente del servidor MT5
            return None  # Se maneja directamente en _get_today_reset_time
        else:
            return timezone.utc

    def is_new_day(self, current_day: str, current_time: datetime, reset_executed: bool) -> bool:
        """
        Verificar si es un nuevo día según hora de reset.
        Extraído de MaxLossDaily._is_new_day() - EXACTAMENTE como backup original.

        Args:
            current_day: Día actual en formato YYYY-MM-DD
            current_time: Tiempo actual
            reset_executed: Si ya se ejecutó reset

        Returns:
            bool: True si es un nuevo día para reset
        """
        reset_time = self._get_today_reset_time(current_time.date())

        # Verificar si pasó la hora de reset
        if current_time >= reset_time:
            # Si nunca se ha ejecutado reset hoy
            if not reset_executed:
                return True
            else:
                # Permitir reset si la hora:minuto coincide exactamente
                current_time_str = current_time.strftime("%H:%M")
                if current_time_str == self.reset_time_str:
                    return True

                # Ventana de tiempo para no perder el reset (±1 minuto)
                reset_datetime = self._get_today_reset_time(current_time.date())
                time_diff = abs((current_time - reset_datetime).total_seconds())
                if time_diff <= 60:
                    return True

        return False


    def _get_today_reset_time(self, date) -> datetime:
        """
        Obtener datetime de reset para la fecha dada (con cache).
        Extraído de MaxLossDaily._get_today_reset_time()

        Args:
            date: Fecha para la cual calcular el reset time

        Returns:
            datetime: Tiempo de reset para la fecha
        """
        # Verificar cache primero
        date_str = date.isoformat()
        if date_str in self._reset_time_cache:
            return self._reset_time_cache[date_str]

        # Calcular y cachear
        if self._cached_timezone:
            # UTC o timezone específico - devolver timezone-aware
            result = datetime.combine(date, time(self.reset_hour, self.reset_minute), self._cached_timezone)
        else:
            # Timezone local o broker - devolver timezone-naive
            result = datetime.combine(date, time(self.reset_hour, self.reset_minute))

        # Guardar en cache (máximo 3 fechas para evitar crecimiento infinito)
        if len(self._reset_time_cache) >= 3:
            # Limpiar cache viejo
            oldest_key = min(self._reset_time_cache.keys())
            del self._reset_time_cache[oldest_key]

        self._reset_time_cache[date_str] = result
        return result

    def get_time_until_reset(self, current_time: Optional[datetime] = None) -> str:
        """
        Calcular tiempo hasta próximo reset.
        Extraído de MaxLossDaily.get_time_until_reset() - EXACTAMENTE como backup original.

        Args:
            current_time: Tiempo actual (opcional, se obtiene automáticamente)

        Returns:
            str: Tiempo formateado hasta próximo reset
        """
        try:
            if current_time is None:
                current_time = self.get_current_time()

            current_date = current_time.date()

            # Reset de hoy
            today_reset = self._get_today_reset_time(current_date)

            # Si ya pasó el reset de hoy, calcular para mañana
            if current_time >= today_reset:
                tomorrow = current_date + timedelta(days=1)
                next_reset = self._get_today_reset_time(tomorrow)
            else:
                next_reset = today_reset

            # Ensure both datetimes have same timezone awareness for subtraction
            if current_time.tzinfo is not None and next_reset.tzinfo is None:
                # current_time is timezone-aware, next_reset is naive - should not happen with current logic
                next_reset = next_reset.replace(tzinfo=current_time.tzinfo)
            elif current_time.tzinfo is None and next_reset.tzinfo is not None:
                # current_time is naive, next_reset is timezone-aware - convert current_time
                current_time = current_time.replace(tzinfo=next_reset.tzinfo)

            time_diff = next_reset - current_time

            # Formatear tiempo
            hours, remainder = divmod(int(time_diff.total_seconds()), 3600)
            minutes, _ = divmod(remainder, 60)

            return f"{hours}h {minutes}m"

        except Exception:
            return "N/A"

    def is_valid_time_format(self, time_str: str) -> bool:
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

    def get_current_day_string(self, current_time: Optional[datetime] = None) -> str:
        """
        Obtener día actual en formato string YYYY-MM-DD.

        Args:
            current_time: Tiempo actual (opcional)

        Returns:
            str: Día en formato YYYY-MM-DD
        """
        if current_time is None:
            current_time = self.get_current_time()
        return current_time.strftime("%Y-%m-%d")

    def calculate_time_diff_seconds(self, time1: datetime, time2: datetime) -> float:
        """
        Calcular diferencia en segundos entre dos tiempos.

        Args:
            time1: Primer tiempo
            time2: Segundo tiempo

        Returns:
            float: Diferencia en segundos
        """
        return abs((time2 - time1).total_seconds())

    def get_timezone_info(self) -> dict:
        """
        Obtener información sobre la configuración de timezone.

        Returns:
            dict: Información de timezone
        """
        return {
            'timezone_type': self.timezone_type,
            'reset_time': self.reset_time_str,
            'reset_hour': self.reset_hour,
            'reset_minute': self.reset_minute,
            'current_time': self.get_current_time().isoformat(),
            'time_until_reset': self.get_time_until_reset()
        }