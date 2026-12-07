import tempfile
import unittest
from datetime import datetime
from decimal import Decimal as D
from pathlib import Path
from openpyxl import load_workbook
from sales_comparison import (summarize, growth, top_lines, validate_periods,
                              fetch_comparison, export_comparison, SALES_SQL,
                              DEVOLUCIONES_SQL)


def row(product=12280, quantity='1', sale='7800', vat='1014', kqty='-1', cost='-2557.80', line='45'):
    return dict(document_type='09007',document_id=58297,warehouse='05494',
        sale_date=datetime(2026,10,21),product_id=product,quantity=D(quantity),
        net_sale=D(sale),vat=D(vat),line_id=line,line_name='Prueba',matches=1,
        kardex_quantity=D(kqty),kardex_cost=D(cost))


def devolucion(product=12280, quantity='1', sale='7800', vat='1014', cost='2557.80', line='45'):
    """Nota de crédito tal como la devuelve DEVOLUCIONES_SQL: el costo es propio
    de la nota (vtdetdev) y viene en positivo, no del kardex."""
    return dict(document_type='10101',document_id=1944,warehouse='05494',
        sale_date=datetime(2026,11,28),origin_type='09007',origin_id=58297,
        product_id=product,quantity=D(quantity),net_sale=D(sale),vat=D(vat),
        cost=D(cost),line_id=line,line_name='Prueba')


