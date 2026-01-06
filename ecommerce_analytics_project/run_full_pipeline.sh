#!/bin/bash
################################################################################
# E-Commerce Analytics - Pipeline Completo
# Ejecuta EDA, ML y Dashboard en secuencia
################################################################################

echo "================================="
echo "E-COMMERCE ANALYTICS PIPELINE"
echo "================================="
echo ""

# Configurar variables de entorno
export SPARK_HOME=/usr/local/spark
export HADOOP_HOME=/home/cinnmint/hadoop-3.4.1
export JAVA_HOME=/usr/lib/jvm/java-1.8.0-openjdk-amd64
export PATH=$PATH:$SPARK_HOME/bin:$HADOOP_HOME/bin

# Verificar que Hadoop esté corriendo
echo "[1/4] Verificando servicios de Hadoop..."
if ! jps | grep -q "NameNode"; then
    echo "ERROR: NameNode no está corriendo. Ejecuta:"
    echo "  $HADOOP_HOME/sbin/start-dfs.sh"
    exit 1
fi
echo "✓ Servicios de Hadoop activos"
echo ""

# Verificar que el dataset esté en HDFS
echo "[2/4] Verificando dataset en HDFS..."
if ! $HADOOP_HOME/bin/hdfs dfs -test -e /user/hadoop/ecommerce/raw/data.csv; then
    echo "ERROR: Dataset no encontrado en HDFS. Ejecuta:"
    echo "  $HADOOP_HOME/bin/hdfs dfs -mkdir -p /user/hadoop/ecommerce/raw"
    echo "  $HADOOP_HOME/bin/hdfs dfs -put /ruta/a/data.csv /user/hadoop/ecommerce/raw/"
    exit 1
fi
echo "✓ Dataset encontrado en HDFS"
echo ""

# Ejecutar EDA
echo "[3/4] Ejecutando Análisis Exploratorio de Datos..."
echo "Tiempo estimado: 15-25 minutos"
echo ""
START_TIME=$(date +%s)
python3 ecommerce_eda_spark.py
if [ $? -eq 0 ]; then
    END_TIME=$(date +%s)
    DURATION=$((END_TIME - START_TIME))
    echo "✓ EDA completado en $DURATION segundos"
    echo "  Resultados en: eda_results/"
else
    echo "✗ Error en EDA"
    exit 1
fi
echo ""

# Ejecutar modelo ML
echo "[4/4] Ejecutando Modelo de Machine Learning..."
echo "Tiempo estimado: 3-5 minutos"
echo ""
START_TIME=$(date +%s)
python3 simple_ml_model.py
if [ $? -eq 0 ]; then
    END_TIME=$(date +%s)
    DURATION=$((END_TIME - START_TIME))
    echo "✓ ML completado en $DURATION segundos"
    echo "  Resultados en: ml_results/"
else
    echo "✗ Error en ML"
    exit 1
fi
echo ""

# Generar dashboard
echo "[5/5] Generando Dashboard..."
START_TIME=$(date +%s)
python3 create_dashboard.py
if [ $? -eq 0 ]; then
    END_TIME=$(date +%s)
    DURATION=$((END_TIME - START_TIME))
    echo "✓ Dashboard generado en $DURATION segundos"
    echo "  Ubicación: dashboard/dashboard.html"
else
    echo "✗ Error generando dashboard"
    exit 1
fi
echo ""

# Resumen final
echo "================================="
echo "PIPELINE COMPLETADO"
echo "================================="
echo ""
echo "Resultados disponibles en:"
echo "  📊 EDA:       eda_results/"
echo "  🤖 ML:        ml_results/"
echo "  📈 Dashboard: dashboard/dashboard.html"
echo ""
echo "Ver resumen ejecutivo:"
echo "  cat eda_results/11_executive_summary.txt"
echo ""
echo "Ver métricas ML:"
echo "  cat ml_results/01_model_metrics.txt"
echo ""
echo "Abrir dashboard:"
echo "  xdg-open dashboard/dashboard.html"
echo ""
