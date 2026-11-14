# Dataset IA — extracción de ventas e inventario global

## Instalar la actualización

Con la aplicación cerrada, conserva una copia de tu carpeta actual. Copia `app.py`
y el nuevo `dataset_ia.py` a la carpeta que contiene tu `.env` y `db.py`.
También puedes usar el proyecto completo adjunto y copiar tu `.env` existente.
El paquete no incluye credenciales, entornos virtuales ni archivos de IDE.
Las dependencias son las mismas que en v2.2.

```powershell
python -m pip install -r requirements.txt
python app.py
```

La conexión usa la configuración existente. SQL Server 2008 R2 sigue requiriendo
un controlador ODBC y una configuración de conexión compatibles con tu servidor.
No se ha comprobado una conexión real desde el entorno de desarrollo.

## Uso

1. Abre **Dataset IA** en el menú lateral.
2. Pega códigos internos sin separadores de miles: `7237, 8000, 9000`.
   También se aceptan saltos de línea. Los repetidos se consultan una sola vez.
3. Elige fechas en formato AAAA-MM-DD; la fecha final se incluye completa.
   Debe ser anterior a hoy para evitar tratar un día parcial como completo.
4. Pulsa **Exportar dataset a Excel** y elige la ubicación.
5. Empieza por 7237 y concilia el resultado con el kardex del mismo periodo,
   empresa 98101 y todos los almacenes, antes de ampliar la selección.

El módulo ejecuta solo SELECT parametrizados. No usa los módulos de actualización
de precios o costos. Para garantizar permisos de solo lectura a nivel servidor,
utiliza una cuenta SQL con esos permisos. Las otras funciones conservan su
comportamiento original.

## Datos y compatibilidad

Tablas existentes utilizadas: `ivproduc`, `ivkardex`, `vtvtapro`.
Maestro: `ivprnpro`, `ivprcfab`, `ivprdesc`, `ivprline`, filtro `ivprofic=98101`.
No se requiere catálogo de líneas: se exporta el código original `line_id`.
Kardex: campos originales de empresa, producto, almacén, secuencia, documento,
fecha, dirección, concepto, cantidad y costos. Se omite la glosa porque no es
necesaria para el modelo y puede contener datos personales.

Las consultas evitan funciones posteriores a SQL Server 2008 R2. Los acumulados
se calculan en Python con Decimal; al exportar a Excel pasan a valores numéricos.
El detalle de cada producto se carga en memoria; conviene dividir extracciones
muy grandes en lotes. El límite de entrada es 1000 productos. Las hojas se
separan automáticamente antes de superar 1.048.576 filas.

## Reglas

- **Stock:** suma firmada de todos los movimientos del historial disponible hasta
  la fecha. La apertura es la suma de los movimientos anteriores a la fecha
  inicial. Se asume que 05501 es una apertura única, confirmado por el usuario.
- **Ventas válidas:** concepto 05605, dirección 05702, cantidad negativa y una
  única cabecera de venta en estado 91001. El enlace usa empresa, tipo de documento
  y número de documento. Debe verificarse con el primer producto en la base real.
- **Ventas por revisar:** cabecera inexistente/duplicada, estado distinto o signo
  inesperado. No entran en `sales_valid`, pero no se borran del kardex ni del stock.
- **Otros documentos:** no se conoce todavía su mecanismo de anulación. Su cantidad
  original se conserva; el módulo no afirma que todos estén validados.
- **Devoluciones:** 05503 con ingreso, separadas y sin descuento automático de las
  ventas. No se inventa una correspondencia con la venta original.
- **Traspasos:** 05620 salida; 05520 ingreso observado en la captura. Se conserva
  todo el kardex aunque un concepto no esté clasificado. Verificar el catálogo.
  Un neto de traspasos distinto de cero exige revisar tránsito o registros faltantes;
  no se corrige automáticamente ni se atribuye a demanda.
- **Diferencia de conteo:** 05601; demás egresos no venta ni traspaso se agrupan como
  otros egresos. Todos afectan el saldo, ninguno se cuenta como ventas.
- **Signos:** no se aplica ABS ni se fuerza el signo; inconsistencias se reportan.
- **Duplicados:** se marca repetición de empresa y secuencia para revisión;
  no se elimina ninguna fila automáticamente, pues debe confirmarse la clave.
- **Negativos:** se conservan. `stock_nonnegative_display` es solo una columna
  derivada, no una corrección del saldo ni evidencia de inventario físico.

## Hojas exportadas

- **Productos:** identidad, línea, primer movimiento conocido, apertura, movimiento
  neto, cierre, ventas válidas y necesidad de revisar el historial.
- **Movimientos:** detalle original del periodo, clasificación y estado de cotejo.
  No incluye el detalle anterior al periodo, pero este participa en la apertura.
- **Stock_diario:** una fila por producto/día, desde el inicio o su primer movimiento
  si es posterior. Apertura y cierre global, movimientos y banderas de revisión.
- **Ventas_diarias:** ventas válidas, ventas por revisar y devoluciones separadas.
- **Observaciones:** incidencias y límites; no todas las filas son errores.
- **Parametros:** versión, fechas, códigos solicitados, alcance y reglas.

No se generan fechas previas al primer movimiento ni ventas cero para productos
sin historial. Los días vacíos posteriores se rellenan con cero bajo el supuesto
explícito de extracción completa. Un cero con falta de stock no demuestra demanda
cero. El primer movimiento no prueba la fecha de alta del producto.

`stock_review_required` es conservador: si el historial tiene inconsistencias,
se marca la serie completa para revisión. No es una variable predictiva ni una
etiqueta de quiebre. Las marcas de auditoría calculadas usando todo el periodo
no deben introducirse como atributos en un experimento histórico.

Los saldos son existencias registradas, no disponibilidad descontando reservas.
Los costos se conservan sin interpretarlos como precios ni costos unitarios.
Pedidos pendientes, plazos LEO/Vulcano, entrenamiento y pronósticos corresponden
al siguiente módulo y no se calculan aquí.

## Comprobaciones antes de entrenar

- Comparar ventas válidas con el reporte comercial y movimientos con el kardex.
- Verificar apertura + neto = cierre y traspasos compensados.
- Revisar ventas no cotejadas, saldos negativos y faltantes de historial.
- Extraer sin operaciones concurrentes: la conexión usa el aislamiento por defecto,
  no se garantiza una instantánea única para todas las consultas/productos.
- Documentar modificaciones retroactivas: el estado actual de una venta no prueba
  cuál era su estado conocido en una fecha histórica.

## Pruebas incluidas

```powershell
python -m unittest discover -s tests -v
```

Cubren cálculos manuales, aperturas anteriores al periodo, ajustes, traspasos,
reversiones, ventas anuladas/no cotejadas, negativos, fechas, códigos, Excel y
conservación del archivo anterior si falla la extracción. La prueba de extracción
completa usa una conexión simulada, no SQL Server real. Falta validar visualmente
la ventana en Windows y conciliar el primer producto contra la base del usuario.
