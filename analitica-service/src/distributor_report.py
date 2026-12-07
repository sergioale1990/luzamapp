"""Clientes con lista 2 actual y participación en ventas. SQL Server: solo SELECT.

Las cifras son netas de devoluciones: las notas de crédito (vtdevpro/vtdetdev,
tipo 10101) se restan del cliente y de la línea que corresponde, en el período
de la nota. El cliente sale de la venta de origen, porque la nota no lo guarda.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal

from sales_comparison import WAREHOUSES, ZERO, number, atomic_write

DIRECTORY_SQL = """
SELECT cl.ccclcodi AS customer_id, p.epnombre AS customer_name,
       cl.ccclesta AS customer_status
FROM ccmaecli cl
LEFT JOIN epersona p ON p.epcodigo=cl.ccclcodi AND p.epoficin=cl.ccclofic
WHERE cl.ccclofic=? AND EXISTS (
 SELECT 1 FROM ccpercli a
 WHERE a.ccpcccli=cl.ccclcodi AND a.ccpcofic=cl.ccclofic
   AND a.ccpcnper=30 AND a.ccpcesta='91001'
   AND LTRIM(RTRIM(a.ccpcdato))='2'
)
ORDER BY p.epnombre,cl.ccclcodi
"""

SALES_SQL = """
SELECT v.vtvpccli AS customer_id, p.ivprline AS line_id,
       l.ivlidesc AS line_name, SUM(d.vtdpvnmn) AS sales,
       COUNT(*) AS detail_count, COUNT(d.vtdpvnmn) AS amount_count
FROM vtvtapro v
JOIN vtdetvta d ON d.vtdpofic=v.vtvpofic AND d.vtdptdoc=v.vtvptdoc
 AND d.vtdpndoc=v.vtvpndoc
LEFT JOIN ivproduc p ON p.ivprofic=d.vtdpofic AND p.ivprnpro=d.vtdpnpro
LEFT JOIN ivlinpro l ON l.ivliofic=p.ivprofic AND l.ivlicodi=p.ivprline
WHERE v.vtvpofic=? AND v.vtvpesta='91001'
 AND v.vtvptdoc IN ('09003','09004','09007')
 AND v.vtvpcalm IN ({warehouses}) AND v.vtvpfdoc>=? AND v.vtvpfdoc<?
GROUP BY v.vtvpccli,p.ivprline,l.ivlidesc
"""

# Devoluciones. Se exige que la venta de origen siga vigente y pertenezca a los
# mismos puntos de venta y almacenes que suma el reporte, para restar
# exactamente de lo que se sumo. La fecha que filtra es la de la nota.
RETURNS_SQL = """
SELECT v.vtvpccli AS customer_id, p.ivprline AS line_id,
       l.ivlidesc AS line_name, SUM(x.vtpdvdmn) AS sales,
       COUNT(*) AS detail_count, COUNT(x.vtpdvdmn) AS amount_count
FROM vtdevpro n
JOIN vtdetdev x ON x.vtpdofic=n.vtdvofic
 AND x.vtpdtdoc=n.vtdvtdoc AND x.vtpdndoc=n.vtdvndoc
JOIN vtvtapro v ON v.vtvpofic=n.vtdvofic
 AND v.vtvptdoc=n.vtdvtdve AND v.vtvpndoc=n.vtdvndve
LEFT JOIN ivproduc p ON p.ivprofic=x.vtpdofic AND p.ivprnpro=x.vtpdnpro
LEFT JOIN ivlinpro l ON l.ivliofic=p.ivprofic AND l.ivlicodi=p.ivprline
WHERE n.vtdvofic=? AND n.vtdvesta='91001' AND n.vtdvtdoc='10101'
 AND v.vtvpesta='91001' AND v.vtvptdoc IN ('09003','09004','09007')
 AND v.vtvpcalm IN ({warehouses}) AND n.vtdvfdoc>=? AND n.vtdvfdoc<?
