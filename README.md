# Guardian VPS Package

Sistema de **monitoreo defensivo 24/7 para cuentas MetaTrader 5 (MT5)**. Corre de forma independiente en una VPS Windows y protege cuentas de trading mediante filtros que vigilan el estado de la cuenta de forma continua y ejecutan acciones de protección (cerrar posiciones, cancelar órdenes) cuando se detecta una condición de riesgo.

Pensado especialmente como red de seguridad externa para cuentas de *prop firms* (FTMO, FundedNext, etc.) y cuentas reales, donde superar un límite de pérdida diaria o de drawdown total puede invalidar la cuenta.

---

## ⚠️ Aviso importante (leer antes de usar)

- Este software interactúa con cuentas de trading reales y **puede cerrar posiciones y cancelar órdenes** automáticamente.
- Se entrega **"tal cual", sin ninguna garantía**. No es asesoramiento financiero. El uso es **bajo tu propia responsabilidad**.
- Es una red de seguridad de *mejor esfuerzo*, **no infalible**: depende de la conexión a MT5, del terminal abierto, de que el broker acepte las órdenes de cierre, etc. No reemplaza tu propia gestión de riesgo.
- **Probá siempre primero en una cuenta demo** y verificá que el cierre funcione con tu broker antes de confiarle una cuenta real.

---

## 🛡️ Filtros disponibles

| Filtro | Qué hace | Reset |
|---|---|---|
| **MaxLossDaily** | Protege contra pérdidas diarias excesivas (monto fijo o % del equity). | Diario, a una hora/timezone configurable |
| **MaxDrawdownProtection** | Protección permanente: se activa cuando el equity cae por debajo de un objetivo y cierra cualquier operación nueva. | Nunca (protección "infinita") |
| **ProfitTarget** | Asegura ganancias cerrando operaciones al alcanzar un objetivo de equity. | Nunca, una vez alcanzado |

---

## 📋 Requisitos

- **Windows** (la librería `MetaTrader5` solo funciona en Windows).
- **Python 3.8+** (probado en 3.12).
- **Terminal MetaTrader 5 instalado** y con la cuenta logueada.

## 📦 Instalación

```bash
git clone https://github.com/TiagoAI/guardians_funding_mt5.git
cd guardians_funding_mt5
pip install -r requirements.txt
```

## ⚙️ Configuración de cuentas

1. Copiá la plantilla:
   ```bash
   copy data\accounts\config_example.json data\accounts\config.json   # Windows
   ```
2. Editá `data/accounts/config.json` con tus cuentas reales (`mt5_path`, `server`, `login`, `password`).
   El propio archivo de ejemplo documenta cada campo en su clave `_README`.

> 🔒 **`config.json` está en `.gitignore` y NO se versiona** (contiene credenciales en texto plano). Solo se versiona `config_example.json`. Ver [Seguridad](#-seguridad).

## ▶️ Uso

Con el terminal MT5 de la cuenta **abierto y logueado**:

```bash
python guardians/main.py
```

En el menú interactivo:
1. Seleccionar cuenta MT5
2. Configurar filtros
3. Iniciar monitoreo
4. (opcional) Abrir monitor en tiempo real

`Ctrl+C` detiene el monitoreo.

### Multi-cuenta

La librería `MetaTrader5` mantiene **una sola conexión por proceso**. Para vigilar varias cuentas hay que abrir **una terminal/proceso por cuenta** (cada uno con su propio terminal MT5):

```bash
# Ventana 1
python guardians/main.py   # → seleccionar cuenta1
# Ventana 2
python guardians/main.py   # → seleccionar cuenta2
```

---

## 🗂️ Arquitectura (resumen)

```
guardians/
├── main.py                     # Menú interactivo (punto de entrada)
├── core/
│   ├── guardian_engine.py      # Motor de monitoreo (loop adaptativo, aplica filtros)
│   ├── account_monitor.py      # Conexión MT5 + polling + cache
│   ├── simple_mt5_connector.py # Conector MT5
│   └── state_manager.py        # Estados y persistencia
├── filters/
│   ├── base_filter.py          # Clase base de todos los filtros
│   ├── max_loss_daily_filter.py
│   ├── max_drawdown_protection_filter.py
│   ├── profit_target_filter.py
│   ├── components/             # Operaciones MT5, tiempo, dashboard, persistencia
│   └── utils/                  # Parsers, validadores, cálculos de métricas
└── config/                     # Configuración del guardian
utils/                          # Detección de broker, cifrado opcional de credenciales
data/                           # Config de cuentas (local) + estado + logs (no versionados)
```

Flujo: `AccountMonitor` obtiene datos de la cuenta → `GuardianEngine` los pasa a cada filtro activo → si un filtro devuelve `TRIGGER`, ejecuta su acción de protección (cierre de posiciones/órdenes).

---

## 🕐 Zona horaria y horario de verano (DST)

Solo afecta a **MaxLossDaily** (los otros dos no tienen reset). El reset diario debe alinearse con la medianoche del broker para reflejar fielmente su límite diario.

- En *prop firms* tipo FTMO el servidor suele estar en GMT+2 (invierno) / GMT+3 (verano), así que su medianoche cae en **22:00 UTC (invierno)** / **21:00 UTC (verano)**: esa diferencia de 1 hora cambia con el horario de verano.
- Recomendación: usar timezone **UTC** y poner `reset_time` en la medianoche del broker expresada en UTC, ajustándola en cada cambio de horario. Confirmá el offset mirando el reloj del *Market Watch* en MT5.

---

## 🔐 Seguridad

- Las contraseñas MT5 se guardan en **texto plano** en `config.json` (que **no se versiona**).
- Si tu broker lo permite, usá una **contraseña de solo lectura** para la cuenta.
- Hay un módulo opcional de cifrado de credenciales en [`utils/security.py`](utils/security.py) (Fernet). Si lo usás, la clave `data/.credential_key` tampoco debe versionarse (ya está en `.gitignore`).
- Nunca subas `config.json` ni `data/.credential_key` a un repositorio.

---

## 📄 Licencia

**Todos los derechos reservados.** Este código se publica solo con fines de
visualización y evaluación (portfolio). No se permite su uso, copia,
modificación ni distribución sin permiso previo y por escrito del autor.
Ver [LICENSE](LICENSE).
