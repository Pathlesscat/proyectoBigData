#!/usr/bin/env python3
"""
MODELO SIMPLE DE PREDICCIÓN DE PROPENSIÓN A COMPRA
===================================================
Ejercicio práctico con Spark MLlib
Tiempo de ejecución estimado: 5-8 minutos
"""

from pyspark.sql import SparkSession
from pyspark.sql.functions import *
from pyspark.sql.window import Window
from pyspark.ml.feature import VectorAssembler, StringIndexer
from pyspark.ml.classification import LogisticRegression
from pyspark.ml.evaluation import BinaryClassificationEvaluator, MulticlassClassificationEvaluator
from pyspark.ml import Pipeline
import time

print("="*80)
print("MODELO DE PREDICCIÓN DE PROPENSIÓN A COMPRA - VERSIÓN SIMPLE")
print("="*80)
print()

# Iniciar timer
start_time = time.time()

# 1. INICIALIZAR SPARK
print("[1/8] Inicializando Spark...")
spark = SparkSession.builder \
    .appName("Simple Purchase Propensity Model") \
    .master("local[*]") \
    .config("spark.driver.memory", "3g") \
    .config("spark.executor.memory", "3g") \
    .config("spark.sql.shuffle.partitions", "20") \
    .getOrCreate()

spark.sparkContext.setLogLevel("WARN")

# 2. CARGAR DATOS (SAMPLE para rapidez)
print("[2/8] Cargando datos desde HDFS...")
print("       (Usando sample de 10% para ejecución rápida)")

df = spark.read.format("csv") \
    .option("header", "true") \
    .option("inferSchema", "true") \
    .load("hdfs://localhost:9000/user/hadoop/ecommerce/raw/data.csv") \
    .sample(fraction=0.1, seed=42)  # Sample 10% para rapidez

# Limpiar datos
df = df.filter(col("price").isNotNull()) \
    .filter(col("user_id").isNotNull()) \
    .filter(col("product_id").isNotNull())

print(f"       Registros cargados: {df.count():,}")

# 3. FEATURE ENGINEERING (Simple)
print("[3/8] Creando features...")

# Convertir timestamp
df = df.withColumn("event_time", to_timestamp(col("event_time"), "yyyy-MM-dd HH:mm:ss z"))

# Features temporales
df = df.withColumn("hour", hour(col("event_time"))) \
    .withColumn("day_of_week", dayofweek(col("event_time")))

# Agregar features por usuario
print("       - Agregando estadísticas de usuario...")
user_stats = df.groupBy("user_id").agg(
    count("*").alias("user_total_events"),
    sum(when(col("event_type") == "view", 1).otherwise(0)).alias("user_total_views"),
    sum(when(col("event_type") == "cart", 1).otherwise(0)).alias("user_total_carts"),
    sum(when(col("event_type") == "purchase", 1).otherwise(0)).alias("user_total_purchases"),
    avg("price").alias("user_avg_price")
)

# Agregar features por producto
print("       - Agregando estadísticas de producto...")
product_stats = df.groupBy("product_id").agg(
    count("*").alias("product_total_events"),
    sum(when(col("event_type") == "purchase", 1).otherwise(0)).alias("product_purchases")
).withColumn(
    "product_conversion_rate",
    col("product_purchases") / col("product_total_events")
)

# Join features
df_features = df \
    .join(user_stats, "user_id") \
    .join(product_stats, "product_id")

# 4. CREAR LABELS
print("[4/8] Creando labels (target variable)...")
print("       - Label = 1 si usuario compró producto, 0 si solo vio")

# Para simplificar: label = 1 si event_type == purchase, 0 si view
df_ml = df_features.filter(col("event_type").isin(["view", "purchase"])) \
    .withColumn("label", when(col("event_type") == "purchase", 1).otherwise(0))

# Filtrar solo registros con datos completos
df_ml = df_ml.filter(
    (col("user_total_events").isNotNull()) &
    (col("product_conversion_rate").isNotNull()) &
    (col("price") > 0)
)

print(f"       Registros finales: {df_ml.count():,}")

