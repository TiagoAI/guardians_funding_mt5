#!/usr/bin/env python3
"""
GUARDIAN ENGINE - Motor principal de monitoreo 24/7
=================================================

Motor asíncrono para monitoreo continuo de cuentas MT5.
Gestiona polling adaptativo, filtros y recursos optimizados.

Características:
- Monitoreo 24/7 con polling adaptativo
- Gestión de recursos optimizada
- Thread-safe operations
- Reconexión automática
- Aplicación de filtros en tiempo real

Autor: AUTRADE Development Team
Versión: 2.1.0
"""

import asyncio
import threading
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Callable
from concurrent.futures import ThreadPoolExecutor

from ..config import GuardianConfig
from .account_monitor import AccountMonitor
from .state_manager import StateManager, GuardianState
from ..filters import BaseFilter, filter_registry


class ResourceOptimizer:
    """Optimizador de recursos para operación 24/7."""

    def __init__(self, config: Dict[str, Any]):
        """
        Inicializar optimizador de recursos.

        Args:
            config: Configuración de recursos
        """
        self.config = config
        self.logger = logging.getLogger(__name__)

        # Intervalos de polling
        self.default_interval = config.get('default_interval', 30)
        self.quiet_interval = config.get('quiet_interval', 120)
        self.active_interval = config.get('active_interval', 15)
        self.max_interval = config.get('max_interval', 300)
        self.min_interval = config.get('min_interval', 10)

        # Control de cambios
        self.last_significant_change = time.time()
        self.consecutive_unchanged = 0
        self.last_balance = None
        self.last_equity = None

        # Métricas de volatilidad
        self.change_threshold = 0.001  # 0.1% cambio considerado significativo

    def calculate_next_interval(self, account_data: Optional[Dict[str, Any]]) -> int:
        """
        Calcular próximo intervalo de polling basado en actividad.

        Args:
            account_data: Datos actuales de la cuenta

        Returns:
            Intervalo en segundos para el próximo polling
        """
        try:
            if not account_data:
                return self.default_interval

            current_balance = account_data.get('balance', 0)
            current_equity = account_data.get('equity', 0)
            has_positions = account_data.get('positions_count', 0) > 0

            # Detectar cambios significativos
            significant_change = False

            if self.last_balance is not None and self.last_equity is not None:
                balance_change = abs(current_balance - self.last_balance) / max(self.last_balance, 1)
                equity_change = abs(current_equity - self.last_equity) / max(self.last_equity, 1)

                if balance_change > self.change_threshold or equity_change > self.change_threshold:
                    significant_change = True

            # Actualizar valores
            self.last_balance = current_balance
            self.last_equity = current_equity

            # Calcular intervalo
            if significant_change:
                self.last_significant_change = time.time()
                self.consecutive_unchanged = 0
                interval = self.active_interval
                self.logger.debug("Cambio significativo detectado - polling activo")
            elif has_positions:
                # Con posiciones abiertas, polling más frecuente
                interval = max(self.active_interval, self.default_interval // 2)
                self.consecutive_unchanged += 1
            else:
                # Sin cambios ni posiciones
                self.consecutive_unchanged += 1
                time_since_change = time.time() - self.last_significant_change

                if self.consecutive_unchanged > 10 and time_since_change > 300:  # 5 minutos
                    interval = self.quiet_interval
                    self.logger.debug("Sin actividad - polling tranquilo")
                else:
                    interval = self.default_interval

            # Aplicar límites
            interval = max(self.min_interval, min(interval, self.max_interval))

            return interval

        except Exception as e:
            self.logger.error(f"Error calculando intervalo: {str(e)}")
            return self.default_interval

    def get_stats(self) -> Dict[str, Any]:
        """Obtener estadísticas del optimizador."""
        return {
            'last_significant_change': datetime.fromtimestamp(self.last_significant_change).isoformat(),
            'consecutive_unchanged': self.consecutive_unchanged,
            'current_balance': self.last_balance,
            'current_equity': self.last_equity,
            'intervals': {
                'default': self.default_interval,
                'quiet': self.quiet_interval,
                'active': self.active_interval,
                'min': self.min_interval,
                'max': self.max_interval
            }
        }


class GuardianEngine:
    """Motor principal de monitoreo 24/7."""

    def __init__(self, account_id: str):
        """
        Inicializar motor guardian.

        Args:
            account_id: ID de la cuenta a monitorear
        """
        self.account_id = account_id

        # Configuración
        self.guardian_config = GuardianConfig()
        self.polling_config = self.guardian_config.get_polling_config()
        self.resource_config = self.guardian_config.get_resource_config()
        self.monitoring_config = self.guardian_config.get_monitoring_config()

        # Componentes core
        self.account_monitor = AccountMonitor(self.guardian_config)
        self.state_manager = StateManager(account_id, self.guardian_config)
        self.resource_optimizer = ResourceOptimizer(self.polling_config)

        # Seleccionar cuenta si se especifica en constructor
        if account_id:
            self.account_monitor.select_account(account_id)

        # Control de ejecución
        self.is_running = False
        self.monitoring_task: Optional[asyncio.Task] = None
        self.event_loop: Optional[asyncio.AbstractEventLoop] = None
        self.loop_thread: Optional[threading.Thread] = None

        # Filtros activos
        self.active_filters: List[BaseFilter] = []

        # Estadísticas
        self.start_time: Optional[datetime] = None
        self.total_polls = 0
        self.successful_polls = 0
        self.failed_polls = 0
        self.last_poll_time: Optional[datetime] = None
        self.last_error: Optional[str] = None

        # Thread safety
        self._lock = threading.RLock()

        # Logger
        self.logger = logging.getLogger(__name__)

        # Callbacks
        self.on_data_update: Optional[Callable] = None
        self.on_filter_trigger: Optional[Callable] = None
        self.on_error: Optional[Callable] = None

        # Thread pool para operaciones blocking
        self.thread_pool = ThreadPoolExecutor(
            max_workers=self.resource_config.get('max_threads', 2),
            thread_name_prefix="guardian"
        )

    def start(self, account_id: Optional[str] = None) -> bool:
        """
        Iniciar monitoreo de cuenta.

        Args:
            account_id: ID de cuenta (opcional, usa el configurado)

        Returns:
            True si se inició correctamente
        """
        with self._lock:
            try:
                if self.is_running:
                    self.logger.warning("Guardian ya está ejecutándose")
                    return True

                # Seleccionar cuenta si se especifica
                if account_id:
                    self.logger.info(f"Seleccionando cuenta: {account_id}")
                    if not self.account_monitor.select_account(account_id):
                        self.logger.error(f"No se pudo seleccionar cuenta: {account_id}")
                        return False
                    self.logger.info(f"Cuenta seleccionada exitosamente: {account_id}")

                # Verificar que hay cuenta seleccionada
                if not self.account_monitor.selected_account_id:
                    self.logger.error("No hay cuenta seleccionada")
                    return False

                # Conectar a la cuenta MT5
                self.logger.info("Conectando a cuenta MT5...")
                if not self.account_monitor.connect_to_account():
                    self.logger.error("No se pudo conectar a la cuenta MT5")
                    return False
                self.logger.info("Conexión MT5 establecida exitosamente")

                # Cambiar estado
                if not self.state_manager.transition_to(GuardianState.MONITORING, "Inicio manual"):
                    self.logger.error("No se pudo cambiar a estado MONITORING")
                    return False

                # Iniciar loop asíncrono en thread separado
                self.is_running = True
                self.start_time = datetime.now()
                self.total_polls = 0
                self.successful_polls = 0
                self.failed_polls = 0
                self.last_error = None

                # Crear y iniciar thread del loop
                self.loop_thread = threading.Thread(
                    target=self._run_async_loop,
                    name=f"guardian-{self.account_id}",
                    daemon=True
                )
                self.loop_thread.start()

                self.logger.info(f"Guardian iniciado para cuenta: {self.account_monitor.selected_account_id}")
                return True

            except Exception as e:
                self.logger.error(f"Error iniciando guardian: {str(e)}")
                self.state_manager.transition_to(GuardianState.ERROR, f"Error inicio: {str(e)}")
                return False

    def stop(self, reason: str = "Parada manual") -> bool:
        """
        Detener monitoreo.

        Args:
            reason: Razón de la parada

        Returns:
            True si se detuvo correctamente
        """
        with self._lock:
            try:
                if not self.is_running:
                    self.logger.info("Guardian ya está detenido")
                    return True

                self.logger.info(f"Deteniendo guardian: {reason}")

                # Cancelar task de monitoreo si existe
                if self.monitoring_task and not self.monitoring_task.done():
                    self.monitoring_task.cancel()

                # Detener loop
                self.is_running = False

                # Esperar a que termine el thread
                if self.loop_thread and self.loop_thread.is_alive():
                    self.loop_thread.join(timeout=5.0)

                # Cambiar estado
                self.state_manager.transition_to(GuardianState.STOPPED, reason)

                self.logger.info("Guardian detenido correctamente")
                return True

            except Exception as e:
                self.logger.error(f"Error deteniendo guardian: {str(e)}")
                return False

    def _run_async_loop(self):
        """Ejecutar loop asíncrono en thread separado."""
        try:
            # Crear nuevo loop para este thread
            self.event_loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self.event_loop)

            # Ejecutar monitoreo
            self.event_loop.run_until_complete(self._monitoring_loop())

        except Exception as e:
            self.logger.error(f"Error en loop asíncrono: {str(e)}")
            self.state_manager.transition_to(GuardianState.ERROR, f"Error loop: {str(e)}")
        finally:
            # Limpiar loop
            if self.event_loop:
                self.event_loop.close()
                self.event_loop = None

    async def _monitoring_loop(self):
        """Loop principal de monitoreo asíncrono."""
        self.logger.info("Iniciando loop de monitoreo 24/7")

        while self.is_running:
            try:
                poll_start_time = datetime.now()

                # Ejecutar polling en thread pool para no bloquear loop
                account_data = await self.event_loop.run_in_executor(
                    self.thread_pool,
                    self._poll_account_data
                )

                # Procesar datos obtenidos
                if account_data:
                    await self._process_account_data(account_data)
                    self.successful_polls += 1
                    self.last_error = None

                    # Log debug cada 10 polls exitosos para monitoreo
                    if self.successful_polls % 10 == 0:
                        self.logger.debug(f"Polling exitoso #{self.successful_polls} - {len(self.active_filters)} filtros activos")
                else:
                    self.failed_polls += 1
                    self.logger.warning(f"Failed poll #{self.failed_polls} - No account data received")

                self.total_polls += 1
                self.last_poll_time = poll_start_time

                # Calcular próximo intervalo con lógica de filtros críticos
                next_interval = self._calculate_adaptive_interval(account_data)

                # Sleep adaptativo
                if self.is_running:
                    await asyncio.sleep(next_interval)

            except asyncio.CancelledError:
                self.logger.info("Monitoreo cancelado")
                break
            except Exception as e:
                self.logger.error(f"Error en loop de monitoreo: {str(e)}")
                self.failed_polls += 1
                self.last_error = str(e)

                # En caso de error, esperar antes de reintentar
                if self.is_running:
                    await asyncio.sleep(30)

        self.logger.info("Loop de monitoreo finalizado")

    def _calculate_adaptive_interval(self, account_data: Optional[Dict[str, Any]]) -> int:
        """
        Calcular intervalo adaptativo con LÓGICA DE FILTROS CRÍTICOS.

        CRÍTICO: MaxDrawdown triggered requiere polling ULTRA-AGRESIVO (1-2 segundos).

        Args:
            account_data: Datos de la cuenta

        Returns:
            Intervalo en segundos
        """
        try:
            # 🚨 VERIFICAR FILTROS CRÍTICOS ACTIVADOS
            critical_filters_triggered = False
            has_operations = False

            if account_data:
                has_operations = (
                    account_data.get('positions_count', 0) > 0 or
                    account_data.get('pending_orders_count', 0) > 0
                )

            # Verificar si hay filtros MaxDrawdown triggered
            for filter_instance in self.active_filters:
                if (filter_instance.__class__.__name__ == 'MaxDrawdownProtectionFilter' and
                    filter_instance.is_triggered):
                    critical_filters_triggered = True
                    break

            # 🔄 SINCRONIZAR MODO CRITICO CON ACCOUNT MONITOR (cache TTL dinamico)
            if critical_filters_triggered and not getattr(self, '_cache_critical_mode_set', False):
                self.account_monitor.set_critical_mode(True)
                self._cache_critical_mode_set = True
            elif not critical_filters_triggered and getattr(self, '_cache_critical_mode_set', False):
                self.account_monitor.set_critical_mode(False)
                self._cache_critical_mode_set = False

            # 🚨 MODO CRÍTICO: MaxDrawdown triggered + operaciones
            if critical_filters_triggered and has_operations:
                self.logger.debug("[POLLING CRÍTICO] MaxDrawdown triggered con operaciones - Intervalo 1s")
                return 1  # 1 SEGUNDO para respuesta inmediata

            # 🚨 MODO CRÍTICO: MaxDrawdown triggered (standby)
            if critical_filters_triggered:
                self.logger.debug("[POLLING AGRESIVO] MaxDrawdown triggered en standby - Intervalo 3s")
                return 3  # 3 segundos para detección rápida

            # 🚨 MODO ACTIVO: Operaciones sin filtros críticos
            if has_operations:
                self.logger.debug("[POLLING ACTIVO] Operaciones detectadas - Intervalo 5s")
                return 5  # 5 segundos para monitoreo activo

            # Modo normal: usar optimizador estándar
            return self.resource_optimizer.calculate_next_interval(account_data)

        except Exception as e:
            self.logger.error(f"Error calculando intervalo adaptativo: {str(e)}")
            return self.resource_optimizer.calculate_next_interval(account_data)

    # =============================================================================
    # OPTIMIZACIÓN CRÍTICA DE POLLING (OCTUBRE 2025):
    # =============================================================================
    #
    # PROBLEMA ORIGINAL:
    # Guardian usaba intervalos de 15-30 segundos que causaban retraso en cierre de operaciones
    #
    # SOLUCIÓN IMPLEMENTADA:
    # - MaxDrawdown triggered + operaciones: 1 segundo (RESPUESTA INMEDIATA)
    # - MaxDrawdown triggered + standby: 3 segundos (DETECCIÓN RÁPIDA)
    # - Solo operaciones: 5 segundos (MONITOREO ACTIVO)
    # - Normal: 15-30 segundos (OPTIMIZACIÓN RECURSOS)
    #
    # RESULTADO: MaxDrawdown ahora cierra operaciones en 1-2 segundos máximo
    # =============================================================================

    def _poll_account_data(self) -> Optional[Dict[str, Any]]:
        """Obtener datos de cuenta (operación blocking)."""
        try:
            # Verificar conexión y reconectar si es necesario
            if not self.account_monitor.is_account_connected():
                if not self.account_monitor.reconnect_if_needed():
                    self.state_manager.transition_to(
                        GuardianState.ERROR,
                        "Error de conexión MT5"
                    )
                    return None

            # Obtener datos de cuenta
            account_data = self.account_monitor.get_account_data()

            if not account_data:
                self.logger.warning("No se pudieron obtener datos de cuenta")
                return None

            return account_data

        except Exception as e:
            self.logger.error(f"Error obteniendo datos de cuenta: {str(e)}")
            return None

    async def _process_account_data(self, account_data: Dict[str, Any]):
        """
        Procesar datos de cuenta y aplicar filtros.

        Args:
            account_data: Datos de la cuenta
        """
        try:
            # Callback de actualización de datos
            if self.on_data_update:
                try:
                    self.on_data_update(account_data)
                except Exception as e:
                    self.logger.error(f"Error en callback de datos: {str(e)}")

            # Aplicar filtros activos
            await self._apply_filters(account_data)

        except Exception as e:
            self.logger.error(f"Error procesando datos: {str(e)}")

    async def _apply_filters(self, account_data: Dict[str, Any]):
        """
        Aplicar filtros activos a los datos de cuenta.

        Args:
            account_data: Datos de la cuenta
        """
        # Log debug si hay filtros activos
        if self.active_filters:
            self.logger.debug(f"Aplicando {len(self.active_filters)} filtros a datos de cuenta")

        for filter_instance in self.active_filters:
            try:
                # Verificar que el filtro esté activo antes de procesarlo
                if not filter_instance.is_active:
                    self.logger.warning(f"Filtro {filter_instance.name} está inactivo - omitiendo")
                    continue

                # Procesar filtro en thread pool
                filter_result = await self.event_loop.run_in_executor(
                    self.thread_pool,
                    filter_instance.process,
                    account_data
                )

                # Manejar resultado del filtro
                if filter_result.get('action_executed', False):
                    # Log solo en primera activación o cada 50 ejecuciones para evitar spam
                    if not hasattr(filter_instance, '_log_count'):
                        filter_instance._log_count = 0
                    filter_instance._log_count += 1

                    if filter_instance._log_count == 1 or filter_instance._log_count % 50 == 0:
                        self.logger.info(f"Filtro {filter_instance.name}: Acción ejecutada (#{filter_instance._log_count})")

                    # Callback de filtro activado
                    if self.on_filter_trigger:
                        try:
                            self.on_filter_trigger(filter_instance, account_data, filter_result)
                        except Exception as e:
                            self.logger.error(f"Error en callback de filtro: {str(e)}")

            except Exception as e:
                self.logger.error(f"Error aplicando filtro {filter_instance.name}: {str(e)}")

    def add_filter(self, filter_instance: BaseFilter) -> bool:
        """
        Agregar filtro activo.

        Args:
            filter_instance: Instancia del filtro

        Returns:
            True si se agregó correctamente
        """
        with self._lock:
            try:
                if filter_instance not in self.active_filters:
                    # Si es un filtro que necesita MT5Connector, pasárselo
                    filter_needs_mt5 = filter_instance.__class__.__name__ in [
                        'MaxLossDailyFilter',
                        'MaxDrawdownProtectionFilter',
                        'ProfitTargetFilter'
                    ]

                    if filter_needs_mt5:
                        if hasattr(self.account_monitor, 'mt5_connector') and self.account_monitor.mt5_connector:
                            filter_instance.set_mt5_connector(self.account_monitor.mt5_connector)
                            self.logger.info(f"MT5Connector pasado al filtro: {filter_instance.name}")
                        else:
                            self.logger.warning(f"No hay MT5Connector disponible para filtro: {filter_instance.name}")

                    # CRÍTICO: ACTIVAR el filtro automáticamente
                    if not filter_instance.is_active:
                        filter_instance.activate()
                        self.logger.info(f"Filtro activado automáticamente: {filter_instance.name}")

                    self.active_filters.append(filter_instance)
                    self.logger.info(f"Filtro agregado: {filter_instance.name}")
                    return True
                return False
            except Exception as e:
                self.logger.error(f"Error agregando filtro: {str(e)}")
                return False

    def remove_filter(self, filter_name: str) -> bool:
        """
        Remover filtro activo.

        Args:
            filter_name: Nombre del filtro

        Returns:
            True si se removió correctamente
        """
        with self._lock:
            try:
                for i, filter_instance in enumerate(self.active_filters):
                    if filter_instance.name == filter_name:
                        removed_filter = self.active_filters.pop(i)
                        removed_filter.deactivate()
                        self.logger.info(f"Filtro removido: {filter_name}")
                        return True
                return False
            except Exception as e:
                self.logger.error(f"Error removiendo filtro: {str(e)}")
                return False

    def get_active_filters(self) -> List[str]:
        """Obtener lista de filtros activos."""
        with self._lock:
            return [f.name for f in self.active_filters if f.is_active]

    def get_status(self) -> Dict[str, Any]:
        """Obtener estado completo del guardian."""
        with self._lock:
            uptime = (
                (datetime.now() - self.start_time).total_seconds()
                if self.start_time else 0
            )

            return {
                'account_id': self.account_id,
                'selected_account': self.account_monitor.selected_account_id,
                'is_running': self.is_running,
                'state': self.state_manager.get_current_state().value,
                'state_duration': self.state_manager.get_state_duration(),
                'uptime_seconds': uptime,
                'start_time': self.start_time.isoformat() if self.start_time else None,
                'last_poll_time': self.last_poll_time.isoformat() if self.last_poll_time else None,
                'statistics': {
                    'total_polls': self.total_polls,
                    'successful_polls': self.successful_polls,
                    'failed_polls': self.failed_polls,
                    'success_rate': (
                        self.successful_polls / max(self.total_polls, 1) * 100
                        if self.total_polls > 0 else 0
                    )
                },
                'active_filters': [f.name for f in self.active_filters],
                'account_monitor': self.account_monitor.get_status(),
                'resource_optimizer': self.resource_optimizer.get_stats(),
                'last_error': self.last_error
            }

    def set_callbacks(self, on_data_update: Optional[Callable] = None,
                     on_filter_trigger: Optional[Callable] = None,
                     on_error: Optional[Callable] = None):
        """Establecer callbacks para eventos."""
        self.on_data_update = on_data_update
        self.on_filter_trigger = on_filter_trigger
        self.on_error = on_error

    def cleanup(self):
        """Limpiar recursos al finalizar."""
        with self._lock:
            try:
                # Detener monitoreo
                self.stop("Cleanup")

                # Limpiar filtros
                for filter_instance in self.active_filters:
                    filter_instance.deactivate()
                self.active_filters.clear()

                # Limpiar componentes
                self.account_monitor.cleanup()
                self.state_manager.cleanup()

                # Cerrar thread pool
                self.thread_pool.shutdown(wait=True)

                self.logger.info("GuardianEngine limpiado")

            except Exception as e:
                self.logger.error(f"Error en cleanup: {str(e)}")

    def __del__(self):
        """Destructor - asegurar cleanup."""
        try:
            self.cleanup()
        except:
            pass