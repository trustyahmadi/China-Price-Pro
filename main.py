# -*- coding: utf-8 -*-
"""China Price Pro - Android product pricing app."""
import os, sys, sqlite3, shutil, datetime, csv
from pathlib import Path

from kivy.app import App
from kivy.lang import Builder
from kivy.metrics import dp
from kivy.core.window import Window
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.spinner import Spinner
from kivy.uix.popup import Popup

KV = r'''
<MainUI>:
    orientation: 'vertical'
    padding: dp(8)
    spacing: dp(6)
    canvas.before:
        Color:
            rgba: (0.055, 0.075, 0.12, 1)
        Rectangle:
            pos: self.pos
            size: self.size
    BoxLayout:
        size_hint_y: None
        height: dp(48)
        Label:
            text: 'CHINA PRICE PRO'
            bold: True
            font_size: '20sp'
            color: (0.35, 0.9, 0.65, 1)
        Label:
            id: rate_label
            text: 'نرخ یوآن: -'
            font_size: '14sp'
            color: (1,1,1,1)
            size_hint_x: 1.1
    BoxLayout:
        size_hint_y: None
        height: dp(42)
        spacing: dp(4)
        Button:
            text: 'محصولات'
            on_release: root.show_products()
        Button:
            text: 'افزودن محصول'
            on_release: root.show_form()
        Button:
            text: 'نرخ یوآن'
            on_release: root.show_rate()
        Button:
            text: 'گزارش‌ها'
            on_release: root.show_exports()
    Label:
        id: status
        text: 'مدیریت قیمت محصولات وارداتی'
        size_hint_y: None
        height: dp(28)
        color: (0.8,0.85,0.9,1)
    ScrollView:
        do_scroll_x: False
        GridLayout:
            id: content
            cols: 1
            spacing: dp(6)
            padding: dp(4)
            size_hint_y: None
            height: self.minimum_height
'''


def fmt(n):
    try: return f"{float(n):,.0f}"
    except Exception: return str(n)


def safe_float(value, default=0.0):
    s = str(value).strip().replace(',', '').replace('٬','').replace('٫','.')
    if not s: return default
    return float(s)

