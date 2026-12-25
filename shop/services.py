from decimal import Decimal as D, ROUND_HALF_UP
from io import BytesIO
from django.http import FileResponse
from django.utils import timezone
from .models import Product, Event


def money(value):
    return value.quantize(D('.01'), ROUND_HALF_UP)


def quote(cart, address):
    rows = []
    value = tax = D('0.00')
    qty = 0
    for p in Product.objects.select_for_update().filter(pk__in=cart).order_by('pk'):
        n = cart[str(p.pk)]
        subtotal = p.price * n
        gst = money(subtotal * p.gst / 100)
        value += subtotal
        tax += gst
        qty += n
        rows.append(dict(id=p.pk,name=p.name,n=n,price=str(p.price),rate=p.gst,
                         subtotal=str(subtotal),gst=str(gst),stock=p.stock))
    freight = D('5.00') * qty
    local = address and address.state.casefold() == 'west bengal'
    half = money(tax/2)
    taxes = {'CGST':str(half),'SGST':str(tax-half)} if local else {'IGST':str(tax)}
    return dict(rows=rows,qty=qty,value=str(value),freight=str(freight),taxes=taxes,
                total=str(value+tax+freight),address=str(address))


def record(user, detail, order=None):
    Event.objects.create(actor=user.username, detail=detail, order=order)


def pdf(order, kind):
    from reportlab.pdfgen.canvas import Canvas
    buf = BytesIO()
    c = Canvas(buf,pagesize=(595,842))
    bill = order.bill
    number = {'pi':order.number,'invoice':f'TAX-{order.pk:05}','receipt':f'PAY-{order.pk:05}'}[kind]
    title = {'pi':'Proforma invoice','invoice':'Tax invoice','receipt':'Payment confirmation'}[kind]
    date = {'pi':order.created,'invoice':order.invoiced,'receipt':order.confirmed}[kind]
    y = 800
    def line(s,size=11):
        nonlocal y
        if y < 50:
            c.showPage()
            y = 800
        c.setFillColorRGB(.06,.18,.22)
        c.setFont('Helvetica',size)
        c.drawString(40,y,s)
        y -= size+10
    import textwrap
    line('SUPPLYLANE    /    SAMPLE ONLY - NOT FOR PAYMENT OR TAX USE',12)
    line(f'{title}     {number}',21)
    line(f'Issued {timezone.localdate(date)}    |    Reference {order.number}    |    All amounts in INR')
    line('Demo supplier, Kolkata, West Bengal')
    for s in [bill['company'],bill['gstin'],bill['address']]:
        for part in textwrap.wrap(s,72):
            line(part)
    line(' ')
    for row in bill['rows']:
        line(row['name'])
        line("{n} x {price}    |    Value {subtotal}    |    GST {rate}%   {gst}".format(**row))
    line(' ')
    line(f"Product value {bill['value']}    |    Freight {bill['freight']}")
    for k,v in bill['taxes'].items():
        line(f'{k}   {v}')
    line('Total INR '+bill['total'],16)
    if kind != 'pi':
        line('UTR '+order.utr)
    c.save()
    buf.seek(0)
    return FileResponse(buf,as_attachment=True,filename=number+'.pdf')


def report(orders):
    from openpyxl import Workbook
    book = Workbook()
    sheet = book.active
    sheet.title = 'Orders and payments'
    sheet.append(['Reference','Company','Created','Status','Units','Goods','Freight','GST','Total INR','UTR','Confirmed'])
    for o in orders:
        b = o.bill
        sheet.append([o.number,b['company'],str(timezone.localdate(o.created)),o.status,b['qty'],D(b['value']),
                      D(b['freight']),sum(map(D,b['taxes'].values())),D(b['total']),o.utr,
                      str(timezone.localdate(o.confirmed)) if o.confirmed else ''])
        sheet.cell(sheet.max_row,2).data_type='s'
    sheet.freeze_panes='A2'
    for col in 'ABCDEFGHIJK':
        sheet.column_dimensions[col].width=23
    buf=BytesIO()
    book.save(buf)
    buf.seek(0)
    return FileResponse(buf,as_attachment=True,filename='sales-payments.xlsx')
