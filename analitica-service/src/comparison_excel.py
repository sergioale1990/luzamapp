"""Formato del top 10, conforme a la referencia amarilla/azul del usuario."""
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.formatting.rule import CellIsRule
from openpyxl.utils import get_column_letter

YELLOW = 'FFFF00'
BLUE = '00B0E0'
GREEN = '00B050'
RED = 'FF0000'


def build_totals(sh, periods, warehouse_label):
    """Dos o tres gestiones; variaciones sobre ventas, conforme al original."""
    last_col = len(periods)*3-1
    last_letter = get_column_letter(last_col)
    sh.merge_cells(start_row=1,start_column=1,end_row=1,end_column=last_col)
    sh['A1']='COMPARATIVO DE VENTAS Y MARGEN DE CONTRIBUCIÓN'
    sh['A1'].font=Font(name='Arial',size=14,bold=True)
    sh.merge_cells(start_row=2,start_column=1,end_row=2,end_column=last_col)
    sh['A2']=warehouse_label+' · Importes superiores en Bs; inferiores en USD'
    thin=Side(style='thin',color='000000')

    def variation(cell,formula):
        cell.value=formula;cell.number_format='0%'
        for operator,color in [('greaterThanOrEqual',GREEN),('lessThan',RED)]:
            sh.conditional_formatting.add(cell.coordinate,CellIsRule(operator=operator,formula=['0'],
                fill=PatternFill('solid',fgColor=color)))

    for i,p in enumerate(periods):
        col=1+i*3
        a,b=get_column_letter(col),get_column_letter(col+1)
        for row in (3,4,9):
            sh.merge_cells(start_row=row,start_column=col,end_row=row,end_column=col+1)
        sh.cell(3,col,f"{p['start']} al {p['end']}")
        sh.cell(4,col,p['year'])
        sh.cell(5,col,'Ventas Netas');sh.cell(5,col+1,'Margen Contribución')
        sh.cell(6,col,float(p['sales']));sh.cell(6,col+1,float(p['margin']))
        sh.cell(9,col,float(p['rate'])).number_format='0.####'
        sh.cell(10,col,f'={a}6/{a}9');sh.cell(10,col+1,f'={b}6/{a}9')
        sh.column_dimensions[a].width=22;sh.column_dimensions[b].width=22
        if i:
            prev=get_column_letter(col-3)
            sh.cell(5,col-1,'Comparación')
            variation(sh.cell(6,col-1),f'=IF({prev}6=0,1,({a}6-{prev}6)/{prev}6)')
            variation(sh.cell(10,col-1),f'=IF({prev}10=0,1,({a}10-{prev}10)/{prev}10)')
            sh.column_dimensions[get_column_letter(col-1)].width=13
    sh.merge_cells(start_row=8,start_column=1,end_row=8,end_column=last_col)
    sh['A8']='TIPO DE CAMBIO (Bs por USD)'
    if len(periods)==3:
        for row in (7,11):
            sh.merge_cells(start_row=row,start_column=4,end_row=row,end_column=5)
        variation(sh['D7'],'=IF(A6=0,1,(G6-A6)/A6)')
        variation(sh['D11'],'=IF(A10=0,1,(G10-A10)/A10)')
    for row in range(4,12):
        for col in range(1,last_col+1):
            cell=sh.cell(row,col)
            cell.border=Border(left=thin,right=thin,top=thin,bottom=thin)
            cell.alignment=Alignment(horizontal='center',vertical='center',wrap_text=True)
            cell.font=Font(name='Arial',size=15 if row in (6,7,10,11) else 11,bold=row!=5)
            if row in (4,5,8,9) and (row!=4 or col%3!=0):
                cell.fill=PatternFill('solid',fgColor=YELLOW)
            if row in (6,10) and col%3!=0:cell.number_format='#,##0.00'
    for row,height in [(1,27),(2,23),(3,22),(4,28),(5,38),(6,30),(7,28),(8,25),(9,25),(10,30),(11,28)]:
        sh.row_dimensions[row].height=height
    sh.merge_cells(start_row=13,start_column=1,end_row=13,end_column=last_col)
    sh['A13']='Comparaciones sobre ventas totales. Fila intermedia: última gestión frente a la primera (solo con tres gestiones).'
    sh.merge_cells(start_row=14,start_column=1,end_row=14,end_column=last_col)
    sh['A14']='Sin base anterior o base cero: +100 % por convención. Los tipos de cambio son los introducidos por el usuario.'
    for row in (13,14):
        sh.cell(row,1).font=Font(name='Arial',size=9)
        sh.cell(row,1).alignment=Alignment(wrap_text=True,vertical='center')
        sh.row_dimensions[row].height=28
    sh.sheet_view.showGridLines=False;sh.freeze_panes='A6'
    sh.print_area=f'A1:{last_letter}14'
    sh.print_options.horizontalCentered=True;sh.sheet_properties.pageSetUpPr.fitToPage=True
    sh.page_setup.orientation='landscape';sh.page_setup.paperSize=sh.PAPERSIZE_A4
    sh.page_setup.fitToWidth=1;sh.page_setup.fitToHeight=1
    sh.page_margins.left=sh.page_margins.right=0.25
    return sh