# 5. SPLIT DE DATOS
print("[5/8] Dividiendo datos en train/test (80/20)...")
train_df, test_df = df_ml.randomSplit([0.8, 0.2], seed=42)

train_count = train_df.count()
test_count = test_df.count()
print(f"       Training set: {train_count:,} registros")
print(f"       Test set: {test_count:,} registros")

# Calcular baseline (sin modelo)
baseline_purchases = test_df.filter(col("label") == 1).count()
baseline_rate = baseline_purchases / test_count
print(f"       Baseline conversion rate: {baseline_rate*100:.2f}%")

# 6. PREPARAR FEATURES PARA ML
print("[6/8] Preparando features para modelo...")

feature_cols = [
    "user_total_views",
    "user_total_carts",
    "user_total_purchases",
    "user_avg_price",
    "product_conversion_rate",
    "price",
    "hour",
    "day_of_week"
]

# Rellenar valores nulos con 0
for col_name in feature_cols:
    train_df = train_df.fillna({col_name: 0})
    test_df = test_df.fillna({col_name: 0})

# Vector assembler
assembler = VectorAssembler(
    inputCols=feature_cols,
    outputCol="features",
    handleInvalid="skip"
)

# 7. ENTRENAR MODELO
print("[7/8] Entrenando modelo (Logistic Regression)...")

lr = LogisticRegression(
    featuresCol="features",
    labelCol="label",
    maxIter=10,
    regParam=0.01,
    elasticNetParam=0.0
)

# Pipeline
pipeline = Pipeline(stages=[assembler, lr])

# Entrenar
training_start = time.time()
model = pipeline.fit(train_df)
training_time = time.time() - training_start

print(f"       ✓ Modelo entrenado en {training_time:.1f} segundos")

# 8. EVALUAR MODELO
print("[8/8] Evaluando modelo...")

# Predicciones
predictions = model.transform(test_df)

# Calcular métricas
evaluator_auc = BinaryClassificationEvaluator(labelCol="label", metricName="areaUnderROC")
evaluator_accuracy = MulticlassClassificationEvaluator(labelCol="label", metricName="accuracy")
evaluator_precision = MulticlassClassificationEvaluator(labelCol="label", metricName="weightedPrecision")
evaluator_recall = MulticlassClassificationEvaluator(labelCol="label", metricName="weightedRecall")

auc = evaluator_auc.evaluate(predictions)
accuracy = evaluator_accuracy.evaluate(predictions)
precision = evaluator_precision.evaluate(predictions)
recall = evaluator_recall.evaluate(predictions)

# Matriz de confusión
tp = predictions.filter((col("label") == 1) & (col("prediction") == 1)).count()
tn = predictions.filter((col("label") == 0) & (col("prediction") == 0)).count()
fp = predictions.filter((col("label") == 0) & (col("prediction") == 1)).count()
fn = predictions.filter((col("label") == 1) & (col("prediction") == 0)).count()

# Feature importance (de Logistic Regression)
lr_model = model.stages[-1]
coefficients = lr_model.coefficients.toArray()

# GUARDAR RESULTADOS
print("\n" + "="*80)
print("RESULTADOS DEL MODELO")
print("="*80)

results_dir = "/home/cinnmint/hadoop-3.4.1/ml_results"
import os
os.makedirs(results_dir, exist_ok=True)

