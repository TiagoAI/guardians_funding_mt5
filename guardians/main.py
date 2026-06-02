#!/usr/bin/env python3
"""
GUARDIANS MAIN - Interfaz principal del sistema de filtrado defensivo
===================================================================

UI principal con header dinámico mostrando estado en tiempo real.
Implementa el flujo UX exacto especificado en los requerimientos.

Funcionalidades:
- Header dinámico con contexto siempre visible
- Selección de cuentas MT5 (UI idéntica a backtesting)
- Gestión de monitoreo 24/7
- Configuración de filtros (framework vacío)
- Estados persistentes entre sesiones

Autor: AUTRADE Development Team
Versión: 2.1.0
"""

import sys
import os
import time
import logging
from datetime import datetime
from typing import Dict, Any, Optional
from pathlib import Path

# Agregar package root al path para imports relativos
PACKAGE_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PACKAGE_ROOT))

# Imports locales del package (independientes)
from guardians.config import GuardianConfig
from guardians.core import GuardianEngine, AccountMonitor, StateManager
from guardians.filters import filter_registry


class GuardianManagerMain:
    """Gestor principal de filtros defensivos - Patrón AUTRADE."""

    def __init__(self):
        """Inicializar gestor principal."""
        self.guardian_config = GuardianConfig()
        self.account_monitor = AccountMonitor(self.guardian_config)
        self.guardian_engine: Optional[GuardianEngine] = None

        # Estado de la sesión
        self.selected_account_id: Optional[str] = None
        self.last_account_data: Optional[Dict[str, Any]] = None

        # Sistema de alertas de filtros
        self.filter_alerts = []
        self.max_alerts = 10  # Máximo número de alertas a mostrar

        # Logger
        self.logger = logging.getLogger(__name__)

        # Setup logging
        self._setup_logging()

    def _setup_logging(self):
        """Configurar logging para guardians."""
        try:
            # Crear directorio de logs si no existe (path local)
            logs_dir = PACKAGE_ROOT / 'data' / 'guardians' / 'logs'
            logs_dir.mkdir(parents=True, exist_ok=True)

            # Log file con rotación diaria
            log_file = logs_dir / f"guardian_{datetime.now().strftime('%Y%m%d')}.log"

            # Configurar handler de archivo
            file_handler = logging.FileHandler(log_file, encoding='utf-8')
            file_handler.setLevel(logging.INFO)

            # Formato de log
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            file_handler.setFormatter(formatter)

            # Agregar handler a logger de guardians
            guardian_logger = logging.getLogger('guardians')
            guardian_logger.addHandler(file_handler)
            guardian_logger.setLevel(logging.INFO)

        except Exception as e:
            print(f"[WARNING] Error configurando logging: {str(e)}")

    def run(self):
        """Ejecutar interfaz principal de guardians."""
        try:
            while True:
                self._show_dynamic_header()
                self._show_main_menu()

                choice = input("\nSelecciona una opción: ").strip()

                if choice == "0":
                    self._exit_guardians()
                    break
                elif choice == "1":
                    self._select_account_interactive()
                elif choice == "2":
                    self._show_detailed_status()
                elif choice == "3":
                    self._configure_filters_menu()
                elif choice == "4":
                    self._start_monitoring()
                elif choice == "5":
                    self._stop_monitoring()
                elif choice == "6":
                    self._real_time_monitor()
                else:
                    print("[ERROR] Opción inválida. Selecciona 0-6.")
                    input("\nPresiona Enter para continuar...")

        except KeyboardInterrupt:
            print("\n\nSaliendo de Guardians...")
            self._exit_guardians()
        except Exception as e:
            print(f"\n[ERROR] Error inesperado: {str(e)}")
            self.logger.error(f"Error en main loop: {str(e)}")

    def _show_dynamic_header(self):
        """Mostrar header dinámico con contexto siempre visible."""
        print("\n" + "="*50)
        print("   GUARDIANS - Filtros Defensivos 24/7")
        print("="*50)

        # Línea 1: Cuenta actual
        if self.selected_account_id:
            account_info = self._get_account_display_info()
            print(f"Cuenta actual: {account_info}")
        else:
            print("Cuenta actual: [No seleccionada]")

        # Línea 2: Estado del guardian
        engine_status = self._get_engine_status()
        print(f"Estado: {engine_status}")

        # Línea 3: Datos financieros (si disponibles)
        if self.last_account_data:
            balance = self.last_account_data.get('balance', 0)
            equity = self.last_account_data.get('equity', 0)
            print(f"Balance: ${balance:,.2f} | Equity: ${equity:,.2f}")
        else:
            print("Balance: -- | Equity: --")

        # Línea 4: Filtros activos
        active_filters = self._get_active_filters_display()
        print(f"Filtros activos: {active_filters}")

        # Línea 5: Última actualización
        last_update = self._get_last_update_display()
        print(f"Última actualización: {last_update}")

        print("-" * 50)

    def _get_account_display_info(self) -> str:
        """Obtener información de cuenta para mostrar."""
        if not self.selected_account_id:
            return "[No seleccionada]"

        try:
            accounts = self.account_monitor.load_available_accounts()
            for account in accounts:
                if account['account_id'] == self.selected_account_id:
                    broker = account.get('broker', 'Unknown')
                    return f"{self.selected_account_id} ({broker})"

            return f"{self.selected_account_id} (Unknown)"

        except Exception:
            return f"{self.selected_account_id}"

    def _get_engine_status(self) -> str:
        """Obtener estado del guardian engine."""
        if not self.guardian_engine:
            return "STOPPED"

        try:
            status = self.guardian_engine.get_status()
            state = status.get('state', 'UNKNOWN')

            if status.get('is_running', False):
                duration = status.get('state_duration', 0)
                hours = int(duration // 3600)
                minutes = int((duration % 3600) // 60)
                if hours > 0:
                    return f"{state} ({hours}h {minutes}m)"
                else:
                    return f"{state} ({minutes}m)"
            else:
                return state

        except Exception:
            return "ERROR"

    def _get_active_filters_display(self) -> str:
        """Obtener filtros activos para mostrar."""
        if not self.guardian_engine:
            return "Ninguno"

        try:
            active_filters = self.guardian_engine.get_active_filters()
            if not active_filters:
                return "Ninguno"

            if len(active_filters) <= 2:
                return ", ".join(active_filters)
            else:
                return f"{', '.join(active_filters[:2])}, +{len(active_filters)-2} más"

        except Exception:
            return "Error"

    def _get_last_update_display(self) -> str:
        """Obtener tiempo de última actualización."""
        if not self.guardian_engine:
            return "Nunca"

        try:
            status = self.guardian_engine.get_status()
            last_poll = status.get('last_poll_time')

            if not last_poll:
                return "Nunca"

            last_poll_dt = datetime.fromisoformat(last_poll)
            elapsed = (datetime.now() - last_poll_dt).total_seconds()

            if elapsed < 60:
                return f"hace {int(elapsed)}s"
            elif elapsed < 3600:
                return f"hace {int(elapsed//60)}m"
            else:
                return f"hace {int(elapsed//3600)}h"

        except Exception:
            return "Error"

    def _show_main_menu(self):
        """Mostrar menú principal."""
        print("1. Seleccionar cuenta MT5")
        print("2. Ver estado detallado")
        print("3. Configurar filtros")
        print("4. Iniciar monitoreo")
        print("5. Detener monitoreo")
        print("6. Monitor en tiempo real")
        print()
        print("0. Volver al menú principal")
        print("-" * 50)

    def _select_account_interactive(self):
        """Selección interactiva de cuenta MT5."""
        print("\n" + "="*40)
        print("  SELECCIÓN DE CUENTA MT5")
        print("="*40)

        try:
            # Usar el monitor para selección interactiva
            selected_account = self.account_monitor.select_account_interactive()

            if selected_account:
                self.selected_account_id = selected_account
                print(f"\n[OK] Cuenta seleccionada exitosamente")

                # Crear nuevo engine para esta cuenta
                if self.guardian_engine:
                    self.guardian_engine.cleanup()

                self.guardian_engine = GuardianEngine(selected_account)

                # Configurar callbacks para actualizar datos
                self.guardian_engine.set_callbacks(
                    on_data_update=self._on_account_data_update,
                    on_filter_trigger=self._on_filter_triggered
                )

                print("[INFO] Guardian engine configurado")

                # Actualizar datos iniciales de la cuenta (una sola vez)
                print("[INFO] Obteniendo datos iniciales de la cuenta...")
                self._refresh_account_data(force=True)

            else:
                print("\n[INFO] No se seleccionó ninguna cuenta")

        except Exception as e:
            print(f"\n[ERROR] Error seleccionando cuenta: {str(e)}")
            self.logger.error(f"Error en selección de cuenta: {str(e)}")

        input("\nPresiona Enter para continuar...")

    def _refresh_account_data(self, force=False):
        """Actualizar datos de cuenta con cache temporal."""
        from datetime import datetime, timedelta

        try:
            if self.guardian_engine and self.guardian_engine.account_monitor:
                # Solo actualizar si es forzado o si han pasado más de 30 segundos
                now = datetime.now()
                if not force and hasattr(self, '_last_data_refresh'):
                    time_since_refresh = now - self._last_data_refresh
                    if time_since_refresh < timedelta(seconds=30):
                        self.logger.debug("Using cached account data (recent refresh)")
                        return

                # Verificar conexión rápida
                if not self.guardian_engine.account_monitor.is_connected:
                    self.guardian_engine.account_monitor.connect_to_account()

                # Obtener datos
                account_data = self.guardian_engine.account_monitor.get_account_data(force_refresh=True)
                if account_data:
                    self.last_account_data = account_data
                    self._last_data_refresh = now
                    self.logger.debug(f"Account data refreshed: balance={account_data.get('balance')}, equity={account_data.get('equity')}")
                else:
                    self.logger.debug("No account data received")

        except Exception as e:
            self.logger.debug(f"Error refreshing account data: {str(e)}")

    def _on_account_data_update(self, account_data: Dict[str, Any]):
        """Callback para actualización de datos de cuenta."""
        self.last_account_data = account_data

    def _on_filter_triggered(self, filter_instance, account_data: Dict[str, Any], filter_result: Dict[str, Any]):
        """Callback para cuando se activa un filtro con contexto mejorado."""
        from datetime import datetime

        # Extraer información de contexto según el tipo de filtro
        context_info = {}
        filter_class = filter_instance.__class__.__name__

        if filter_class == 'MaxLossDailyFilter':
            # Contexto específico de Max Loss Daily
            current_loss = filter_result.get('current_loss', 0)
            loss_percentage = filter_result.get('loss_percentage', 0)
            limit_amount = filter_result.get('limit_amount', 0)
            context_info = {
                'current_loss': current_loss,
                'loss_percentage': loss_percentage,
                'limit_amount': limit_amount,
                'context': f"Pérdida: ${current_loss:,.2f} ({loss_percentage:.1f}%) de límite ${limit_amount:,.2f}"
            }

        elif filter_class == 'MaxDrawdownProtectionFilter':
            # Contexto específico de Max Drawdown Protection
            current_equity = account_data.get('equity', 0)
            # Obtener target_equity directamente del filtro, no del result
            target_equity = getattr(filter_instance.state, 'target_equity', 0) if hasattr(filter_instance, 'state') else 0
            drawdown_amount = max(0, target_equity - current_equity)
            context_info = {
                'current_equity': current_equity,
                'target_equity': target_equity,
                'drawdown_amount': drawdown_amount,
                'context': f"MaxDrawdown activo - Target: ${target_equity:,.0f}" if target_equity > 0 else "MaxDrawdown activo"
            }

        alert = {
            'timestamp': datetime.now(),
            'filter_name': filter_instance.name,
            'filter_type': filter_class,
            'message': filter_result.get('message', 'Filtro activado'),
            'context': context_info.get('context', 'Sin contexto adicional'),
            'action_type': filter_result.get('action_type', 'unknown'),
            'trigger_equity': account_data.get('equity', 0),
            'action_executed': filter_result.get('action_executed', False),
            'positions_closed': filter_result.get('positions_closed', 0),
            'orders_cancelled': filter_result.get('orders_cancelled', 0),
            **context_info  # Incluir toda la información de contexto
        }

        # Agregar a buffer de alertas (FIFO)
        self.filter_alerts.append(alert)
        if len(self.filter_alerts) > self.max_alerts:
            self.filter_alerts.pop(0)  # Remover la más antigua

        # Log crítico inteligente - solo primera vez y cada 100 alertas para evitar spam
        alert_key = alert['filter_name']
        if not hasattr(self, '_alert_counts'):
            self._alert_counts = {}

        if alert_key not in self._alert_counts:
            self._alert_counts[alert_key] = 0
        self._alert_counts[alert_key] += 1

        # Log solo en primera activación o cada 100 alertas
        if self._alert_counts[alert_key] == 1 or self._alert_counts[alert_key] % 100 == 0:
            self.logger.critical(f"FILTRO ACTIVADO: {alert['filter_name']} - {alert['message']} | {alert['context']} (Alert #{self._alert_counts[alert_key]})")

    def _show_max_loss_daily_info(self):
        """Mostrar información específica del filtro Max Loss Daily con display mejorado."""
        if not self.guardian_engine or not self.last_account_data:
            return

        try:
            # Buscar filtros Max Loss Daily activos
            max_loss_filters = []
            for filter_instance in self.guardian_engine.active_filters:
                if filter_instance.__class__.__name__ == 'MaxLossDailyFilter':
                    max_loss_filters.append(filter_instance)

            if not max_loss_filters:
                return

            # Procesar cada filtro Max Loss Daily
            for filter_instance in max_loss_filters:
                try:
                    # PASO 1: Verificar condición del filtro
                    filter_result = filter_instance.check_condition(self.last_account_data)

                    # PASO 2: Si el filtro se activa, ejecutar acción automáticamente
                    action_result = None
                    if filter_result.name == 'TRIGGER':
                        self.logger.info(f"[GUARDIAN] Filtro {filter_instance.name} activado - Ejecutando acción")

                        # Ejecutar acción automáticamente
                        action_result = filter_instance.execute_action(self.last_account_data)

                        # Agregar alerta
                        self._add_filter_alert(
                            filter_name=filter_instance.name,
                            message="Filtro activado",
                            action_executed=action_result.get('action_executed', False) if action_result else False
                        )

                    # PASO 3: Mostrar display mejorado y claro
                    if hasattr(filter_instance, 'get_detailed_display'):
                        # Usar el nuevo display mejorado
                        detailed_display = filter_instance.get_detailed_display(self.last_account_data)
                        print(f"\n{detailed_display}")
                    else:
                        # Fallback al display anterior si no está disponible
                        self._show_legacy_max_loss_display(filter_instance)

                    # PASO 4: Mostrar resultado de acciones si se ejecutaron
                    if action_result and action_result.get('action_executed', False):
                        print(f"\n[ACCION EJECUTADA]")
                        print(f"  Posiciones cerradas: {action_result.get('positions_closed', 0)}")
                        print(f"  Ordenes canceladas: {action_result.get('orders_cancelled', 0)}")
                        print(f"  Trading deshabilitado: {'SI' if action_result.get('trading_disabled', False) else 'NO'}")

                        # Mostrar errores si los hay
                        errors = action_result.get('errors', [])
                        if errors:
                            print(f"  Errores: {len(errors)}")
                            for error in errors[:2]:  # Mostrar máximo 2 errores
                                print(f"    - {error}")

                    # Solo mostrar el primer filtro para evitar spam
                    break

                except Exception as e:
                    self.logger.error(f"Error procesando Max Loss Daily filter: {str(e)}")

        except Exception as e:
            self.logger.debug(f"Error en _show_max_loss_daily_info: {str(e)}")

    def _show_legacy_max_loss_display(self, filter_instance):
        """Display legacy para compatibilidad hacia atrás."""
        try:
            status = filter_instance.get_status()
            if status.get('current_day') and status.get('day_start_equity', 0) > 0:
                print(f"\n[MAX LOSS DAILY - {filter_instance.name}]")
                if status.get('protection_active'):
                    print("  PROTECCION ACTIVA")
                else:
                    print("  MONITOREO NORMAL")
        except Exception as e:
            self.logger.debug(f"Error en legacy display: {str(e)}")

    def _show_legacy_max_drawdown_display(self, filter_instance):
        """Display legacy para compatibilidad hacia atrás - Max Drawdown."""
        try:
            status = filter_instance.get_status()
            if status.get('target_equity', 0) > 0:
                print(f"\n[MAX DRAWDOWN PROTECTION - {filter_instance.name}]")
                if status.get('is_triggered'):
                    print("  PROTECCION INFINITA ACTIVA")
                else:
                    print("  MONITOREO NORMAL")
        except Exception as e:
            self.logger.debug(f"Error en legacy max drawdown display: {str(e)}")

    def _show_detailed_max_drawdown_info(self):
        """Mostrar información específica del filtro Max Drawdown Protection con display compacto unificado."""
        if not self.guardian_engine or not self.last_account_data:
            return

        try:
            # Buscar filtros Max Drawdown Protection activos
            max_drawdown_filters = []
            for filter_instance in self.guardian_engine.active_filters:
                if filter_instance.__class__.__name__ == 'MaxDrawdownProtectionFilter':
                    max_drawdown_filters.append(filter_instance)

            if not max_drawdown_filters:
                return

            # Procesar cada filtro Max Drawdown Protection
            for filter_instance in max_drawdown_filters:
                try:
                    # PASO 1: Verificar condición del filtro
                    filter_result = filter_instance.check_condition(self.last_account_data)

                    # PASO 2: Si el filtro se activa, ejecutar acción automáticamente
                    action_result = None
                    if filter_result.name == 'TRIGGER':
                        self.logger.info(f"[GUARDIAN] Filtro {filter_instance.name} activado - Ejecutando acción")

                        # Ejecutar acción automáticamente
                        action_result = filter_instance.execute_action(self.last_account_data)

                        # Agregar alerta
                        self._add_filter_alert(
                            filter_name=filter_instance.name,
                            message="Filtro activado - Protección infinita",
                            action_executed=action_result.get('action_executed', False) if action_result else False
                        )

                    # PASO 3: Mostrar display compacto unificado
                    if hasattr(filter_instance, 'get_detailed_display'):
                        # Usar el nuevo display compacto unificado
                        detailed_display = filter_instance.get_detailed_display(self.last_account_data)
                        print(f"\n{detailed_display}")
                    else:
                        # Fallback al display anterior si no está disponible
                        self._show_legacy_max_drawdown_display(filter_instance)

                    # PASO 4: Mostrar resultado de acciones si se ejecutaron
                    if action_result and action_result.get('action_executed', False):
                        print(f"\n[ACCION EJECUTADA]")
                        print(f"  Posiciones cerradas: {action_result.get('positions_closed', 0)}")
                        print(f"  Ordenes canceladas: {action_result.get('orders_cancelled', 0)}")
                        print(f"  Trading deshabilitado: {'SI' if action_result.get('trading_disabled', False) else 'NO'}")

                        # Mostrar errores si los hay
                        errors = action_result.get('errors', [])
                        if errors:
                            print(f"  Errores: {len(errors)}")
                            for error in errors[:2]:  # Mostrar máximo 2 errores
                                print(f"    - {error}")

                    # Solo mostrar el primer filtro para evitar spam
                    break

                except Exception as e:
                    self.logger.error(f"Error procesando Max Drawdown Protection filter: {str(e)}")

        except Exception as e:
            self.logger.debug(f"Error en _show_detailed_max_drawdown_info: {str(e)}")

    def _show_profit_target_info(self):
        """Mostrar informacion especifica del filtro Profit Target con display mejorado."""
        if not self.guardian_engine or not self.last_account_data:
            return

        try:
            # Buscar filtros Profit Target activos
            profit_target_filters = []
            for filter_instance in self.guardian_engine.active_filters:
                if filter_instance.__class__.__name__ == 'ProfitTargetFilter':
                    profit_target_filters.append(filter_instance)

            if not profit_target_filters:
                return

            # Procesar cada filtro Profit Target
            for filter_instance in profit_target_filters:
                try:
                    # PASO 1: Verificar condicion del filtro
                    filter_result = filter_instance.check_condition(self.last_account_data)

                    # PASO 2: Si el filtro se activa, ejecutar accion automaticamente
                    action_result = None
                    if filter_result.name == 'TRIGGER':
                        self.logger.info(f"[GUARDIAN] Filtro {filter_instance.name} activado - Ejecutando accion")

                        # Ejecutar accion automaticamente
                        action_result = filter_instance.execute_action(self.last_account_data)

                        # Agregar alerta
                        self._add_filter_alert(
                            filter_name=filter_instance.name,
                            message="Objetivo de ganancia alcanzado",
                            action_executed=action_result.get('action_executed', False) if action_result else False
                        )

                    # PASO 3: Mostrar display mejorado y claro
                    if hasattr(filter_instance, 'get_detailed_display'):
                        # Usar el nuevo display mejorado
                        detailed_display = filter_instance.get_detailed_display(self.last_account_data)
                        print(f"\n{detailed_display}")
                    else:
                        # Fallback al display anterior si no esta disponible
                        self._show_legacy_profit_target_display(filter_instance)

                    # PASO 4: Mostrar resultado de acciones si se ejecutaron
                    if action_result and action_result.get('action_executed', False):
                        print(f"\n[ACCION EJECUTADA]")
                        print(f"  Posiciones cerradas: {action_result.get('positions_closed', 0)}")
                        print(f"  Ordenes canceladas: {action_result.get('orders_closed', 0)}")

                        # Mostrar errores si los hay
                        if action_result.get('error'):
                            print(f"  Error: {action_result.get('error')}")

                    # Solo mostrar el primer filtro para evitar spam
                    break

                except Exception as e:
                    self.logger.error(f"Error procesando Profit Target filter: {str(e)}")

        except Exception as e:
            self.logger.debug(f"Error en _show_profit_target_info: {str(e)}")

    def _show_legacy_profit_target_display(self, filter_instance):
        """Display legacy para compatibilidad hacia atras."""
        try:
            metrics = filter_instance.get_detailed_metrics()
            if metrics.get('target_equity', 0) > 0:
                print(f"\n[PROFIT TARGET - {filter_instance.name}]")
                if metrics.get('is_triggered'):
                    print("  OBJETIVO ALCANZADO - PROTECCION INFINITA")
                else:
                    progress = metrics.get('progress_percentage', 0)
                    print(f"  PROGRESO: {progress:.1f}%")
        except Exception as e:
            self.logger.debug(f"Error en legacy display: {str(e)}")

    def _add_filter_alert(self, filter_name: str, message: str, action_executed: bool = False):
        """Agregar alerta de filtro al historial."""
        try:
            alert = {
                'timestamp': datetime.now(),
                'filter_name': filter_name,
                'message': message,
                'action_executed': action_executed
            }

            self.filter_alerts.append(alert)

            # Mantener solo las últimas alertas
            if len(self.filter_alerts) > self.max_alerts:
                self.filter_alerts = self.filter_alerts[-self.max_alerts:]

        except Exception as e:
            self.logger.debug(f"Error agregando alerta: {str(e)}")

    def _show_detailed_max_loss_daily_info(self):
        """Mostrar información detallada completa del filtro Max Loss Daily."""
        if not self.guardian_engine:
            return

        try:
            # Buscar filtros Max Loss Daily activos
            max_loss_filters = []
            for filter_instance in self.guardian_engine.active_filters:
                if filter_instance.__class__.__name__ == 'MaxLossDailyFilter':
                    max_loss_filters.append(filter_instance)

            if not max_loss_filters:
                return

            print(f"\n--- MAX LOSS DAILY FILTER DETALLADO ---")

            for filter_instance in max_loss_filters:
                try:
                    status = filter_instance.get_status()
                    metrics = filter_instance.get_loss_metrics()

                    if status.get('current_day') and status.get('day_start_equity', 0) > 0:
                        filter_name = status.get('filter_name', 'Max Loss Daily')
                        print(f"\nFiltro: {filter_name}")

                        # Configuración del filtro
                        loss_type = status.get('loss_type', 'fixed')
                        if loss_type == 'fixed':
                            amount = status.get('max_loss_amount', 0)
                            print(f"Tipo: Cantidad fija (${amount:,.2f})")
                        else:
                            percentage = status.get('max_loss_percentage', 0)
                            print(f"Tipo: Porcentaje ({percentage}%)")

                        reset_time = status.get('reset_time', '00:00')
                        timezone_type = status.get('timezone', 'UTC')
                        print(f"Reset: {reset_time} {timezone_type}")

                        # Métricas diarias detalladas con nueva lógica
                        day_start_balance = metrics.get('day_start_balance', 0)
                        day_start_equity = metrics.get('day_start_equity', 0)
                        day_start_value = metrics.get('day_start_value', 0)  # NUEVA REFERENCIA
                        max_today = metrics.get('max_equity_today', 0)
                        current_equity = self.last_account_data.get('equity', 0) if self.last_account_data else day_start_value - metrics.get('current_loss', 0)
                        current_loss = metrics.get('current_loss', 0)
                        max_loss_threshold = metrics.get('max_loss_threshold', 0)

                        gain_from_start = max_today - day_start_value  # Ganancia desde valor de referencia
                        loss_from_start = current_loss  # Pérdida desde inicio del día
                        drawdown_from_max = max_today - current_equity
                        drawdown_pct = (drawdown_from_max / max_today * 100) if max_today > 0 else 0
                        remaining_until_limit = max(0, max_loss_threshold - current_loss)
                        limit_used_pct = metrics.get('limit_percentage_used', 0)
                        available_pct = metrics.get('available_percentage', 0)

                        print(f"\nMétricas del día:")
                        print(f"  • Balance inicial: ${day_start_balance:,.2f}")
                        print(f"  • Equity inicial: ${day_start_equity:,.2f}")
                        print(f"  • Valor de referencia: ${day_start_value:,.2f} (mayor entre balance/equity)")
                        print(f"  • Máximo alcanzado: ${max_today:,.2f} (+${gain_from_start:,.2f} desde referencia)")
                        print(f"  • Equity actual: ${current_equity:,.2f}")
                        print(f"  • Pérdida desde inicio: ${loss_from_start:,.2f} ({loss_from_start/day_start_value*100:.1f}% del valor inicial)" if day_start_value > 0 else f"  • Pérdida desde inicio: ${loss_from_start:,.2f}")
                        print(f"  • Drawdown desde máximo: ${drawdown_from_max:,.2f} ({drawdown_pct:.1f}%)")
                        print(f"  • Límite configurado: ${max_loss_threshold:,.2f}")
                        print(f"  • Restante hasta límite: ${remaining_until_limit:,.2f}")
                        print(f"  • Uso del límite: {limit_used_pct:.1f}% usado | {available_pct:.1f}% disponible")

                        # Estado y alertas
                        time_until_reset = filter_instance.get_time_until_reset()
                        print(f"\nEstado actual:")
                        if status.get('protection_active'):
                            print(f"  • Estado: PROTECCIÓN ACTIVA (límite excedido)")
                            if status.get('trading_disabled'):
                                print(f"  • Trading: DESACTIVADO hasta reset")
                            actions_count = status.get('actions_count', 0)
                            if actions_count > 0:
                                print(f"  • Acciones ejecutadas: {actions_count}")
                        elif limit_used_pct > 80:
                            print(f"  • Estado: WARNING - Cerca del límite")
                        else:
                            print(f"  • Estado: NORMAL - Monitoreando")

                        print(f"  • Tiempo hasta reset: {time_until_reset}")

                        # Solo mostrar el primer filtro
                        break

                except Exception as e:
                    self.logger.debug(f"Error mostrando info detallada Max Loss Daily: {str(e)}")

        except Exception as e:
            self.logger.debug(f"Error en _show_detailed_max_loss_daily_info: {str(e)}")

    def _show_detailed_status(self):
        """Mostrar estado detallado del guardian."""
        print("\n" + "="*50)
        print("  ESTADO DETALLADO DEL GUARDIAN")
        print("="*50)

        if not self.guardian_engine:
            print("\n[INFO] No hay guardian activo")
            print("Selecciona una cuenta primero (opción 1)")
            input("\nPresiona Enter para continuar...")
            return

        try:
            status = self.guardian_engine.get_status()

            # Información básica
            print(f"\nCuenta: {status.get('selected_account', 'N/A')}")
            print(f"Estado: {status.get('state', 'UNKNOWN')}")

            if status.get('is_running', False):
                uptime = status.get('uptime_seconds', 0)
                hours = int(uptime // 3600)
                minutes = int((uptime % 3600) // 60)
                seconds = int(uptime % 60)
                print(f"Tiempo activo: {hours:02d}:{minutes:02d}:{seconds:02d}")
            else:
                print("Tiempo activo: No está ejecutándose")

            # Estadísticas de polling
            stats = status.get('statistics', {})
            print(f"\n--- ESTADÍSTICAS DE MONITOREO ---")
            print(f"Total polls: {stats.get('total_polls', 0)}")
            print(f"Polls exitosos: {stats.get('successful_polls', 0)}")
            print(f"Polls fallidos: {stats.get('failed_polls', 0)}")
            print(f"Tasa de éxito: {stats.get('success_rate', 0):.1f}%")

            # Último poll
            last_poll = status.get('last_poll_time')
            if last_poll:
                print(f"Último chequeo: {last_poll}")
            else:
                print("Último chequeo: Nunca")

            # Datos de cuenta actuales
            if self.last_account_data:
                print(f"\n--- DATOS DE CUENTA ACTUALES ---")
                print(f"Balance: ${self.last_account_data.get('balance', 0):,.2f}")
                print(f"Equity: ${self.last_account_data.get('equity', 0):,.2f}")
                print(f"Margen libre: ${self.last_account_data.get('margin_free', 0):,.2f}")
                print(f"Posiciones abiertas: {self.last_account_data.get('positions_count', 0)}")
                print(f"Profit total: ${self.last_account_data.get('total_profit', 0):,.2f}")

            # Filtros activos
            active_filters = status.get('active_filters', [])
            print(f"\n--- FILTROS ACTIVOS ---")
            if active_filters:
                for filter_name in active_filters:
                    print(f"- {filter_name}")
            else:
                print("Ningún filtro activo")

            # Información detallada de Max Loss Daily si está activo
            self._show_detailed_max_loss_daily_info()

            # Optimizador de recursos
            optimizer_stats = status.get('resource_optimizer', {})
            if optimizer_stats:
                print(f"\n--- OPTIMIZACIÓN DE RECURSOS ---")
                intervals = optimizer_stats.get('intervals', {})
                print(f"Intervalo actual: {intervals.get('default', 30)}s")
                print(f"Cambios consecutivos sin actividad: {optimizer_stats.get('consecutive_unchanged', 0)}")

            # Errores
            last_error = status.get('last_error')
            if last_error:
                print(f"\n--- ÚLTIMO ERROR ---")
                print(f"Error: {last_error}")

        except Exception as e:
            print(f"\n[ERROR] Error obteniendo estado: {str(e)}")

        input("\nPresiona Enter para continuar...")

    def _configure_filters_menu(self):
        """Menú de configuración de filtros."""
        print("\n" + "="*40)
        print("  CONFIGURACIÓN DE FILTROS")
        print("="*40)

        if not self.selected_account_id:
            print("\n[ERROR] Primero debes seleccionar una cuenta")
            input("\nPresiona Enter para continuar...")
            return

        print(f"\nCuenta: {self.selected_account_id}")

        # Mostrar filtros realmente implementados
        print("\nFiltros disponibles:")
        print("1. Proteccion de Drawdown - Alertar cuando equity baje de un limite")
        print("2. Max Loss Daily - Controlar perdida maxima diaria")
        print("3. Profit Target - Asegurar ganancias al alcanzar objetivo [NUEVO]")

        print("\nOpciones:")
        print("A. Activar filtro")
        print("D. Desactivar filtro")
        print("V. Ver filtros activos")
        print("0. Volver al menú principal")

        choice = input("\nSelecciona una opción: ").strip().upper()

        if choice == "0":
            return
        elif choice == "A":
            self._activate_filter_menu()
        elif choice == "D":
            self._deactivate_filter_menu()
        elif choice == "V":
            self._show_active_filters()
        else:
            print("[ERROR] Opción inválida")

        input("\nPresiona Enter para continuar...")

    def _show_active_filters(self):
        """Mostrar filtros activos."""
        print("\n--- FILTROS ACTIVOS ---")

        if not self.guardian_engine:
            print("No hay guardian activo")
            return

        try:
            active_filters = self.guardian_engine.get_active_filters()

            if not active_filters:
                print("Ningún filtro activo")
            else:
                for filter_name in active_filters:
                    print(f"- {filter_name} [ACTIVO]")

        except Exception as e:
            print(f"Error obteniendo filtros: {str(e)}")

    def _start_monitoring(self):
        """Iniciar monitoreo 24/7."""
        print("\n" + "="*40)
        print("  INICIAR MONITOREO")
        print("="*40)

        if not self.guardian_engine:
            print("\n[ERROR] Primero debes seleccionar una cuenta")
            input("\nPresiona Enter para continuar...")
            return

        if self.guardian_engine.is_running:
            print("\n[INFO] El monitoreo ya está activo")
            input("\nPresiona Enter para continuar...")
            return

        try:
            print(f"\nCuenta seleccionada: {self.selected_account_id}")
            print("¿Confirmas iniciar monitoreo 24/7? (s/n): ", end="")

            confirm = input().strip().lower()

            if confirm in ['s', 'si', 'y', 'yes']:
                print("\n[INFO] Iniciando motor de monitoreo...")

                if self.guardian_engine.start():
                    print("[OK] Guardian Engine iniciado correctamente")
                    print("[INFO] Estado: MONITORING")
                    print("[INFO] El monitoreo continuará en segundo plano")
                    print("\nUsa la opción 2 para ver el estado en cualquier momento")
                else:
                    print("[ERROR] No se pudo iniciar el monitoreo")
                    print("Verifica la conexión a MT5 y la configuración de la cuenta")
            else:
                print("\n[INFO] Operación cancelada")

        except Exception as e:
            print(f"\n[ERROR] Error iniciando monitoreo: {str(e)}")
            self.logger.error(f"Error iniciando monitoreo: {str(e)}")

        input("\nPresiona Enter para continuar...")

    def _stop_monitoring(self):
        """Detener monitoreo."""
        print("\n" + "="*40)
        print("  DETENER MONITOREO")
        print("="*40)

        if not self.guardian_engine:
            print("\n[INFO] No hay guardian activo")
            input("\nPresiona Enter para continuar...")
            return

        if not self.guardian_engine.is_running:
            print("\n[INFO] El monitoreo ya está detenido")
            input("\nPresiona Enter para continuar...")
            return

        try:
            # Mostrar estado actual
            status = self.guardian_engine.get_status()
            uptime = status.get('uptime_seconds', 0)
            hours = int(uptime // 3600)
            minutes = int((uptime % 3600) // 60)

            print(f"\nEstado actual: {status.get('state', 'UNKNOWN')}")
            print(f"Tiempo activo: {hours}h {minutes}m")

            print("\n¿Confirmas detener monitoreo? (s/n): ", end="")
            confirm = input().strip().lower()

            if confirm in ['s', 'si', 'y', 'yes']:
                print("\n[INFO] Deteniendo motor de monitoreo...")

                if self.guardian_engine.stop("Parada manual por usuario"):
                    print("[OK] Guardian Engine detenido correctamente")
                    print("[INFO] Estado: STOPPED")
                else:
                    print("[ERROR] Error deteniendo el monitoreo")
            else:
                print("\n[INFO] Operación cancelada")

        except Exception as e:
            print(f"\n[ERROR] Error deteniendo monitoreo: {str(e)}")
            self.logger.error(f"Error deteniendo monitoreo: {str(e)}")

        input("\nPresiona Enter para continuar...")

    def _real_time_monitor(self):
        """Monitor en tiempo real con actualizaciones automáticas."""
        print("\n" + "="*60)
        print("  MONITOR EN TIEMPO REAL - GUARDIANS")
        print("="*60)
        print("Presiona Ctrl+C para salir del monitor en tiempo real")
        print("-" * 60)

        if not self.guardian_engine or not self.selected_account_id:
            print("\n[ERROR] No hay cuenta seleccionada o guardian configurado")
            input("\nPresiona Enter para continuar...")
            return

        try:
            import time
            while True:
                # Limpiar pantalla (compatible con Windows y Unix)
                import os
                os.system('cls' if os.name == 'nt' else 'clear')

                print("="*60)
                print("  MONITOR EN TIEMPO REAL - GUARDIANS")
                print("="*60)
                print("Actualizando cada 3 segundos... (Ctrl+C para salir)")
                print("-" * 60)

                # Obtener datos frescos (forzar actualización en monitor)
                self._refresh_account_data(force=True)

                if self.last_account_data:
                    # Datos principales
                    print(f"\n[CUENTA] {self.selected_account_id}")
                    print(f"[BALANCE] ${self.last_account_data.get('balance', 0):,.2f}")
                    print(f"[EQUITY]  ${self.last_account_data.get('equity', 0):,.2f}")
                    print(f"[MARGIN]  ${self.last_account_data.get('margin_free', 0):,.2f}")
                    print(f"[POSICIONES] {self.last_account_data.get('positions_count', 0)}")
                    print(f"[ORDENES] {self.last_account_data.get('pending_orders_count', 0)}")
                    print(f"[PROFIT]  ${self.last_account_data.get('total_profit', 0):,.2f}")

                    # Estado del guardian
                    if self.guardian_engine:
                        if self.guardian_engine.is_running:
                            status = self.guardian_engine.get_status()
                            uptime = status.get('uptime_seconds', 0)
                            hours = int(uptime // 3600)
                            minutes = int((uptime % 3600) // 60)
                            seconds = int(uptime % 60)
                            print(f"[ESTADO]  MONITORING ({hours:02d}:{minutes:02d}:{seconds:02d})")
                        else:
                            print("[ESTADO]  STOPPED")

                        # Mostrar filtros activos
                        active_filters = self.guardian_engine.get_active_filters()
                        if active_filters:
                            print(f"[FILTROS] {len(active_filters)} activos: {', '.join(active_filters)}")
                        else:
                            print("[FILTROS] Ninguno activo")

                    # Detalle de órdenes pendientes (si las hay)
                    pending_orders = self.last_account_data.get('pending_orders', [])
                    if pending_orders:
                        print(f"\n[ORDENES PENDIENTES]")
                        for i, order in enumerate(pending_orders[:5], 1):  # Mostrar máximo 5
                            # Compatibilidad con objetos MT5 TradeOrder y diccionarios
                            if hasattr(order, 'symbol'):
                                # MT5 TradeOrder object
                                symbol = order.symbol
                                order_type = str(order.type) if hasattr(order, 'type') else 'N/A'
                                volume = order.volume_current if hasattr(order, 'volume_current') else 0
                                price = order.price_open if hasattr(order, 'price_open') else 0
                            elif isinstance(order, dict):
                                # Dictionary format
                                symbol = order.get('symbol', 'N/A')
                                order_type = order.get('type', 'N/A')
                                volume = order.get('volume', 0)
                                price = order.get('price_open', 0)
                            else:
                                continue

                            print(f"  {i}. {symbol} {order_type} {volume:.2f} @ {price:.5f}")

                        if len(pending_orders) > 5:
                            print(f"  ... y {len(pending_orders) - 5} más")

                    # Mostrar información de Max Loss Daily si está activo
                    self._show_max_loss_daily_info()

                    # Mostrar información de Max Drawdown Protection si está activo
                    self._show_detailed_max_drawdown_info()

                    # Mostrar información de Profit Target si está activo
                    self._show_profit_target_info()

                    # Mostrar alertas de filtros con contexto mejorado (últimas 3)
                    if self.filter_alerts:
                        print(f"\n[ALERTAS FILTROS]")
                        recent_alerts = self.filter_alerts[-3:]  # Últimas 3 alertas
                        for alert in recent_alerts:
                            timestamp = alert['timestamp'].strftime("%H:%M:%S")

                            # Status con información de acciones
                            if alert['action_executed']:
                                positions = alert.get('positions_closed', 0)
                                orders = alert.get('orders_cancelled', 0)
                                action_info = f"({positions}P/{orders}O)" if positions > 0 or orders > 0 else ""
                                status = f"EJECUTADO {action_info}"
                            else:
                                status = "ALERTA"

                            # Mostrar contexto si está disponible
                            context = alert.get('context', '')
                            if context and context != 'Sin contexto adicional':
                                print(f"  {timestamp} [{status}] {alert['filter_name']}: {alert['message']}")
                                print(f"    └─ {context}")
                            else:
                                print(f"  {timestamp} [{status}] {alert['filter_name']}: {alert['message']}")

                    # Timestamp
                    from datetime import datetime
                    now = datetime.now().strftime("%H:%M:%S")
                    print(f"\n[ACTUALIZADO] {now}")

                else:
                    print("\n[ERROR] No se pudieron obtener datos de la cuenta")
                    print("        Verifica la conexión MT5")

                # Esperar 3 segundos - sin mensaje repetitivo
                time.sleep(3)

        except KeyboardInterrupt:
            print("\n\n[INFO] Saliendo del monitor en tiempo real...")
            time.sleep(1)
        except Exception as e:
            print(f"\n[ERROR] Error en monitor tiempo real: {str(e)}")
            input("\nPresiona Enter para continuar...")

    def _activate_filter_menu(self):
        """Menú para activar filtros específicos."""
        print("\n" + "="*40)
        print("  ACTIVAR FILTRO")
        print("="*40)

        print("\nFiltros disponibles:")
        print("1. Proteccion de Drawdown - Alertar cuando equity baje de un limite")
        print("2. Max Loss Daily - Controlar perdida maxima diaria")
        print("3. Profit Target - Asegurar ganancias al alcanzar objetivo [NUEVO]")
        print("0. Cancelar")

        choice = input("\nSelecciona filtro a activar: ").strip()

        if choice == "1":
            self._setup_max_drawdown_protection_filter()
        elif choice == "2":
            self._setup_max_loss_daily_filter()
        elif choice == "3":
            self._setup_profit_target_filter()
        elif choice == "0":
            return
        else:
            print("[ERROR] Opción inválida")

    def _deactivate_filter_menu(self):
        """Menú para desactivar filtros específicos."""
        print("\n" + "="*40)
        print("  DESACTIVAR FILTRO")
        print("="*40)

        if not self.guardian_engine:
            print("\n[ERROR] No hay guardian engine activo")
            return

        # Obtener filtros activos
        active_filters = []
        try:
            for filter_instance in self.guardian_engine.active_filters:
                filter_name = getattr(filter_instance, 'name', 'Unknown')
                filter_type = filter_instance.__class__.__name__
                active_filters.append({
                    'instance': filter_instance,
                    'name': filter_name,
                    'type': filter_type
                })
        except Exception as e:
            print(f"[ERROR] Error obteniendo filtros activos: {str(e)}")
            return

        if not active_filters:
            print("\n[INFO] No hay filtros activos para desactivar")
            return

        print("\nFiltros activos:")
        for i, filter_info in enumerate(active_filters, 1):
            filter_name = filter_info['name']
            filter_type = filter_info['type']

            # Mostrar información específica según el tipo
            if filter_type == 'MaxLossDailyFilter':
                try:
                    status = filter_info['instance'].get_status()
                    if status.get('loss_type') == 'fixed':
                        amount = status.get('max_loss_amount', 0)
                        limit_info = f"${amount:,.0f} fijo"
                    else:
                        percentage = status.get('max_loss_percentage', 0)
                        limit_info = f"{percentage}% del equity"

                    protection_status = "PROTECCION ACTIVA" if status.get('protection_active') else "Monitoreando"
                    print(f"{i}. {filter_name} - Limite: {limit_info} - Estado: {protection_status}")
                except:
                    print(f"{i}. {filter_name} - Max Loss Daily")
            elif filter_type == 'MaxDrawdownProtectionFilter':
                try:
                    status = filter_info['instance'].get_status()
                    target_equity = status.get('target_equity', 0)
                    print(f"{i}. {filter_name} - Drawdown limite: ${target_equity:,.0f}")
                except:
                    print(f"{i}. {filter_name} - Proteccion Drawdown")
            elif filter_type == 'ProfitTargetFilter':
                try:
                    metrics = filter_info['instance'].get_detailed_metrics()
                    target_equity = metrics.get('target_equity', 0)
                    initial_equity = metrics.get('initial_equity', 0)
                    profit_goal = target_equity - initial_equity if initial_equity else 0
                    progress = metrics.get('progress_percentage', 0)
                    print(f"{i}. {filter_name} - Objetivo: ${target_equity:,.0f} (Ganancia: ${profit_goal:,.0f}) - Progreso: {progress:.1f}%")
                except:
                    print(f"{i}. {filter_name} - Profit Target")
            else:
                print(f"{i}. {filter_name} - {filter_type}")

        print("0. Cancelar")

        choice = input("\nSelecciona filtro a desactivar: ").strip()

        if choice == "0":
            return

        try:
            filter_index = int(choice) - 1
            if 0 <= filter_index < len(active_filters):
                filter_to_remove = active_filters[filter_index]
                filter_name = filter_to_remove['name']

                # Confirmar desactivación
                print(f"\n¿Estas seguro de desactivar el filtro '{filter_name}'?")
                confirm = input("Esta acción detendra el monitoreo de este filtro (s/n): ").strip().lower()

                if confirm == 's':
                    # Desactivar el filtro
                    success = self.guardian_engine.remove_filter(filter_name)
                    if success:
                        print(f"\n[OK] Filtro '{filter_name}' desactivado exitosamente")
                        self.logger.info(f"Filtro {filter_name} desactivado por usuario")
                    else:
                        print(f"\n[ERROR] No se pudo desactivar el filtro '{filter_name}'")
                else:
                    print("\n[INFO] Desactivación cancelada")
            else:
                print("[ERROR] Selección inválida")
        except ValueError:
            print("[ERROR] Ingresa un número válido")
        except Exception as e:
            print(f"[ERROR] Error desactivando filtro: {str(e)}")
            self.logger.error(f"Error en desactivación de filtro: {str(e)}")

    def _setup_max_drawdown_protection_filter(self):
        """Configurar filtro de protección de drawdown."""
        try:
            print("\n=== CONFIGURAR PROTECCIÓN DE DRAWDOWN ===")

            if not self.last_account_data:
                print("[ERROR] No hay datos de cuenta disponibles")
                return

            current_equity = self.last_account_data.get('equity', 0)
            print(f"Equity actual: ${current_equity:,.2f}")

            # Solicitar límite mínimo
            while True:
                try:
                    min_equity_input = input(f"\nEquity mínimo permitido (actual: ${current_equity:,.2f}): ").strip()
                    if not min_equity_input:
                        print("[ERROR] Debes ingresar un valor")
                        continue

                    min_equity = float(min_equity_input.replace(',', '').replace('$', ''))

                    if min_equity >= current_equity:
                        print(f"[WARNING] El límite ${min_equity:,.2f} es mayor o igual al equity actual")
                        confirm = input("¿Continuar? (s/n): ").strip().lower()
                        if confirm != 's':
                            continue

                    break

                except ValueError:
                    print("[ERROR] Ingresa un número válido")

            # Solicitar acción
            print("\nAcciones disponibles:")
            print("1. Solo alertar (recomendado)")
            print("2. Pausar trading (cerrar posiciones, cancelar ordenes)")
            print("3. Detener cuenta completamente (cerrar todo + deshabilitar trading permanente)")

            while True:
                action_choice = input("Selecciona acción (1-3): ").strip()
                if action_choice == "1":
                    action = "alert"
                    break
                elif action_choice == "2":
                    action = "pause"
                    break
                elif action_choice == "3":
                    action = "stop"
                    break
                else:
                    print("[ERROR] Selecciona 1, 2 o 3")

            # Crear y activar filtro
            from guardians.filters import MaxDrawdownProtectionFilter

            filter_name = f"DrawdownProtection_{min_equity:.0f}"
            filter_config = {
                'name': filter_name,
                'target_equity': min_equity,
                'action': action,
                'initial_equity': current_equity,
                'continuous_protection': True,
                'permanent_disable': True,
                'auto_close_new_trades': True
            }

            drawdown_filter = MaxDrawdownProtectionFilter(filter_name, filter_config)

            # Agregar al guardian engine
            if self.guardian_engine:
                success = self.guardian_engine.add_filter(drawdown_filter)
                if success:
                    drawdown_filter.activate()
                    action_description = {
                        'alert': 'Solo alertar',
                        'pause': 'Cerrar posiciones + cancelar ordenes',
                        'stop': 'Cerrar todo + deshabilitar trading permanente'
                    }

                    print(f"\n[OK] FILTRO DRAWDOWN ACTIVADO:")
                    print(f"     Nombre: {filter_name}")
                    print(f"     Límite: ${min_equity:,.2f}")
                    print(f"     Comportamiento: {action_description.get(action, action)}")
                    print(f"     Estado: ACTIVO - Monitoreando continuamente")

                    if action == 'stop':
                        print(f"     [WARNING] Modo agresivo: cancelará TODAS las operaciones")
                        print(f"               y deshabilitará trading permanentemente")
                else:
                    print("[ERROR] No se pudo agregar el filtro")
            else:
                print("[ERROR] No hay guardian engine configurado")

        except Exception as e:
            print(f"[ERROR] Error configurando filtro: {str(e)}")

    def _setup_max_loss_daily_filter(self):
        """Configurar filtro de pérdida máxima diaria."""
        try:
            print("\n=== CONFIGURAR MAX LOSS DAILY ===")

            if not self.last_account_data:
                print("[ERROR] No hay datos de cuenta disponibles")
                return

            current_equity = self.last_account_data.get('equity', 0)
            print(f"Equity actual: ${current_equity:,.2f}")

            # 1. Tipo de límite
            print("\n1. Tipo de límite:")
            print("   [1] Cantidad fija en dinero")
            print("   [2] Porcentaje del equity actual")

            while True:
                loss_type_choice = input("\n> Selección: ").strip()
                if loss_type_choice == "1":
                    loss_type = "fixed"
                    break
                elif loss_type_choice == "2":
                    loss_type = "percentage"
                    break
                else:
                    print("[ERROR] Selecciona 1 o 2")

            # 2. Cantidad de pérdida máxima
            print(f"\n2. Pérdida máxima permitida por día:")
            print(f"   Equity actual: ${current_equity:,.2f}")

            max_loss_amount = 0.0
            max_loss_percentage = 0.0

            while True:
                try:
                    if loss_type == "fixed":
                        loss_input = input(f"\n> Cantidad máxima de pérdida ($): ").strip()
                        if not loss_input:
                            print("[ERROR] Debes ingresar un valor")
                            continue

                        max_loss_amount = float(loss_input.replace(',', '').replace('$', ''))

                        if max_loss_amount <= 0:
                            print("[ERROR] La cantidad debe ser mayor a 0")
                            continue
                        if max_loss_amount >= current_equity:
                            print(f"[WARNING] La cantidad ${max_loss_amount:,.2f} es mayor al equity actual")
                            confirm = input("¿Continuar? (s/n): ").strip().lower()
                            if confirm != 's':
                                continue

                        break

                    else:  # percentage
                        pct_input = input(f"\n> Porcentaje máximo de pérdida (%): ").strip()
                        if not pct_input:
                            print("[ERROR] Debes ingresar un valor")
                            continue

                        max_loss_percentage = float(pct_input.replace('%', ''))

                        if max_loss_percentage <= 0 or max_loss_percentage > 100:
                            print("[ERROR] El porcentaje debe estar entre 0 y 100")
                            continue

                        # Calcular cantidad equivalente para mostrar
                        equivalent_amount = current_equity * (max_loss_percentage / 100)
                        print(f"   Equivalente a: ${equivalent_amount:,.2f}")

                        if max_loss_percentage > 20:
                            print(f"[WARNING] {max_loss_percentage}% es un porcentaje muy alto")
                            confirm = input("¿Continuar? (s/n): ").strip().lower()
                            if confirm != 's':
                                continue

                        break

                except ValueError:
                    print("[ERROR] Ingresa un número válido")

            # 3. Hora de reinicio
            print("\n3. Hora de reinicio diario (formato 24h):")
            print("   Ejemplo: 00:00 para medianoche, 08:00 para 8 AM")

            while True:
                reset_time = input("\n> Hora de reinicio (HH:MM): ").strip()
                if not reset_time:
                    reset_time = "00:00"
                    break

                # Validar formato
                try:
                    from datetime import time
                    time.fromisoformat(reset_time + ':00')
                    break
                except ValueError:
                    print("[ERROR] Formato inválido. Use HH:MM (ej: 08:30)")

            # 4. Zona horaria para reset diario
            print("\n4. Zona horaria para reset diario:")
            print("   [1] UTC (recomendado) - Reset a medianoche hora UTC")
            print("   [2] Local del sistema - Reset a medianoche hora local de este PC")
            print("   [3] Broker timezone - Reset a medianoche hora del servidor MT5")

            while True:
                tz_choice = input("\n> Selección: ").strip()
                if tz_choice == "1":
                    timezone_type = "UTC"
                    break
                elif tz_choice == "2":
                    timezone_type = "local"
                    break
                elif tz_choice == "3":
                    timezone_type = "broker"
                    break
                else:
                    print("[ERROR] Selecciona 1, 2 o 3")

            # 5. Acción cuando se alcance el límite
            print("\n5. Acción cuando se alcance el límite:")
            print("   [1] Solo alertar")
            print("   [2] Cerrar posiciones y alertar")
            print("   [3] Cerrar todo (posiciones + órdenes) y alertar (recomendado)")

            while True:
                action_choice = input("\n> Selección: ").strip()
                if action_choice == "1":
                    action = "alert"
                    close_positions = False
                    close_orders = False
                    break
                elif action_choice == "2":
                    action = "stop"
                    close_positions = True
                    close_orders = False
                    break
                elif action_choice == "3":
                    action = "stop"
                    close_positions = True
                    close_orders = True
                    break
                else:
                    print("[ERROR] Selecciona 1, 2 o 3")

            # 6. Protección continua (siempre activada)
            continuous_protection = True
            disable_trading = True

            # Crear y configurar filtro
            from guardians.filters import MaxLossDailyFilter

            filter_config = {
                'loss_type': loss_type,
                'max_loss_amount': max_loss_amount,
                'max_loss_percentage': max_loss_percentage,
                'reset_time': reset_time,
                'timezone': timezone_type,
                'action': action,
                'close_positions': close_positions,
                'close_orders': close_orders,
                'warning_threshold': 0.8,  # Warning al 80%
                'continuous_protection': continuous_protection,
                'disable_trading': disable_trading
            }

            # Generar nombre único
            if loss_type == "fixed":
                filter_name = f"MaxLossDaily_{int(max_loss_amount)}"
                limit_display = f"${max_loss_amount:,.2f}"
            else:
                filter_name = f"MaxLossDaily_{max_loss_percentage}pct"
                limit_display = f"{max_loss_percentage}% (${current_equity * (max_loss_percentage / 100):,.2f})"

            # Crear filtro
            max_loss_filter = MaxLossDailyFilter(filter_name, filter_config)

            # Agregar al guardian engine
            if self.guardian_engine:
                success = self.guardian_engine.add_filter(max_loss_filter)
                if success:
                    max_loss_filter.activate()
                    print(f"\n[OK] Filtro Max Loss Daily activado:")
                    print(f"     Nombre: {filter_name}")
                    print(f"     Límite: {limit_display} por día")
                    print(f"     Reset: {reset_time} {timezone_type}")

                    # Mostrar acciones
                    actions_desc = []
                    if close_positions:
                        actions_desc.append("cerrar posiciones")
                    if close_orders:
                        actions_desc.append("cancelar órdenes")
                    if not actions_desc:
                        actions_desc.append("solo alertar")

                    print(f"     Acciones: {', '.join(actions_desc)}")
                    print(f"     Protección continua: ACTIVA")
                    print(f"     Warning: {limit_display} x 80% = ${(max_loss_amount if loss_type == 'fixed' else current_equity * max_loss_percentage / 100) * 0.8:,.2f}")
                    print(f"     Estado: ACTIVO - Monitoreando")
                else:
                    print("[ERROR] No se pudo agregar el filtro")
            else:
                print("[ERROR] No hay guardian engine configurado")

        except Exception as e:
            print(f"[ERROR] Error configurando filtro Max Loss Daily: {str(e)}")
            self.logger.error(f"Error configurando Max Loss Daily filter: {str(e)}")

    def _setup_profit_target_filter(self):
        """Configurar filtro de objetivo de ganancia (Profit Target)."""
        try:
            print("\n=== CONFIGURAR PROFIT TARGET ===")
            print("Asegura tus ganancias cerrando operaciones al alcanzar un objetivo de equity")

            if not self.last_account_data:
                print("[ERROR] No hay datos de cuenta disponibles")
                return

            current_equity = self.last_account_data.get('equity', 0)
            print(f"\nEquity actual: ${current_equity:,.2f}")

            # Solicitar objetivo de equity
            print(f"\n1. Objetivo de equity a alcanzar:")
            print(f"   (Debe ser MAYOR al equity actual)")
            print(f"   Ejemplo: Si tienes $100,000 y quieres asegurar $10,000 de ganancia")
            print(f"            ingresa: 110000")

            while True:
                try:
                    target_input = input(f"\n> Objetivo de equity: $").strip()
                    if not target_input:
                        print("[ERROR] Debes ingresar un valor")
                        continue

                    target_equity = float(target_input.replace(',', '').replace('$', ''))

                    if target_equity <= current_equity:
                        print(f"[ERROR] El objetivo ${target_equity:,.2f} debe ser MAYOR al equity actual ${current_equity:,.2f}")
                        print(f"        Este filtro protege GANANCIAS, no pérdidas")
                        continue

                    # Mostrar ganancia objetivo
                    target_profit = target_equity - current_equity
                    print(f"\n[INFO] Ganancia objetivo: ${target_profit:,.2f}")
                    print(f"       Una vez alcanzado ${target_equity:,.2f}, se cerraran TODAS las operaciones")
                    confirm = input("       ¿Confirmar? (s/n): ").strip().lower()
                    if confirm == 's':
                        break

                except ValueError:
                    print("[ERROR] Ingresa un número válido")

            # Solicitar warning threshold
            print("\n2. Warning threshold (% de progreso para alerta previa):")
            print("   [1] 90% (alertar cuando falte 10% para el objetivo)")
            print("   [2] 95% (alertar cuando falte 5% para el objetivo) [RECOMENDADO]")
            print("   [3] 99% (alertar cuando falte 1% para el objetivo)")

            while True:
                threshold_choice = input("\n> Selección: ").strip()
                if threshold_choice == "1":
                    warning_threshold = 0.90
                    break
                elif threshold_choice == "2":
                    warning_threshold = 0.95
                    break
                elif threshold_choice == "3":
                    warning_threshold = 0.99
                    break
                else:
                    print("[ERROR] Selecciona 1, 2 o 3")

            # Mostrar equity de warning
            target_profit = target_equity - current_equity
            warning_equity = current_equity + (target_profit * warning_threshold)
            print(f"\n[INFO] Warning se activará en: ${warning_equity:,.2f}")

            # Solicitar acción
            print("\n3. Acción cuando se alcance el objetivo:")
            print("   [1] Solo alertar (no cerrar operaciones)")
            print("   [2] Cerrar posiciones y alertar")
            print("   [3] Cerrar todo (posiciones + órdenes) y alertar [RECOMENDADO]")

            while True:
                action_choice = input("\n> Selección: ").strip()
                if action_choice == "1":
                    action = "alert"
                    close_positions = False
                    close_orders = False
                    break
                elif action_choice == "2":
                    action = "stop"
                    close_positions = True
                    close_orders = False
                    break
                elif action_choice == "3":
                    action = "stop"
                    close_positions = True
                    close_orders = True
                    break
                else:
                    print("[ERROR] Selecciona 1, 2 o 3")

            # Crear y configurar filtro
            from guardians.filters import ProfitTargetFilter

            filter_config = {
                'target_equity': target_equity,
                'initial_equity': current_equity,  # Se detecta automáticamente pero podemos enviarlo
                'warning_threshold': warning_threshold,
                'action': action,
                'close_positions': close_positions,
                'close_orders': close_orders,
                'continuous_protection': True,  # Siempre True para Profit Target
                'permanent_disable': True,      # Siempre True para Profit Target
                'auto_close_new_trades': True   # Siempre True para Profit Target
            }

            # Generar nombre único
            profit_amount = int(target_equity - current_equity)
            filter_name = f"ProfitTarget_{profit_amount}"

            # Crear filtro
            profit_filter = ProfitTargetFilter(filter_name, filter_config)

            # Agregar al guardian engine
            if self.guardian_engine:
                success = self.guardian_engine.add_filter(profit_filter)
                if success:
                    profit_filter.activate()
                    print(f"\n[OK] Filtro Profit Target activado:")
                    print(f"     Nombre: {filter_name}")
                    print(f"     Equity inicial: ${current_equity:,.2f}")
                    print(f"     Objetivo: ${target_equity:,.2f}")
                    print(f"     Ganancia objetivo: ${target_profit:,.2f}")
                    print(f"     Warning: ${warning_equity:,.2f} ({warning_threshold*100:.0f}% del progreso)")

                    # Mostrar acciones
                    actions_desc = []
                    if close_positions:
                        actions_desc.append("cerrar posiciones")
                    if close_orders:
                        actions_desc.append("cancelar órdenes")
                    if not actions_desc:
                        actions_desc.append("solo alertar")

                    print(f"     Acciones: {', '.join(actions_desc)}")
                    print(f"     Protección INFINITA: Una vez alcanzado, NUNCA se resetea")
                    print(f"     Estado: ACTIVO - Monitoreando progreso")
                    print(f"\n[IMPORTANTE] Este filtro NO se resetea automáticamente")
                    print(f"              Una vez alcanzado el objetivo, la protección es PERMANENTE")
                else:
                    print("[ERROR] No se pudo agregar el filtro")
            else:
                print("[ERROR] No hay guardian engine configurado")

        except Exception as e:
            print(f"[ERROR] Error configurando filtro Profit Target: {str(e)}")
            self.logger.error(f"Error configurando Profit Target filter: {str(e)}")

    def _exit_guardians(self):
        """Salir del módulo guardians."""
        print("\n[INFO] Finalizando Guardians...")

        try:
            # Detener guardian si está activo
            if self.guardian_engine and self.guardian_engine.is_running:
                print("[INFO] Deteniendo monitoreo activo...")
                self.guardian_engine.stop("Salida del módulo")

            # Cleanup
            if self.guardian_engine:
                self.guardian_engine.cleanup()

            self.logger.info("Módulo Guardians finalizado")
            print("[OK] Guardians finalizado correctamente")

        except Exception as e:
            print(f"[WARNING] Error al finalizar: {str(e)}")
            self.logger.error(f"Error al finalizar: {str(e)}")

        print("\nVolviendo al menú principal de AUTRADE...")


if __name__ == "__main__":
    # Permitir ejecución directa para testing
    manager = GuardianManagerMain()
    manager.run()