class ComparisonTests(unittest.TestCase):
    def test_validated_sale_58297(self):
        result=summarize([row(),row(2383,'5','315','40.95','-5','-194.88','441')])
        self.assertEqual(result['sales'],D('8115'))
        self.assertEqual(result['margin'],D('4307.37'))
        self.assertEqual(result['details'][1]['unit_cost'],D('38.976'))
        self.assertEqual(list(result['lines']),['45'])
        self.assertEqual(result['lines']['45']['name'],'STIHL')

    def test_quantities_need_not_match(self):
        result=summarize([row(quantity='2')])
        self.assertEqual(result['details'][0]['total_cost'],D('5115.60'))

    def test_discount_already_applied_sale_58279(self):
        r=row(product=4115,sale='1320.00',vat='171.60',cost='-763.04')
        r.update(document_id=58279,list_unit_price=D('1344.774'),discount=D('24.77'))
        result=summarize([r])
        self.assertEqual(result['sales'],D('1320.00'))
        self.assertEqual(result['margin'],D('385.36'))
        self.assertEqual(result['details'][0]['sale_unit_price'],D('1320.00'))

    def test_final_unit_price_does_not_round_before_total(self):
        r=row(quantity='3',sale='100.00')
        result=summarize([r])
        self.assertEqual(result['sales'],D('100.00'))
        self.assertEqual(result['details'][0]['sale_unit_price'],D('100')/D('3'))

    def test_sin_costo_cuenta_la_venta_y_no_el_margen(self):
        """Regla igual al tablero de distribuidores: la venta se cuenta, el margen no."""
        for changes in [{'matches':0},{'kardex_quantity':D('0')},{'kardex_cost':None},{'quantity':D('-1')},
                        {'kardex_cost':D('2557.80')}]:   # costo positivo = signo invertido
            r=row();r.update(changes)
            with self.subTest(changes=changes):
                result=summarize([r])
                self.assertEqual(result['sales'],D('7800'))
                self.assertEqual(result['margin'],D('0'))
                self.assertEqual(result['sales_without_cost'],D('7800'))
                self.assertEqual(len(result['issues']),1)
                self.assertIn('58297',result['issues'][0])
                self.assertIsNone(result['details'][0]['total_cost'])

    def test_venta_sin_importe_si_detiene_el_reporte(self):
        for campo in ('net_sale','vat'):
            r=row();r[campo]=None
            with self.subTest(campo=campo),self.assertRaises(ValueError):summarize([r])

    def test_producto_sin_linea_se_agrupa_aparte(self):
        result=summarize([row(line=None),row()])
        self.assertEqual(sorted(result['lines']),['45','SIN_LINEA'])
        self.assertEqual(result['lines']['SIN_LINEA']['name'],'Sin catálogo')
        self.assertEqual(result['sales'],D('15600'))
        sin_nombre=dict(row(line='520'),line_name='')
        self.assertEqual(summarize([sin_nombre])['lines']['520']['name'],'Sin catálogo (520)')

    def test_una_venta_sin_costo_no_contamina_a_las_demas(self):
        bueno=row(product=1,sale='1000',vat='130',cost='-600')
        malo=row(product=2,sale='500',vat='65');malo['matches']=0
        result=summarize([bueno,malo])
        self.assertEqual((result['sales'],result['margin'],result['sales_without_cost']),
                         (D('1500'),D('270'),D('500')))
        self.assertEqual(result['lines']['45']['sales_without_cost'],D('500'))

    def test_repeated_product_uses_one_aggregated_unit_cost(self):
        # Dos movimientos: 2 unidades a 10 y 4 a 13 => 72/6 = 12.
        # El agregado de kardex aparece en ambos detalles; no se cobra dos veces.
        first=row(quantity='2',sale='100',vat='13',kqty='-6',cost='-72')
        second=row(quantity='4',sale='200',vat='26',kqty='-6',cost='-72')
        first['matches']=second['matches']=2
        result=summarize([first,second])
        self.assertEqual(result['count'],2)
        self.assertEqual(result['sales'],D('300'))
        self.assertEqual([r['unit_cost'] for r in result['details']],[D('12'),D('12')])
        self.assertEqual([r['total_cost'] for r in result['details']],[D('24'),D('48')])
        self.assertEqual(result['margin'],D('189'))

    def test_repeated_kardex_does_not_require_equal_sales_quantity(self):
        r=row(quantity='3',kqty='-6',cost='-72');r['matches']=2
        self.assertEqual(summarize([r])['details'][0]['total_cost'],D('36'))

    def test_growth_convention_and_negative_growth(self):
        self.assertEqual(growth(D('80'),D('100')),D('-.2'))
        self.assertEqual(growth(D('10'),D('0')),D('1'))

    def test_grouping_precedes_top_ten(self):
        rows=[row(line=str(i),sale=str(1000+i)) for i in range(1,13)]
        rows += [row(line='45',sale='5000'),row(line='441',sale='5000')]
        result=summarize(rows)
        self.assertEqual(top_lines(result)[0]['id'],'45')
        self.assertEqual(len(top_lines(result)),10)

    def test_period_validation(self):
        valid=[dict(year=y,start=f'{y}-01-01',end=f'{y}-10-21',rate='7.2') for y in (2025,2026)]
        self.assertEqual(validate_periods(valid)[0]['rate'],D('7.2'))
        for rate in ('0','-1','NaN','Infinity',''):
            invalid=[dict(p) for p in valid];invalid[0]['rate']=rate
            with self.subTest(rate=rate),self.assertRaises(ValueError):validate_periods(invalid)
        invalid=[dict(p) for p in valid];invalid[0]['end']='2026-10-21'
        with self.assertRaises(ValueError):validate_periods(invalid)

    def test_read_only_fetch_with_inclusive_end(self):
        class Connection:
            closed=False
            calls=[]
            def cursor(self):return self
            def execute(self,sql,*args):
                self.calls.append((sql,args))
                self.ultima=devolucion() if 'vtdevpro' in sql else row()
                self.description=[(k,) for k in self.ultima]
            def fetchall(self):return [tuple(self.ultima.values())]
            def close(self):self.closed=True
        c=Connection()
        periods=[dict(year=y,start=f'{y}-01-01',end=f'{y}-10-21',rate='7.2') for y in (2025,2026)]
        data=fetch_comparison(periods,'05494',lambda:c)
        self.assertTrue(c.closed)
        self.assertEqual(len(c.calls),4)   # ventas y devoluciones por gestión
        self.assertEqual(c.calls[1][1][-1].isoformat(),'2025-10-22')
        self.assertTrue(all(sql.lstrip().startswith('SELECT') for sql,_ in c.calls))
        self.assertIn("ivkpctra='05605'",SALES_SQL)
        self.assertIn("n.vtdvtdoc='10101'",DEVOLUCIONES_SQL)
        # La misma venta devuelta por completo deja la gestión en cero.
        self.assertEqual(data['periods'][1]['sales'],D('0'))
        self.assertEqual(data['periods'][1]['margin'],D('0'))
        self.assertEqual(data['periods'][1]['returns'],D('7800'))

    def test_devolucion_resta_venta_y_margen_de_su_linea(self):
        parcial=summarize([row()],[devolucion(sale='3900',vat='507',cost='1278.90')])
        self.assertEqual(parcial['sales'],D('3900'))
        self.assertEqual(parcial['margin'],D('2114.10'))
        self.assertEqual(parcial['returns'],D('3900'))
        self.assertEqual(parcial['lines']['45']['sales'],D('3900'))
        self.assertEqual(parcial['lines']['45']['margin'],D('2114.10'))

    def test_devolucion_sin_costo_resta_la_venta_y_no_el_margen(self):
        for costo in (None,'-10'):
            with self.subTest(costo=costo):
                mala=devolucion(sale='1000',vat='130')
                mala['cost']=None if costo is None else D(costo)
                result=summarize([row()],[mala])
                self.assertEqual(result['sales'],D('6800'))
                self.assertEqual(result['margin'],D('4228.20'))   # el margen queda intacto
                self.assertEqual(result['sales_without_cost'],D('1000'))
                self.assertEqual(len(result['issues']),1)
                self.assertIn('Devolución 10101/1944',result['issues'][0])

    def test_devolucion_sin_importe_si_detiene_el_reporte(self):
        sin_importe=devolucion()
        sin_importe['net_sale']=None
        with self.assertRaises(ValueError):summarize([row()],[sin_importe])

    def test_devolucion_sin_venta_en_el_periodo_deja_la_linea_en_negativo(self):
        result=summarize([],[devolucion()])
        self.assertEqual(result['sales'],D('-7800'))
        self.assertEqual(result['margin'],D('-4228.20'))
        self.assertEqual(result['lines']['45']['name'],'STIHL')
        self.assertEqual(result['details'][0]['movement'],'Devolución')
        self.assertEqual(result['details'][0]['net_sale'],D('-7800'))
        self.assertEqual(result['details'][0]['margin'],D('-4228.20'))

    def test_devolucion_agrupa_441_en_stihl_igual_que_la_venta(self):
        result=summarize([row(line='45')],[devolucion(line='441')])
        self.assertEqual(list(result['lines']),['45'])
        self.assertEqual(result['sales'],D('0'))

    def test_excel_ranking_full_prior_base_and_preserve_file_on_error(self):
        previous=summarize([row(line=str(i),sale=str(9000+i)) for i in range(1,12)]+[row(line='99',sale='4000')])
        current=summarize([row(line='99',sale='8000')])
        data=dict(warehouse='05494',periods=[dict(previous,year=2025,start='2025-01-01',end='2025-10-21',rate=D('7.2')),
            dict(current,year=2026,start='2026-01-01',end='2026-10-21',rate=D('9.3'))])
        origins={str(i):'Nacional' for i in range(1,12)};origins['99']='Importada'
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'report.xlsx'
            export_comparison(data,origins,path)
            wb=load_workbook(path)
            self.assertEqual(wb.sheetnames,['Top 10 por margen','Comparativo total','Datos líneas','Detalle de cálculo','Parámetros'])
            sh=wb['Top 10 por margen']
            self.assertEqual(sh['D5'].value,'=IF(K5=0,1,(G5-K5)/K5)')
            self.assertEqual(sh['D5'].number_format,'0%')
            base_cell=sh['K5'].value.split('!')[1]
            self.assertAlmostEqual(wb['Datos líneas'][base_cell].value,float(previous['lines']['99']['margin']))
            self.assertEqual(sh['B5'].fill.fgColor.rgb[-6:],'FFFF00')
            self.assertEqual(sh['F5'].fill.fgColor.rgb[-6:],'00B0E0')
            self.assertEqual(sh['C17'].value,'=SUMIF(I5:I14,"Nacional",C5:C14)')
            self.assertTrue(sh.column_dimensions['I'].hidden)
            self.assertEqual(wb['Comparativo total']['D10'].value,'=D6/D9')
            wb.close()
            before=path.read_bytes()
            with self.assertRaises(ValueError):export_comparison(data,{},path)
            self.assertEqual(path.read_bytes(),before)

    def test_excel_deja_constancia_de_las_ventas_sin_costo(self):
        sin_costo=row(product=11241,sale='760',vat='98.8',line='520');sin_costo['matches']=0
        actual=summarize([row(line='520',sale='1000',vat='130',cost='-600'),sin_costo])
        data=dict(warehouse='05494',periods=[
            dict(summarize([row(line='520',sale='500',vat='65',cost='-300')]),
                 year=2025,start='2025-12-01',end='2025-12-06',rate=D('7.2')),
            dict(actual,year=2026,start='2026-12-01',end='2026-12-06',rate=D('9.3'))])
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'r.xlsx'
            export_comparison(data,{'520':'Importada'},path)
            wb=load_workbook(path)
            self.assertIn('Observaciones',wb.sheetnames)
            hoja=wb['Observaciones']
            self.assertEqual(hoja.max_row,2)
            self.assertEqual(hoja['A2'].value,2026)
            self.assertIn('Sin movimientos de costo',hoja['B2'].value)
            parametros=[c.value for fila in wb['Parámetros'].iter_rows() for c in fila]
            self.assertTrue(any('SIN COSTO: Bs 760.00' in str(v) for v in parametros))
            # La venta se cuenta igual en el total de la gestión.
            self.assertEqual(wb['Comparativo total']['D6'].value,1760.0)

    def test_total_layout_three_years_and_formulas(self):
        from openpyxl import Workbook
        from comparison_excel import build_totals
        wb=Workbook();sh=wb.active
        periods=[dict(year=y,start=f'{y}-01-01',end=f'{y}-10-21',rate=D('7.2'),
                      sales=D('1000'),margin=D('300')) for y in (2024,2025,2026)]
        build_totals(sh,periods,'Tarija')
        self.assertEqual(sh['A4'].value,2024)
        self.assertEqual(sh['D4'].value,2025)
        self.assertEqual(sh['G4'].value,2026)
        self.assertEqual(sh['C6'].value,'=IF(A6=0,1,(D6-A6)/A6)')
        self.assertEqual(sh['F6'].value,'=IF(D6=0,1,(G6-D6)/D6)')
        self.assertEqual(sh['D7'].value,'=IF(A6=0,1,(G6-A6)/A6)')
        self.assertEqual(sh['D11'].value,'=IF(A10=0,1,(G10-A10)/A10)')
        self.assertEqual(sh['H10'].value,'=H6/G9')
        self.assertIn('D7:E7',str(sh.merged_cells))
        self.assertEqual(sh['A8'].fill.fgColor.rgb[-6:],'FFFF00')
        self.assertEqual(sh['F10'].number_format,'0%')
        self.assertEqual(sh.page_setup.fitToHeight,1)

    def test_local_sqlite_persistence_and_stihl_group(self):
        from comparison_store import save_origins,load_origins,set_origin
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'local.sqlite3'
            save_origins({'441':'Importada','12':'Nacional'},path)
            self.assertEqual(load_origins(path),{'45':'Importada','12':'Nacional'})
            save_origins({'45':'Nacional'},path,only_missing=True)
            self.assertEqual(load_origins(path)['45'],'Importada')
            set_origin('45','Nacional',path)
            self.assertEqual(load_origins(path)['45'],'Nacional')
            set_origin('441','Sin clasificar',path)
            self.assertNotIn('45',load_origins(path))
            with self.assertRaises(ValueError):save_origins({'12':'otro'},path)
            self.assertEqual(load_origins(path),{'12':'Nacional'})

    def test_json_origins_migrate_once_and_keep_local_changes(self):
        import json
        from unittest.mock import patch
        import comparison_store
        import sales_comparison
        with tempfile.TemporaryDirectory() as tmp:
            config=Path(tmp)/'config.json';db=Path(tmp)/'local.sqlite3'
            config.write_text(json.dumps({'origins':{'45':'Importada'},'warehouse':'05494'}),encoding='utf-8')
            with patch.object(sales_comparison,'CONFIG_PATH',config),patch.object(comparison_store,'DATABASE_PATH',db):
                self.assertEqual(sales_comparison.load_settings()['origins'],{'45':'Importada'})
                comparison_store.set_origin('45','Sin clasificar')
                self.assertEqual(sales_comparison.load_settings()['origins'],{})
                self.assertEqual(sales_comparison.load_settings()['warehouse'],'05494')


if __name__=='__main__':unittest.main()
