#!/usr/bin/env python3
"""
STATE MANAGER - Gestión de estados y persistencia
===============================================

Gestión thread-safe de estados de cuentas y persistencia JSON.
Maneja transiciones de estado y histórico de cambios.

Estados de cuenta:
- STOPPED: Motor detenido
- MONITORING: Monitoreo activo
- PAUSED: Pausado por filtro
- ERROR: Error de conexión/datos

Autor: AUTRADE Development Team
Versión: 2.1.0
"""

import threading
import logging
from datetime import datetime
from typing import Dict, Any, Optional, List
from enum import Enum

from ..config import GuardianConfig


class GuardianState(Enum):
    """Estados posibles del guardian."""
    STOPPED = "stopped"         # Motor detenido
    MONITORING = "monitoring"   # Monitoreo activo
    PAUSED = "paused"          # Pausado por filtro
    ERROR = "error"            # Error de conexión/datos


class StateTransition:
    """Representa una transición de estado."""

    def __init__(self, from_state: GuardianState, to_state: GuardianState,
                 reason: str = "", metadata: Optional[Dict[str, Any]] = None):
        """
        Inicializar transición de estado.

        Args:
            from_state: Estado origen
            to_state: Estado destino
            reason: Razón de la transición
            metadata: Datos adicionales
        """
        self.from_state = from_state
        self.to_state = to_state
        self.reason = reason
        self.metadata = metadata or {}
        self.timestamp = datetime.now()

    def to_dict(self) -> Dict[str, Any]:
        """Convertir a diccionario para serialización."""
        return {
            'from_state': self.from_state.value,
            'to_state': self.to_state.value,
            'reason': self.reason,
            'metadata': self.metadata,
            'timestamp': self.timestamp.isoformat()
        }


