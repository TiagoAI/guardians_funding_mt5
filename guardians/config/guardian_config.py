#!/usr/bin/env python3
"""
GUARDIAN CONFIG - Configuración y persistencia JSON
==================================================

Sistema de configuración para guardians con persistencia thread-safe.
Gestiona configuraciones de filtros activos y estados de cuentas.

Autor: AUTRADE Development Team
Versión: 2.1.0
"""

import json
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List
import logging


class GuardianConfig:
    """Gestión de configuración y persistencia para guardians."""

    def __init__(self):
        """Inicializar gestor de configuración."""
        # Rutas del package independiente
        package_root = Path(__file__).parent.parent.parent
        self.guardians_path = package_root / 'data' / 'guardians'
        self.active_guardians_file = self.guardians_path / 'active_guardians.json'
        self.account_states_file = self.guardians_path / 'account_states.json'
        self.config_file = self.guardians_path / 'guardian_config.json'

        # Thread safety
        self._lock = threading.RLock()

        # Crear directorio si no existe
        self.guardians_path.mkdir(parents=True, exist_ok=True)

        # Logger
        self.logger = logging.getLogger(__name__)

        # Cargar configuración por defecto
        self._ensure_default_config()

    def _ensure_default_config(self):
        """Asegurar que existe configuración por defecto."""
        if not self.config_file.exists():
            default_config = self.get_default_config()
            self.save_config(default_config)

    def get_default_config(self) -> Dict[str, Any]:
        """Obtener configuración por defecto del sistema."""
        return {
            "version": "2.1.0",
            "polling": {
                "default_interval": 30,
                "quiet_interval": 120,
                "active_interval": 15,
                "max_interval": 300,
                "min_interval": 10
            },
            "resources": {
                "max_memory_mb": 50,
                "max_threads": 2,
                "cache_ttl_seconds": 60,
                "auto_cleanup": True
            },
            "monitoring": {
                "auto_reconnect": True,
                "reconnect_attempts": 3,
                "reconnect_delay": 5,
                "timeout_seconds": 30
            },
            "logging": {
                "level": "INFO",
                "console_enabled": True,
                "file_enabled": True,
                "max_log_files": 10
            },
            "alerts": {
                "enabled": True,
                "console_alerts": True,
                "log_alerts": True
            }
        }

    def save_config(self, config_data: Dict[str, Any]) -> bool:
        """Guardar configuración general del sistema."""
        with self._lock:
            try:
                config_data['last_updated'] = datetime.now().isoformat()

                with open(self.config_file, 'w', encoding='utf-8') as f:
                    json.dump(config_data, f, indent=2, ensure_ascii=False)

                self.logger.debug(f"Configuración guardada en {self.config_file}")
                return True

            except Exception as e:
                self.logger.error(f"Error guardando configuración: {str(e)}")
                return False

    def load_config(self) -> Dict[str, Any]:
        """Cargar configuración del sistema."""
        with self._lock:
            try:
                if self.config_file.exists():
                    with open(self.config_file, 'r', encoding='utf-8') as f:
                        return json.load(f)
                else:
                    self.logger.warning("Archivo de configuración no existe, usando defaults")
                    return self.get_default_config()

            except Exception as e:
                self.logger.error(f"Error cargando configuración: {str(e)}")
                return self.get_default_config()

    def save_guardian_config(self, account_id: str, guardian_data: Dict[str, Any]) -> bool:
        """Guardar configuración específica de un guardian activo."""
        with self._lock:
            try:
                # Cargar configuraciones existentes
                guardians = self.load_all_guardians()

                # Actualizar configuración del guardian
                guardians[account_id] = {
                    **guardian_data,
                    'account_id': account_id,
                    'last_updated': datetime.now().isoformat()
                }

                # Guardar archivo
                with open(self.active_guardians_file, 'w', encoding='utf-8') as f:
                    json.dump(guardians, f, indent=2, ensure_ascii=False)

                self.logger.debug(f"Guardian config guardada para cuenta {account_id}")
                return True

            except Exception as e:
                self.logger.error(f"Error guardando guardian config: {str(e)}")
                return False

    def load_guardian_config(self, account_id: str) -> Optional[Dict[str, Any]]:
        """Cargar configuración específica de un guardian."""
        with self._lock:
            try:
                guardians = self.load_all_guardians()
                return guardians.get(account_id)

            except Exception as e:
                self.logger.error(f"Error cargando guardian config: {str(e)}")
                return None

    def load_all_guardians(self) -> Dict[str, Dict[str, Any]]:
        """Cargar todas las configuraciones de guardians activos."""
        with self._lock:
            try:
                if self.active_guardians_file.exists():
                    with open(self.active_guardians_file, 'r', encoding='utf-8') as f:
                        return json.load(f)
                else:
                    return {}

            except Exception as e:
                self.logger.error(f"Error cargando guardians: {str(e)}")
                return {}

    def remove_guardian_config(self, account_id: str) -> bool:
        """Eliminar configuración de un guardian."""
        with self._lock:
            try:
                guardians = self.load_all_guardians()

                if account_id in guardians:
                    del guardians[account_id]

                    with open(self.active_guardians_file, 'w', encoding='utf-8') as f:
                        json.dump(guardians, f, indent=2, ensure_ascii=False)

                    self.logger.debug(f"Guardian config eliminada para cuenta {account_id}")
                    return True

                return False

            except Exception as e:
                self.logger.error(f"Error eliminando guardian config: {str(e)}")
                return False

    def save_account_state(self, account_id: str, state_data: Dict[str, Any]) -> bool:
        """Guardar estado actual de una cuenta."""
        with self._lock:
            try:
                # Cargar estados existentes
                states = self.load_all_account_states()

                # Actualizar estado
                states[account_id] = {
                    **state_data,
                    'account_id': account_id,
                    'timestamp': state_data.get('timestamp', datetime.now().isoformat())
                }

                # Guardar archivo
                with open(self.account_states_file, 'w', encoding='utf-8') as f:
                    json.dump(states, f, indent=2, ensure_ascii=False)

                return True

            except Exception as e:
                self.logger.error(f"Error guardando estado de cuenta: {str(e)}")
                return False

    def load_account_state(self, account_id: str) -> Optional[Dict[str, Any]]:
        """Cargar estado actual de una cuenta."""
        with self._lock:
            try:
                states = self.load_all_account_states()
                return states.get(account_id)

            except Exception as e:
                self.logger.error(f"Error cargando estado de cuenta: {str(e)}")
                return None

    def load_all_account_states(self) -> Dict[str, Dict[str, Any]]:
        """Cargar todos los estados de cuentas."""
        with self._lock:
            try:
                if self.account_states_file.exists():
                    with open(self.account_states_file, 'r', encoding='utf-8') as f:
                        return json.load(f)
                else:
                    return {}

            except Exception as e:
                self.logger.error(f"Error cargando estados: {str(e)}")
                return {}

    def get_polling_config(self) -> Dict[str, int]:
        """Obtener configuración de polling."""
        config = self.load_config()
        return config.get('polling', self.get_default_config()['polling'])

    def get_resource_config(self) -> Dict[str, Any]:
        """Obtener configuración de recursos."""
        config = self.load_config()
        return config.get('resources', self.get_default_config()['resources'])

    def get_monitoring_config(self) -> Dict[str, Any]:
        """Obtener configuración de monitoreo."""
        config = self.load_config()
        return config.get('monitoring', self.get_default_config()['monitoring'])

    def cleanup_old_states(self, max_age_hours: int = 24) -> int:
        """Limpiar estados antiguos."""
        with self._lock:
            try:
                states = self.load_all_account_states()
                current_time = datetime.now()
                cleaned = 0

                for account_id in list(states.keys()):
                    state = states[account_id]
                    timestamp_str = state.get('timestamp', '')

                    if timestamp_str:
                        try:
                            timestamp = datetime.fromisoformat(timestamp_str)
                            age_hours = (current_time - timestamp).total_seconds() / 3600

                            if age_hours > max_age_hours:
                                del states[account_id]
                                cleaned += 1
                        except ValueError:
                            # Si no se puede parsear timestamp, eliminar
                            del states[account_id]
                            cleaned += 1

                if cleaned > 0:
                    with open(self.account_states_file, 'w', encoding='utf-8') as f:
                        json.dump(states, f, indent=2, ensure_ascii=False)

                    self.logger.info(f"Estados antiguos limpiados: {cleaned}")

                return cleaned

            except Exception as e:
                self.logger.error(f"Error limpiando estados antiguos: {str(e)}")
                return 0