#!/usr/bin/env python3
"""
MT5 OPERATIONS - Operaciones MT5 reutilizables
==============================================

Componente extraído del MaxLossDaily filter para reutilización
en múltiples filtros. Contiene todas las operaciones críticas de MT5.

Autor: AUTRADE Development Team
Versión: 2.1.0
"""

import logging
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Dict, Any, Optional, List, Tuple


class MT5Operations:
    """Operaciones MT5 reutilizables para todos los filtros."""

    @staticmethod
    def close_all_positions_and_orders_ultra_fast(account_data: Dict[str, Any], mt5_connector, logger: logging.Logger) -> Dict[str, Any]:
        """
        CIERRE ULTRA-RÁPIDO EN PARALELO de todas las posiciones y órdenes.
        Optimizado para velocidad máxima usando threading.

        Args:
            account_data: Datos de la cuenta con posiciones y órdenes
            mt5_connector: Conector MT5 para operaciones
            logger: Logger para registro

        Returns:
            Dict con resultados: {'positions_closed': int, 'orders_cancelled': int, 'errors': []}
        """
        start_time = datetime.now()
        logger.critical("[ULTRA-FAST] INICIANDO CIERRE PARALELO DE TODAS LAS OPERACIONES")

        positions = account_data.get('positions', [])
        orders = account_data.get('pending_orders', [])

        total_operations = len(positions) + len(orders)
        if total_operations == 0:
            return {'positions_closed': 0, 'orders_cancelled': 0, 'errors': []}

        logger.critical(f"[ULTRA-FAST] CERRANDO {len(positions)} posiciones + {len(orders)} órdenes EN PARALELO")

        # Verificar MT5Connector
        if not mt5_connector:
            error_msg = "No MT5Connector available"
            return {'positions_closed': 0, 'orders_cancelled': 0, 'errors': [error_msg]}

        results = {'positions_closed': 0, 'orders_cancelled': 0, 'errors': []}

        # CIERRE PARALELO usando ThreadPoolExecutor para máxima velocidad
        max_workers = min(total_operations, 10)  # Máximo 10 threads simultáneos

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = []

            # Enviar todas las posiciones para cierre paralelo
            for position in positions:
                future = executor.submit(MT5Operations._close_single_position_fast, position, logger)
                futures.append(('position', future))

            # Enviar todas las órdenes para cancelación paralela
            for order in orders:
                future = executor.submit(MT5Operations._cancel_single_order_fast, order, logger)
                futures.append(('order', future))

            # Recoger resultados conforme van completándose
            for operation_type, future in futures:
                try:
                    success = future.result(timeout=5)  # 5 segundos máximo por operación
                    if success:
                        if operation_type == 'position':
                            results['positions_closed'] += 1
                        else:
                            results['orders_cancelled'] += 1
                except Exception as e:
                    error_msg = f"Error en {operation_type}: {str(e)}"
                    results['errors'].append(error_msg)
                    logger.error(f"[ULTRA-FAST] {error_msg}")

        elapsed_time = (datetime.now() - start_time).total_seconds()
        logger.critical(f"[ULTRA-FAST] COMPLETADO: {results['positions_closed']} pos + {results['orders_cancelled']} ord cerradas en {elapsed_time:.2f}s")

        return results

    @staticmethod
    def _close_single_position_fast(position, logger: logging.Logger) -> bool:
        """
        Cerrar una posición individual de forma ultra-rápida.
        Optimizado para uso en threads paralelos.
        """
        try:
            # Extraer información de la posición (lógica existente optimizada)
            ticket = 0
            symbol = "UNKNOWN"
            position_type = 0
            volume = 0.0

            if hasattr(position, 'ticket') and hasattr(position, 'type') and hasattr(position, 'volume'):
                # MT5 Position object nativo
                ticket = position.ticket
                symbol = position.symbol
                position_type = position.type
                volume = position.volume
            elif hasattr(position, 'symbol') and hasattr(position, 'side') and hasattr(position, 'size'):
                # AUTRADE Position object - buscar en MT5 rápidamente
                try:
                    import MetaTrader5 as mt5
                    mt5_positions = mt5.positions_get(symbol=position.symbol)
                    if mt5_positions:
                        for mt5_pos in mt5_positions:
                            mt5_side = 'long' if mt5_pos.type == 0 else 'short'
                            if mt5_side == position.side and abs(float(mt5_pos.volume) - float(position.size)) < 0.001:
                                ticket = mt5_pos.ticket
                                symbol = mt5_pos.symbol
                                position_type = mt5_pos.type
                                volume = mt5_pos.volume
                                break
                        else:
                            return False
                    else:
                        return False
                except Exception:
                    return False
            elif isinstance(position, dict):
                # Dictionary format
                ticket = position.get('ticket', 0)
                symbol = position.get('symbol', 'UNKNOWN')
                position_type = position.get('type', 0)
                volume = position.get('volume', 0.0)
            else:
                return False

            # Cierre usando método unificado
            if ticket > 0:
                return MT5Operations._close_position_mt5(ticket, symbol, position_type, volume, logger)

            return False

        except Exception as e:
            logger.error(f"[ULTRA-FAST] Error cerrando posición: {str(e)}")
            return False

    @staticmethod
    def _cancel_single_order_fast(order, logger: logging.Logger) -> bool:
        """
        Cancelar una orden individual de forma ultra-rápida.
        Optimizado para uso en threads paralelos.
        """
        try:
            # Extraer ticket de la orden (compatible con múltiples tipos)
            ticket = 0
            symbol = ""
            order_type = ""

            if hasattr(order, 'ticket') and hasattr(order, 'symbol'):
                # MT5 TradeOrder object nativo
                ticket = order.ticket
                symbol = order.symbol
                order_type = str(order.type) if hasattr(order, 'type') else ""
            elif hasattr(order, 'id') and hasattr(order, 'symbol'):
                # AUTRADE Order object (autrade.connectors.base.interfaces.Order)
                ticket = int(order.id)
                symbol = order.symbol
                order_type = order.type.name if hasattr(order.type, 'name') else str(order.type)
            elif isinstance(order, dict):
                # Dictionary format
                ticket = order.get('ticket', 0)
                symbol = order.get('symbol', '')
                order_type = str(order.get('type', ''))
            else:
                return False

            # Cancelación usando método unificado
            if ticket > 0:
                return MT5Operations._cancel_order_mt5(ticket, symbol, order_type, logger)

            return False

        except Exception as e:
            logger.error(f"[ULTRA-FAST] Error cancelando orden: {str(e)}")
            return False

    @staticmethod
    def close_all_positions(account_data: Dict[str, Any], mt5_connector, logger: logging.Logger) -> int:
        """
        Cerrar todas las posiciones abiertas usando MT5Connector.
        Extraído de MaxLossDaily._close_all_positions()

        Args:
            account_data: Datos de la cuenta con posiciones
            mt5_connector: Conector MT5 para operaciones
            logger: Logger para registro

        Returns:
            int: Número de posiciones cerradas
        """
        positions = account_data.get('positions', [])
        closed_count = 0

        if not positions:
            return 0

        logger.critical(f"[GUARDIAN] CERRANDO {len(positions)} POSICIONES - PROTECCION ACTIVA")

        # Verificar que tengamos MT5Connector
        if not mt5_connector:
            logger.error("[ERROR] No hay MT5Connector disponible - NO SE PUEDEN CERRAR POSICIONES")
            return 0

        # Cerrar cada posición individualmente
        for position in positions:
            try:
                # Extraer información de la posición (compatible con múltiples tipos)
                if hasattr(position, 'ticket') and hasattr(position, 'type') and hasattr(position, 'volume'):
                    # MT5 Position object nativo
                    ticket = position.ticket
                    symbol = position.symbol
                    position_type = position.type  # 0=BUY, 1=SELL
                    volume = position.volume
                elif hasattr(position, 'symbol') and hasattr(position, 'side') and hasattr(position, 'size'):
                    # AUTRADE Position object (autrade.connectors.base.interfaces.Position)

                    # Intentar obtener posiciones directamente desde MT5
                    try:
                        import MetaTrader5 as mt5
                        mt5_positions = mt5.positions_get(symbol=position.symbol)
                        if mt5_positions:
                            for mt5_pos in mt5_positions:
                                # Verificar si coincide con la posición AUTRADE
                                mt5_side = 'long' if mt5_pos.type == 0 else 'short'
                                if mt5_side == position.side and abs(float(mt5_pos.volume) - float(position.size)) < 0.001:
                                    ticket = mt5_pos.ticket
                                    symbol = mt5_pos.symbol
                                    position_type = mt5_pos.type
                                    volume = mt5_pos.volume
                                    break
                            else:
                                continue
                        else:
                            continue
                    except Exception:
                        continue
                elif isinstance(position, dict):
                    # Dictionary format
                    ticket = position.get('ticket', 0)
                    symbol = position.get('symbol', 'UNKNOWN')
                    position_type = position.get('type', 0)
                    volume = position.get('volume', 0.0)
                else:
                    continue

                # Crear orden de cierre (orden contraria)
                success = MT5Operations._close_position_mt5(ticket, symbol, position_type, volume, logger)

                if success:
                    closed_count += 1

            except Exception:
                pass

        logger.critical(f"[RESULTADO] {closed_count}/{len(positions)} posiciones cerradas")
        return closed_count

    @staticmethod
    def _close_position_mt5(ticket: int, symbol: str, position_type: int, volume: float, logger: logging.Logger) -> bool:
        """
        Cerrar una posición específica creando orden contraria.
        Extraído de MaxLossDaily._close_position_mt5()

        Args:
            ticket: Ticket de la posición
            symbol: Símbolo de la posición
            position_type: Tipo (0=BUY, 1=SELL)
            volume: Volumen de la posición
            logger: Logger para registro

        Returns:
            True si se cerró exitosamente
        """
        try:
            import MetaTrader5 as mt5

            # Determinar tipo de orden contraria
            if position_type == 0:  # BUY position -> SELL to close
                order_type = mt5.ORDER_TYPE_SELL
            else:  # SELL position -> BUY to close
                order_type = mt5.ORDER_TYPE_BUY

            # Obtener precio actual
            symbol_info = mt5.symbol_info(symbol)
            if not symbol_info:
                return False

            # Usar bid para venta, ask para compra
            if position_type == 0:  # Cerrar BUY con SELL
                price = symbol_info.bid
            else:  # Cerrar SELL con BUY
                price = symbol_info.ask

            # Crear request de cierre optimizado
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": symbol,
                "volume": volume,
                "type": order_type,
                "position": ticket,  # Posición específica a cerrar
                "price": price,
                "deviation": 20,
                "magic": 0,
                "comment": "GUARDIAN_FAST_CLOSE",
                "type_filling": mt5.ORDER_FILLING_IOC,  # Immediate or Cancel para velocidad
            }

            # Enviar orden de cierre
            result = mt5.order_send(request)

            # Verificar resultado básico
            if result is None:
                return False

            # Verificar resultado
            return result.retcode == mt5.TRADE_RETCODE_DONE

        except Exception:
            return False

    @staticmethod
    def cancel_all_orders(account_data: Dict[str, Any], logger: logging.Logger) -> int:
        """
        Cancelar todas las órdenes pendientes usando MT5 directo.
        Extraído de MaxLossDaily._cancel_all_orders()

        Args:
            account_data: Datos de la cuenta con órdenes
            logger: Logger para registro

        Returns:
            int: Número de órdenes canceladas
        """
        orders = account_data.get('pending_orders', [])
        cancelled_count = 0

        if not orders:
            return 0

        logger.critical(f"[GUARDIAN] CANCELANDO {len(orders)} ORDENES PENDIENTES - PROTECCION ACTIVA")

        # Cancelar cada orden individualmente
        for order in orders:
            try:
                # Extraer información de la orden (compatible con múltiples tipos)
                if hasattr(order, 'ticket') and hasattr(order, 'type'):
                    # MT5 Order object nativo
                    ticket = order.ticket
                    symbol = order.symbol
                    order_type = order.type
                elif hasattr(order, 'id') and hasattr(order, 'symbol'):
                    # AUTRADE Order object (autrade.connectors.base.interfaces.Order)
                    ticket = int(order.id)  # Convertir id a int para MT5
                    symbol = order.symbol
                    order_type = order.type.name if hasattr(order.type, 'name') else str(order.type)
                    pass
                elif isinstance(order, dict):
                    # Dictionary format
                    ticket = order.get('ticket', 0)
                    symbol = order.get('symbol', 'UNKNOWN')
                    order_type = order.get('type', 'UNKNOWN')
                else:
                    continue

                # Cancelar orden usando MT5 directo
                success = MT5Operations._cancel_order_mt5(ticket, symbol, str(order_type), logger)

                if success:
                    cancelled_count += 1

            except Exception:
                pass

        logger.critical(f"[RESULTADO] {cancelled_count}/{len(orders)} ordenes canceladas")
        return cancelled_count

    @staticmethod
    def _cancel_order_mt5(ticket: int, symbol: str, order_type: str, logger: logging.Logger) -> bool:
        """
        Cancelar una orden pendiente específica.
        Extraído de MaxLossDaily._cancel_order_mt5()

        Args:
            ticket: Ticket de la orden
            symbol: Símbolo de la orden
            order_type: Tipo de orden (para logging)
            logger: Logger para registro

        Returns:
            True si se canceló exitosamente
        """
        try:
            import MetaTrader5 as mt5

            # Crear request de cancelación optimizada
            request = {
                "action": mt5.TRADE_ACTION_REMOVE,
                "order": ticket,
                "comment": "GUARDIAN_FAST_CANCEL"
            }

            # Enviar cancelación
            result = mt5.order_send(request)

            if result is None:
                return False

            # Verificar resultado
            return result.retcode == mt5.TRADE_RETCODE_DONE

        except Exception:
            return False

    @staticmethod
    def check_autotrading_status(logger: logging.Logger) -> bool:
        """
        Verificar si AutoTrading está habilitado en MT5.
        Extraído de MaxLossDaily._check_autotrading_status()

        Args:
            logger: Logger para registro

        Returns:
            bool: True si AutoTrading está habilitado
        """
        try:
            import MetaTrader5 as mt5

            # Verificar si MT5 ya está conectado
            account_info = mt5.account_info()
            mt5_already_connected = account_info is not None

            if not mt5_already_connected:
                # Solo inicializar si no está conectado
                if not mt5.initialize():
                    logger.warning("[AUTOTRADING] No se puede conectar a MT5 para verificar AutoTrading - Asumiendo habilitado")
                    return True  # Asumir que está habilitado si no podemos verificar

            # Obtener información de la terminal
            terminal_info = mt5.terminal_info()

            if terminal_info is None:
                logger.warning("[AUTOTRADING] No se puede obtener info de terminal MT5 - Asumiendo habilitado")
                if not mt5_already_connected:
                    mt5.shutdown()
                return True  # Asumir que está habilitado si no podemos verificar

            # Verificar si AutoTrading está habilitado
            trade_allowed = terminal_info.trade_allowed

            logger.info(f"[AUTOTRADING] Trade allowed: {trade_allowed}")

            # Solo cerrar conexión si la abrimos nosotros
            if not mt5_already_connected:
                mt5.shutdown()

            return trade_allowed

        except Exception as e:
            logger.warning(f"[AUTOTRADING] Error verificando estado: {str(e)} - Asumiendo habilitado")
            return True  # Asumir que está habilitado en caso de error

    @staticmethod
    def set_mt5_connector_and_verify(filter_instance, mt5_connector):
        """
        Establecer MT5Connector y verificar AutoTrading.
        Extraído de MaxLossDaily.set_mt5_connector()

        Args:
            filter_instance: Instancia del filtro
            mt5_connector: Conector MT5 a establecer
        """
        filter_instance.mt5_connector = mt5_connector
        filter_instance.logger.info("MT5Connector configurado para operaciones reales")

        # Verificar AutoTrading al configurar el connector
        if MT5Operations.check_autotrading_status(filter_instance.logger):
            filter_instance.logger.info("[AUTOTRADING] AutoTrading HABILITADO - Listo para cerrar operaciones")
        else:
            filter_instance.logger.warning("[AUTOTRADING] AutoTrading DESHABILITADO - No se podrán cerrar operaciones automáticamente")