class StateManager:
    """Gestión thread-safe de estados de guardian."""

    def __init__(self, account_id: str, guardian_config: GuardianConfig):
        """
        Inicializar gestor de estados.

        Args:
            account_id: ID de la cuenta monitoreada
            guardian_config: Configuración del guardian
        """
        self.account_id = account_id
        self.guardian_config = guardian_config

        # Estado actual
        self._current_state = GuardianState.STOPPED
        self._state_start_time = datetime.now()

        # Histórico de transiciones
        self._state_history: List[StateTransition] = []
        self._max_history_size = 100

        # Metadatos del estado actual
        self._state_metadata: Dict[str, Any] = {}

        # Thread safety
        self._lock = threading.RLock()

        # Logger
        self.logger = logging.getLogger(__name__)

        # Transiciones válidas
        self._valid_transitions = {
            GuardianState.STOPPED: [GuardianState.MONITORING, GuardianState.ERROR],
            GuardianState.MONITORING: [GuardianState.PAUSED, GuardianState.STOPPED, GuardianState.ERROR],
            GuardianState.PAUSED: [GuardianState.MONITORING, GuardianState.STOPPED, GuardianState.ERROR],
            GuardianState.ERROR: [GuardianState.STOPPED, GuardianState.MONITORING]
        }

        # Cargar estado previo si existe
        self._load_persisted_state()

    def get_current_state(self) -> GuardianState:
        """Obtener estado actual."""
        with self._lock:
            return self._current_state

    def get_state_duration(self) -> float:
        """Obtener duración del estado actual en segundos."""
        with self._lock:
            return (datetime.now() - self._state_start_time).total_seconds()

    def transition_to(self, new_state: GuardianState, reason: str = "",
                     metadata: Optional[Dict[str, Any]] = None) -> bool:
        """
        Transicionar a nuevo estado.

        Args:
            new_state: Nuevo estado
            reason: Razón de la transición
            metadata: Datos adicionales

        Returns:
            True si la transición fue exitosa
        """
        with self._lock:
            try:
                # Verificar si la transición es válida
                if new_state not in self._valid_transitions.get(self._current_state, []):
                    if new_state != self._current_state:  # Permitir "transición" al mismo estado
                        self.logger.warning(
                            f"Transición inválida: {self._current_state.value} -> {new_state.value}"
                        )
                        return False

                # No hacer nada si ya está en el estado correcto
                if new_state == self._current_state and not metadata:
                    return True

                # Crear transición
                transition = StateTransition(
                    from_state=self._current_state,
                    to_state=new_state,
                    reason=reason,
                    metadata=metadata
                )

                # Actualizar estado
                old_state = self._current_state
                self._current_state = new_state
                self._state_start_time = datetime.now()

                # Actualizar metadatos si se proporcionan
                if metadata:
                    self._state_metadata.update(metadata)

                # Agregar al histórico
                self._state_history.append(transition)

                # Limpiar histórico si es muy largo
                if len(self._state_history) > self._max_history_size:
                    self._state_history = self._state_history[-self._max_history_size:]

                # Persistir estado
                self._persist_state()

                # Log de la transición
                if old_state != new_state:
                    self.logger.info(
                        f"Estado cambiado: {old_state.value} -> {new_state.value} "
                        f"(Razón: {reason or 'N/A'})"
                    )

                return True

            except Exception as e:
                self.logger.error(f"Error en transición de estado: {str(e)}")
                return False

    def set_metadata(self, key: str, value: Any) -> None:
        """Establecer metadatos del estado actual."""
        with self._lock:
            self._state_metadata[key] = value
            self._persist_state()

    def get_metadata(self, key: str, default: Any = None) -> Any:
        """Obtener metadatos del estado actual."""
        with self._lock:
            return self._state_metadata.get(key, default)

    def clear_metadata(self) -> None:
        """Limpiar metadatos del estado actual."""
        with self._lock:
            self._state_metadata = {}
            self._persist_state()

    def get_status(self) -> Dict[str, Any]:
        """Obtener estado completo del manager."""
        with self._lock:
            return {
                'account_id': self.account_id,
                'current_state': self._current_state.value,
                'state_duration_seconds': self.get_state_duration(),
                'state_start_time': self._state_start_time.isoformat(),
                'metadata': self._state_metadata.copy(),
                'total_transitions': len(self._state_history),
                'last_transition': (
                    self._state_history[-1].to_dict()
                    if self._state_history else None
                )
            }

    def get_state_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Obtener histórico de transiciones.

        Args:
            limit: Número máximo de transiciones a retornar

        Returns:
            Lista de transiciones (más recientes primero)
        """
        with self._lock:
            recent_transitions = self._state_history[-limit:] if limit > 0 else self._state_history
            return [t.to_dict() for t in reversed(recent_transitions)]

    def is_state(self, state: GuardianState) -> bool:
        """Verificar si está en un estado específico."""
        with self._lock:
            return self._current_state == state

    def is_active(self) -> bool:
        """Verificar si el guardian está activo (monitoring o paused)."""
        with self._lock:
            return self._current_state in [GuardianState.MONITORING, GuardianState.PAUSED]

    def is_stopped(self) -> bool:
        """Verificar si el guardian está detenido."""
        with self._lock:
            return self._current_state == GuardianState.STOPPED

    def is_error(self) -> bool:
        """Verificar si el guardian está en estado de error."""
        with self._lock:
            return self._current_state == GuardianState.ERROR

    def reset_to_stopped(self, reason: str = "Reset manual") -> bool:
        """Resetear a estado STOPPED."""
        with self._lock:
            return self.transition_to(GuardianState.STOPPED, reason)

    def _persist_state(self) -> bool:
        """Persistir estado actual."""
        try:
            state_data = {
                'current_state': self._current_state.value,
                'state_start_time': self._state_start_time.isoformat(),
                'metadata': self._state_metadata,
                'last_updated': datetime.now().isoformat()
            }

            return self.guardian_config.save_account_state(self.account_id, state_data)

        except Exception as e:
            self.logger.error(f"Error persistiendo estado: {str(e)}")
            return False

    def _load_persisted_state(self) -> bool:
        """Cargar estado persistido previo."""
        try:
            state_data = self.guardian_config.load_account_state(self.account_id)

            if not state_data:
                self.logger.debug("No hay estado previo persistido")
                return False

            # Cargar estado
            state_str = state_data.get('current_state', 'stopped')
            try:
                self._current_state = GuardianState(state_str)
            except ValueError:
                self.logger.warning(f"Estado inválido cargado: {state_str}, usando STOPPED")
                self._current_state = GuardianState.STOPPED

            # Cargar timestamp
            start_time_str = state_data.get('state_start_time')
            if start_time_str:
                try:
                    self._state_start_time = datetime.fromisoformat(start_time_str)
                except ValueError:
                    self._state_start_time = datetime.now()
            else:
                self._state_start_time = datetime.now()

            # Cargar metadatos
            self._state_metadata = state_data.get('metadata', {})

            self.logger.debug(f"Estado cargado: {self._current_state.value}")
            return True

        except Exception as e:
            self.logger.error(f"Error cargando estado persistido: {str(e)}")
            return False

    def get_uptime_stats(self) -> Dict[str, Any]:
        """Obtener estadísticas de tiempo activo."""
        with self._lock:
            total_monitoring_time = 0
            total_paused_time = 0
            total_error_time = 0

            # Calcular tiempo en cada estado del histórico
            for i, transition in enumerate(self._state_history):
                if i < len(self._state_history) - 1:
                    # Calcular duración hasta la siguiente transición
                    next_transition = self._state_history[i + 1]
                    duration = (next_transition.timestamp - transition.timestamp).total_seconds()
                else:
                    # Última transición - calcular hasta ahora
                    duration = (datetime.now() - transition.timestamp).total_seconds()

                # Sumar a contador correspondiente
                state = transition.to_state
                if state == GuardianState.MONITORING:
                    total_monitoring_time += duration
                elif state == GuardianState.PAUSED:
                    total_paused_time += duration
                elif state == GuardianState.ERROR:
                    total_error_time += duration

            return {
                'current_state': self._current_state.value,
                'current_state_duration': self.get_state_duration(),
                'total_monitoring_time': total_monitoring_time,
                'total_paused_time': total_paused_time,
                'total_error_time': total_error_time,
                'total_transitions': len(self._state_history)
            }

    def cleanup(self):
        """Limpiar recursos al finalizar."""
        with self._lock:
            # Guardar estado final
            if not self.is_stopped():
                self.transition_to(GuardianState.STOPPED, "Guardian cleanup")

            self.logger.info(f"StateManager limpiado para cuenta {self.account_id}")