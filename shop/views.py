from io import BytesIO
import re
import qrcode
from django import forms
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction, IntegrityError
from django.db.models import F, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from .models import User, Company, Profile, Address, Product, Order, Message, Event
from .services import quote, record, pdf, report, D


class Registration(forms.Form):
    company = forms.CharField(max_length=100)
    gstin = forms.RegexField(r'^[A-Za-z0-9]{15}$',label='GSTIN',max_length=15)
    contact = forms.CharField(label='Contact person',max_length=100)
    mobile = forms.RegexField(r'^\d{10}$',max_length=10)
    email = forms.EmailField(max_length=150)
    password = forms.CharField(widget=forms.PasswordInput,min_length=10)


def register(request):
    form = Registration(request.POST or None)
    if form.is_valid():
        d = form.cleaned_data
        try:
            with transaction.atomic():
                co = Company.objects.create(name=d['company'],gstin=d['gstin'].upper(),mobile=d['mobile'])
                email = d['email'].lower()
                u = User.objects.create_user(email,email,d['password'],first_name=d['contact'])
                Profile.objects.create(user=u,company=co,role='Customer')
                record(u,'Registered '+co.name)
            messages.success(request,'Registration received. Sign in with your email to check approval.')
            return redirect('/login/')
        except IntegrityError:
            form.add_error(None,'Email or GSTIN already registered.')
    return render(request,'auth.html',dict(form=form,register=True))


def signin(request):
    form = AuthenticationForm(request,data=request.POST or None)
    if form.is_valid():
        user = form.get_user()
        if hasattr(user,'profile'):
            login(request,user)
            record(user,'Signed in')
            return redirect('/')
        form.add_error(None,'Ask Super Admin to assign a portal profile.')
    return render(request,'auth.html',dict(form=form,demos=[]))


def require(condition):
    if not condition:
        raise PermissionDenied


def context(r):
    p = get_object_or_404(Profile,user=r.user)
    role = p.role
    customer = role=='Customer'
    co = p.company if customer else None
    require(not customer or co)
    orders = Order.objects.select_related('company').order_by('-id')
    if customer:
        orders = orders.filter(company=co)
    elif role=='Finance':
        orders = orders.exclude(status__in=['Admin review','Contacted'])
    elif role=='Logistics':
        orders = orders.filter(confirmed__isnull=False)
    else:
        require(role in ['Admin','Super Admin'])
    return dict(role=role,customer=customer,co=co,admin=role in ['Admin','Super Admin'],
                finance=role in ['Finance','Super Admin'],warehouse=role in ['Logistics','Super Admin'],
                superuser=role=='Super Admin',orders=orders,count=sum(r.session.get('cart',{}).values()))


@login_required
def image(request,pk):
    product = get_object_or_404(Product,pk=pk)
    if not product.image:
        raise Http404
    return FileResponse(product.image.open())


def number(value,default=0):
    return int(value) if value and re.fullmatch('[0-9]{1,8}',value) else default


