#!/usr/bin/env python3
"""
Simple MT5 Connector - Conector minimalista para MT5
===================================================

Conector simple y directo para MetaTrader 5.
"""

import MetaTrader5 as mt5
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime


class SimpleMT5Connector:
    """Conector simple para MT5."""

    def __init__(self, config: Dict[str, Any]):
        """
        Inicializar conector.

        Args:
            config: Configuración con server, login, password, mt5_path (opcional)
        """
        self.server = config.get('server', '')
        self.login = int(config.get('login', 0))
        self.password = config.get('password', '')
        self.mt5_path = config.get('mt5_path', None)
        self.is_connected = False
        self.logger = logging.getLogger(__name__)

    async def connect(self) -> bool:
        """Conectar a MT5 (método async para compatibilidad)."""
        return self.connect_sync()

    def connect_sync(self) -> bool:
        """
        Conectar a MT5 de forma sincrónica.

        Returns:
            True si conectó exitosamente
        """
        try:
            # Inicializar MT5
            if self.mt5_path:
                if not mt5.initialize(path=self.mt5_path):
                    self.logger.error(f"No se pudo inicializar MT5 en: {self.mt5_path}")
                    return False
            else:
                if not mt5.initialize():
                    self.logger.error("No se pudo inicializar MT5")
                    return False

            # Login a la cuenta
            if not mt5.login(self.login, password=self.password, server=self.server):
                error = mt5.last_error()
                self.logger.error(f"Error login MT5: {error}")
                mt5.shutdown()
                return False

            self.is_connected = True
            self.logger.info(f"Conectado a MT5: {self.server} (login: {self.login})")
            return True

        except Exception as e:
            self.logger.error(f"Error conectando a MT5: {e}")
            return False

    def get_account_info(self) -> Optional[Dict[str, Any]]:
        """
        Obtener información de la cuenta.

        Returns:
            Dict con balance, equity, etc.
        """
        try:
            if not self.is_connected:
                return None

            account_info = mt5.account_info()
            if not account_info:
                return None

            return {
                'balance': account_info.balance,
                'equity': account_info.equity,
                'margin': account_info.margin,
                'margin_free': account_info.margin_free,
                'margin_level': account_info.margin_level,
                'profit': account_info.profit,
                'server': account_info.server,
                'currency': account_info.currency,
                'leverage': account_info.leverage,
                'trade_allowed': account_info.trade_allowed
            }

        except Exception as e:
            self.logger.error(f"Error obteniendo account info: {e}")
            return None

    async def get_open_positions(self) -> List:
        """Obtener posiciones abiertas (async para compatibilidad)."""
        return self.get_positions_sync()

    def get_positions_sync(self) -> List:
        """
        Obtener posiciones abiertas.

        Returns:
            Lista de posiciones
        """
        try:
            if not self.is_connected:
                return []

            positions = mt5.positions_get()
            if positions is None:
                return []

            return list(positions)

        except Exception as e:
            self.logger.error(f"Error obteniendo posiciones: {e}")
            return []

    async def get_pending_orders(self) -> List:
        """Obtener órdenes pendientes (async para compatibilidad)."""
        return self.get_orders_sync()

    def get_orders_sync(self) -> List:
        """
        Obtener órdenes pendientes.

        Returns:
            Lista de órdenes
        """
        try:
            if not self.is_connected:
                return []

            orders = mt5.orders_get()
            if orders is None:
                return []

            return list(orders)

        except Exception as e:
            self.logger.error(f"Error obteniendo órdenes: {e}")
            return []

    async def disconnect(self) -> bool:
        """Desconectar de MT5 (async para compatibilidad)."""
        return self.disconnect_sync()

    def disconnect_sync(self) -> bool:
        """
        Desconectar de MT5.

        Returns:
            True si desconectó correctamente
        """
        try:
            if self.is_connected:
                mt5.shutdown()
                self.is_connected = False
                self.logger.info("Desconectado de MT5")
            return True

        except Exception as e:
            self.logger.error(f"Error desconectando MT5: {e}")
            return False

    def __del__(self):
        """Destructor - asegurar desconexión."""
        try:
            if self.is_connected:
                self.disconnect_sync()
        except:
            pass
