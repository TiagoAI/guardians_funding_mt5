#!/usr/bin/env python3
"""
ACCOUNT MONITOR - Monitor de cuentas MT5 en tiempo real
=====================================================

Monitor específico de cuentas MT5 reutilizando exactamente
el sistema de connectors existente de AUTRADE.

Funcionalidades:
- Selección de cuentas MT5 (UI idéntica a backtesting)
- Conexión a MT5 usando connectors existentes
- Obtención de datos en tiempo real con cache TTL
- Reconexión automática en caso de fallos
- Optimización para operación 24/7

Autor: AUTRADE Development Team
Versión: 2.1.0
"""

import os
import json
import time
import threading
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from pathlib import Path

# Imports locales al package
from ..config import GuardianConfig
import sys
from pathlib import Path

# Agregar utils al path si no está
_package_root = Path(__file__).parent.parent.parent
if str(_package_root) not in sys.path:
    sys.path.insert(0, str(_package_root))

from utils.broker_detection import detect_broker_from_server


class AccountMonitor:
    """Monitor de cuentas MT5 en tiempo real."""

    def __init__(self, guardian_config: GuardianConfig):
        """
        Inicializar monitor de cuentas.

        Args:
            guardian_config: Configuración del guardian
        """
        self.guardian_config = guardian_config
        self.selected_account_id: Optional[str] = None
        self.selected_account_config: Optional[Dict[str, Any]] = None
        self.mt5_connector = None
        self.is_connected = False

        # Cache de datos con TTL dinamico
        self._data_cache: Dict[str, Any] = {}
        self._cache_timestamp: Optional[datetime] = None
        self._cache_ttl_seconds = 60  # 1 minuto de cache por defecto
        self._cache_ttl_critical = 1   # 1 segundo en modo critico
        self._cache_ttl_active = 5     # 5 segundos en modo activo
        self._cache_ttl_normal = 60    # 60 segundos en modo normal
        self._is_in_critical_mode = False  # Flag para modo critico

        # Métricas de cache para debugging/optimización
        self._cache_hits = 0
        self._cache_misses = 0

        # Thread safety
        self._lock = threading.RLock()

        # Logger
        self.logger = logging.getLogger(__name__)

        # Configuracion
        self._load_cache_config()

        # Directorio de cuentas (relativo al package)
        self.accounts_dir = _package_root / 'data' / 'accounts'

    def _load_cache_config(self):
        """Cargar configuración de cache."""
        try:
            resource_config = self.guardian_config.get_resource_config()
            self._cache_ttl_seconds = resource_config.get('cache_ttl_seconds', 60)
        except Exception as e:
            self.logger.warning(f"Error cargando config cache, usando defaults: {str(e)}")

    def load_available_accounts(self) -> List[Dict[str, Any]]:
        """
        Cargar cuentas MT5 disponibles desde config.json local.

        Returns:
            Lista de cuentas disponibles con metadata
        """
        try:
            # Buscar config.json local (nueva estructura simplificada)
            config_file = self.accounts_dir / 'config.json'

            if not config_file.exists():
                self.logger.warning(f"Archivo de configuración no encontrado: {config_file}")
                return []

            with open(config_file, 'r', encoding='utf-8') as f:
                config_data = json.load(f)

            # Extraer cuentas (todas las keys excepto configuracion_global)
            available_accounts = []

            for account_key, account_info in config_data.items():
                if account_key == 'configuracion_global':
                    continue

                if not isinstance(account_info, dict):
                    continue

                # Extraer nombre y datos MT5
                account_name = account_info.get('nombre', account_key)
                mt5_data = account_info.get('mt5', {})

                # Extraer broker del server
                server = mt5_data.get('server', '')
                broker = self._extract_broker_from_server(server)

                # Desencriptar credenciales si es necesario
                decrypted_config = self._decrypt_account_config(account_info)

                available_accounts.append({
                    'account_id': account_key,
                    'name': account_name,
                    'description': account_info.get('description', ''),
                    'broker': broker,
                    'server': server,
                    'enabled': account_info.get('enabled', True),
                    'is_active': False,  # No hay concepto de cuenta activa en config simple
                    'config': decrypted_config
                })

            self.logger.debug(f"Cuentas MT5 cargadas: {len(available_accounts)}")
            return available_accounts

        except Exception as e:
            self.logger.error(f"Error cargando cuentas MT5: {str(e)}")
            return []

    def _extract_broker_from_server(self, server: str) -> str:
        """
        Extraer nombre del broker del servidor MT5.

        Uses centralized broker detection utility.
        """
        return detect_broker_from_server(server)

    def _decrypt_account_config(self, account_config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Desencriptar configuración de cuenta si es necesario.

        Args:
            account_config: Configuración de cuenta (posiblemente encriptada)

        Returns:
            Configuración con credenciales desencriptadas
        """
        try:
            # Hacer copia para no modificar el original
            decrypted_config = account_config.copy()

            # Verificar si hay credenciales MT5 encriptadas
            if 'mt5' in decrypted_config:
                mt5_config = decrypted_config['mt5'].copy()

                # Solo desencriptar si está marcada como encriptada
                if mt5_config.get('password_encrypted', False):
                    # Import local del credential manager del package
                    try:
                        from utils.security import get_credential_manager
                    except ImportError:
                        # Fallback: password no encriptado (modo VPS sin encriptación)
                        self.logger.warning("Credential manager no disponible, usando password directo")
                        return decrypted_config

                    credential_manager = get_credential_manager()
                    encrypted_password = mt5_config['password']

                    try:
                        decrypted_password = credential_manager.decrypt_value(encrypted_password)
                        mt5_config['password'] = decrypted_password
                        # Remover flag de encriptación en la copia
                        mt5_config.pop('password_encrypted', None)

                        decrypted_config['mt5'] = mt5_config

                    except Exception as e:
                        self.logger.error(f"Error desencriptando credenciales: {str(e)}")
                        # En caso de error, devolver configuración original
                        return account_config

            return decrypted_config

        except Exception as e:
            self.logger.error(f"Error en desencriptación de configuración: {str(e)}")
            return account_config

    def select_account_interactive(self) -> Optional[str]:
        """
        Selección interactiva de cuenta MT5 - UI IDÉNTICA a backtesting.

        Returns:
            account_id de la cuenta seleccionada o None si canceló
        """
        accounts = self.load_available_accounts()

        if not accounts:
            print("[ERROR] No hay cuentas MT5 configuradas")
            print("   Configure cuentas MT5 usando el Account Manager")
            return None

        if len(accounts) == 1:
            # Solo una cuenta - usar automáticamente
            selected = accounts[0]
            print(f"[OK] Usando única cuenta MT5: {selected['name']}")
            return self.select_account(selected['account_id'])

        # Múltiples cuentas - mostrar selección
        print("\n=== SELECCIÓN DE CUENTA MT5 ===")
        print("\nCuentas MT5 disponibles:")

        for i, account in enumerate(accounts, 1):
            status = " [ACTIVA]" if account['is_active'] else ""
            description = account['description']
            broker = account['broker']
            print(f"{i}. {account['name']} - {broker}{status}")
            if description:
                print(f"   {description}")

        print("0. Cancelar")

        while True:
            try:
                choice = input("\nSelecciona cuenta (número): ").strip()

                if choice == "0":
                    print("Selección cancelada")
                    return None

                choice_num = int(choice)
                if 1 <= choice_num <= len(accounts):
                    selected = accounts[choice_num - 1]
                    print(f"\n[OK] Cuenta seleccionada: {selected['name']}")
                    print(f"[INFO] Broker: {selected['broker']}")
                    print(f"[INFO] Server: {selected['server']}")

                    return self.select_account(selected['account_id'])
                else:
                    print(f"[ERROR] Selección inválida. Escoge entre 1-{len(accounts)} o 0")

            except ValueError:
                print("[ERROR] Ingresa un número válido")
            except KeyboardInterrupt:
                print("\nSelección cancelada")
                return None

    def select_account(self, account_id: str) -> Optional[str]:
        """
        Seleccionar cuenta específica por ID.

        Args:
            account_id: ID de la cuenta a seleccionar

        Returns:
            account_id si se seleccionó correctamente
        """
        with self._lock:
            try:
                accounts = self.load_available_accounts()

                # Buscar cuenta por ID
                selected_account = None
                for account in accounts:
                    if account['account_id'] == account_id:
                        selected_account = account
                        break

                if not selected_account:
                    self.logger.error(f"Cuenta no encontrada: {account_id}")
                    return None

                # Guardar configuración seleccionada
                self.selected_account_id = account_id
                self.selected_account_config = selected_account['config']

                # Limpiar cache al cambiar cuenta
                self._clear_cache()

                # Desconectar conexión anterior
                self._disconnect()

                self.logger.info(f"Cuenta seleccionada: {account_id}")
                return account_id

            except Exception as e:
                self.logger.error(f"Error seleccionando cuenta {account_id}: {str(e)}")
                return None

    def connect_to_account(self) -> bool:
        """
        Conectar a la cuenta MT5 seleccionada usando connectors existentes.

        Returns:
            True si la conexión fue exitosa
        """
        with self._lock:
            try:
                if not self.selected_account_id or not self.selected_account_config:
                    self.logger.error("No hay cuenta seleccionada")
                    return False

                # Importar connector MT5 simple local
                try:
                    from .simple_mt5_connector import SimpleMT5Connector as MT5Connector
                except ImportError as e:
                    self.logger.error(f"Error importando SimpleMT5Connector: {str(e)}")
                    return False

                # Extraer configuración MT5
                mt5_config = self.selected_account_config.get('mt5', {})
                if not mt5_config:
                    self.logger.error("No hay configuración MT5 en la cuenta seleccionada")
                    self.logger.debug(f"Configuración de cuenta disponible: {list(self.selected_account_config.keys())}")
                    return False

                self.logger.debug(f"Configuración MT5 encontrada: server={mt5_config.get('server', 'N/A')}, login={mt5_config.get('login', 'N/A')}")

                # Crear connector si no existe
                if not self.mt5_connector:
                    self.mt5_connector = MT5Connector(mt5_config)

                # Conectar de forma sincrónica (más simple y directo)
                try:
                    connection_result = self.mt5_connector.connect_sync()

                    if connection_result:
                        self.is_connected = True
                        self.logger.info(f"Conectado a MT5 cuenta: {self.selected_account_id}")
                        return True
                    else:
                        self.is_connected = False
                        self.logger.error("Error conectando a MT5")
                        return False

                except Exception as e:
                    self.is_connected = False
                    self.logger.error(f"Error en conexión: {str(e)}")
                    return False

            except Exception as e:
                self.is_connected = False
                self.logger.error(f"Error en conexión MT5: {str(e)}")
                return False

    def get_account_data(self, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """
        Obtener datos actuales de la cuenta con cache TTL.

        Args:
            force_refresh: Forzar actualización ignorando cache

        Returns:
            Dict con datos de la cuenta o None si error
        """
        with self._lock:
            try:
                # Verificar cache si no se fuerza refresh
                if not force_refresh and self._is_cache_valid():
                    self._cache_hits += 1
                    self.logger.debug(f"Usando datos de cache (hit rate: {self.get_cache_hit_rate():.1f}%)")
                    return self._data_cache.copy()

                # Cache miss - obtener datos frescos
                self._cache_misses += 1

                # Verificar conexión
                if not self.is_connected:
                    if not self.connect_to_account():
                        return None

                # Obtener datos frescos usando connector
                account_data = self._fetch_fresh_data()

                if account_data:
                    # Actualizar cache
                    self._data_cache = account_data
                    self._cache_timestamp = datetime.now()

                    self.logger.debug(f"Datos de cuenta actualizados (hit rate: {self.get_cache_hit_rate():.1f}%)")
                    return account_data.copy()
                else:
                    return None

            except Exception as e:
                self.logger.error(f"Error obteniendo datos de cuenta: {str(e)}")
                return None

    def _fetch_fresh_data(self) -> Optional[Dict[str, Any]]:
        """Obtener datos frescos de MT5 usando connector."""
        try:
            if not self.mt5_connector or not self.is_connected:
                return None

            # Manejar llamadas async en event loop separado
            import asyncio

            try:
                # Obtener información de cuenta usando MT5 directamente para datos completos
                import MetaTrader5 as mt5
                account_info_native = mt5.account_info()
                if not account_info_native:
                    self.logger.warning("No se pudo obtener info de cuenta")
                    return None

                # Obtener posiciones abiertas usando _run_async_safely
                positions = []
                if hasattr(self.mt5_connector, 'get_open_positions'):
                    positions = self._run_async_safely(self.mt5_connector.get_open_positions(), timeout=10)
                    if positions is False:  # Error en async
                        positions = []
                elif hasattr(self.mt5_connector, 'get_positions'):
                    positions = self._run_async_safely(self.mt5_connector.get_positions(), timeout=10)
                    if positions is False:  # Error en async
                        positions = []

                # Obtener ordenes pendientes usando _run_async_safely
                pending_orders = []
                if hasattr(self.mt5_connector, 'get_pending_orders'):
                    pending_orders = self._run_async_safely(self.mt5_connector.get_pending_orders(), timeout=10)
                    if pending_orders is False:  # Error en async
                        pending_orders = []

            except Exception as e:
                self.logger.error(f"Error en llamadas async: {str(e)}")
                return None

            # Calcular métricas adicionales
            total_profit = 0
            if positions:
                for pos in positions:
                    if hasattr(pos, 'profit'):
                        total_profit += getattr(pos, 'profit', 0)
                    elif isinstance(pos, dict):
                        total_profit += pos.get('profit', 0)
            positions_count = len(positions) if positions else 0
            pending_orders_count = len(pending_orders) if pending_orders else 0

            # Usar datos directos de MT5 nativo para información completa
            balance = getattr(account_info_native, 'balance', 0)
            equity = getattr(account_info_native, 'equity', 0)
            margin = getattr(account_info_native, 'margin', 0)
            margin_free = getattr(account_info_native, 'margin_free', 0)
            margin_level = getattr(account_info_native, 'margin_level', 0)
            account_profit = getattr(account_info_native, 'profit', 0)

            # Compilar datos
            account_data = {
                'account_id': self.selected_account_id,
                'timestamp': datetime.now().isoformat(),
                'balance': balance,
                'equity': equity,
                'margin': margin,
                'margin_free': margin_free,
                'margin_level': margin_level,
                'positions_count': positions_count,
                'total_profit': account_profit,  # Usar profit de MT5, no suma de posiciones
                'positions': positions or [],
                'pending_orders_count': pending_orders_count,
                'pending_orders': pending_orders or []
            }

            # Agregar campos opcionales desde datos nativos de MT5
            account_data['server'] = getattr(account_info_native, 'server', '')
            account_data['currency'] = getattr(account_info_native, 'currency', 'USD')
            account_data['leverage'] = getattr(account_info_native, 'leverage', 1)
            account_data['trade_allowed'] = getattr(account_info_native, 'trade_allowed', True)

            return account_data

        except Exception as e:
            self.logger.error(f"Error obteniendo datos frescos: {str(e)}")
            # Debug detallado del error
            import traceback
            self.logger.debug(f"Stack trace: {traceback.format_exc()}")
            return None

    def set_critical_mode(self, is_critical: bool):
        """
        Establecer modo critico para cache.

        En modo critico, el cache TTL es de 1 segundo para datos mas frescos.
        Llamado por Guardian Engine cuando MaxDrawdown esta triggered.

        Args:
            is_critical: True si esta en modo critico
        """
        self._is_in_critical_mode = is_critical
        if is_critical:
            self.logger.debug("[CACHE] Modo CRITICO activado - TTL: 1s")
        else:
            self.logger.debug("[CACHE] Modo NORMAL restaurado - TTL: 60s")

    def _get_dynamic_cache_ttl(self) -> int:
        """
        Obtener TTL dinamico segun estado.

        Returns:
            TTL en segundos
        """
        if self._is_in_critical_mode:
            return self._cache_ttl_critical  # 1 segundo en modo critico

        # Verificar si hay operaciones activas
        if self._data_cache:
            has_operations = (
                self._data_cache.get('positions_count', 0) > 0 or
                self._data_cache.get('pending_orders_count', 0) > 0
            )
            if has_operations:
                return self._cache_ttl_active  # 5 segundos si hay operaciones

        return self._cache_ttl_normal  # 60 segundos modo normal

    def _is_cache_valid(self) -> bool:
        """Verificar si el cache es valido con TTL dinamico."""
        if not self._cache_timestamp or not self._data_cache:
            return False

        elapsed = (datetime.now() - self._cache_timestamp).total_seconds()
        dynamic_ttl = self._get_dynamic_cache_ttl()
        return elapsed < dynamic_ttl

    def _clear_cache(self):
        """Limpiar cache de datos."""
        self._data_cache = {}
        self._cache_timestamp = None

    def get_cache_hit_rate(self) -> float:
        """
        Calcular tasa de aciertos del cache.

        Returns:
            Porcentaje de hits (0-100)
        """
        total = self._cache_hits + self._cache_misses
        if total == 0:
            return 0.0
        return (self._cache_hits / total) * 100

    def get_cache_stats(self) -> Dict[str, Any]:
        """
        Obtener estadísticas detalladas del cache.

        Returns:
            Dict con métricas de cache
        """
        return {
            'hits': self._cache_hits,
            'misses': self._cache_misses,
            'hit_rate': self.get_cache_hit_rate(),
            'current_ttl': self._get_dynamic_cache_ttl(),
            'is_critical_mode': self._is_in_critical_mode,
            'cache_valid': self._is_cache_valid()
        }

    def _run_async_safely(self, coro, timeout=30):
        """
        Ejecutar corrutina async de forma segura sin crear nuevos event loops.

        Args:
            coro: Corrutina a ejecutar
            timeout: Timeout en segundos (default 30)

        Returns:
            Resultado de la corrutina
        """
        import asyncio
        import threading
        from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError

        def run_in_thread():
            """Ejecutar async en thread separado."""
            try:
                # Crear nuevo loop solo en el thread
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    result = loop.run_until_complete(coro)
                    return result
                finally:
                    loop.close()
            except Exception as e:
                self.logger.error(f"Error en ejecución async: {str(e)}")
                return False

        # Ejecutar en thread con timeout
        try:
            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(run_in_thread)
                result = future.result(timeout=timeout)
                return result
        except FutureTimeoutError:
            self.logger.error(f"Timeout ({timeout}s) en operación async")
            return False
        except Exception as e:
            self.logger.error(f"Error ejecutando async safely: {str(e)}")
            return False

    def is_account_connected(self) -> bool:
        """Verificar si la cuenta está conectada."""
        return self.is_connected and self.mt5_connector is not None

    def reconnect_if_needed(self) -> bool:
        """Reconectar automáticamente si es necesario."""
        with self._lock:
            try:
                if self.is_connected:
                    # Verificar conexión con ping
                    test_data = self._fetch_fresh_data()
                    if test_data:
                        return True  # Conexión OK

                # Reconectar
                self.logger.info("Intentando reconexión automática...")
                self.is_connected = False

                return self.connect_to_account()

            except Exception as e:
                self.logger.error(f"Error en reconexión automática: {str(e)}")
                return False

    def _disconnect(self):
        """Desconectar de MT5."""
        try:
            if self.mt5_connector:
                # Manejar desconexión async usando _run_async_safely
                try:
                    result = self._run_async_safely(self.mt5_connector.disconnect(), timeout=10)
                    if result:
                        self.logger.debug("Desconectado de MT5")
                    else:
                        self.logger.warning("Error en desconexión async (timeout o error)")
                except Exception as e:
                    self.logger.warning(f"Error en desconexión async: {str(e)}")
        except Exception as e:
            self.logger.warning(f"Error desconectando MT5: {str(e)}")
        finally:
            self.is_connected = False
            self.mt5_connector = None

    def get_status(self) -> Dict[str, Any]:
        """Obtener estado actual del monitor."""
        with self._lock:
            return {
                'selected_account': self.selected_account_id,
                'is_connected': self.is_connected,
                'cache_valid': self._is_cache_valid(),
                'cache_age_seconds': (
                    (datetime.now() - self._cache_timestamp).total_seconds()
                    if self._cache_timestamp else None
                ),
                'cache_ttl_seconds': self._cache_ttl_seconds,
                'last_data_timestamp': self._data_cache.get('timestamp') if self._data_cache else None
            }

    def cleanup(self):
        """Limpiar recursos al finalizar."""
        with self._lock:
            self._disconnect()
            self._clear_cache()
            self.selected_account_id = None
            self.selected_account_config = None
            self.logger.info("AccountMonitor limpiado")