@login_required
@transaction.atomic
def home(request,page=None):
    r = request
    if page=='logout' and r.method=='POST':
        logout(r)
        return redirect('/login/')
    ctx = context(r)
    co,orders = ctx['co'],ctx['orders']
    page = page or ('catalogue' if co else 'dashboard')
    ctx['page'] = page
    data = r.POST
    act = data.get('action')
    cart = r.session.get('cart',{})
    products = Product.objects.order_by('id')
    if page in ['catalogue','cart','account']:
        require(co)
        addresses = co.address_set.order_by('id')
        address = addresses.filter(pk=r.session.get('address')).first() or addresses.first()
        ctx.update(addresses=addresses,address=address)
        if act=='address':
            street,state = [data.get(k,'').strip() for k in ['street','state']]
            if street and state:
                a = co.address_set.create(street=street[:200],state=state[:50])
                r.session['address']=a.pk
                record(r.user,'Added delivery address')
            return redirect('/account/')
        if act in ['add','update','checkout','select']:
            require(co.approved)
            if act=='select':
                r.session['address']=get_object_or_404(addresses,pk=number(data.get('address'))).pk
                return redirect('/cart/')
            if act in ['add','update']:
                p = get_object_or_404(products,pk=number(data.get('id')))
                key = str(p.pk)
                n = number(data.get('qty'),-1)
                if act=='add':
                    require(n>0)
                    n += cart.get(key,0)
                if n<0 or n>p.stock:
                    messages.error(r,f'Only {p.stock} available. Check the quantity already in your cart.')
                else:
                    if n:
                        cart[key]=n
                    else:
                        cart.pop(key,None)
                    r.session['cart']=cart
                    messages.success(r,'Cart updated.')
                return redirect(r.get_full_path())
            bill = quote(cart,address)
            if not address or not bill['qty'] or len(bill['rows'])!=len(cart) or any(i['n']>i['stock'] for i in bill['rows']):
                messages.error(r,'Check your delivery address and available stock.')
                return redirect('/cart/')
            if bill!=r.session.get('reviewed'):
                messages.error(r,'Review the updated totals and submit again.')
                return redirect('/cart/')
            bill.update(company=co.name,gstin=co.gstin)
            status = 'Admin review' if bill['qty']>250 else 'Awaiting payment'
            o = Order.objects.create(company=co,buyer=r.user,status=status,bill=bill)
            record(r.user,status,o)
            r.session['cart']={}
            return redirect(f'/order/{o.pk}/')
        if page=='cart':
            ctx['bill']=quote(cart,address)
            r.session['reviewed']=ctx['bill']
        if page=='catalogue':
            g = r.GET
            ctx['categories']=products.order_by('category').values_list('category',flat=True).distinct()
            q = g.get('q','').strip()
            items = products.filter(Q(name__icontains=q)|Q(specs__icontains=q)|Q(category__icontains=q),
                                    price__gte=number(g.get('min')),price__lte=number(g.get('max'),99999999),
                                    stock__gte=number(g.get('stock')))
            if g.get('category'):
                items=items.filter(category=g['category'])
            ctx['items']=items
    elif page=='dashboard':
        require(not co)
        if act=='approve':
            require(ctx['admin'])
            company=get_object_or_404(Company,pk=number(data.get('id')),approved=False)
            company.approved=True
            company.save()
            record(r.user,'Approved '+company.name)
            return redirect('/')
        if act=='inward':
            require(ctx['superuser'])
            p=get_object_or_404(products,pk=number(data.get('id')))
            n=number(data.get('qty'))
            p.stock+=n
            p.save()
            record(r.user,f'Stock inward · {p.name} +{n}')
            return redirect('/')
        queue={'Admin':['Admin review'],'Finance':['Under review','Confirmed','Packed','Dispatched','Delivered'],
               'Logistics':['Confirmed','Packed','Dispatched']}.get(ctx['role'])
        work=orders.filter(status__in=queue) if queue else orders
        if ctx['role']=='Finance':
            work=work.filter(invoiced=None)
        ctx.update(pending=Company.objects.filter(approved=False),items=products,low=products.filter(stock__lte=F('threshold')),
                   orders=work,paid=sum((D(o.bill['total']) for o in orders.filter(confirmed__isnull=False)),D('0.00')))
    elif page=='export':
        require(ctx['superuser'])
        record(r.user,'Exported sales and payments')
        return report(orders)
    elif page=='activity':
        require(ctx['superuser'])
        from django.contrib.admin.models import LogEntry
        ctx.update(events=Event.objects.order_by('-id'),changes=LogEntry.objects.all())
    elif page=='chat':
        require(co or ctx['admin'])
        companies=Company.objects.all()
        target=co or companies.filter(pk=number(r.GET.get('id'))).first() or companies.first()
        if target:
            body=data.get('body','').strip()
            if body:
                Message.objects.create(company=target,sender=r.user,body=body[:1000])
                record(r.user,'Message to '+target.name)
                return redirect(r.get_full_path())
            ctx.update(thread=target.message_set.select_related('sender').order_by('id'),target=target,companies=companies)
    elif page!='orders':
        raise Http404
    return render(r,'home.html',ctx)


