import sys
import tempfile
import unittest
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from dataset_ia import (parse_codes, validate_dates, prepare_product, export_dataset,
                        PRODUCT_SQL, MOVEMENTS_SQL)
from openpyxl import load_workbook

PRODUCT = dict(product_id=7237, factory_code='APm37', description='Bomba', line_id='LEO')

def movement(mid, day, qty, concept='05605', direction='05702', status='91001', count=1, warehouse='05401'):
    return dict(movement_id=mid, company_id='98101', product_id=7237,
                warehouse_id=warehouse, document_id=mid, document_type='09001',
                movement_date=datetime.fromisoformat(day), direction=direction,
                concept=concept, quantity=Decimal(str(qty)),
                cost_usd_original=Decimal('0'), cost_bs_original=Decimal('0'),
                header_count=count, sale_status=status)

class DatasetTests(unittest.TestCase):
    def analyze(self, rows):
        return prepare_product(PRODUCT, rows, date(2024, 1, 1), date(2024, 1, 3))

    def test_codes_and_injection_rejection(self):
        self.assertEqual(parse_codes('7237, 008000;7237\n9000'), ['7237','8000','9000'])
        for value in ('', '7237 OR 1=1', '7.237', '0', '-1'):
            with self.assertRaises(ValueError): parse_codes(value)

    def test_closed_dates(self):
        self.assertEqual(validate_dates('2024-01-01','2024-01-03')[0], date(2024,1,1))
        for start, end in [('2024-02-01','2024-01-01'), ('1700-01-01','2024-01-01'),
                           ('2024-01-01',date.today().isoformat())]:
            with self.assertRaises(ValueError): validate_dates(start,end)

    def test_opening_adjustments_and_daily_carry(self):
        rows=[movement(1,'2023-12-01',100,'05501','05701'),
              movement(2,'2024-01-01',-20),
              movement(3,'2024-01-01',-5,'05601'),
              movement(4,'2024-01-03',10,'05502','05701')]
        summary, detail, daily, issues=self.analyze(rows)
        self.assertEqual(summary[5:9], [100,-15,85,20])
        self.assertEqual([r[14] for r in daily],[75,75,85])
        self.assertEqual(daily[1][3],0)
        self.assertEqual(len(detail),3)

    def test_transfer_cancels_and_is_not_sale(self):
        rows=[movement(1,'2023-12-01',20,'05501','05701'),
              movement(2,'2024-01-01',-10,'05620'),
              movement(3,'2024-01-01',10,'05520','05701',warehouse='05402')]
        summary, _, daily, _=self.analyze(rows)
        self.assertEqual(summary[7],20)
        self.assertEqual(summary[8],0)
        self.assertEqual(daily[0][9],0)

    def test_cancelled_unmatched_and_ambiguous_sales(self):
        rows=[movement(1,'2023-12-01',20,'05501','05701'),
              movement(2,'2024-01-01',-2,status='91003'),
              movement(3,'2024-01-01',-3,status=None,count=0),
              movement(4,'2024-01-01',-4,count=2)]
        summary, detail, daily, issues=self.analyze(rows)
        self.assertEqual(summary[7],11)  # Ledger preserved, not silently repaired.
        self.assertEqual(summary[8],0)
        self.assertEqual(daily[0][4:6],[9,3])
        self.assertTrue(summary[-1])

    def test_returns_separate_and_reversal_flagged(self):
        rows=[movement(1,'2023-12-01',20,'05501','05701'),
              movement(2,'2024-01-01',-4),
              movement(3,'2024-01-02',2,'05503','05701'),
              movement(4,'2024-01-03',1)]
        summary, _, daily, issues=self.analyze(rows)
        self.assertEqual(summary[8],4)
        self.assertEqual(daily[1][6],2)
        self.assertTrue(any('SIGNO_DIRECCION' in r[-1] for r in issues))

    def test_negative_stock_preserved(self):
        summary, _, daily, _=self.analyze([movement(1,'2023-12-01',1,'05501','05701'),movement(2,'2024-01-01',-3)])
        self.assertEqual(daily[0][14],-2)
        self.assertEqual(daily[0][15],0)
        self.assertTrue(daily[0][16])

    def test_no_history_does_not_invent_sales(self):
        summary, detail, daily, issues=self.analyze([])
        self.assertEqual(daily,[])
        self.assertTrue(any('SIN_HISTORIAL' in r[-1] for r in issues))

    def test_first_movement_and_duplicate_flag(self):
        row=movement(1,'2024-01-02',2,'05501','05701')
        _, detail, daily, issues=self.analyze([row,row])
        self.assertEqual(len(daily),2)
        self.assertEqual(len(detail),2)
        self.assertTrue(any('IDENTIFICADOR_REPETIDO' in r[-1] for r in issues))

    def test_null_quantity_rejected(self):
        row=movement(1,'2024-01-01',1)
        row['quantity']=None
        with self.assertRaises(ValueError): self.analyze([row])

    def test_end_to_end_fake_database_and_excel(self):
        rows=[movement(1,'2023-12-01',10,'05501','05701'),movement(2,'2024-01-01',-3)]
        product=dict(PRODUCT,description='=HYPERLINK("bad")')
        connection=FakeConnection(product,rows)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'dataset.xlsx'
            export_dataset('7237,9999','2024-01-01','2024-01-03',path,
                           connection_factory=lambda:connection)
            wb=load_workbook(path,data_only=False)
            self.assertEqual(wb.sheetnames,['Productos','Movimientos','Stock_diario','Ventas_diarias','Observaciones','Parametros'])
            self.assertEqual(wb['Productos']['C2'].data_type,'s')
            self.assertEqual(wb['Stock_diario']['O2'].value,7)
            self.assertEqual(wb['Ventas_diarias']['D2'].value,3)
            self.assertEqual(wb['Stock_diario'].max_row,4)
            self.assertEqual(wb['Movimientos'].max_row,2)
            wb.close()
        self.assertTrue(connection.closed)
        self.assertEqual(connection.calls[1][1][-1],date(2024,1,4))
        self.assertTrue(all(sql.lstrip().startswith('SELECT') for sql, args in connection.calls))

    def test_failure_keeps_existing_output_and_closes_connection(self):
        row=movement(1,'2024-01-01',1)
        row['quantity']=None
        connection=FakeConnection(PRODUCT,[row])
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'dataset.xlsx';path.write_bytes(b'original')
            with self.assertRaises(ValueError):
                export_dataset('7237','2024-01-01','2024-01-03',path,
                               connection_factory=lambda:connection)
            self.assertEqual(path.read_bytes(),b'original')
        self.assertTrue(connection.closed)

class FakeConnection:
    def __init__(self,product,rows):
        self.product,self.rows=product,rows
        self.calls=[];self.closed=False
    def cursor(self):return self
    def execute(self,sql,*args):
        self.calls.append((sql,args))
        self.data=([self.product] if args[1]=='7237' else []) if sql==PRODUCT_SQL else self.rows
        keys=list(self.data[0]) if self.data else list(self.product)
        self.description=[(key,) for key in keys]
    def fetchall(self):return [tuple(row[c[0]] for c in self.description) for row in self.data]
    def close(self):self.closed=True

if __name__=='__main__':unittest.main()
