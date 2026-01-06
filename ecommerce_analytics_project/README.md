# E-Commerce Analytics - Hadoop + Spark + ML

Proyecto de análisis exploratorio de datos y machine learning para datos de e-commerce usando Hadoop 3.4.1 y Spark 3.5.3.

## Requisitos Previos

- Hadoop 3.4.1 instalado y configurado
- Spark 3.5.3 instalado en `/usr/local/spark`
- Java 8 instalado
- Python 3 con las siguientes librerías:
  ```bash
  python3 -m pip install --user pyspark==3.5.3 pandas numpy matplotlib seaborn
  ```

## Variables de Entorno

Configurar antes de ejecutar cualquier script:

```bash
export SPARK_HOME=/usr/local/spark
export HADOOP_HOME=/home/cinnmint/hadoop-3.4.1
export JAVA_HOME=/usr/lib/jvm/java-1.8.0-openjdk-amd64
export PATH=$PATH:$SPARK_HOME/bin:$HADOOP_HOME/bin
```

## Preparación de Datos

1. **Iniciar servicios de Hadoop:**
   ```bash
   $HADOOP_HOME/sbin/start-dfs.sh
   $HADOOP_HOME/sbin/start-yarn.sh
   ```

2. **Verificar que HDFS esté funcionando:**
   ```bash
   jps  # Debe mostrar NameNode, DataNode, ResourceManager, NodeManager
   ```

3. **Crear directorio en HDFS y cargar datos:**
   ```bash
   $HADOOP_HOME/bin/hdfs dfs -mkdir -p /user/hadoop/ecommerce/raw
   $HADOOP_HOME/bin/hdfs dfs -put /ruta/a/data.csv /user/hadoop/ecommerce/raw/
   ```

## Ejecución del Flujo de Trabajo

### 1. Análisis Exploratorio de Datos (EDA)

Genera 10 archivos de resultados con estadísticas y análisis del dataset.

```bash
python3 ecommerce_eda_spark.py
```

**Salidas:**
- `eda_results/02_record_count.txt` - Conteo total de registros
- `eda_results/03_general_statistics.txt` - Estadísticas generales
- `eda_results/04_event_distribution.txt` - Distribución de eventos
- `eda_results/05_hourly_activity.txt` - Actividad por hora
- `eda_results/06_daily_activity.txt` - Actividad por día
- `eda_results/07_category_analysis.txt` - Análisis de categorías
- `eda_results/08_brand_analysis.txt` - Análisis de marcas
- `eda_results/09_conversion_funnel.txt` - Funnel de conversión
- `eda_results/10_top_products.txt` - Productos más vendidos
- `eda_results/11_executive_summary.txt` - Resumen ejecutivo

**Tiempo estimado:** 15-25 minutos (para ~42M eventos)

### 2. Modelo de Machine Learning

Entrena un modelo de Logistic Regression para predecir propensión a compra.

```bash
python3 simple_ml_model.py
```

**Salidas:**
- `ml_results/01_model_metrics.txt` - Métricas del modelo (AUC, Accuracy, etc.)
- `ml_results/02_feature_importance.txt` - Importancia de features

**Tiempo estimado:** 3-5 minutos (usando 10% sample)

### 3. Dashboard de Visualización

Genera 6 visualizaciones PNG y un dashboard HTML interactivo.

```bash
python3 create_dashboard.py
```

**Salidas:**
- `dashboard/01_event_distribution.png` - Distribución de eventos
- `dashboard/02_hourly_activity.png` - Actividad horaria
- `dashboard/03_category_analysis.png` - Análisis de categorías
- `dashboard/04_conversion_funnel.png` - Funnel de conversión
- `dashboard/05_brand_analysis.png` - Análisis de marcas
- `dashboard/06_ml_metrics.png` - Métricas del modelo ML
- `dashboard/dashboard.html` - Dashboard interactivo

**Visualizar el dashboard:**
```bash
xdg-open dashboard/dashboard.html
```

**Tiempo estimado:** < 1 minuto

## Flujo Completo (Script Único)

Para ejecutar todo el flujo de trabajo de una sola vez:

```bash
#!/bin/bash
# Configurar variables de entorno
export SPARK_HOME=/usr/local/spark
export HADOOP_HOME=/home/cinnmint/hadoop-3.4.1
export JAVA_HOME=/usr/lib/jvm/java-1.8.0-openjdk-amd64

# Ejecutar análisis
python3 ecommerce_eda_spark.py
python3 simple_ml_model.py
python3 create_dashboard.py

echo "Flujo completado. Ver resultados en:"
echo "  - EDA: eda_results/"
echo "  - ML: ml_results/"
echo "  - Dashboard: dashboard/dashboard.html"
```

## Ver Resultados

```bash
# Ver resumen ejecutivo del EDA
cat eda_results/11_executive_summary.txt

# Ver métricas del modelo ML
cat ml_results/01_model_metrics.txt

# Abrir dashboard
xdg-open dashboard/dashboard.html
```

## Estructura del Proyecto

```
ecommerce_analytics_project/
├── README.md                     # Este archivo
├── ecommerce_eda_spark.py        # Script de análisis exploratorio
├── simple_ml_model.py            # Script de modelo ML
├── create_dashboard.py           # Script de visualización
├── eda_results/                  # Resultados del EDA (se genera)
├── ml_results/                   # Resultados del ML (se genera)
└── dashboard/                    # Dashboard y gráficos (se genera)
```

## Notas Importantes

- El dataset debe estar en HDFS en la ruta: `hdfs://localhost:9000/user/hadoop/ecommerce/raw/data.csv`
- Los scripts crean automáticamente las carpetas de salida si no existen
- El modelo ML usa un sample del 10% de los datos para ejecución rápida
- Asegurar que los servicios de Hadoop (HDFS y YARN) estén corriendo antes de ejecutar

## Troubleshooting

**Error: "Connection refused to localhost:9000"**
```bash
# Verificar que NameNode esté corriendo
jps
# Si no está corriendo, iniciar HDFS
$HADOOP_HOME/sbin/start-dfs.sh
```

**Error: "Java heap space"**
```bash
# Aumentar memoria en spark-defaults.conf:
# spark.driver.memory=8g
# spark.executor.memory=8g
```

**Error: "Module not found"**
```bash
# Instalar dependencias de Python
python3 -m pip install --user pyspark==3.5.3 pandas numpy matplotlib seaborn
```

## Soporte

Para más detalles sobre los resultados, ver:
- `PROJECT_SUMMARY.txt` (en directorio padre)
- `ANALYSIS_RESULTS_SUMMARY.txt` (en directorio padre)
