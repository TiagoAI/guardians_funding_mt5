"""
Broker Detection Utilities
==========================

Sistema centralizado para detectar brokers basado en servidores MT5.
Mantiene un mapeo consistente en todo el proyecto.
"""

from typing import Dict, Optional


class BrokerDetector:
    """Detector centralizado de brokers basado en servidores MT5."""

    # Mapeo centralizado de servidores a brokers
    BROKER_MAPPINGS = {
        'darwinex': 'Darwinex',
        'ftmo': 'FTMO',
        'vtmarkets': 'VT Markets',
        'icmarkets': 'IC Markets',
        'fxpro': 'FxPro',
        'exness': 'Exness',
        'pepperstone': 'Pepperstone',
        'axitrader': 'AxiTrader',
        'fxtm': 'FXTM',
        'xm': 'XM',
        'alpari': 'Alpari',
        'roboforex': 'RoboForex',
        'hotforex': 'HotForex',
        'tickmill': 'Tickmill',
        'fbs': 'FBS',
        'admiralmarkets': 'Admiral Markets',
        'oanda': 'OANDA',
        'ig': 'IG Markets',
        # Agregar más brokers según se necesiten
    }

    @classmethod
    def detect_broker(cls, server: str) -> str:
        """
        Detectar broker basado en el nombre del servidor MT5.

        Args:
            server: Nombre del servidor MT5 (ej: 'VTMarkets-Demo')

        Returns:
            Nombre del broker o 'Unknown' si no se detecta
        """
        if not server:
            return 'Unknown'

        server_lower = server.lower()

        # Buscar coincidencias en el servidor
        for key, broker_name in cls.BROKER_MAPPINGS.items():
            if key in server_lower:
                return broker_name

        # Si no se encuentra, extraer del dominio
        try:
            # Ejemplo: liveUK-mt5.darwinex.com -> darwinex
            parts = server.split('.')
            if len(parts) >= 2:
                domain_part = parts[-2]  # darwinex de liveUK-mt5.darwinex.com
                return domain_part.capitalize()
        except:
            pass

        return 'Unknown'

    @classmethod
    def add_broker_mapping(cls, server_key: str, broker_name: str) -> None:
        """
        Agregar nuevo mapeo de broker dinámicamente.

        Args:
            server_key: Parte del servidor que identifica al broker (en minúsculas)
            broker_name: Nombre completo del broker
        """
        cls.BROKER_MAPPINGS[server_key.lower()] = broker_name

    @classmethod
    def get_all_supported_brokers(cls) -> Dict[str, str]:
        """
        Obtener todos los brokers soportados.

        Returns:
            Diccionario con mapeo servidor_key -> broker_name
        """
        return cls.BROKER_MAPPINGS.copy()


# Función de conveniencia para uso directo
def detect_broker_from_server(server: str) -> str:
    """
    Función de conveniencia para detectar broker.

    Args:
        server: Nombre del servidor MT5

    Returns:
        Nombre del broker
    """
    return BrokerDetector.detect_broker(server)


# Para facilitar imports
__all__ = ['BrokerDetector', 'detect_broker_from_server']