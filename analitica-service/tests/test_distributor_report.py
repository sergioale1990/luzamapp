import unittest
from datetime import datetime
from decimal import Decimal as D
from pathlib import Path
import tempfile
from openpyxl import load_workbook
from distributor_report import (prepare_report,directory_rows,fetch_report,export_report,
                                DIRECTORY_SQL,SALES_SQL,RETURNS_SQL)


def sale(client,line,amount):
    return dict(customer_id=client,line_id=line,line_name='Vulcano' if line=='70' else 'Prueba',
                sales=D(amount),detail_count=1,amount_count=1)


class DistributorTests(unittest.TestCase):
    def customers(self):
        return directory_rows([dict(customer_id=1,customer_name='Tacaraya',customer_status='91001'),
            dict(customer_id=2,customer_name='Hidrofer',customer_status='91001'),
            dict(customer_id=3,customer_name='Sin compras',customer_status='91002')])

    def test_requested_example_and_directory_without_sales(self):
        result=prepare_report([sale(1,'70','50000'),sale(2,'70','30000'),sale(99,'70','70000')],self.customers())
        self.assertEqual(result['total'],D('150000'))
        self.assertEqual(result['distributor_sales'],D('80000'))
        self.assertEqual(result['share'],D('80000')/D('150000'))
        self.assertEqual(result['ranking'][0]['name'],'Tacaraya')
        self.assertEqual(result['lines'][0]['other_sales'],D('70000'))
        self.assertEqual(next(r for r in result['directory'] if r['id']=='3')['sales'],D('0'))
        self.assertEqual(len(result['directory']),3)

    def test_all_sales_for_current_distributor_and_stihl_grouping(self):
        # No se filtra por lista de la venta; ambas compras del cliente cuentan.
        result=prepare_report([sale(1,'45','100'),sale(1,'441','200'),sale(99,'45','100')],self.customers())
        self.assertEqual(result['distributor_sales'],D('300'))
        self.assertEqual(len(result['lines']),1)
        self.assertEqual(result['lines'][0]['name'],'STIHL')
        self.assertEqual(result['pairs'][0]['sales'],D('300'))
        self.assertNotIn('vtvplpre',SALES_SQL)
        self.assertIn('EXISTS',DIRECTORY_SQL)
        self.assertIn('ccpcnper=30',DIRECTORY_SQL)

    def test_empty_period_and_zero_denominator(self):
        result=prepare_report([],self.customers())
        self.assertEqual(result['total'],D('0'))
        self.assertIsNone(result['share'])
        self.assertEqual(len(result['directory']),3)
        self.assertEqual(result['ranking'],[])

    def test_line_filter_and_missing_catalog_retained(self):
        rows=[sale(1,'70','30'),sale(1,'45','40'),sale(99,None,'100')]
        filtered=prepare_report(rows,self.customers(),'70')
        self.assertEqual(filtered['total'],D('30'))
        self.assertEqual(filtered['share'],D('1'))
        all_rows=prepare_report(rows,self.customers())
        self.assertEqual(all_rows['total'],D('170'))
        self.assertIn('SIN_LINEA',[l['id'] for l in all_rows['lines']])

    def test_null_amount_and_duplicate_client_rejected(self):
        r=sale(1,'70','10');r['amount_count']=0
        with self.assertRaises(ValueError):prepare_report([r],self.customers())
        client=dict(customer_id=1,customer_name='Prueba',customer_status='91001')
        with self.assertRaises(ValueError):directory_rows([client,client])

    def test_read_only_queries_and_inclusive_date(self):
        customers=[dict(customer_id=1,customer_name='Tacaraya',customer_status='91001')]
        sales=[sale(1,'70','80'),sale(99,'70','70')]
        devoluciones=[sale(1,'70','30')]
        class Connection:
            def __init__(self):self.calls=[];self.closed=False
            def cursor(self):return self
            def execute(self,sql,*params):
                self.calls.append((sql,params))
                if 'FROM ccmaecli' in sql:self.rows=customers
                elif 'vtdevpro' in sql:self.rows=devoluciones
                else:self.rows=sales
                self.description=[(k,) for k in self.rows[0]]
            def fetchall(self):return [tuple(r.values()) for r in self.rows]
            def close(self):self.closed=True
        c=Connection()
        result=fetch_report('2026-08-01','2026-08-31','TODOS',connection_factory=lambda:c)
        self.assertTrue(c.closed)
        self.assertEqual(result['total'],D('120'))          # 150 menos 30 devueltos
        self.assertEqual(result['distributor_sales'],D('50'))   # 80 menos 30
        self.assertIn("n.vtdvtdoc='10101'",RETURNS_SQL)
        self.assertEqual(c.calls[-1][1][-1].isoformat(),'2026-09-01')
        self.assertTrue(all(q.lstrip().startswith('SELECT') for q,_ in c.calls))
        self.assertEqual(c.calls[-1][1][1:4],('05405','05406','05494'))
        with self.assertRaises(ValueError):fetch_report('2026-09-01','2026-08-01',connection_factory=lambda:c)
        with self.assertRaises(ValueError):fetch_report('2026-08-01','2026-08-31','05403',connection_factory=lambda:c)

    def test_devoluciones_restan_del_cliente_y_de_la_linea(self):
        result=prepare_report([sale(1,'70','50000'),sale(2,'70','30000'),sale(99,'70','70000')],
                              self.customers(),None,[sale(1,'70','10000')])
        self.assertEqual(result['total'],D('140000'))
        self.assertEqual(result['distributor_sales'],D('70000'))
        self.assertEqual(next(r for r in result['ranking'] if r['name']=='Tacaraya')['sales'],D('40000'))
        self.assertEqual(result['lines'][0]['total'],D('140000'))
        self.assertEqual(result['share'],D('70000')/D('140000'))

    def test_sin_total_positivo_la_participacion_es_na(self):
        result=prepare_report([sale(1,'70','5000')],self.customers(),None,[sale(1,'70','5000')])
        self.assertEqual(result['total'],D('0'))
        self.assertIsNone(result['share'])
        self.assertIsNone(result['lines'][0]['share'])

    def test_excel_complete_roster_and_formula_like_name_as_text(self):
        customers=self.customers();customers['3']['name']='=1+1'
        data=prepare_report([sale(1,'70','80'),sale(99,'70','70')],customers)
        data.update(start='2026-08-01',end='2026-08-31',warehouse='TODOS',line_filter=None,generated_at=datetime(2026,11,5))
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'report.xlsx';export_report(data,path)
            wb=load_workbook(path)
            self.assertEqual(wb['Resumen']['B2'].value,150)
            self.assertEqual(wb['Resumen']['B3'].value,80)
            self.assertEqual(wb['Todos los distribuidores'].max_row,4)
            self.assertEqual(wb['Todos los distribuidores']['B2'].value,'=1+1')
            self.assertEqual(wb['Todos los distribuidores']['B2'].data_type,'s')
            wb.close()
            export_report(data,path,directory_only=True)
            wb=load_workbook(path)
            self.assertEqual(wb.sheetnames,['Todos los distribuidores','Parámetros'])
            self.assertEqual(wb['Todos los distribuidores'].max_column,4)
            wb.close()


if __name__=='__main__':unittest.main()