GROUP BY v.vtvpccli,p.ivprline,l.ivlidesc
"""


def official_connection():
    # La base la define DB_NAME (orixdbs en trabajo, orixdbs2 en pruebas).
    from db import get_connection
    return get_connection()


def current_database():
    from db import database_name
    return database_name()


def read_rows(cur, sql, *params):
    cur.execute(sql, *params)
    keys=[x[0] for x in cur.description]
    return [dict(zip(keys,row)) for row in cur.fetchall()]


def directory_rows(rows):
    customers={}
    for r in rows:
        key=str(r['customer_id']).strip()
        if key in customers:
            raise ValueError(f'Cliente {key} duplicado en el maestro; revisar antes de generar el reporte.')
        customers[key]=dict(id=key,name=str(r.get('customer_name') or f'Sin nombre ({key})').strip(),
                            status=str(r['customer_status']).strip())
    return customers


def get_directory(connection_factory=None):
    conn=(connection_factory or official_connection)()
    try:
        return directory_rows(read_rows(conn.cursor(),DIRECTORY_SQL,'98101'))
    finally:conn.close()


def ratio(value,total):
    # Sin un total positivo no hay participación que informar: con las
    # devoluciones netas un total puede quedar en cero o en negativo.
    return value/total if total>0 else None


def prepare_report(rows,customers,line_filter=None,return_rows=()):
    """El denominador incluye todas las ventas; el numerador usa lista 2 ACTUAL.

    `return_rows` son las devoluciones del período: restan de la línea y del
    cliente, de modo que todas las cifras quedan netas."""
    if line_filter=='441':line_filter='45'
    lines={};pairs={};totals={}
    for r,signo in [(x,1) for x in rows]+[(x,-1) for x in return_rows]:
        if r['amount_count']!=r['detail_count']:
            raise ValueError('Hay importes de venta nulos; no se genera un total parcial.')
        original=str(r['line_id']).strip() if r['line_id'] is not None else 'SIN_LINEA'
        key='45' if original in ('45','441') else original
        if line_filter and key!=line_filter:continue
        name='STIHL' if key=='45' else str(r.get('line_name') or f'Sin catálogo ({key})').strip()
        line=lines.setdefault(key,dict(id=key,name=name,total=ZERO,distributor_sales=ZERO))
        amount=signo*number(r['sales']);line['total']+=amount
        customer=str(r['customer_id']).strip()
        if customer in customers:
            line['distributor_sales']+=amount
            totals[customer]=totals.get(customer,ZERO)+amount
            pair=pairs.setdefault((key,customer),dict(line_id=key,line_name=name,
                customer_id=customer,customer_name=customers[customer]['name'],sales=ZERO))
            pair['sales']+=amount
    total=sum((l['total'] for l in lines.values()),ZERO)
    dist=sum((l['distributor_sales'] for l in lines.values()),ZERO)
    for l in lines.values():
        l.update(other_sales=l['total']-l['distributor_sales'],share=ratio(l['distributor_sales'],l['total']))
    for p in pairs.values():
        l=lines[p['line_id']]
        p.update(line_share=ratio(p['sales'],l['total']),
                 distributor_share=ratio(p['sales'],l['distributor_sales']))
    ranking=[dict(id=k,name=customers[k]['name'],sales=v,share=ratio(v,total),
                  distributor_share=ratio(v,dist)) for k,v in totals.items()]
    ranking.sort(key=lambda r:(-r['sales'],r['id']))
    directory=[dict(c,sales=totals.get(k,ZERO)) for k,c in customers.items()]
    return dict(total=total,distributor_sales=dist,other_sales=total-dist,share=ratio(dist,total),
        lines=sorted(lines.values(),key=lambda l:(-l['distributor_sales'],l['name'])),
        ranking=ranking,pairs=sorted(pairs.values(),key=lambda p:(p['line_name'],-p['sales'],p['customer_id'])),
        directory=sorted(directory,key=lambda c:(c['name'],c['id'])))


def fetch_report(start,end,warehouse='TODOS',line_filter=None,connection_factory=None):
    first,last=date.fromisoformat(start),date.fromisoformat(end)
    if first>last or first.year<1753 or last==date.max:
        raise ValueError('Período inválido. Usa fechas AAAA-MM-DD, desde 1753.')
    if warehouse!='TODOS' and warehouse not in WAREHOUSES:
        raise ValueError('Almacén no habilitado.')
    warehouses=list(WAREHOUSES) if warehouse=='TODOS' else [warehouse]
    conn=(connection_factory or official_connection)()
    try:
        cur=conn.cursor()
        customers=directory_rows(read_rows(cur,DIRECTORY_SQL,'98101'))
        sql=SALES_SQL.format(warehouses=','.join('?' for _ in warehouses))
        rows=read_rows(cur,sql,'98101',*warehouses,first,last+timedelta(days=1))
        devoluciones=read_rows(cur,RETURNS_SQL.format(warehouses=','.join('?' for _ in warehouses)),
                               '98101',*warehouses,first,last+timedelta(days=1))
        result=prepare_report(rows,customers,line_filter,devoluciones)
        result.update(start=start,end=end,warehouse=warehouse,line_filter=line_filter,
                      generated_at=datetime.now(),database=current_database())
        return result
    finally:conn.close()


def export_report(data,path,directory_only=False):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb=Workbook();wb.remove(wb.active)
    def sheet(name,headers,rows,percent_cols=(),money_cols=()):
        sh=wb.create_sheet(name);sh.append(headers)
        for row in rows:
            sh.append([float(v) if isinstance(v,Decimal) else 'n.a.' if v is None else v for v in row])
            for c in sh[sh.max_row]:
                if isinstance(c.value,str):c.data_type='s'
        for c in sh[1]:
            c.font=Font(name='Calibri',bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='17365D')
            c.alignment=Alignment(wrap_text=True,vertical='center')
        sh.row_dimensions[1].height=32
        for col in range(1,len(headers)+1):
            sh.column_dimensions[get_column_letter(col)].width=22
        for row in sh.iter_rows(min_row=2):
            for col in percent_cols:row[col-1].number_format='0.00%'
            for col in money_cols:row[col-1].number_format='#,##0.00'
        sh.freeze_panes='A2';sh.auto_filter.ref=sh.dimensions;sh.sheet_view.showGridLines=False
        sh.page_setup.orientation='landscape';sh.sheet_properties.pageSetUpPr.fitToPage=True
        sh.page_setup.fitToWidth=1;sh.page_setup.fitToHeight=0
        sh.print_title_rows='1:1'
        return sh
    if not directory_only:
        sheet('Resumen',['Indicador','Valor'],[
            ['Ventas totales Bs',data['total']],['Ventas a distribuidores Bs',data['distributor_sales']],
            ['Ventas a otros clientes Bs',data['other_sales']],['Participación distribuidores',data['share']],
            ['Distribuidores actuales',len(data['directory'])],['Distribuidores con ventas en el período',len(data['ranking'])],
            ['Período',f"{data['start']} al {data['end']}"],
            ['Almacén',data['warehouse']],['Línea',data['line_filter'] or 'Todas']])
        wb['Resumen'].column_dimensions['A'].width=45
        wb['Resumen'].column_dimensions['B'].width=32
        wb['Resumen']['B5'].number_format='0.00%'
        for row in (2,3,4):wb['Resumen'].cell(row,2).number_format='#,##0.00'
        sheet('Por línea',['Código línea','Línea','Ventas totales Bs','Distribuidores Bs','Otros clientes Bs','Participación distribuidores'],
            [[r[k] for k in ('id','name','total','distributor_sales','other_sales','share')] for r in data['lines']],(6,),(3,4,5))
        sheet('Ranking distribuidores',['Código','Distribuidor','Compras Bs','% ventas totales','% ventas a distribuidores'],
            [[r[k] for k in ('id','name','sales','share','distributor_share')] for r in data['ranking']],(4,5),(3,))
        sheet('Distribuidores por línea',['Código línea','Línea','Código cliente','Distribuidor','Compras Bs','% total línea','% distribuidores línea'],
            [[r[k] for k in ('line_id','line_name','customer_id','customer_name','sales','line_share','distributor_share')] for r in data['pairs']],(6,7),(5,))
    headers=['Código cliente','Nombre','Estado cliente','Lista asignada']
    rows=[[r['id'],r['name'],'Activo' if r['status']=='91001' else f"Otro estado ({r['status']})",2] for r in data['directory']]
    if not directory_only:
        headers+=['Compras en período Bs']
        for row,r in zip(rows,data['directory']):row.append(r['sales'])
    sheet('Todos los distribuidores',headers,rows,money_cols=() if directory_only else (5,))
    params=[['Base',data.get('database') or current_database()],['Empresa','98101'],['Lista actual','2 — distribuidor'],
        ['Criterio','ccpercli: atributo 30 activo, valor 2; relacionado con ccmaecli y epersona por empresa y código'],
        ['Alcance del padrón','Todos los clientes con asignación activa de lista 2, incluso sin compras. Se informa el estado del cliente.'],
        ['Histórico','Clasificación ACTUAL del cliente; se incluyen todas sus ventas válidas, aunque se usara lista 1 u otra.'],
        ['Importe','SUM(vtdetvta.vtdpvnmn): venta total con descuento aplicado, sin multiplicar por cantidad ni restar IVA.'],
        ['Devoluciones','Netas: las notas de crédito (tipo 10101) se restan de la línea y del cliente de la venta de origen, '
                        'en el período de la nota. Un total puede quedar en cero o negativo si se devolvió todo lo vendido; '
                        'las participaciones con denominador no positivo se informan como n.a.'],
        ['Generado',str(data['generated_at'])],['Lectura','Solo SELECT en SQL Server. No se garantiza instantánea única frente a cambios concurrentes.']]
    if not directory_only:
        params.extend([['Desde',data['start']],['Hasta (incluida)',data['end']],
            ['Almacén',data['warehouse']],['Línea',data['line_filter'] or 'Todas'],
            ['Almacenes habilitados',', '.join(WAREHOUSES)],['Puntos de venta','09003, 09004, 09007'],
            ['Estado venta','91001'],['Agrupación','45 + 441 → STIHL'],
            ['Cero ventas','Distribuidores sin compras permanecen en el padrón. Participación con denominador cero: n.a.'],
            ['Otros clientes','Incluye cualquier cliente que no tenga actualmente lista 2; no equivale necesariamente a lista pública.']])
    sheet('Parámetros',['Parámetro','Valor'],params)
    for sh in wb:
        for col in range(1,sh.max_column+1):
            if sh.cell(1,col).value in ('Nombre','Línea','Distribuidor'):
                sh.column_dimensions[get_column_letter(col)].width=40
    wb['Parámetros'].column_dimensions['A'].width=28;wb['Parámetros'].column_dimensions['B'].width=105
    for row in wb['Parámetros'].iter_rows(min_row=2):
        row[1].alignment=Alignment(wrap_text=True,vertical='center');wb['Parámetros'].row_dimensions[row[0].row].height=34
    atomic_write(path,wb.save)
    return f'Reporte guardado en: {path}'