class MainUI(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.db_path = os.path.join(App.get_running_app().user_data_dir, 'china_price_pro.db')
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self.init_db()
        self.current_product_id = None
        self.refresh_rate_label()
        self.show_products()

    def init_db(self):
        c = self.conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)''')
        c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('yuan_rate','45000')")
        c.execute('''CREATE TABLE IF NOT EXISTS categories (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL)''')
        c.execute('''CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, category TEXT DEFAULT 'سایر محصولات',
            yuan_price REAL NOT NULL DEFAULT 0, freight REAL NOT NULL DEFAULT 0,
            extra_cost REAL NOT NULL DEFAULT 0, profit_percent REAL NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL)''')
        c.execute('''CREATE TABLE IF NOT EXISTS price_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT, product_id INTEGER, product_name TEXT,
            rate REAL, final_price REAL, recorded_at TEXT)''')
        for name in ['ماشین اصلاح','لوازم آرایشگاهی','لوازم الکترونیکی','لوازم جانبی','سایر محصولات']:
            c.execute('INSERT OR IGNORE INTO categories(name) VALUES(?)', (name,))
        self.conn.commit()

    def get_rate(self):
        row = self.conn.execute("SELECT value FROM settings WHERE key='yuan_rate'").fetchone()
        return safe_float(row['value'], 45000)

    def set_status(self, text): self.ids.status.text = text

    def refresh_rate_label(self):
        self.ids.rate_label.text = 'نرخ یوآن: ' + fmt(self.get_rate()) + ' تومان'

    def clear_content(self): self.ids.content.clear_widgets()

    def add_label(self, text, height=dp(30), color=(1,1,1,1), size='14sp', bold=False):
        w = Label(text=str(text), size_hint_y=None, height=height, color=color, font_size=size, bold=bold,
                  halign='right', valign='middle')
        w.bind(size=lambda inst, val: setattr(inst, 'text_size', (val[0]-dp(12), None)))
        self.ids.content.add_widget(w)
        return w

    def add_button(self, text, callback, height=dp(42), bg=(0.12,0.42,0.34,1)):
        b = Button(text=text, size_hint_y=None, height=height, background_normal='', background_color=bg)
        b.bind(on_release=lambda *_: callback())
        self.ids.content.add_widget(b)
        return b

    def field(self, hint, value=''):
        w = TextInput(hint_text=hint, text=str(value), multiline=False, size_hint_y=None, height=dp(44),
                      padding=(dp(10), dp(10)), font_size='15sp')
        self.ids.content.add_widget(w)
        return w

    def calc(self, product):
        base = float(product['yuan_price']) * self.get_rate() + float(product['freight']) + float(product['extra_cost'])
        profit = base * float(product['profit_percent']) / 100.0
        return base, profit, base + profit

    def show_products(self):
        self.clear_content()
        products = self.conn.execute('SELECT * FROM products ORDER BY name COLLATE NOCASE').fetchall()
        self.add_label(f'تعداد محصولات: {len(products)}', height=dp(36), color=(0.35,0.9,0.65,1), bold=True, size='16sp')
        search = TextInput(hint_text='جست‌وجوی نام محصول یا دسته‌بندی...', multiline=False,
                           size_hint_y=None, height=dp(42), font_size='14sp')
        self.ids.content.add_widget(search)
        holder = GridLayout(cols=1, spacing=dp(5), size_hint_y=None)
        holder.bind(minimum_height=holder.setter('height'))
        self.ids.content.add_widget(holder)
        def render(query=''):
            holder.clear_widgets()
            q = query.strip().lower()
            for p in products:
                if q and q not in p['name'].lower() and q not in p['category'].lower(): continue
                base, prof, final = self.calc(p)
                card = BoxLayout(orientation='vertical', size_hint_y=None, height=dp(116), padding=dp(7), spacing=dp(2))
                card.add_widget(Label(text=f"{p['name']}  |  {p['category']}", bold=True, halign='right', size_hint_y=None, height=dp(27)))
                card.add_widget(Label(text=f"{fmt(p['yuan_price'])} یوآن  •  خرید تمام‌شده: {fmt(base)} تومان  •  سود: {p['profit_percent']:g}%", halign='right', size_hint_y=None, height=dp(25), font_size='12sp'))
                card.add_widget(Label(text=f'قیمت فروش: {fmt(final)} تومان', color=(0.35,0.9,0.65,1), bold=True, halign='right', size_hint_y=None, height=dp(25)))
                actions = BoxLayout(size_hint_y=None, height=dp(32), spacing=dp(4))
                edit = Button(text='ویرایش')
                edit.bind(on_release=lambda *_ , pid=p['id']: self.show_form(pid))
                delete = Button(text='حذف', background_color=(0.65,0.2,0.2,1))
                delete.bind(on_release=lambda *_ , pid=p['id']: self.confirm_delete(pid))
                actions.add_widget(edit); actions.add_widget(delete); card.add_widget(actions)
                holder.add_widget(card)
        search.bind(text=lambda _, value: render(value))
        render()
        if not products: self.add_label('هنوز محصولی ثبت نشده است. از دکمه «افزودن محصول» استفاده کن.', height=dp(60))

    def show_form(self, product_id=None):
        self.current_product_id = product_id
        self.clear_content()
        p = self.conn.execute('SELECT * FROM products WHERE id=?',(product_id,)).fetchone() if product_id else None
        self.add_label('ویرایش محصول' if p else 'ثبت محصول جدید', height=dp(36), bold=True, size='17sp')
        name = self.field('نام محصول', p['name'] if p else '')
        cats = [r['name'] for r in self.conn.execute('SELECT name FROM categories ORDER BY name').fetchall()]
        if not cats: cats=['سایر محصولات']
        cat = Spinner(text=(p['category'] if p else cats[-1]), values=cats, size_hint_y=None, height=dp(44))
        self.ids.content.add_widget(cat)
        yuan = self.field('قیمت خرید به یوآن', p['yuan_price'] if p else '')
        freight = self.field('کرایه اختصاصی به تومان', p['freight'] if p else '0')
        extra = self.field('هزینه اضافی به تومان', p['extra_cost'] if p else '0')
        profit = self.field('درصد سود اختصاصی', p['profit_percent'] if p else '20')
        self.add_button('ذخیره محصول', lambda: self.save_product(product_id, name.text, cat.text, yuan.text, freight.text, extra.text, profit.text))
        self.add_button('مدیریت دسته‌بندی‌ها', self.show_categories, bg=(0.2,0.3,0.48,1))
        self.add_button('بازگشت به فهرست', self.show_products, bg=(0.3,0.3,0.35,1))

    def save_product(self, pid, name, category, yuan, freight, extra, profit):
        try:
            name=name.strip()
            if not name: raise ValueError('نام محصول را وارد کن.')
            y=safe_float(yuan); f=safe_float(freight); e=safe_float(extra); s=safe_float(profit)
            if min(y,f,e,s)<0: raise ValueError('مقادیر نمی‌توانند منفی باشند.')
            now=datetime.datetime.now().isoformat(timespec='seconds')
            if pid:
                self.conn.execute('UPDATE products SET name=?,category=?,yuan_price=?,freight=?,extra_cost=?,profit_percent=?,updated_at=? WHERE id=?', (name,category,y,f,e,s,now,pid))
            else:
                self.conn.execute('INSERT INTO products(name,category,yuan_price,freight,extra_cost,profit_percent,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)', (name,category,y,f,e,s,now,now))
            self.conn.commit(); self.set_status('محصول ذخیره شد.'); self.show_products()
        except Exception as ex: self.popup('خطا', str(ex))

    def confirm_delete(self, pid):
        p=self.conn.execute('SELECT name FROM products WHERE id=?',(pid,)).fetchone()
        if not p: return
        self.simple_confirm('حذف محصول', f'محصول «{p["name"]}» حذف شود؟', lambda: self.delete_product(pid))

    def delete_product(self,pid):
        self.conn.execute('DELETE FROM products WHERE id=?',(pid,)); self.conn.commit(); self.show_products(); self.set_status('محصول حذف شد.')

    def show_rate(self):
        self.clear_content(); self.add_label('تنظیم نرخ یوآن', height=dp(38), bold=True, size='17sp')
        self.add_label('نرخ هر ۱ یوآن به تومان را وارد کن. قیمت تمام محصولات با نرخ جدید محاسبه می‌شود.', height=dp(54))
        rate=self.field('نرخ یوآن به تومان', self.get_rate())
        def save():
            try:
                value=safe_float(rate.text)
                if value<=0: raise ValueError('نرخ باید بیشتر از صفر باشد.')
                old=self.get_rate()
                # Preserve a snapshot of all current prices before changing the rate.
                now=datetime.datetime.now().isoformat(timespec='seconds')
                for p in self.conn.execute('SELECT * FROM products').fetchall():
                    base=float(p['yuan_price'])*old+float(p['freight'])+float(p['extra_cost'])
                    final=base*(1+float(p['profit_percent'])/100)
                    self.conn.execute('INSERT INTO price_history(product_id,product_name,rate,final_price,recorded_at) VALUES(?,?,?,?,?)', (p['id'],p['name'],old,final,now))
                self.conn.execute("UPDATE settings SET value=? WHERE key='yuan_rate'", (str(value),)); self.conn.commit()
                self.refresh_rate_label(); self.set_status('نرخ جدید ذخیره شد و قیمت همه محصولات به‌روز شد.'); self.show_products()
            except Exception as ex: self.popup('خطا',str(ex))
        self.add_button('ذخیره نرخ و محاسبه مجدد همه محصولات', save)
        self.add_label('نرخ فعلی: '+fmt(self.get_rate())+' تومان', color=(0.35,0.9,0.65,1), height=dp(42))

    def show_categories(self):
        self.clear_content(); self.add_label('مدیریت دسته‌بندی‌ها', height=dp(36), bold=True, size='17sp')
        new=self.field('نام دسته‌بندی جدید')
        def add():
            n=new.text.strip()
            if not n: return self.popup('خطا','نام دسته‌بندی را وارد کن.')
            try: self.conn.execute('INSERT INTO categories(name) VALUES(?)',(n,)); self.conn.commit(); self.show_categories()
            except sqlite3.IntegrityError: self.popup('توجه','این دسته‌بندی از قبل وجود دارد.')
        self.add_button('افزودن دسته‌بندی',add)
        for r in self.conn.execute('SELECT name FROM categories ORDER BY name').fetchall(): self.add_label('• '+r['name'])
        self.add_button('بازگشت',self.show_form,bg=(0.3,0.3,0.35,1))

    def show_exports(self):
        self.clear_content(); self.add_label('گزارش و خروجی گرفتن', height=dp(36), bold=True, size='17sp')
        self.add_label('گزارش شامل نام، دسته، قیمت یوآنی، نرخ تبدیل، کرایه، هزینه اضافی، درصد سود، قیمت تمام‌شده و قیمت فروش است.', height=dp(70))
        self.add_button('خروجی PDF', lambda: self.export_file('pdf'))
        self.add_button('خروجی Excel (XLSX)', lambda: self.export_file('xlsx'))
        self.add_button('خروجی متنی (TXT)', lambda: self.export_file('txt'))
        self.add_button('تهیه نسخه پشتیبان از دیتابیس', self.backup_db, bg=(0.2,0.3,0.48,1))
        self.add_button('تاریخچه قیمت‌های قبلی', self.show_history, bg=(0.2,0.3,0.48,1))
        self.add_label('فایل‌ها در پوشه خصوصی برنامه ذخیره می‌شوند. مسیر پس از ساخت نمایش داده می‌شود.', height=dp(55), color=(0.8,0.85,0.9,1))

    def export_rows(self):
        rows=[]; rate=self.get_rate()
        for p in self.conn.execute('SELECT * FROM products ORDER BY category,name').fetchall():
            base, prof, final=self.calc(p)
            rows.append({'name':p['name'],'category':p['category'],'yuan':p['yuan_price'],'rate':rate,'purchase':p['yuan_price']*rate,'freight':p['freight'],'extra':p['extra_cost'],'profit_pct':p['profit_percent'],'cost':base,'profit':prof,'final':final})
        return rows

    def export_file(self, kind):
        try:
            rows=self.export_rows(); stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
            outdir=os.path.join(App.get_running_app().user_data_dir,'exports'); os.makedirs(outdir,exist_ok=True)
            path=os.path.join(outdir,f'china_price_report_{stamp}.{kind}')
            if kind=='txt':
                with open(path,'w',encoding='utf-8-sig') as f:
                    f.write('CHINA PRICE PRO - گزارش قیمت محصولات\n')
                    f.write('تاریخ: '+datetime.datetime.now().strftime('%Y-%m-%d %H:%M')+'\n')
                    f.write('نرخ یوآن: '+fmt(self.get_rate())+' تومان\n\n')
                    for i,r in enumerate(rows,1):
                        f.write(f"{i}. {r['name']} | دسته: {r['category']} | خرید: {fmt(r['purchase'])} | کرایه: {fmt(r['freight'])} | هزینه اضافی: {fmt(r['extra'])} | سود: {r['profit_pct']:g}% | قیمت نهایی: {fmt(r['final'])} تومان\n")
            elif kind=='xlsx':
                from openpyxl import Workbook
                from openpyxl.styles import Font, PatternFill, Alignment
                wb=Workbook(); ws=wb.active; ws.title='قیمت محصولات'
                headers=['نام محصول','دسته‌بندی','قیمت (یوان)','نرخ یوآن (تومان)','قیمت خرید (تومان)','کرایه','هزینه اضافی','درصد سود','قیمت تمام‌شده','مبلغ سود','قیمت فروش']
                ws.append(headers)
                for cell in ws[1]:
                    cell.font=Font(bold=True,color='FFFFFF'); cell.fill=PatternFill('solid',fgColor='176B55'); cell.alignment=Alignment(horizontal='center')
                for r in rows:
                    n=ws.max_row+1
                    ws.append([r['name'],r['category'],r['yuan'],r['rate'],f'=C{n}*D{n}',r['freight'],r['extra'],r['profit_pct'],f'=E{n}+F{n}+G{n}',f'=I{n}*H{n}/100',f'=I{n}+J{n}'])
                for col,w in enumerate([25,22,15,18,20,16,18,14,20,18,20],1): ws.column_dimensions[chr(64+col)].width=w
                ws.freeze_panes='A2'; ws.auto_filter.ref=ws.dimensions
                info=wb.create_sheet('اطلاعات'); info.append(['نرخ فعلی یوآن (تومان)',self.get_rate()]); info.append(['تاریخ گزارش',datetime.datetime.now().strftime('%Y-%m-%d %H:%M')]); info.append(['توضیح','فرمول‌های قیمت خرید، تمام‌شده، سود و فروش در فایل اکسل قابل محاسبه مجدد هستند.'])
                wb.save(path)
            elif kind=='pdf':
                from reportlab.lib import colors
                from reportlab.lib.pagesizes import A4, landscape
                from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
                from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
                from reportlab.pdfbase import pdfmetrics
                from reportlab.pdfbase.ttfonts import TTFont
                from reportlab.lib.enums import TA_RIGHT, TA_CENTER
                font_path='/system/fonts/NotoNaskhArabic-Regular.ttf' if os.path.exists('/system/fonts/NotoNaskhArabic-Regular.ttf') else '/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf'
                font_name='Helvetica'
                if os.path.exists(font_path):
                    try: pdfmetrics.registerFont(TTFont('PersianFont',font_path)); font_name='PersianFont'
                    except Exception: pass
                def rtl(s):
                    try:
                        import arabic_reshaper
                        from bidi.algorithm import get_display
                        return get_display(arabic_reshaper.reshape(str(s)))
                    except Exception: return str(s)
                styles=getSampleStyleSheet(); title=ParagraphStyle('PTitle',parent=styles['Title'],fontName=font_name,fontSize=15,alignment=TA_CENTER)
                normal=ParagraphStyle('PNormal',parent=styles['Normal'],fontName=font_name,fontSize=8,alignment=TA_RIGHT)
                doc=SimpleDocTemplate(path,pagesize=landscape(A4),rightMargin=18,leftMargin=18,topMargin=22,bottomMargin=22)
                story=[Paragraph(rtl('گزارش قیمت محصولات - CHINA PRICE PRO'),title),Spacer(1,8),Paragraph(rtl('نرخ یوآن: '+fmt(self.get_rate())+' تومان | تاریخ: '+datetime.datetime.now().strftime('%Y-%m-%d %H:%M')),normal),Spacer(1,8)]
                data=[[rtl(x) for x in ['محصول','دسته','یوان','خرید تومان','کرایه','اضافی','سود٪','تمام‌شده','سود','فروش نهایی']]]
                for r in rows: data.append([rtl(str(r['name'])),rtl(str(r['category'])),fmt(r['yuan']),fmt(r['purchase']),fmt(r['freight']),fmt(r['extra']),str(r['profit_pct']),fmt(r['cost']),fmt(r['profit']),fmt(r['final'])])
                table=Table(data,repeatRows=1)
                table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#176B55')),('TEXTCOLOR',(0,0),(-1,0),colors.white),('FONTNAME',(0,0),(-1,-1),font_name),('FONTSIZE',(0,0),(-1,-1),7),('GRID',(0,0),(-1,-1),0.35,colors.grey),('ALIGN',(0,0),(-1,-1),'CENTER'),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#EFF5F2')])]))
                story.append(table); doc.build(story)
            self.popup('خروجی آماده شد', 'فایل ساخته شد:\n'+path)
            self.set_status('خروجی '+kind.upper()+' ساخته شد.')
        except Exception as ex: self.popup('خطا در ساخت خروجی',str(ex))

    def show_history(self):
        self.clear_content(); self.add_label('تاریخچه قیمت‌ها',height=dp(36),bold=True,size='17sp')
        rows=self.conn.execute('SELECT * FROM price_history ORDER BY id DESC LIMIT 200').fetchall()
        if not rows: self.add_label('هنوز سابقه‌ای ثبت نشده است. با تغییر نرخ یوآن، قیمت‌های قبلی ذخیره می‌شوند.')
        for r in rows: self.add_label(f"{r['product_name']} | نرخ: {fmt(r['rate'])} | قیمت قبلی: {fmt(r['final_price'])} تومان | {r['recorded_at']}",height=dp(48),size='12sp')
        self.add_button('بازگشت',self.show_exports,bg=(0.3,0.3,0.35,1))

    def backup_db(self):
        try:
            folder=os.path.join(App.get_running_app().user_data_dir,'backups'); os.makedirs(folder,exist_ok=True)
            path=os.path.join(folder,'china_price_backup_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S')+'.db')
            self.conn.commit(); shutil.copy2(self.db_path,path); self.popup('پشتیبان آماده شد',path)
        except Exception as ex: self.popup('خطا',str(ex))

    def simple_confirm(self,title,message,callback):
        box=BoxLayout(orientation='vertical',padding=dp(10),spacing=dp(8)); box.add_widget(Label(text=message))
        row=BoxLayout(size_hint_y=None,height=dp(42),spacing=dp(6)); pop=Popup(title=title,content=box,size_hint=(.85,.35))
        yes=Button(text='بله'); no=Button(text='انصراف'); yes.bind(on_release=lambda *_:(pop.dismiss(),callback())); no.bind(on_release=pop.dismiss)
        row.add_widget(yes);row.add_widget(no);box.add_widget(row);pop.open()

    def popup(self,title,message):
        box=BoxLayout(orientation='vertical',padding=dp(10),spacing=dp(8)); lbl=Label(text=str(message),halign='center',valign='middle'); lbl.bind(size=lambda i,v:setattr(i,'text_size',v)); box.add_widget(lbl)
        b=Button(text='باشه',size_hint_y=None,height=dp(42)); box.add_widget(b); pop=Popup(title=title,content=box,size_hint=(.9,.45)); b.bind(on_release=pop.dismiss); pop.open()

class ChinaPriceApp(App):
    title='China Price Pro'
    def build(self):
        Window.clearcolor=(0.055,0.075,0.12,1)
        Builder.load_string(KV)
        return MainUI()

if __name__ == '__main__':
    ChinaPriceApp().run()
