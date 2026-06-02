# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**Guardian VPS Package** — a 24/7 defensive monitoring system for MetaTrader 5 (MT5) accounts. It runs independently on a Windows VPS and protects trading accounts through filters that continuously monitor account state and execute protective actions (close positions, cancel orders) when a risk condition is detected. Primary use case: an external safety net for prop-firm accounts (FTMO, FundedNext, etc.) where breaching a daily-loss or max-drawdown limit invalidates the account.

**Filters:**
- **MaxLossDaily** — daily loss limit (fixed amount or % of equity), with a configurable daily reset.
- **MaxDrawdownProtection** — permanent ("infinite") protection: once equity drops below a target, it closes any new operation and never resets.
- **ProfitTarget** — locks in profit by closing operations when equity reaches a target.

## Commands

```bash
# Install dependencies (Windows + Python 3.8+; MetaTrader5 is Windows-only)
pip install -r requirements.txt

# Run a single Guardian instance (interactive menu)
python guardians/main.py

# View logs (PowerShell)
Get-Content data\guardians\logs\guardian_YYYYMMDD.log -Wait
```

Interactive menu flow: select account → configure filters → start monitoring → (optional) real-time monitor. `Ctrl+C` stops monitoring.

**Before running:** the target account's MT5 terminal must be installed at the path in `config.json` and already logged in — the Guardian attaches to that running terminal.

### Configuration

Account credentials live in `data/accounts/config.json`, which is **git-ignored** (plaintext passwords). Copy `data/accounts/config_example.json` → `config.json` and fill it in. The example file documents each field in its `_README` key.

System tuning lives in `data/guardians/guardian_config.json` (polling intervals, resource limits, reconnect/timeout, logging).

## Critical constraints (read before changing core behavior)

- **One MT5 connection per process.** The `MetaTrader5` package keeps a single global connection. Monitoring multiple accounts requires **one process per account** (each with its own terminal). Do not attempt to multiplex several accounts in one process with threads.
- **"Disable trading" is effectively a flag, not an MT5-level block.** `TradingProtection.disable_trading()` only sets state; MT5 has no remote autotrading kill-switch. Real protection = *closing positions/orders on every poll* while triggered (see `MaxDrawdownProtectionFilter.process()` override, which re-executes the action each cycle).
- **Close path is the single point of failure.** `MT5Operations._close_position_mt5()` (static method) sends the closing order. The filling mode is currently hardcoded to `ORDER_FILLING_IOC`, which is broker-dependent — some brokers require FOK/RETURN. If a close is rejected the function returns `False`; verify closing works on the real broker before trusting it.
- **DST / timezone affects only MaxLossDaily.** The daily reset should align with the broker's midnight (e.g. FTMO server ≈ GMT+2 winter / GMT+3 summer → 22:00 / 21:00 UTC). The `'broker'` timezone mode in `TimeManager._get_mt5_server_time()` has known issues (it calls `mt5.shutdown()`, which tears down the shared connection, and converts the tick timestamp using local time) — prefer `'UTC'` mode with `reset_time` set to the broker midnight expressed in UTC.

## Architecture

### Core engine

- **GuardianEngine** ([guardians/core/guardian_engine.py](guardians/core/guardian_engine.py)) — monitoring loop in a background thread; manages filter lifecycle; adaptive polling (1s critical → 120s quiet) via `ResourceOptimizer`; callbacks `on_data_update` / `on_filter_trigger`.
- **AccountMonitor** ([guardians/core/account_monitor.py](guardians/core/account_monitor.py)) — MT5 connection with auto-reconnect, account-data polling, TTL cache (dynamic: 1s critical / 5s active / 60s normal).
- **StateManager** ([guardians/core/state_manager.py](guardians/core/state_manager.py)) — thread-safe state machine (STOPPED/MONITORING/PAUSED/ERROR) with JSON persistence.
- **SimpleMT5Connector** ([guardians/core/simple_mt5_connector.py](guardians/core/simple_mt5_connector.py)) — thin MT5 wrapper.

### Filters

All filters inherit from **BaseFilter** ([guardians/filters/base_filter.py](guardians/filters/base_filter.py)):
- `check_condition(account_data)` → `FilterResult` (NO_ACTION / WARNING / TRIGGER / ERROR)
- `execute_action(account_data)` → executes the protective action
- `get_action_type()` → `FilterAction`
- `activate()` / `deactivate()` / `process()`

Shared components (under [guardians/filters/components/](guardians/filters/components/)): `MT5Operations` (static methods for closing positions / cancelling orders), `TimeManager`, `DisplayFormatter` (a.k.a. `CompactDashboardFormatter`), `TradingProtection`, `StatePersistence`. Per-filter helpers under [guardians/filters/utils/](guardians/filters/utils/): config parsers, validators, metric calculators.

### Data flow

```
AccountMonitor.get_account_data()
    → GuardianEngine polling loop (adaptive interval)
        → for each active filter: filter.process(account_data)
            → check_condition(); if TRIGGER → execute_action() (close positions/orders)
    → StateManager persists state; callbacks fire
```

## Key patterns

### Adding a new filter
1. Subclass `BaseFilter`; implement `check_condition()`, `execute_action()`, `get_action_type()`.
2. Reuse shared components instead of re-implementing MT5/time/display logic.
3. Register it in [guardians/filters/__init__.py](guardians/filters/__init__.py) (`filter_registry`).
4. Add interactive setup in [guardians/main.py](guardians/main.py).

### Closing positions / cancelling orders
Use the static `MT5Operations` API (not an instance) via `BaseFilter.close_positions_and_orders()`:
```python
result = self.close_positions_and_orders(account_data)
# internally calls:
#   MT5Operations.close_all_positions(account_data, self.mt5_connector, self.logger)
#   MT5Operations.cancel_all_orders(account_data, self.logger)
```

### Dashboard display
Filters build a config dict and call the compact formatter:
```python
dashboard = CompactDashboardFormatter.create_compact_display({
    'filter_name': 'MAX DRAWDOWN',
    'status': 'OK' | 'WARNING' | 'PROTECCION INFINITA',
    'values': {...}, 'progress': {...}, 'config_info': {...},
})
```

### Timezone handling
```python
self.time_manager = TimeManager(timezone='UTC', reset_time='00:00')
now = self.time_manager.get_current_time()
```
(See the DST constraint above — only relevant for MaxLossDaily.)

## Threading & error handling
- Filter operations and state access use `threading.RLock()`.
- MT5 connection errors trigger auto-reconnect (limited attempts).
- Filters should log via `self.logger` and degrade gracefully.

## Language
The codebase is primarily **Spanish** (UI, logs, comments). Match the surrounding style when editing: UI/log messages in Spanish; variable names English or Spanish to match the file.

## Security
- MT5 passwords are plaintext in `config.json` (**git-ignored**, never commit it).
- Optional credential encryption available in [utils/security.py](utils/security.py); its key `data/.credential_key` is also git-ignored.
- Prefer broker read-only passwords when available.
