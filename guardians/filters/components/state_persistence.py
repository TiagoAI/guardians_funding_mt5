#!/usr/bin/env python3
"""
STATE PERSISTENCE - Sistema de persistencia de estado
=====================================================

Componente para persistencia genérica de estado de filtros,
extraído del sistema MaxLossDaily.

Autor: AUTRADE Development Team
Versión: 2.1.0
"""

import json
import logging
from datetime import datetime
from typing import Dict, Any, Optional


class StatePersistence:
    """Sistema de persistencia de estado para filtros."""

    @staticmethod
    def save_filter_state(filter_name: str, filter_type: str, state_data: Dict[str, Any],
                         config: Dict[str, Any], filepath: str, logger: Optional[logging.Logger] = None) -> bool:
        """
        Guardar estado de filtro en archivo JSON.
        Extraído de MaxLossDaily.save_state()

        Args:
            filter_name: Nombre del filtro
            filter_type: Tipo del filtro
            state_data: Datos de estado del filtro
            config: Configuración del filtro
            filepath: Ruta del archivo donde guardar
            logger: Logger opcional

        Returns:
            bool: True si se guardó correctamente
        """
        try:
            complete_state_data = {
                'filter_name': filter_name,
                'filter_type': filter_type,
                'config': config,
                'state': state_data,
                'saved_at': datetime.now().isoformat(),
                'version': '2.1.0'
            }

            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(complete_state_data, f, indent=2, default=str)

            if logger:
                logger.debug(f"Estado guardado en {filepath}")

            return True

        except Exception as e:
            if logger:
                logger.error(f"Error guardando estado: {str(e)}")
            return False

    @staticmethod
    def load_filter_state(filepath: str, logger: Optional[logging.Logger] = None) -> Optional[Dict[str, Any]]:
        """
        Cargar estado de filtro desde archivo JSON.
        Extraído de MaxLossDaily.load_state()

        Args:
            filepath: Ruta del archivo a cargar
            logger: Logger opcional

        Returns:
            Dict con datos cargados o None si error
        """
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                state_data = json.load(f)

            if logger:
                logger.info(f"Estado restaurado desde {filepath}")

            return state_data

        except Exception as e:
            if logger:
                logger.error(f"Error cargando estado: {str(e)}")
            return None

    @staticmethod
    def create_state_dict(filter_instance) -> Dict[str, Any]:
        """
        Crear diccionario de estado genérico desde instancia de filtro.

        Args:
            filter_instance: Instancia del filtro

        Returns:
            Dict con estado base del filtro
        """
        try:
            base_state = {
                'name': getattr(filter_instance, 'name', 'unknown'),
                'is_active': getattr(filter_instance, 'is_active', False),
                'is_triggered': getattr(filter_instance, 'is_triggered', False),
                'trigger_count': getattr(filter_instance, 'trigger_count', 0),
                'last_check': None,
                'trigger_time': None
            }

            # Formatear timestamps
            if hasattr(filter_instance, 'last_check') and filter_instance.last_check:
                base_state['last_check'] = filter_instance.last_check.isoformat()

            if hasattr(filter_instance, 'trigger_time') and filter_instance.trigger_time:
                base_state['trigger_time'] = filter_instance.trigger_time.isoformat()

            # Añadir estado específico si el filtro lo tiene
            if hasattr(filter_instance, 'state') and hasattr(filter_instance.state, 'to_dict'):
                base_state['specific_state'] = filter_instance.state.to_dict()

            return base_state

        except Exception:
            return {}

    @staticmethod
    def validate_state_structure(state_data: Dict[str, Any], required_fields: list) -> bool:
        """
        Validar estructura de estado cargado.

        Args:
            state_data: Datos de estado a validar
            required_fields: Lista de campos requeridos

        Returns:
            bool: True si la estructura es válida
        """
        try:
            if not isinstance(state_data, dict):
                return False

            for field in required_fields:
                if field not in state_data:
                    return False

            return True

        except Exception:
            return False

    @staticmethod
    def restore_filter_state(filter_instance, loaded_state: Dict[str, Any],
                           logger: Optional[logging.Logger] = None) -> bool:
        """
        Restaurar estado en instancia de filtro.

        Args:
            filter_instance: Instancia del filtro
            loaded_state: Estado cargado
            logger: Logger opcional

        Returns:
            bool: True si se restauró correctamente
        """
        try:
            # Restaurar estado base
            if 'state' in loaded_state:
                base_state = loaded_state['state']

                if 'is_active' in base_state:
                    filter_instance.is_active = base_state['is_active']

                if 'is_triggered' in base_state:
                    filter_instance.is_triggered = base_state['is_triggered']

                if 'trigger_count' in base_state:
                    filter_instance.trigger_count = base_state['trigger_count']

                # Restaurar timestamps
                if 'last_check' in base_state and base_state['last_check']:
                    filter_instance.last_check = datetime.fromisoformat(base_state['last_check'])

                if 'trigger_time' in base_state and base_state['trigger_time']:
                    filter_instance.trigger_time = datetime.fromisoformat(base_state['trigger_time'])

                # Restaurar estado específico si existe
                if ('specific_state' in base_state and
                    hasattr(filter_instance, 'state') and
                    hasattr(filter_instance.state, 'from_dict')):
                    filter_instance.state = filter_instance.state.__class__.from_dict(base_state['specific_state'])

            if logger:
                logger.info(f"Estado restaurado en filtro {filter_instance.name}")

            return True

        except Exception as e:
            if logger:
                logger.error(f"Error restaurando estado: {str(e)}")
            return False

    @staticmethod
    def create_backup_filename(filter_name: str, timestamp: Optional[datetime] = None) -> str:
        """
        Crear nombre de archivo de backup con timestamp.

        Args:
            filter_name: Nombre del filtro
            timestamp: Timestamp opcional (usa actual si None)

        Returns:
            str: Nombre de archivo de backup
        """
        if timestamp is None:
            timestamp = datetime.now()

        timestamp_str = timestamp.strftime("%Y%m%d_%H%M%S")
        safe_filter_name = filter_name.replace(' ', '_').replace('/', '_')

        return f"{safe_filter_name}_backup_{timestamp_str}.json"

    @staticmethod
    def cleanup_old_backups(directory: str, filter_name: str, keep_count: int = 5,
                          logger: Optional[logging.Logger] = None) -> int:
        """
        Limpiar backups antiguos manteniendo solo los más recientes.

        Args:
            directory: Directorio con backups
            filter_name: Nombre del filtro
            keep_count: Número de backups a mantener
            logger: Logger opcional

        Returns:
            int: Número de archivos eliminados
        """
        try:
            import os
            import glob

            # Buscar archivos de backup del filtro
            safe_filter_name = filter_name.replace(' ', '_').replace('/', '_')
            pattern = os.path.join(directory, f"{safe_filter_name}_backup_*.json")
            backup_files = glob.glob(pattern)

            if len(backup_files) <= keep_count:
                return 0

            # Ordenar por fecha de modificación (más reciente primero)
            backup_files.sort(key=os.path.getmtime, reverse=True)

            # Eliminar archivos antiguos
            files_to_delete = backup_files[keep_count:]
            deleted_count = 0

            for file_path in files_to_delete:
                try:
                    os.remove(file_path)
                    deleted_count += 1
                    if logger:
                        logger.debug(f"Backup eliminado: {file_path}")
                except Exception as e:
                    if logger:
                        logger.warning(f"No se pudo eliminar backup {file_path}: {str(e)}")

            if logger and deleted_count > 0:
                logger.info(f"Eliminados {deleted_count} backups antiguos de {filter_name}")

            return deleted_count

        except Exception as e:
            if logger:
                logger.error(f"Error limpiando backups: {str(e)}")
            return 0