class Proof(forms.Form):
    proof=forms.ImageField()
    utr=forms.RegexField(r'^[A-Za-z0-9-]{4,64}$')

    def clean_proof(self):
        f=self.cleaned_data['proof']
        if f.size>5*1024*1024 or f.image.format not in ('PNG','JPEG'):
            raise forms.ValidationError('Use PNG or JPEG up to 5 MB.')
        return f


@login_required
@transaction.atomic
def detail(request,pk,doc=None):
    r=request
    ctx=context(r)
    o=get_object_or_404(ctx['orders'].select_for_update(),pk=pk)
    pi=o.number.startswith('PI')
    if doc:
        if doc=='proof' and o.proof and (ctx['finance'] or ctx['customer']):
            return FileResponse(o.proof.open(),as_attachment=True)
        if doc=='qr' and pi:
            buf=BytesIO()
            qrcode.make('DEMO ONLY - NO PAYMENT '+o.number+' INR '+o.bill['total']).save(buf,format='PNG')
            buf.seek(0)
            return FileResponse(buf,content_type='image/png')
        if (doc=='pi' and pi) or (doc=='invoice' and o.invoiced) or (doc=='receipt' and o.confirmed):
            return pdf(o,doc)
        raise Http404
    pay=ctx['customer'] and o.status in ['Awaiting payment','Rejected']
    if r.method=='POST':
        d=r.POST
        action=d.get('action')
        url=f'/order/{pk}/'
        def fail(msg):
            messages.error(r,msg)
            return redirect(url)
        if ctx['customer']:
            require(ctx['co'].approved)
        if action=='reorder' and ctx['customer']:
            cart=r.session.get('cart',{})
            for row in o.bill['rows']:
                key=str(row['id'])
                if not Product.objects.filter(pk=key,stock__gte=cart.get(key,0)+row['n']).exists():
                    return fail('Insufficient stock for '+row['name'])
                cart[key]=cart.get(key,0)+row['n']
            r.session['cart']=cart
            return redirect('/cart/')
        if action=='contact' and ctx['admin'] and o.status=='Admin review':
            o.status='Contacted'
        elif action=='submit' and pay:
            form=Proof(d,r.FILES)
            if not form.is_valid():
                return fail('Use a PNG or JPEG up to 5 MB and a 4–64 character UTR with letters, digits or hyphens.')
            utr=form.cleaned_data['utr'].upper()
            if Order.objects.exclude(pk=pk).filter(utr=utr).exists():
                return fail('Transaction reference already submitted.')
            o.utr=utr
            o.proof=form.cleaned_data['proof']
            o.status='Under review'
            o.reason=''
        elif action=='reject' and ctx['finance'] and o.status=='Under review':
            o.reason=d.get('reason','').strip()[:300]
            if not o.reason:
                return fail('Enter a rejection reason.')
            o.status='Rejected'
        elif action=='confirm' and ctx['finance'] and o.status=='Under review':
            for row in o.bill['rows']:
                if not Product.objects.filter(pk=row['id'],stock__gte=row['n']).update(stock=F('stock')-row['n']):
                    transaction.set_rollback(True)
                    return fail('Stock shortage. Replenish before confirming.')
            o.status='Confirmed'
            o.confirmed=timezone.now()
        elif action=='invoice' and ctx['finance'] and o.confirmed and not o.invoiced:
            o.invoiced=timezone.now()
        elif action=='pack' and ctx['warehouse'] and o.status=='Confirmed':
            o.status='Packed'
        elif action=='dispatch' and ctx['warehouse'] and o.status=='Packed':
            o.courier=d.get('courier','').strip()[:80]
            o.awb=d.get('awb','').strip()[:80]
            if not o.courier or not o.awb:
                return fail('Courier and AWB are required.')
            o.status='Dispatched'
        elif action=='deliver' and ctx['warehouse'] and o.status=='Dispatched':
            o.status='Delivered'
        else:
            raise PermissionDenied
        o.save()
        record(r.user,'Tax invoice issued' if action=='invoice' else o.status,o)
        return redirect(url)
    ctx.update(o=o,bill=o.bill,pi=pi,pay=pay,page='orders')
    return render(r,'detail.html',ctx)



