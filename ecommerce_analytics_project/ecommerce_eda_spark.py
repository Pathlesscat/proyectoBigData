#!/usr/bin/env python3
"""
Análisis Exploratorio de Datos (EDA) - E-Commerce Dataset
Dataset: Eventos de comportamiento de usuarios en tienda online (Octubre 2019)
Registros: ~42.4 millones de eventos
Tamaño: 5.3 GB
Fecha: 2026-01-05
"""

import sys
import os
from datetime import datetime
from pyspark.sql import SparkSession
from pyspark.sql.functions import *
from pyspark.sql.types import *
from pyspark.sql.window import Window

print("=" * 80)
print("ANÁLISIS EXPLORATORIO DE DATOS - E-COMMERCE OCTUBRE 2019")
print("=" * 80)
print(f"Inicio: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print()

# Crear directorio de resultados
results_dir = "/home/cinnmint/hadoop-3.4.1/eda_results"
os.makedirs(results_dir, exist_ok=True)

# ============================================================================
# 1. CREAR SPARKSESSION
# ============================================================================
print("1. Creando SparkSession...")
spark = SparkSession.builder \
    .appName("ECommerce-EDA-Analysis") \
    .master("local[*]") \
    .config("spark.driver.memory", "4g") \
    .config("spark.executor.memory", "4g") \
    .config("spark.sql.adaptive.enabled", "true") \
    .config("spark.sql.adaptive.coalescePartitions.enabled", "true") \
    .config("spark.serializer", "org.apache.spark.serializer.KryoSerializer") \
    .getOrCreate()

print(f"   ✓ SparkSession creado - Spark {spark.version}")
print(f"   ✓ Master: {spark.sparkContext.master}")
print()

# ============================================================================
# 2. CARGAR DATOS DESDE HDFS
# ============================================================================
print("2. Cargando datos desde HDFS...")
hdfs_path = "hdfs://localhost:9000/user/hadoop/ecommerce/raw/data.csv"

# Schema del dataset
schema = StructType([
    StructField("event_time", StringType(), True),
    StructField("event_type", StringType(), True),
    StructField("product_id", LongType(), True),
    StructField("category_id", LongType(), True),
    StructField("category_code", StringType(), True),
    StructField("brand", StringType(), True),
    StructField("price", FloatType(), True),
    StructField("user_id", LongType(), True),
    StructField("user_session", StringType(), True)
])

df = spark.read \
    .format("csv") \
    .option("header", "true") \
    .schema(schema) \
    .load(hdfs_path)

# Cache para mejor performance
df.cache()

total_records = df.count()
print(f"   ✓ Datos cargados exitosamente")
print(f"   ✓ Total de registros: {total_records:,}")
print()

# Guardar conteo
with open(f"{results_dir}/02_record_count.txt", "w") as f:
    f.write("=" * 80 + "\n")
    f.write("CONTEO DE REGISTROS\n")
    f.write("=" * 80 + "\n")
    f.write(f"Total de eventos: {total_records:,}\n")
    f.write(f"Archivo: {hdfs_path}\n")
    f.write(f"Fecha de análisis: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    f.write("\nCOMMAND TO VIEW:\n")
    f.write(f"cat {results_dir}/02_record_count.txt\n")

# ============================================================================
# 3. TRANSFORMACIONES Y LIMPIEZA
# ============================================================================
print("3. Aplicando transformaciones...")
df_clean = df \
    .withColumn("event_timestamp", to_timestamp("event_time", "yyyy-MM-dd HH:mm:ss 'UTC'")) \
    .withColumn("event_date", to_date("event_timestamp")) \
    .withColumn("event_hour", hour("event_timestamp")) \
    .withColumn("event_day_of_week", dayofweek("event_timestamp")) \
    .withColumn("event_day_name", date_format("event_timestamp", "EEEE")) \
    .withColumn("brand_clean", lower(trim(coalesce("brand", lit("unknown"))))) \
    .withColumn("category_main", split(coalesce("category_code", lit("unknown")), "\\.").getItem(0)) \
    .withColumn("price_range",
        when(col("price") < 50, "0-50")
        .when((col("price") >= 50) & (col("price") < 100), "50-100")
        .when((col("price") >= 100) & (col("price") < 200), "100-200")
        .when((col("price") >= 200) & (col("price") < 500), "200-500")
        .when((col("price") >= 500) & (col("price") < 1000), "500-1000")
        .otherwise("1000+"))

df_clean.cache()
print("   ✓ Transformaciones aplicadas")
print()

# ============================================================================
# 4. ESTADÍSTICAS GENERALES
# ============================================================================
print("4. Calculando estadísticas generales...")

# Descripción de precio
price_stats = df_clean.select("price").describe().collect()

stats_output = []
stats_output.append("=" * 80)
stats_output.append("ESTADÍSTICAS GENERALES DEL DATASET")
stats_output.append("=" * 80)
stats_output.append("")
stats_output.append("ESTADÍSTICAS DE PRECIO:")
for row in price_stats:
    stats_output.append(f"  {row['summary']:>10s}: {float(row['price']):>12.2f}")

# Usuarios únicos
unique_users = df_clean.select("user_id").distinct().count()
unique_sessions = df_clean.select("user_session").distinct().count()
unique_products = df_clean.select("product_id").distinct().count()

stats_output.append("")
stats_output.append("MÉTRICAS GENERALES:")
stats_output.append(f"  Total eventos:      {total_records:>15,}")
stats_output.append(f"  Usuarios únicos:    {unique_users:>15,}")
stats_output.append(f"  Sesiones únicas:    {unique_sessions:>15,}")
stats_output.append(f"  Productos únicos:   {unique_products:>15,}")
stats_output.append(f"  Promedio sesiones por usuario: {unique_sessions/unique_users:>10.2f}")
stats_output.append("")
stats_output.append("COMMAND TO VIEW:")
stats_output.append(f"cat {results_dir}/03_general_statistics.txt")

with open(f"{results_dir}/03_general_statistics.txt", "w") as f:
    f.write("\n".join(stats_output))

for line in stats_output:
    print(f"   {line}")
print()

# ============================================================================
# 5. DISTRIBUCIÓN DE EVENTOS
# ============================================================================
print("5. Analizando distribución de eventos...")

event_dist = df_clean.groupBy("event_type") \
    .agg(
        count("*").alias("total_events"),
        countDistinct("user_id").alias("unique_users"),
        countDistinct("user_session").alias("unique_sessions")
    ) \
    .orderBy(desc("total_events"))

event_dist_data = event_dist.collect()

event_output = []
event_output.append("=" * 80)
event_output.append("DISTRIBUCIÓN DE TIPOS DE EVENTOS")
event_output.append("=" * 80)
event_output.append("")
event_output.append(f"{'Tipo de Evento':<15} {'Total Eventos':>15} {'% Total':>10} {'Usuarios':>12} {'Sesiones':>12}")
event_output.append("-" * 80)

for row in event_dist_data:
    percentage = (row['total_events'] / total_records) * 100
    event_output.append(
        f"{row['event_type']:<15} {row['total_events']:>15,} {percentage:>9.2f}% "
        f"{row['unique_users']:>12,} {row['unique_sessions']:>12,}"
    )

event_output.append("")
event_output.append("COMMAND TO VIEW:")
event_output.append(f"cat {results_dir}/04_event_distribution.txt")

with open(f"{results_dir}/04_event_distribution.txt", "w") as f:
    f.write("\n".join(event_output))

for line in event_output:
    print(f"   {line}")
print()

# ============================================================================
# 6. ANÁLISIS TEMPORAL
# ============================================================================
print("6. Analizando patrones temporales...")

# Eventos por hora
hourly = df_clean.groupBy("event_hour") \
    .count() \
    .orderBy("event_hour") \
    .collect()

hourly_output = []
hourly_output.append("=" * 80)
hourly_output.append("ACTIVIDAD POR HORA DEL DÍA")
hourly_output.append("=" * 80)
hourly_output.append("")
hourly_output.append(f"{'Hora':>4} {'Eventos':>12} {'% del Total':>12} {'Barra Visual':<30}")
hourly_output.append("-" * 80)

max_hourly = 0
for h in hourly:
    if h['count'] > max_hourly:
        max_hourly = h['count']
for row in hourly:
    percentage = (row['count'] / total_records) * 100
    bar_length = int((row['count'] / max_hourly) * 40)
    bar = "█" * bar_length
    hourly_output.append(f"{row['event_hour']:>4} {row['count']:>12,} {percentage:>11.2f}% {bar}")

hourly_output.append("")
hourly_output.append("COMMAND TO VIEW:")
hourly_output.append(f"cat {results_dir}/05_hourly_activity.txt")

with open(f"{results_dir}/05_hourly_activity.txt", "w") as f:
    f.write("\n".join(hourly_output))

for line in hourly_output[:15]:  # Mostrar primeras horas
    print(f"   {line}")
print(f"   ... (ver archivo completo)")
print()

# Eventos por día de la semana
daily = df_clean.groupBy("event_day_name") \
    .count() \
    .orderBy(desc("count")) \
    .collect()

daily_output = []
daily_output.append("=" * 80)
daily_output.append("ACTIVIDAD POR DÍA DE LA SEMANA")
daily_output.append("=" * 80)
daily_output.append("")
daily_output.append(f"{'Día':>15} {'Eventos':>15} {'% del Total':>12}")
daily_output.append("-" * 80)

for row in daily:
    percentage = (row['count'] / total_records) * 100
    daily_output.append(f"{row['event_day_name']:>15} {row['count']:>15,} {percentage:>11.2f}%")

daily_output.append("")
daily_output.append("COMMAND TO VIEW:")
daily_output.append(f"cat {results_dir}/06_daily_activity.txt")

with open(f"{results_dir}/06_daily_activity.txt", "w") as f:
    f.write("\n".join(daily_output))

for line in daily_output:
    print(f"   {line}")
print()

# ============================================================================
# 7. ANÁLISIS DE CATEGORÍAS
# ============================================================================
print("7. Analizando categorías de productos...")

category_analysis = df_clean.groupBy("category_main") \
    .agg(
        count("*").alias("total_events"),
        countDistinct("user_id").alias("unique_users"),
        countDistinct("product_id").alias("unique_products"),
        avg("price").alias("avg_price"),
        sum(when(col("event_type") == "purchase", 1).otherwise(0)).alias("purchases"),
        sum(when(col("event_type") == "purchase", col("price")).otherwise(0)).alias("revenue")
    ) \
    .orderBy(desc("total_events")) \
    .limit(20)

cat_data = category_analysis.collect()

cat_output = []
cat_output.append("=" * 100)
cat_output.append("TOP 20 CATEGORÍAS POR ACTIVIDAD")
cat_output.append("=" * 100)
cat_output.append("")
cat_output.append(f"{'Categoría':<20} {'Eventos':>12} {'Usuarios':>10} {'Productos':>10} {'Precio Avg':>12} {'Compras':>10} {'Revenue':>15}")
cat_output.append("-" * 100)

for row in cat_data:
    cat_output.append(
        f"{row['category_main']:<20} {row['total_events']:>12,} {row['unique_users']:>10,} "
        f"{row['unique_products']:>10,} ${row['avg_price']:>11,.2f} {row['purchases']:>10,} "
        f"${row['revenue']:>14,.2f}"
    )

cat_output.append("")
cat_output.append("COMMAND TO VIEW:")
cat_output.append(f"cat {results_dir}/07_category_analysis.txt")

with open(f"{results_dir}/07_category_analysis.txt", "w") as f:
    f.write("\n".join(cat_output))

for line in cat_output[:15]:
    print(f"   {line}")
print(f"   ... (ver archivo completo)")
print()

# ============================================================================
# 8. ANÁLISIS DE MARCAS
# ============================================================================
print("8. Analizando marcas más populares...")

brand_analysis = df_clean.filter(col("brand_clean") != "unknown") \
    .groupBy("brand_clean") \
    .agg(
        count("*").alias("total_events"),
        countDistinct("user_id").alias("unique_users"),
        sum(when(col("event_type") == "purchase", col("price")).otherwise(0)).alias("revenue")
    ) \
    .orderBy(desc("revenue")) \
    .limit(20)

brand_data = brand_analysis.collect()

brand_output = []
brand_output.append("=" * 80)
brand_output.append("TOP 20 MARCAS POR REVENUE")
brand_output.append("=" * 80)
brand_output.append("")
brand_output.append(f"{'Marca':<25} {'Eventos':>12} {'Usuarios':>12} {'Revenue':>15}")
brand_output.append("-" * 80)

for row in brand_data:
    brand_output.append(
        f"{row['brand_clean']:<25} {row['total_events']:>12,} "
        f"{row['unique_users']:>12,} ${row['revenue']:>14,.2f}"
    )

brand_output.append("")
brand_output.append("COMMAND TO VIEW:")
brand_output.append(f"cat {results_dir}/08_brand_analysis.txt")

with open(f"{results_dir}/08_brand_analysis.txt", "w") as f:
    f.write("\n".join(brand_output))

for line in brand_output[:15]:
    print(f"   {line}")
print(f"   ... (ver archivo completo)")
print()

# ============================================================================
# 9. FUNNEL DE CONVERSIÓN
# ============================================================================
print("9. Calculando funnel de conversión...")

# Conversión global
funnel_data = df_clean.groupBy("event_type").count().collect()
funnel_dict = {row['event_type']: row['count'] for row in funnel_data}

views = funnel_dict.get('view', 0)
carts = funnel_dict.get('cart', 0)
purchases = funnel_dict.get('purchase', 0)

view_to_cart = (carts / views * 100) if views > 0 else 0
cart_to_purchase = (purchases / carts * 100) if carts > 0 else 0
view_to_purchase = (purchases / views * 100) if views > 0 else 0

funnel_output = []
funnel_output.append("=" * 80)
funnel_output.append("FUNNEL DE CONVERSIÓN GLOBAL")
funnel_output.append("=" * 80)
funnel_output.append("")
funnel_output.append("ETAPAS DEL FUNNEL:")
funnel_output.append(f"  1. Views:     {views:>15,} eventos (100.00%)")
funnel_output.append(f"  2. Carts:     {carts:>15,} eventos ({carts/views*100:>6.2f}%)")
funnel_output.append(f"  3. Purchases: {purchases:>15,} eventos ({purchases/views*100:>6.2f}%)")
funnel_output.append("")
funnel_output.append("TASAS DE CONVERSIÓN:")
funnel_output.append(f"  View → Cart:        {view_to_cart:>6.2f}%")
funnel_output.append(f"  Cart → Purchase:    {cart_to_purchase:>6.2f}%")
funnel_output.append(f"  View → Purchase:    {view_to_purchase:>6.2f}%")
funnel_output.append("")
funnel_output.append("COMMAND TO VIEW:")
funnel_output.append(f"cat {results_dir}/09_conversion_funnel.txt")

with open(f"{results_dir}/09_conversion_funnel.txt", "w") as f:
    f.write("\n".join(funnel_output))

for line in funnel_output:
    print(f"   {line}")
print()

# ============================================================================
# 10. TOP PRODUCTOS
# ============================================================================
print("10. Identificando top productos...")

top_products = df_clean.filter(col("event_type") == "purchase") \
    .groupBy("product_id", "category_main", "brand_clean") \
    .agg(
        count("*").alias("purchase_count"),
        sum("price").alias("total_revenue"),
        avg("price").alias("avg_price")
    ) \
    .orderBy(desc("total_revenue")) \
    .limit(20)

prod_data = top_products.collect()

prod_output = []
prod_output.append("=" * 100)
prod_output.append("TOP 20 PRODUCTOS POR REVENUE")
prod_output.append("=" * 100)
prod_output.append("")
prod_output.append(f"{'Product ID':>12} {'Categoría':<15} {'Marca':<15} {'Compras':>10} {'Precio Avg':>12} {'Revenue Total':>15}")
prod_output.append("-" * 100)

for row in prod_data:
    prod_output.append(
        f"{row['product_id']:>12} {row['category_main']:<15} {row['brand_clean']:<15} "
        f"{row['purchase_count']:>10,} ${row['avg_price']:>11,.2f} ${row['total_revenue']:>14,.2f}"
    )

prod_output.append("")
prod_output.append("COMMAND TO VIEW:")
prod_output.append(f"cat {results_dir}/10_top_products.txt")

with open(f"{results_dir}/10_top_products.txt", "w") as f:
    f.write("\n".join(prod_output))

for line in prod_output[:15]:
    print(f"   {line}")
print(f"   ... (ver archivo completo)")
print()

# ============================================================================
# 11. RESUMEN EJECUTIVO
# ============================================================================
print("11. Generando resumen ejecutivo...")

total_revenue = df_clean.filter(col("event_type") == "purchase") \
    .agg(sum("price")).collect()[0][0]

avg_order_value = total_revenue / purchases if purchases > 0 else 0

exec_summary = []
exec_summary.append("=" * 80)
exec_summary.append("RESUMEN EJECUTIVO - E-COMMERCE EDA")
exec_summary.append("=" * 80)
exec_summary.append(f"Período: Octubre 2019")
exec_summary.append(f"Fecha de análisis: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
exec_summary.append("")
exec_summary.append("MÉTRICAS CLAVE:")
exec_summary.append(f"  • Total de eventos:           {total_records:>15,}")
exec_summary.append(f"  • Usuarios únicos:            {unique_users:>15,}")
exec_summary.append(f"  • Sesiones únicas:            {unique_sessions:>15,}")
exec_summary.append(f"  • Productos únicos:           {unique_products:>15,}")
exec_summary.append(f"  • Total compras:              {purchases:>15,}")
exec_summary.append(f"  • Revenue total:              ${total_revenue:>14,.2f}")
exec_summary.append(f"  • Valor promedio de orden:    ${avg_order_value:>14,.2f}")
exec_summary.append("")
exec_summary.append("CONVERSIÓN:")
exec_summary.append(f"  • Tasa View → Cart:           {view_to_cart:>14.2f}%")
exec_summary.append(f"  • Tasa Cart → Purchase:       {cart_to_purchase:>14.2f}%")
exec_summary.append(f"  • Tasa View → Purchase:       {view_to_purchase:>14.2f}%")
exec_summary.append("")
exec_summary.append("ARCHIVOS GENERADOS:")
exec_summary.append(f"  02_record_count.txt          - Conteo de registros")
exec_summary.append(f"  03_general_statistics.txt    - Estadísticas generales")
exec_summary.append(f"  04_event_distribution.txt    - Distribución de eventos")
exec_summary.append(f"  05_hourly_activity.txt       - Actividad por hora")
exec_summary.append(f"  06_daily_activity.txt        - Actividad por día")
exec_summary.append(f"  07_category_analysis.txt     - Análisis de categorías")
exec_summary.append(f"  08_brand_analysis.txt        - Análisis de marcas")
exec_summary.append(f"  09_conversion_funnel.txt     - Funnel de conversión")
exec_summary.append(f"  10_top_products.txt          - Top productos")
exec_summary.append(f"  11_executive_summary.txt     - Este resumen")
exec_summary.append("")
exec_summary.append("COMMAND TO VIEW ALL:")
exec_summary.append(f"ls -lh {results_dir}/")
exec_summary.append(f"cat {results_dir}/11_executive_summary.txt")

with open(f"{results_dir}/11_executive_summary.txt", "w") as f:
    f.write("\n".join(exec_summary))

for line in exec_summary:
    print(f"   {line}")
print()

# ============================================================================
# FINALIZACIÓN
# ============================================================================
print("=" * 80)
print("ANÁLISIS COMPLETADO EXITOSAMENTE")
print("=" * 80)
print(f"Fin: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print(f"\nResultados guardados en: {results_dir}/")
print("\nPara ver todos los resultados ejecuta:")
print(f"  ls -lh {results_dir}/")
print(f"  cat {results_dir}/11_executive_summary.txt")
print("=" * 80)

# Limpiar cache y detener Spark
df.unpersist()
df_clean.unpersist()
spark.stop()