def build_rankings(wb, ranked, origins, warehouse_label):
    sh = wb.create_sheet('Top 10 por margen', 0)
    sh.append(['LÍNEAS CON MAYOR MARGEN DE CONTRIBUCIÓN (Bs)'])
    sh.merge_cells('A1:H1')
    sh['A1'].font = Font(name='Arial', size=14, bold=True)
    sh.merge_cells('A2:H2'); sh['A2'] = warehouse_label
    previous, current = ranked[0][0], ranked[1][0]
    sh.merge_cells('A3:C3'); sh.merge_cells('E3:H3')
    sh['A3'] = f"{previous['start']} al {previous['end']}"
    sh['E3'] = f"{current['start']} al {current['end']}"
    sh.merge_cells('A4:C4'); sh['A4'] = previous['year']
    sh['D4'] = 'VS'
    sh.merge_cells('E4:H4'); sh['E4'] = current['year']
    # Una fuente por gestión incluye TODAS las líneas. Permite comprobar la base
    # de crecimiento aun cuando una línea no figure en el top anterior.
    source = wb.create_sheet('Datos líneas')
    source.append(['Gestión', 'Código agrupado', 'Línea', 'Margen Bs', 'Ventas Bs', 'Origen'])   # netos de devoluciones
    source_rows = {}
    for period, _ in ranked:
        for line in sorted(period['lines'].values(), key=lambda l:l['id']):
            source.append([period['year'], line['id'], line['name'], float(line['margin']),
                           float(line['sales']), origins.get(line['id'], 'Sin clasificar')])
            source.cell(source.max_row,1).number_format='0'
            source.cell(source.max_row,3).data_type='s'
            source_rows[(period['year'],line['id'])] = source.max_row
    source.auto_filter.ref = source.dimensions
    for index, (period, lines) in enumerate(ranked):
        start = 1 if index == 0 else 5
        origin_col = 9 + index
        for row, line in enumerate(lines, 5):
            src = source_rows[(period['year'],line['id'])]
            sh.cell(row,start,row-4).number_format='0'
            sh.cell(row,start+1,f"='Datos líneas'!C{src}")
            sh.cell(row,start+2,f"='Datos líneas'!D{src}").number_format='#,##0.00'
            sh.cell(row,origin_col,f"='Datos líneas'!F{src}")
            if index:
                base_row=source_rows.get((previous['year'],line['id']))
                sh.cell(row,11,f"='Datos líneas'!D{base_row}" if base_row else 0)
                sh.cell(row,4,f'=IF(K{row}=0,1,(G{row}-K{row})/K{row})').number_format='0%'
        money = 'C' if index == 0 else 'G'
        origin_letter = get_column_letter(origin_col)
        label_col = 2 if index == 0 else 6
        for row, category in [(17,'Nacional'), (18,'Importada')]:
            sh.cell(row,label_col,category.upper())
            sh.cell(row,label_col+1,f'=SUMIF({origin_letter}5:{origin_letter}14,"{category}",{money}5:{money}14)')
            sh.cell(row,label_col+2,f'=IF(SUM({money}5:{money}14)=0,"n.a.",{money}{row}/SUM({money}5:{money}14))').number_format='0%'
    thin = Side(style='thin', color='000000')
    for row in range(4, 15):
        for col in range(1,9):
            c=sh.cell(row,col)
            c.fill=PatternFill('solid',fgColor=YELLOW if col<4 else 'FFE699' if col==4 else BLUE)
            c.font=Font(name='Arial',size=11,bold=True)
            c.border=Border(left=thin,right=thin,top=thin,bottom=thin)
            c.alignment=Alignment(horizontal='left' if col in (2,6) else 'center' if col in (1,4,5) else 'right',
                                  vertical='center',wrap_text=col in (2,6))
        sh.row_dimensions[row].height = 32
    for cell in ('A4','D4','E4'):
        sh[cell].font=Font(name='Arial',size=20 if cell!='D4' else 14,bold=True)
        sh[cell].alignment=Alignment(horizontal='center',vertical='center')
    sh.row_dimensions[4].height=36
    sh.conditional_formatting.add('D5:D14', CellIsRule(operator='greaterThanOrEqual',formula=['0'],
        fill=PatternFill('solid',fgColor=GREEN)))
    sh.conditional_formatting.add('D5:D14', CellIsRule(operator='lessThan',formula=['0'],
        fill=PatternFill('solid',fgColor=RED)))
    for row in (17,18):
        for col in list(range(2,5))+list(range(6,9)):
            cell=sh.cell(row,col)
            cell.fill=PatternFill('solid',fgColor=YELLOW if col<5 else GREEN)
            cell.font=Font(name='Arial',size=11,bold=True)
            cell.border=Border(left=thin,right=thin,top=thin,bottom=thin)
            cell.alignment=Alignment(horizontal='left' if col in (2,6) else 'right',vertical='center')
            if col in (3,7):cell.number_format='#,##0.00'
        sh.row_dimensions[row].height=25
    notes=[
        'Ranking por margen de cada gestión. Participación nacional/importada: solo su top 10.',
        'Variación de cada línea actual contra su margen anterior completo. Sin base o base cero: +100 %.',
        'STIHL agrupa líneas 45 y 441. Total de margen cero: participación n.a.; puede haber márgenes negativos.'
    ]
    for row,text in enumerate(notes,20):
        sh.merge_cells(start_row=row,start_column=1,end_row=row,end_column=8)
        sh.cell(row,1,text).alignment=Alignment(wrap_text=True,vertical='center')
        sh.cell(row,1).font=Font(name='Arial',size=9)
        sh.row_dimensions[row].height=27
    widths={'A':5,'B':31,'C':17,'D':13,'E':5,'F':31,'G':17,'H':10}
    for col,width in widths.items():sh.column_dimensions[col].width=width
    for col in ('I','J','K'):sh.column_dimensions[col].hidden=True
    sh.freeze_panes='C5'
    sh.print_area='A1:H22'
    sh.print_options.horizontalCentered=True
    sh.sheet_properties.pageSetUpPr.fitToPage=True
    sh.page_setup.orientation='landscape';sh.page_setup.paperSize=sh.PAPERSIZE_A4
    sh.page_setup.fitToWidth=1;sh.page_setup.fitToHeight=1
    sh.page_margins.left=sh.page_margins.right=0.25
    sh.page_margins.top=sh.page_margins.bottom=0.3
    sh.sheet_view.showGridLines=False
    return sh