# Archivo 1: Métricas del modelo
metrics_file = f"{results_dir}/01_model_metrics.txt"
with open(metrics_file, 'w') as f:
    f.write("="*80 + "\n")
    f.write("MÉTRICAS DEL MODELO - PREDICCIÓN DE PROPENSIÓN A COMPRA\n")
    f.write("="*80 + "\n\n")

    f.write(f"Fecha de entrenamiento: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
    f.write(f"Algoritmo: Logistic Regression\n")
    f.write(f"Dataset: Sample 10% de datos (ejecución rápida)\n\n")

    f.write("TAMAÑO DE DATOS:\n")
    f.write(f"  Training set: {train_count:,} registros\n")
    f.write(f"  Test set: {test_count:,} registros\n")
    f.write(f"  Baseline conversion: {baseline_rate*100:.2f}%\n\n")

    f.write("MÉTRICAS PRINCIPALES:\n")
    f.write(f"  AUC-ROC: {auc:.4f}\n")
    f.write(f"  Accuracy: {accuracy:.4f} ({accuracy*100:.2f}%)\n")
    f.write(f"  Precision: {precision:.4f}\n")
    f.write(f"  Recall: {recall:.4f}\n\n")

    f.write("MATRIZ DE CONFUSIÓN:\n")
    f.write(f"                 Predicted: No   Predicted: Yes\n")
    f.write(f"  Actual: No     {tn:8,}        {fp:8,}\n")
    f.write(f"  Actual: Yes    {fn:8,}        {tp:8,}\n\n")

    f.write("INTERPRETACIÓN:\n")
    if auc >= 0.70:
        f.write(f"  ✓ AUC de {auc:.4f} es BUENO (> 0.70)\n")
    elif auc >= 0.60:
        f.write(f"  ⚠ AUC de {auc:.4f} es ACEPTABLE (0.60-0.70)\n")
    else:
        f.write(f"  ✗ AUC de {auc:.4f} es BAJO (< 0.60)\n")

    f.write(f"  El modelo puede distinguir compradores de no-compradores\n")
    f.write(f"  con {auc*100:.1f}% de efectividad.\n\n")

    f.write("COMANDO PARA VER:\n")
    f.write(f"  cat {metrics_file}\n")

print(f"\n✓ Métricas guardadas en: {metrics_file}")

# Archivo 2: Feature Importance
importance_file = f"{results_dir}/02_feature_importance.txt"
with open(importance_file, 'w') as f:
    f.write("="*80 + "\n")
    f.write("IMPORTANCIA DE FEATURES\n")
    f.write("="*80 + "\n\n")

    f.write("Feature                          Coefficient      Abs. Value    Impact\n")
    f.write("-"*80 + "\n")

    # Ordenar por valor absoluto
    feature_importance = [(feature_cols[i], coefficients[i], abs(coefficients[i]))
                          for i in range(len(feature_cols))]
    feature_importance.sort(key=lambda x: x[2], reverse=True)

    for fname, coef, abs_coef in feature_importance:
        impact = "+++" if abs_coef > 0.5 else ("+++" if abs_coef > 0.2 else ("+" if abs_coef > 0.05 else "~"))
        f.write(f"{fname:30s}  {coef:10.4f}      {abs_coef:8.4f}      {impact}\n")

    f.write("\n" + "="*80 + "\n")
    f.write("INTERPRETACIÓN:\n")
    f.write("  - Coefficient positivo: aumenta probabilidad de compra\n")
    f.write("  - Coefficient negativo: disminuye probabilidad de compra\n")
    f.write("  - Abs. Value indica magnitud del impacto\n\n")

    f.write("COMANDO PARA VER:\n")
    f.write(f"  cat {importance_file}\n")

print(f"✓ Feature importance guardada en: {importance_file}")

# Archivo 3: Sample de predicciones
sample_predictions = predictions.select(
    "user_id",
    "product_id",
    "price",
    "label",
    "prediction",
    "probability"
).limit(20)

predictions_file = f"{results_dir}/03_sample_predictions.txt"
with open(predictions_file, 'w') as f:
    f.write("="*80 + "\n")
    f.write("SAMPLE DE PREDICCIONES (Primeras 20)\n")
    f.write("="*80 + "\n\n")

    f.write("User ID  Product ID  Price    Real  Predicted  Prob(No)  Prob(Yes)\n")
    f.write("-"*80 + "\n")

    for row in sample_predictions.collect():
        prob_no = row['probability'][0]
        prob_yes = row['probability'][1]
        f.write(f"{row['user_id']:<8} {row['product_id']:<11} ${row['price']:>6.2f}  "
                f"{int(row['label']):>4}  {int(row['prediction']):>9}  "
                f"{prob_no:>8.2%}  {prob_yes:>9.2%}\n")

    f.write("\n" + "="*80 + "\n")
    f.write("COMANDO PARA VER:\n")
    f.write(f"  cat {predictions_file}\n")

print(f"✓ Sample predictions guardada en: {predictions_file}")

# Archivo 4: Resumen ejecutivo
summary_file = f"{results_dir}/04_executive_summary.txt"
total_time = time.time() - start_time

with open(summary_file, 'w') as f:
    f.write("="*80 + "\n")
    f.write("RESUMEN EJECUTIVO - MODELO ML DE PROPENSIÓN A COMPRA\n")
    f.write("="*80 + "\n\n")

    f.write(f"Fecha: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
    f.write(f"Tiempo de ejecución: {total_time/60:.1f} minutos\n\n")

    f.write("OBJETIVO:\n")
    f.write("  Predecir qué usuarios tienen mayor probabilidad de comprar\n")
    f.write("  un producto después de verlo.\n\n")

    f.write("RESULTADO PRINCIPAL:\n")
    f.write(f"  AUC-ROC: {auc:.4f}\n")
    f.write(f"  Accuracy: {accuracy*100:.1f}%\n\n")

    f.write("QUÉ SIGNIFICA:\n")
    f.write(f"  El modelo puede identificar usuarios con alta propensión\n")
    f.write(f"  a comprar con {auc*100:.0f}% de efectividad.\n\n")

    f.write("FEATURES MÁS IMPORTANTES:\n")
    for i, (fname, coef, abs_coef) in enumerate(feature_importance[:3], 1):
        direction = "aumenta" if coef > 0 else "disminuye"
        f.write(f"  {i}. {fname}: {direction} probabilidad de compra\n")

    f.write("\nAPLICACIONES PRÁCTICAS:\n")
    f.write("  1. Identificar usuarios 'listos para comprar'\n")
    f.write("  2. Personalizar recomendaciones\n")
    f.write("  3. Optimizar remarketing y email campaigns\n")
    f.write("  4. Priorizar usuarios en customer service\n\n")

    f.write("PRÓXIMOS PASOS:\n")
    f.write("  1. Probar con dataset completo (no sample)\n")
    f.write("  2. Agregar más features (categoría, marca)\n")
    f.write("  3. Probar algoritmos más complejos (Random Forest)\n")
    f.write("  4. Implementar en producción para A/B testing\n\n")

    f.write("ARCHIVOS GENERADOS:\n")
    f.write(f"  - {metrics_file}\n")
    f.write(f"  - {importance_file}\n")
    f.write(f"  - {predictions_file}\n")
    f.write(f"  - {summary_file}\n\n")

    f.write("="*80 + "\n")
    f.write("COMANDO PARA VER:\n")
    f.write(f"  cat {summary_file}\n")

print(f"✓ Resumen ejecutivo guardado en: {summary_file}")

# IMPRIMIR RESUMEN EN CONSOLA
print("\n" + "="*80)
print("RESUMEN DE RESULTADOS")
print("="*80)
print(f"AUC-ROC:        {auc:.4f}  {'✓ BUENO' if auc >= 0.70 else '⚠ MEJORABLE'}")
print(f"Accuracy:       {accuracy:.4f}  ({accuracy*100:.1f}%)")
print(f"Precision:      {precision:.4f}")
print(f"Recall:         {recall:.4f}")
print(f"\nTiempo total:   {total_time/60:.1f} minutos")
print(f"\nTop 3 Features Importantes:")
for i, (fname, coef, abs_coef) in enumerate(feature_importance[:3], 1):
    print(f"  {i}. {fname} (coef: {coef:.4f})")

print("\n" + "="*80)
print("ARCHIVOS DE RESULTADOS:")
print("="*80)
print(f"  1. Métricas:        {metrics_file}")
print(f"  2. Features:        {importance_file}")
print(f"  3. Predicciones:    {predictions_file}")
print(f"  4. Resumen:         {summary_file}")
print()
print("Para ver todos los resultados:")
print(f"  ls -lh {results_dir}/")
print(f"  cat {summary_file}")
print("="*80)

# Detener Spark
spark.stop()

print("\n✓ Análisis completado exitosamente!")
print()
