# Captura de Movimiento Inercial y Clasificación con XGBoost

Pipeline de captura de movimiento mediante **SlimeVR** y protocolos **OSC/VMC** en Python, preprocesamiento cinemático, extracción de características estadísticas por segmento y clasificación supervisada con **XGBoost**, validado sobre el *NACOB Multi-Surface Walking Dataset* y probado con capturas propias.

---

## Arquitectura del Sistema

El flujo de trabajo conecta la captura inercial del sistema propio y el dataset de referencia con el cálculo de descriptores estadísticos y la evaluación con `XGBClassifier`:

1. **Fuentes inalámbricas:**
   - **Extremidades inferiores:** Dos teléfonos inteligentes con **owoTrack** (Samsung Galaxy A35 5G y Samsung Galaxy S7 Edge) transmitiendo datos de acelerómetro, giroscopio y magnetómetro.
   - **Torso/pecho:** Sensor **ICM-45686** conectado de forma inalámbrica mediante un receptor **nRF52840** (dongle USB).
2. **SlimeVR Server:** Fusiona las señales de los nodos, aplica calibración y restablecimientos de postura, y publica la salida del esqueleto mediante **VMC** sobre UDP (`127.0.0.1:39539`).
3. **Servidor OSC en Python (`python-osc`):** Escucha en `127.0.0.1:39539`, registra nuevos flujos detectados, filtra los objetivos configurados en `TARGET_SENSORS`, controla la frecuencia de registro y exporta a `all_sensors_data.csv` (con revisión en hoja de cálculo/CSV).
4. **Preprocesamiento y extracción de características:** Normaliza marcas de tiempo, interpola posiciones y rotaciones (`Slerp`), estima aceleración y velocidad angular, organiza las 24 señales (`Acc` y `Gyr` en ejes `X`, `Y`, `Z` para `Foot`, `Shank`, `Thigh` y `Trunk`) y calcula **8 descriptores estadísticos** (`mean`, `min`, `max`, `std`, `iqr`, `mad`, `auc` y `sauc` con `scipy.integrate.simpson`) por segmento, generando **192 características**.
5. **Entrenamiento, validación e inferencia (`XGBClassifier`):** Aplica reducción de características (`VarianceThreshold` y filtrado por correlación lineal), partición por sujeto (`80%` entrenamiento / `20%` prueba) sobre NACOB y pruebas de inferencia sobre capturas propias.

---

## Estructura del Repositorio

> Ajusta los nombres de carpetas y archivos según tu organización local.

```text
├── data/
│   ├── all_sensors_data.csv           # Registro crudo de captura OSC/VMC
│   ├── concatenated_data.csv          # Datos concatenados del dataset de referencia
│   ├── statistical_features.csv       # Tabla de 192 características estadísticas
│   └── ...
├── osc_logger.py                      # Servidor OSC en Python para registrar VMC a CSV
├── preprocess_vmc.py                  # Sincronización, interpolación y cálculo cinemático
├── calculate_statistical_features.py  # Cálculo de 192 métricas estadísticas por segmento
├── xgtrain.py                         # Reducción de features, split por sujeto y XGBClassifier
└── README.md
